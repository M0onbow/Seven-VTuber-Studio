# -*- coding: utf-8 -*-
"""
Async Danmaku TTS Announcer for Seven VTuber Studio.
- Subscribes to server._DANMAKU_SUBSCRIBERS
- Bounded queue (max 5 items) with 15s staleness drop & anti-spam dedup
- Multi-engine slots:
  1. Edge-TTS (edge_tts if installed, auto-fallback to zero-dependency Windows SAPI WAV)
  2. Windows SAPI (.NET System.Speech.Synthesis, 100% offline)
  3. GPT-SoVITS / Custom HTTP TTS API (POST JSON with GET fallback)
"""

import asyncio
from collections import OrderedDict
import json
import os
import queue
import re
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.parse
import urllib.request
import uuid

import requests

try:
    import edge_tts  # type: ignore
except ImportError:
    edge_tts = None


DEFAULT_TTS_CONFIG: Dict[str, Any] = {
    "enabled": False,
    "engine": "edge",  # "edge" | "gptsovits" | "http_tts" | "openai_tts" | "sapi"
    "voice": "zh-CN-XiaoxiaoNeural",
    "model": "tts-1",
    "rate": 1.0,       # 0.6 .. 1.6
    "pitch": 0,        # -20 .. +20 Hz
    "volume": 0.9,     # 0.0 .. 1.0
    "lipSync": False,
    "syncToObs": False,
    "readChat": True,
    "readGift": True,
    "readSc": True,
    "readEnter": False,
    "tplChat": "{user}说：{text}",
    "tplGift": "感谢{user}投喂的{num}个{gift}",
    "tplSc": "收到{user}{price}元醒目留言：{text}",
    "tplEnter": "欢迎{user}来到直播间",
    "apiUrl": "http://127.0.0.1:9880/tts",
    "refAudioPath": "",
    "promptText": "",
    "promptLang": "zh",
    "textLang": "zh",
}

DEFAULT_EDGE_VOICES: List[Dict[str, str]] = [
    {"id": "zh-CN-XiaoxiaoNeural", "label": "晓晓 (zh-CN · 温柔女声)"},
    {"id": "zh-CN-XiaoyiNeural", "label": "晓伊 (zh-CN · 活泼少女)"},
    {"id": "zh-CN-YunxiNeural", "label": "云希 (zh-CN · 清朗男声)"},
    {"id": "zh-CN-YunjianNeural", "label": "云健 (zh-CN · 沉稳播音)"},
    {"id": "zh-CN-YunxiaNeural", "label": "云夏 (zh-CN · 元气少年)"},
    {"id": "zh-CN-liaoning-XiaobeiNeural", "label": "晓北 (东北话女声)"},
    {"id": "zh-TW-HsiaoChenNeural", "label": "晓臻 (zh-TW · 台湾女声)"},
    {"id": "ja-JP-NanamiNeural", "label": "Nanami (ja-JP · 日语女声)"},
]

DEFAULT_OPENAI_TTS_VOICES: List[Dict[str, str]] = [
    {"id": "nova", "label": "nova (活泼女声)"},
    {"id": "shimmer", "label": "shimmer (清亮女声)"},
    {"id": "coral", "label": "coral (自然女声)"},
    {"id": "alloy", "label": "alloy (中性均衡)"},
    {"id": "echo", "label": "echo (温暖男声)"},
    {"id": "fable", "label": "fable (叙事声线)"},
    {"id": "onyx", "label": "onyx (低沉男声)"},
    {"id": "sage", "label": "sage (沉稳声线)"},
]

_BRACKET_EMOTE_RE = re.compile(r"\[[^\]]{1,24}\]")
_HAS_SPEAKABLE_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ffA-Za-z0-9]")


def _clean_speakable_text(text: str) -> str:
    s = _BRACKET_EMOTE_RE.sub("", str(text or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _synth_edge_tts(text: str, voice: str, rate: float, pitch: int) -> Tuple[bytes, str]:
    if edge_tts is None:
        raise RuntimeError("edge-tts not installed")
    pct = int(round((_clamp(rate, 0.5, 2.0) - 1.0) * 100))
    rate_str = f"{pct:+d}%"
    pitch_hz = int(round(_clamp(pitch, -30, 30)))
    pitch_str = f"{pitch_hz:+d}Hz"

    proxies = urllib.request.getproxies()
    proxy_url = proxies.get("https") or proxies.get("http") or None

    async def _run() -> bytes:
        kwargs: Dict[str, Any] = {"voice": voice, "rate": rate_str, "pitch": pitch_str}
        if proxy_url:
            kwargs["proxy"] = proxy_url
        comm = edge_tts.Communicate(text, **kwargs)
        chunks: List[bytes] = []
        async for chunk in comm.stream():
            if chunk.get("type") == "audio" and chunk.get("data"):
                chunks.append(chunk["data"])
        return b"".join(chunks)

    loop = asyncio.SelectorEventLoop() if hasattr(asyncio, "SelectorEventLoop") else asyncio.new_event_loop()
    try:
        audio = loop.run_until_complete(asyncio.wait_for(_run(), timeout=9.0))
    finally:
        try:
            pending = asyncio.all_tasks(loop)
            for t in pending:
                t.cancel()
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        except Exception:
            pass
        loop.close()
    if not audio:
        raise RuntimeError("Edge-TTS returned empty audio")
    return audio, "audio/mpeg"


def _synth_windows_sapi(text: str, rate: float) -> Tuple[bytes, str]:
    """Zero-dependency Windows SAPI speech synthesis to WAV bytes via PowerShell."""
    sapi_rate = int(round(_clamp((rate - 1.0) * 8.0, -6.0, 6.0)))
    fd, tmp_wav = tempfile.mkstemp(prefix="seven_tts_", suffix=".wav")
    os.close(fd)
    try:
        ps = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { "
            "  $zh = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'zh*' } | Select-Object -First 1; "
            "  if ($zh) { $s.SelectVoice($zh.VoiceInfo.Name) } "
            "} catch {}; "
            f"$s.Rate = {sapi_rate}; "
            "$s.SetOutputToWaveFile($env:SEVEN_TTS_OUT); "
            "$s.Speak($env:SEVEN_TTS_TXT); "
            "$s.Dispose();"
        )
        env = os.environ.copy()
        env["SEVEN_TTS_OUT"] = tmp_wav
        env["SEVEN_TTS_TXT"] = text
        CREATE_NO_WINDOW = 0x08000000
        subprocess.run(
            ["powershell", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", ps],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
            check=True,
        )
        with open(tmp_wav, "rb") as f:
            data = f.read()
        if len(data) < 64:
            raise RuntimeError("Windows SAPI returned empty WAV")
        return data, "audio/wav"
    finally:
        try:
            if os.path.exists(tmp_wav):
                os.remove(tmp_wav)
        except Exception:
            pass


def _synth_gptsovits(text: str, cfg: Dict[str, Any]) -> Tuple[bytes, str]:
    url = str(cfg.get("apiUrl") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise RuntimeError("请填写有效的 GPT-SoVITS / 自定义 HTTP TTS 接口地址")

    payload: Dict[str, Any] = {
        "text": text,
        "text_lang": str(cfg.get("textLang") or "zh"),
        "speed_factor": round(_clamp(float(cfg.get("rate") or 1.0), 0.5, 2.0), 2),
    }
    ref_audio = str(cfg.get("refAudioPath") or "").strip()
    if ref_audio:
        payload["ref_audio_path"] = ref_audio
    prompt_txt = str(cfg.get("promptText") or "").strip()
    if prompt_txt:
        payload["prompt_text"] = prompt_txt
        payload["prompt_lang"] = str(cfg.get("promptLang") or "zh")
    speaker = str(cfg.get("voice") or "").strip()
    if speaker and not speaker.endswith("Neural"):
        payload["speaker"] = speaker
        payload["reference_id"] = speaker

    resp = requests.post(url, json=payload, timeout=10)
    if resp.status_code in (404, 405):
        resp = requests.get(url, params=payload, timeout=10)
    if resp.status_code != 200 or not resp.content:
        raise RuntimeError(f"本地/自定义 TTS 接口返回 HTTP {resp.status_code}")
    ctype = resp.headers.get("Content-Type", "audio/wav").split(";")[0].strip() or "audio/wav"
    if ctype.startswith("application/json") or ctype.startswith("text/"):
        raise RuntimeError(f"本地/自定义 TTS 接口未返回音频 ({ctype})")
    return resp.content, ctype


def _synth_openai_tts(text: str, cfg: Dict[str, Any], api_key: str) -> Tuple[bytes, str]:
    base_url = str(cfg.get("apiUrl") or "https://api.openai.com/v1").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        base_url = "https://api.openai.com/v1"
    url = base_url if base_url.endswith("/audio/speech") else f"{base_url}/audio/speech"
    key = str(api_key or "").strip()
    if not key:
        raise RuntimeError("尚未填写 OpenAI TTS API Key")
    model = str(cfg.get("model") or "tts-1").strip() or "tts-1"
    voice = str(cfg.get("voice") or "nova").strip() or "nova"
    speed = round(_clamp(float(cfg.get("rate") or 1.0), 0.25, 4.0), 2)
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model, "voice": voice, "input": text, "speed": speed, "response_format": "mp3"},
        timeout=12,
    )
    if resp.status_code == 401:
        raise RuntimeError("HTTP 401: OpenAI TTS API Key 无效")
    if resp.status_code == 404:
        raise RuntimeError(f"HTTP 404: 接口地址或模型 ({model}) 不可用")
    if resp.status_code != 200 or not resp.content:
        raise RuntimeError(f"OpenAI TTS 返回 HTTP {resp.status_code}")
    ctype = resp.headers.get("Content-Type", "audio/mpeg").split(";")[0].strip() or "audio/mpeg"
    return resp.content, ctype


def synthesize_edge_fallback(
    text: str,
    lang: str = "zh",
    voice: str = "",
    rate: float = 1.0,
    pitch: int = 0,
) -> Tuple[bytes, str, str]:
    """Language-aware free Edge-TTS synthesis with offline Windows SAPI fallback."""
    is_ja = str(lang or "zh").lower().startswith("ja")
    v = str(voice or "").strip()
    if is_ja:
        if not v.lower().startswith("ja-"):
            v = "ja-JP-NanamiNeural"
    else:
        if not v or not v.endswith("Neural") or v.lower().startswith("ja-"):
            v = "zh-CN-XiaoyiNeural"

    if edge_tts is not None:
        try:
            data, ctype = _synth_edge_tts(text, v, rate, pitch)
            return data, ctype, "edge_fallback"
        except Exception:
            pass
    data, ctype = _synth_windows_sapi(text, rate)
    return data, ctype, "sapi_fallback"


def synthesize_tts_multi(
    text: str,
    cfg: Dict[str, Any],
    api_key: str = "",
    allow_edge_fallback: bool = True,
) -> Tuple[bytes, str, str]:
    """Unified multi-engine TTS synthesizer shared by Channel A (Avatar) and Channel B (Audience)."""
    engine = str(cfg.get("engine") or "edge").lower()
    voice = str(cfg.get("voice") or "zh-CN-XiaoxiaoNeural")
    rate = float(cfg.get("rate") or 1.0)
    pitch = int(cfg.get("pitch") or 0)

    if engine in ("gptsovits", "http_tts"):
        data, ctype = _synth_gptsovits(text, cfg)
        return data, ctype, engine

    if engine == "openai_tts":
        data, ctype = _synth_openai_tts(text, cfg, api_key)
        return data, ctype, "openai_tts"

    if engine == "sapi":
        data, ctype = _synth_windows_sapi(text, rate)
        return data, ctype, "sapi"

    # Default: Edge-TTS
    if edge_tts is not None:
        try:
            data, ctype = _synth_edge_tts(text, voice, rate, pitch)
            return data, ctype, "edge"
        except Exception:
            if not allow_edge_fallback:
                raise
    elif not allow_edge_fallback:
        raise RuntimeError("当前 Python 环境未安装 edge-tts")
    data, ctype = _synth_windows_sapi(text, rate)
    return data, ctype, "sapi_fallback"


def list_tts_voices(engine: str, api_url: str = "", api_key: str = "") -> Dict[str, Any]:
    """Dynamically probe available voices/models for the selected TTS engine with graceful fallback."""
    eng = str(engine or "edge").lower()
    t0 = time.perf_counter()

    if eng == "edge":
        if edge_tts is not None:
            try:
                proxies = urllib.request.getproxies()
                proxy_url = proxies.get("https") or proxies.get("http") or None

                async def _list() -> List[Dict[str, Any]]:
                    if proxy_url:
                        return await edge_tts.list_voices(proxy=proxy_url)
                    return await edge_tts.list_voices()

                loop = asyncio.SelectorEventLoop() if hasattr(asyncio, "SelectorEventLoop") else asyncio.new_event_loop()
                try:
                    raw_voices = loop.run_until_complete(asyncio.wait_for(_list(), timeout=8.0))
                finally:
                    loop.close()
                zh_voices = []
                other_voices = []
                for v in raw_voices:
                    sn = str(v.get("ShortName") or "")
                    loc = str(v.get("Locale") or "")
                    gen = str(v.get("Gender") or "")
                    if not sn:
                        continue
                    item = {"id": sn, "label": f"{sn} ({loc} · {gen})"}
                    if loc.startswith(("zh-", "ja-")):
                        zh_voices.append(item)
                    elif loc.startswith("en-US") and len(other_voices) < 6:
                        other_voices.append(item)
                merged = zh_voices + other_voices
                if merged:
                    return {
                        "ok": True,
                        "engine": eng,
                        "voices": merged,
                        "latencyMs": int((time.perf_counter() - t0) * 1000),
                    }
            except Exception:
                pass
        return {
            "ok": True,
            "engine": eng,
            "voices": list(DEFAULT_EDGE_VOICES),
            "fallback": True,
            "note": "网络受限，已加载内置常用中文 Edge 音色列表",
            "latencyMs": int((time.perf_counter() - t0) * 1000),
        }

    if eng == "openai_tts":
        models = ["tts-1", "tts-1-hd", "gpt-4o-mini-tts"]
        base = str(api_url or "https://api.openai.com/v1").strip().rstrip("/")
        if base.endswith("/audio/speech"):
            base = base[: -len("/audio/speech")]
        if api_key and base.startswith(("http://", "https://")):
            try:
                r = requests.get(
                    f"{base}/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=4,
                )
                if r.status_code == 200:
                    data = r.json().get("data") or []
                    found = [str(m.get("id")) for m in data if isinstance(m, dict) and "tts" in str(m.get("id") or "").lower()]
                    if found:
                        models = sorted(set(found))
            except Exception:
                pass
        return {
            "ok": True,
            "engine": eng,
            "voices": list(DEFAULT_OPENAI_TTS_VOICES),
            "models": models,
            "latencyMs": int((time.perf_counter() - t0) * 1000),
        }

    if eng == "sapi":
        voices: List[Dict[str, str]] = []
        try:
            ps = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }; "
                "$s.Dispose();"
            )
            CREATE_NO_WINDOW = 0x08000000
            out = subprocess.check_output(
                ["powershell", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", ps],
                timeout=6,
                creationflags=CREATE_NO_WINDOW,
            ).decode("utf-8", errors="ignore")
            for line in out.splitlines():
                line = line.strip()
                if "|" in line:
                    nm, cul = line.split("|", 1)
                    voices.append({"id": nm.strip(), "label": f"{nm.strip()} ({cul.strip()})"})
        except Exception:
            pass
        if not voices:
            voices = [{"id": "default", "label": "系统默认中文 SAPI 语音"}]
        return {"ok": True, "engine": eng, "voices": voices, "latencyMs": int((time.perf_counter() - t0) * 1000)}

    # gptsovits / http_tts: best-effort probe common list endpoints, graceful fallback
    base = str(api_url or "http://127.0.0.1:9880").strip()
    if base.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(base)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        for ep in ("/speakers", "/v1/models", "/models", "/tts/speakers"):
            try:
                r = requests.get(origin + ep, timeout=2.5)
                if r.status_code == 200:
                    d = r.json()
                    items: List[Dict[str, str]] = []
                    if isinstance(d, list):
                        for x in d:
                            if isinstance(x, str):
                                items.append({"id": x, "label": x})
                            elif isinstance(x, dict) and (x.get("id") or x.get("name")):
                                vid = str(x.get("id") or x.get("name"))
                                items.append({"id": vid, "label": str(x.get("name") or vid)})
                    elif isinstance(d, dict):
                        arr = d.get("data") or d.get("speakers") or d.get("models") or []
                        if isinstance(arr, list):
                            for x in arr:
                                if isinstance(x, str):
                                    items.append({"id": x, "label": x})
                                elif isinstance(x, dict) and (x.get("id") or x.get("name")):
                                    vid = str(x.get("id") or x.get("name"))
                                    items.append({"id": vid, "label": str(x.get("name") or vid)})
                    if items:
                        return {
                            "ok": True,
                            "engine": eng,
                            "voices": items[:60],
                            "latencyMs": int((time.perf_counter() - t0) * 1000),
                        }
            except Exception:
                continue
    return {
        "ok": True,
        "engine": eng,
        "voices": [{"id": "default", "label": "默认说话人（服务端未提供列表，可手动填写）"}],
        "fallback": True,
        "note": "目标本地服务未暴露音色列表接口，已降级为预设+手动填写",
        "latencyMs": int((time.perf_counter() - t0) * 1000),
    }


class DanmakuTTSAnnouncer:
    """Async TTS queue worker with bounded size, staleness drop, dedup, and audio cache."""

    MAX_QUEUE = 5
    STALE_SEC = 15.0
    CACHE_MAX = 16

    def __init__(
        self,
        initial_config: Optional[Dict[str, Any]] = None,
        on_audio_ready: Optional[Callable[[Dict[str, Any]], None]] = None,
        get_api_key: Optional[Callable[[], str]] = None,
    ) -> None:
        self._lock = threading.Lock()
        self._cfg: Dict[str, Any] = dict(DEFAULT_TTS_CONFIG)
        if isinstance(initial_config, dict):
            for k, v in initial_config.items():
                if k != "apiKey":
                    self._cfg[k] = v
        # Channel B (Audience Danmaku Reader) must NEVER drive avatar mouth lip-sync
        self._cfg["lipSync"] = False
        self._on_audio_ready = on_audio_ready
        self._get_api_key = get_api_key
        self._queue: queue.Queue = queue.Queue(maxsize=self.MAX_QUEUE)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._recent_spoken: Dict[str, float] = {}
        self._audio_cache: OrderedDict = OrderedDict()
        self._last_error: str = ""
        self._active_engine: str = "edge" if edge_tts is not None else "sapi_fallback"

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
        self._thread = threading.Thread(target=self._worker, name="DanmakuTTSWorker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._running = False

    def get_config(self) -> Dict[str, Any]:
        with self._lock:
            out = dict(self._cfg)
            out.pop("apiKey", None)
            out["hasApiKey"] = bool(self._get_api_key()) if self._get_api_key else False
            out["edgeTtsInstalled"] = edge_tts is not None
            out["activeEngine"] = self._active_engine
            out["queueSize"] = self._queue.qsize()
            out["lastError"] = self._last_error
            return out

    def update_config(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            for k in (
                "enabled", "syncToObs", "readChat", "readGift", "readSc", "readEnter"
            ):
                if k in patch:
                    self._cfg[k] = bool(patch[k])
            # Channel B (Audience Danmaku Reader) must NEVER drive avatar lip-sync
            self._cfg["lipSync"] = False
            for k in (
                "engine", "voice", "model", "tplChat", "tplGift", "tplSc", "tplEnter",
                "apiUrl", "refAudioPath", "promptText", "promptLang", "textLang"
            ):
                if k in patch and patch[k] is not None:
                    self._cfg[k] = str(patch[k]).strip()
            if "rate" in patch and patch["rate"] is not None:
                self._cfg["rate"] = round(_clamp(float(patch["rate"]), 0.6, 1.6), 2)
            if "pitch" in patch and patch["pitch"] is not None:
                self._cfg["pitch"] = int(round(_clamp(float(patch["pitch"]), -20, 20)))
            if "volume" in patch and patch["volume"] is not None:
                self._cfg["volume"] = round(_clamp(float(patch["volume"]), 0.0, 1.0), 2)
            if not self._cfg.get("enabled"):
                self._clear_queue_locked()
            return dict(self._cfg)

    def clear_queue(self) -> None:
        with self._lock:
            self._clear_queue_locked()
            self._last_error = ""
            # Auto-revive worker thread if it ever exited unexpectedly
            if self._running and (self._thread is None or not self._thread.is_alive()):
                self._thread = threading.Thread(target=self._worker, name="DanmakuTTSWorker", daemon=True)
                self._thread.start()

    def _clear_queue_locked(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def get_audio(self, audio_id: str) -> Optional[Tuple[bytes, str]]:
        with self._lock:
            hit = self._audio_cache.get(audio_id)
            if hit is not None:
                self._audio_cache.move_to_end(audio_id)
            return hit

    def _store_audio(self, data: bytes, ctype: str) -> str:
        aid = uuid.uuid4().hex[:12]
        with self._lock:
            self._audio_cache[aid] = (data, ctype)
            self._audio_cache.move_to_end(aid)
            while len(self._audio_cache) > self.CACHE_MAX:
                self._audio_cache.popitem(last=False)
        return aid

    def _format_danmaku(self, item: Dict[str, Any], cfg: Dict[str, Any]) -> Optional[str]:
        kind = str(item.get("kind") or "")
        user = str(item.get("user") or "观众").strip()
        if kind == "chat":
            if not cfg.get("readChat", True):
                return None
            clean = _clean_speakable_text(str(item.get("text") or ""))
            if not clean or not _HAS_SPEAKABLE_RE.search(clean):
                return None
            tpl = str(cfg.get("tplChat") or "{user}说：{text}")
            return tpl.replace("{user}", user).replace("{text}", clean)[:120]
        if kind == "gift":
            if not cfg.get("readGift", True):
                return None
            gift = str(item.get("gift") or "礼物").strip()
            num = str(item.get("num") or 1)
            tpl = str(cfg.get("tplGift") or "感谢{user}投喂的{num}个{gift}")
            return tpl.replace("{user}", user).replace("{gift}", gift).replace("{num}", num)[:120]
        if kind == "sc":
            if not cfg.get("readSc", True):
                return None
            clean = _clean_speakable_text(str(item.get("text") or ""))
            price = str(item.get("price") or 0)
            tpl = str(cfg.get("tplSc") or "收到{user}{price}元醒目留言：{text}")
            return tpl.replace("{user}", user).replace("{price}", price).replace("{text}", clean)[:160]
        if kind == "enter":
            if not cfg.get("readEnter", False):
                return None
            tpl = str(cfg.get("tplEnter") or "欢迎{user}来到直播间")
            return tpl.replace("{user}", user)[:80]
        return None

    def on_danmaku(self, item: Dict[str, Any]) -> None:
        # Never re-read danmaku already spoken by avatar as host speech (Modes 1 & 2)
        if item.get("_handledByHostSpeech"):
            return
        with self._lock:
            if not self._cfg.get("enabled"):
                return
            cfg = dict(self._cfg)
        spoken = self._format_danmaku(item, cfg)
        if not spoken:
            return

        # Anti-spam dedup within 15s
        now = time.time()
        dedup_key = f"{item.get('kind')}:{item.get('user')}:{spoken}"
        with self._lock:
            last = self._recent_spoken.get(dedup_key, 0.0)
            if now - last < 15.0:
                return
            self._recent_spoken[dedup_key] = now
            if len(self._recent_spoken) > 200:
                cutoff = now - 60.0
                self._recent_spoken = {k: v for k, v in self._recent_spoken.items() if v >= cutoff}

        self._enqueue(spoken, str(item.get("kind") or "chat"))

    def enqueue_test(self, text: Optional[str] = None) -> Dict[str, Any]:
        msg = str(text or "").strip() or "测试播报成功！欢迎来到 Seven 奈奈子的直播间，祝你打游戏把把连胜！"
        self._enqueue(msg, "test")
        return {"ok": True, "text": msg}

    def _enqueue(self, text: str, kind: str) -> None:
        job = {"text": text, "kind": kind, "enqueuedAt": time.time()}
        try:
            self._queue.put_nowait(job)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(job)
            except queue.Full:
                pass

    def test_sync(self, text: Optional[str] = None) -> Dict[str, Any]:
        """Synchronously synthesize a test clip, measure real latency, and push audio for playback."""
        msg = str(text or "").strip() or "连通测试成功！当前观众弹幕播报引擎工作正常。"
        with self._lock:
            cfg = dict(self._cfg)
        api_key = self._get_api_key() if self._get_api_key else ""
        t0 = time.perf_counter()
        try:
            data, ctype, used_engine = synthesize_tts_multi(msg, cfg, api_key=api_key, allow_edge_fallback=True)
            ms = int((time.perf_counter() - t0) * 1000)
            aid = self._store_audio(data, ctype)
            with self._lock:
                self._active_engine = used_engine
                self._last_error = ""
            if self._on_audio_ready:
                self._on_audio_ready({
                    "id": aid,
                    "url": f"/api/tts/audio?id={aid}",
                    "text": msg,
                    "kind": "test",
                    "volume": float(cfg.get("volume", 0.9)),
                    "lipSync": False,
                    "syncToObs": bool(cfg.get("syncToObs", False)),
                    "engine": used_engine,
                })
            return {"ok": True, "latencyMs": ms, "engine": used_engine, "bytes": len(data)}
        except Exception as e:
            ms = int((time.perf_counter() - t0) * 1000)
            with self._lock:
                self._last_error = str(e)
            return {"ok": False, "latencyMs": ms, "error": str(e)}

    def _synthesize(self, text: str, cfg: Dict[str, Any]) -> Tuple[bytes, str, str]:
        api_key = self._get_api_key() if self._get_api_key else ""
        return synthesize_tts_multi(text, cfg, api_key=api_key, allow_edge_fallback=True)

    def _worker(self) -> None:
        while True:
            try:
                with self._lock:
                    if not self._running:
                        break
                try:
                    job = self._queue.get(timeout=0.5)
                except queue.Empty:
                    continue

                age = time.time() - float(job.get("enqueuedAt") or 0.0)
                if job.get("kind") != "test" and age > self.STALE_SEC:
                    continue

                with self._lock:
                    cfg = dict(self._cfg)
                if job.get("kind") != "test" and not cfg.get("enabled"):
                    continue

                try:
                    data, ctype, used_engine = self._synthesize(job["text"], cfg)
                    aid = self._store_audio(data, ctype)
                    with self._lock:
                        self._active_engine = used_engine
                        self._last_error = ""
                    if self._on_audio_ready:
                        self._on_audio_ready({
                            "id": aid,
                            "url": f"/api/tts/audio?id={aid}",
                            "text": job["text"],
                            "kind": job["kind"],
                            "volume": float(cfg.get("volume", 0.9)),
                            "lipSync": False,
                            "syncToObs": bool(cfg.get("syncToObs", False)),
                            "engine": used_engine,
                        })
                except Exception as e:
                    with self._lock:
                        self._last_error = str(e)
            except Exception as outer_e:
                with self._lock:
                    self._last_error = f"worker_recover: {outer_e}"
                time.sleep(0.5)
