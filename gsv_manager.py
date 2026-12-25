# -*- coding: utf-8 -*-
"""
Headless GSV.CPP Vulkan Backend Manager & Preset Loader for Seven VTuber Studio.

Features:
- Discovers `GSV.CPP-win64-*` package & `GAG_config.json` automatically.
- Launches Python text sidecar (:9882) and `gsv_server.exe` (:9880) with CREATE_NO_WINDOW
  (no GAG GUI window), logs redirected to `gsv_backend.log`.
- Reuses an already-running healthy `:9880` / `:9882` backend without port conflicts.
- Binds owned child processes to a Windows Job Object (KILL_ON_JOB_CLOSE) + `--parent-pid`
  + `atexit` / `stop()` terminate-then-kill cleanup so GPU VRAM is always freed on exit.
- Fuzzy-matches and reads saved Chinese (`sevenchinese`) and Japanese (`sevenjapenese`)
  presets directly from `GAG_config.json`, preserving reference audio, prompt text, and
  sampling parameters.
- Supports optional real-time optimization (unifying `default` -> `v5turbo` to eliminate
  ~2.5s weight reload on ZH/JA switches, and `cut0` for short live sentences).
"""

import atexit
import ctypes
from ctypes import wintypes
import io
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request
import wave

IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WIN else 0

DEFAULT_GSV_ROOT = os.environ.get("GSV_CPP_ROOT", "").strip()

# Bypass system HTTP proxies for 127.0.0.1 loopback calls
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

_JOB_HANDLE = None
_JOB_LOCK = threading.Lock()


def _ensure_win_job():
    global _JOB_HANDLE
    if not IS_WIN:
        return None
    with _JOB_LOCK:
        if _JOB_HANDLE is not None:
            return _JOB_HANDLE
        try:
            class IO_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_ulonglong),
                    ("WriteOperationCount", ctypes.c_ulonglong),
                    ("OtherOperationCount", ctypes.c_ulonglong),
                    ("ReadTransferCount", ctypes.c_ulonglong),
                    ("WriteTransferCount", ctypes.c_ulonglong),
                    ("OtherTransferCount", ctypes.c_ulonglong),
                ]

            class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                    ("IoInfo", IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            k32 = ctypes.windll.kernel32
            job = k32.CreateJobObjectW(None, None)
            if not job:
                return None
            info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                return None
            _JOB_HANDLE = job
        except Exception:
            _JOB_HANDLE = None
        return _JOB_HANDLE


def _assign_win_job(proc: subprocess.Popen) -> None:
    job = _ensure_win_job()
    if not job:
        return
    try:
        ctypes.windll.kernel32.AssignProcessToJobObject(job, int(proc._handle))
    except Exception:
        pass


def _spawn_hidden(cmd: List[str], env: Optional[Dict[str, str]] = None, cwd: Optional[str] = None) -> subprocess.Popen:
    kwargs: Dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.DEVNULL,
        "cwd": cwd,
        "env": env,
    }
    if IS_WIN:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        kwargs["startupinfo"] = si
        kwargs["creationflags"] = CREATE_NO_WINDOW
    proc = subprocess.Popen(cmd, **kwargs)
    _assign_win_job(proc)
    return proc


def _resolve_gsv_root(raw_path: str) -> Optional[Path]:
    """Accept either the GSV.CPP-win64-* folder or its parent GSV.C folder."""
    cand_strs = [str(raw_path or "").strip(), os.environ.get("GSV_CPP_ROOT", "").strip(), DEFAULT_GSV_ROOT, str(Path(__file__).resolve().parent / "GSV.CPP")]
    for s in cand_strs:
        if not s:
            continue
        p = Path(s)
        if not p.exists():
            continue
        if (p / "runtime" / "gsv" / "gsv_server.exe").is_file():
            return p
        # Check immediate children (e.g. GSV.C -> GSV.CPP-win64-0.1.0)
        try:
            for child in sorted(p.iterdir()):
                if child.is_dir() and (child / "runtime" / "gsv" / "gsv_server.exe").is_file():
                    return child
        except Exception:
            pass
    return None


def _norm_key(name: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", str(name or "").lower())


def _match_preset_name(presets: Dict[str, Any], target_lang: str, preferred_name: str = "") -> Optional[str]:
    """Fuzzy match saved Chinese / Japanese presets from GAG_config.json."""
    if not presets:
        return None
    if preferred_name and preferred_name in presets:
        return preferred_name

    # Exact normalized match for preferred name
    if preferred_name:
        pn = _norm_key(preferred_name)
        for k in presets:
            if _norm_key(k) == pn:
                return k

    is_ja = target_lang.lower().startswith("ja")
    scored: List[Tuple[int, str]] = []
    for name, cfg in presets.items():
        if not isinstance(cfg, dict) or name.lower() == "default":
            continue
        nk = _norm_key(name)
        tlang = str(cfg.get("text_lang") or "").lower()
        has_ref = bool(str(cfg.get("ref_audio_path") or "").strip())
        score = 0
        if has_ref:
            score += 20
        if is_ja:
            if "seven" in nk and any(t in nk for t in ("japenese", "japanese", "jp", "ja", "日")):
                score += 100
            elif any(t in nk for t in ("japenese", "japanese", "jp", "ja", "日")):
                score += 60
            if "ja" in tlang:
                score += 40
        else:
            if "seven" in nk and any(t in nk for t in ("chinese", "zh", "cn", "中")):
                score += 100
            elif any(t in nk for t in ("chinese", "zh", "cn", "中")):
                score += 60
            if "zh" in tlang:
                score += 40
        if score > 20:
            scored.append((score, name))

    if scored:
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]
    return None


def _pad_wav_silence(wav_bytes: bytes, lead_ms: int = 240, trail_ms: int = 80) -> bytes:
    """Prepend clean PCM silence to WAV so browser/OBS AudioContext wakeup never clips opening syllables."""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as rf:
            nch = rf.getnchannels()
            sw = rf.getsampwidth()
            sr = rf.getframerate()
            frames = rf.readframes(rf.getnframes())
        if sr <= 0 or nch <= 0 or sw <= 0 or not frames:
            return wav_bytes
        lead_frames = int(sr * max(0, lead_ms) / 1000)
        trail_frames = int(sr * max(0, trail_ms) / 1000)
        lead_bytes = b"\x00" * (lead_frames * nch * sw)
        trail_bytes = b"\x00" * (trail_frames * nch * sw)
        out = io.BytesIO()
        with wave.open(out, "wb") as wf:
            wf.setnchannels(nch)
            wf.setsampwidth(sw)
            wf.setframerate(sr)
            wf.writeframes(lead_bytes + frames + trail_bytes)
        return out.getvalue()
    except Exception:
        return wav_bytes


class GsvManager:
    """Supervises headless gsv.cpp Vulkan server + sidecar and serves preset-driven /tts."""

    def __init__(
        self,
        app_dir: Path,
        gsv_root: str = DEFAULT_GSV_ROOT,
        port: int = 9880,
        device: str = "vulkan",
        optimize_realtime: bool = True,
        on_status: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._app_dir = Path(app_dir)
        self._log_file = self._app_dir / "gsv_backend.log"
        self._gsv_log_dir = self._app_dir / "logs" / "gsv_cpp"
        self._on_status = on_status

        self._lock = threading.Lock()
        self._gsv_root: Optional[Path] = _resolve_gsv_root(gsv_root)
        self._port: int = int(port or 9880)
        self._sidecar_port: int = self._port + 2
        self._device: str = str(device or "vulkan").strip() or "vulkan"
        self._optimize_realtime: bool = bool(optimize_realtime)

        self._sidecar_proc: Optional[subprocess.Popen] = None
        self._server_proc: Optional[subprocess.Popen] = None
        self._reused_server: bool = False
        self._reused_sidecar: bool = False

        self._starting: bool = False
        self._ready: bool = False
        self._last_error: str = ""
        self._stop_requested: bool = False
        self._start_thread: Optional[threading.Thread] = None
        self._log_lock = threading.Lock()

        # Preset cache (reloaded automatically if GAG_config.json changes)
        self._gag_mtime: float = 0.0
        self._presets: Dict[str, Dict[str, Any]] = {}
        self._zh_preset_name: str = ""
        self._ja_preset_name: str = ""
        self._uploaded_refs: Dict[str, str] = {}

        # Truncate old log if huge (> 2MB)
        try:
            if self._log_file.exists() and self._log_file.stat().st_size > 2 * 1024 * 1024:
                self._log_file.write_text("", encoding="utf-8")
        except Exception:
            pass

        self.reload_presets()
        atexit.register(self.stop)

    # ---- Logging ----
    def _log(self, msg: str) -> None:
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n"
        with self._log_lock:
            try:
                with open(self._log_file, "a", encoding="utf-8", errors="replace") as f:
                    f.write(line)
            except Exception:
                pass

    def _emit_status(self) -> None:
        if self._on_status:
            try:
                self._on_status(self.status())
            except Exception:
                pass

    # ---- Config & Preset Loading ----
    def _gag_config_path(self) -> Optional[Path]:
        if not self._gsv_root:
            return None
        p = self._gsv_root / "GAG_config.json"
        return p if p.is_file() else None

    def reload_presets(self, force: bool = False) -> Dict[str, Any]:
        cfg_path = self._gag_config_path()
        if not cfg_path:
            return {}
        try:
            mtime = cfg_path.stat().st_mtime
        except Exception:
            return {}
        with self._lock:
            if not force and mtime == self._gag_mtime and self._presets:
                return dict(self._presets)
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            presets = raw.get("presets") if isinstance(raw.get("presets"), dict) else {}
            zh_name = _match_preset_name(presets, "zh") or ""
            ja_name = _match_preset_name(presets, "ja") or ""
            with self._lock:
                self._gag_mtime = mtime
                self._presets = {str(k): dict(v) for k, v in presets.items() if isinstance(v, dict)}
                self._zh_preset_name = zh_name
                self._ja_preset_name = ja_name
            self._log(f"[presets] loaded from {cfg_path}: zh={zh_name or 'NONE'}, ja={ja_name or 'NONE'}")
            return dict(self._presets)
        except Exception as e:
            self._log(f"[presets] load error: {e}")
            return {}

    def get_preset(self, lang: str = "zh") -> Tuple[str, Optional[Dict[str, Any]]]:
        self.reload_presets(force=False)
        is_ja = str(lang or "zh").lower().startswith("ja")
        with self._lock:
            name = self._ja_preset_name if is_ja else self._zh_preset_name
            preset = dict(self._presets[name]) if name and name in self._presets else None
        return name, preset

    def update_options(
        self,
        gsv_root: Optional[str] = None,
        port: Optional[int] = None,
        optimize_realtime: Optional[bool] = None,
    ) -> None:
        changed_root = False
        with self._lock:
            if gsv_root is not None and str(gsv_root).strip():
                resolved = _resolve_gsv_root(str(gsv_root).strip())
                if resolved and resolved != self._gsv_root:
                    self._gsv_root = resolved
                    changed_root = True
            if port is not None and int(port) > 0:
                if int(port) != self._port:
                    self._uploaded_refs.clear()
                self._port = int(port)
                self._sidecar_port = self._port + 2
            if optimize_realtime is not None:
                self._optimize_realtime = bool(optimize_realtime)
        if changed_root:
            self.reload_presets(force=True)
        self._emit_status()

    # ---- Health Probing ----
    def check_health(self, timeout: float = 1.5) -> Optional[Dict[str, Any]]:
        url = f"http://127.0.0.1:{self._port}/health"
        try:
            with _LOCAL_OPENER.open(url, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", errors="ignore"))
                if isinstance(data, dict) and data.get("ok"):
                    return data
        except Exception:
            pass
        return None

    def _sidecar_ready(self, timeout: float = 1.5) -> bool:
        url = f"http://127.0.0.1:{self._sidecar_port}/health"
        try:
            with _LOCAL_OPENER.open(url, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", errors="ignore"))
                return bool(isinstance(data, dict) and data.get("ready"))
        except Exception:
            return False

    def is_ready(self) -> bool:
        h = self.check_health(timeout=1.2)
        ok = bool(h and h.get("ok"))
        with self._lock:
            self._ready = ok
            if ok:
                self._starting = False
                self._last_error = ""
        return ok

    # ---- Process Launch & Teardown ----
    def _build_sidecar_env(self, root: Path) -> Dict[str, str]:
        env = os.environ.copy()
        env.setdefault("PYTHONIOENCODING", "utf-8")
        data_dir = root / "runtime" / "models" / "frontend"
        models_dir = root / "runtime" / "models"
        for key, sub in (
            ("GSV_G2PW_MODEL", "g2pw"),
            ("GSV_BERT_DIR", "bert_tokenizer"),
            ("NLTK_DATA", "nltk_data"),
            ("GSV_FAST_LANGDETECT", "fast_langdetect"),
        ):
            for base in (data_dir, models_dir):
                cand = base / sub
                if cand.is_dir():
                    env[key] = str(cand.resolve())
                    break
        return env

    def _attach_log_pump(self, proc: subprocess.Popen, tag: str) -> None:
        def _pump() -> None:
            try:
                if proc.stdout is None:
                    return
                for raw in iter(proc.stdout.readline, b""):
                    line = raw.decode("utf-8", errors="replace").rstrip()
                    if line and "/health" not in line:
                        self._log(f"[{tag}] {line}")
            except Exception:
                pass

        threading.Thread(target=_pump, name=f"GsvLog_{tag}", daemon=True).start()

    def start_async(self) -> None:
        """Start (or attach to existing) gsv.cpp backend without blocking server.py startup."""
        with self._lock:
            if self._starting:
                return
            self._stop_requested = False
            self._starting = True
            self._last_error = ""
        self._emit_status()
        self._start_thread = threading.Thread(target=self._start_worker, name="GsvStarter", daemon=True)
        self._start_thread.start()

    def _start_worker(self) -> None:
        try:
            # 1. Reuse if port 9880 is already healthy
            if self.check_health(timeout=1.8):
                with self._lock:
                    self._ready = True
                    self._starting = False
                    self._reused_server = True
                    self._last_error = ""
                self._log(f"[gsv] reusing existing healthy gsv_server on 127.0.0.1:{self._port}")
                self._emit_status()
                return

            with self._lock:
                root = self._gsv_root
                port = self._port
                sc_port = self._sidecar_port
                device = self._device

            if not root:
                raise FileNotFoundError("未找到 GSV.CPP 目录或 runtime/gsv/gsv_server.exe")

            server_exe = root / "runtime" / "gsv" / "gsv_server.exe"
            models_dir = root / "runtime" / "models"
            sidecar_py = root / "runtime" / "python" / "python.exe"
            sidecar_script = root / "runtime" / "frontend" / "text_sidecar.py"

            if not server_exe.is_file():
                raise FileNotFoundError(f"未找到 gsv_server.exe: {server_exe}")

            # 2. Start or reuse text sidecar (:9882)
            if sidecar_py.is_file() and sidecar_script.is_file():
                if self._sidecar_ready(timeout=1.5):
                    with self._lock:
                        self._reused_sidecar = True
                    self._log(f"[gsv] reusing existing sidecar on 127.0.0.1:{sc_port}")
                else:
                    sc_cmd = [
                        str(sidecar_py),
                        str(sidecar_script),
                        "--host", "127.0.0.1",
                        "--port", str(sc_port),
                        "--parent-pid", str(os.getpid()),
                    ]
                    self._log("[gsv] starting sidecar: " + " ".join(sc_cmd))
                    sc_proc = _spawn_hidden(sc_cmd, env=self._build_sidecar_env(root), cwd=str(root))
                    with self._lock:
                        self._sidecar_proc = sc_proc
                        self._reused_sidecar = False
                    self._attach_log_pump(sc_proc, "sidecar")

                    # Wait up to 90s for sidecar readiness
                    deadline = time.time() + 90.0
                    sc_ok = False
                    while time.time() < deadline:
                        if self._stop_requested:
                            return
                        if self._sidecar_ready(timeout=1.2):
                            sc_ok = True
                            break
                        if sc_proc.poll() is not None:
                            break
                        time.sleep(0.8)
                    if sc_ok:
                        self._log(f"[gsv] sidecar ready on 127.0.0.1:{sc_port}")
                    else:
                        self._log("[gsv] warning: sidecar did not report ready within timeout")

            if self._stop_requested:
                return

            # 3. Start gsv_server.exe (:9880) with Vulkan and --allow-path *
            self._gsv_log_dir.mkdir(parents=True, exist_ok=True)
            srv_cmd = [
                str(server_exe),
                "--models", str(models_dir.resolve()),
                "--device", device,
                "--host", "127.0.0.1",
                "--port", str(port),
                "--sidecar", f"127.0.0.1:{sc_port}",
                "--parent-pid", str(os.getpid()),
                "--allow-path", "*",
                "--log-dir", str(self._gsv_log_dir.resolve()),
            ]
            self._log("[gsv] starting server: " + " ".join(srv_cmd))
            srv_proc = _spawn_hidden(srv_cmd, cwd=str(root))
            with self._lock:
                self._server_proc = srv_proc
                self._reused_server = False
            self._attach_log_pump(srv_proc, "server")

            # Wait up to 150s for Vulkan model load & /health ok
            deadline = time.time() + 150.0
            srv_ok = False
            while time.time() < deadline:
                if self._stop_requested:
                    return
                if self.check_health(timeout=1.5):
                    srv_ok = True
                    break
                if srv_proc.poll() is not None:
                    raise RuntimeError(f"gsv_server 异常退出 (code={srv_proc.returncode})，请查看 gsv_backend.log")
                time.sleep(1.0)

            if not srv_ok:
                raise RuntimeError("gsv_server 启动超时（未通过 /health 检查）")

            with self._lock:
                self._ready = True
                self._starting = False
                self._last_error = ""
            self._log(f"[gsv] backend ready at http://127.0.0.1:{port} (device={device})")
            self._emit_status()
        except Exception as e:
            with self._lock:
                self._ready = False
                self._starting = False
                self._last_error = str(e)
            self._log(f"[gsv] start failed: {e}")
            self._emit_status()

    def stop(self) -> None:
        """Terminate owned gsv_server and sidecar processes and release GPU VRAM."""
        with self._lock:
            self._stop_requested = True
            procs = [self._server_proc, self._sidecar_proc]
            self._server_proc = None
            self._sidecar_proc = None
            self._ready = False
            self._starting = False
            self._uploaded_refs.clear()

        for proc in procs:
            if proc is None:
                continue
            try:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        try:
                            proc.wait(timeout=2)
                        except Exception:
                            pass
            except Exception:
                pass
        self._log("[gsv] backend stopped")

    def restart_async(self) -> Dict[str, Any]:
        self.stop()
        self.reload_presets(force=True)
        self.start_async()
        return {"ok": True, "status": self.status()}

    # ---- Status ----
    def status(self) -> Dict[str, Any]:
        self.reload_presets(force=False)
        with self._lock:
            srv_alive = bool(self._server_proc and self._server_proc.poll() is None)
            sc_alive = bool(self._sidecar_proc and self._sidecar_proc.poll() is None)
            zh_p = self._presets.get(self._zh_preset_name) or {}
            ja_p = self._presets.get(self._ja_preset_name) or {}
            return {
                "ready": bool(self._ready and (srv_alive or self._reused_server)),
                "starting": bool(self._starting),
                "reused": bool(self._reused_server),
                "serverRunning": srv_alive or self._reused_server,
                "sidecarRunning": sc_alive or self._reused_sidecar,
                "port": self._port,
                "device": self._device,
                "gsvRoot": str(self._gsv_root) if self._gsv_root else "",
                "optimizeRealtime": self._optimize_realtime,
                "zhPreset": self._zh_preset_name,
                "jaPreset": self._ja_preset_name,
                "zhRefExists": bool(zh_p.get("ref_audio_path") and Path(str(zh_p["ref_audio_path"])).is_file()),
                "jaRefExists": bool(ja_p.get("ref_audio_path") and Path(str(ja_p["ref_audio_path"])).is_file()),
                "lastError": self._last_error,
            }

    # ---- Reference Upload Fallback (for path restrictions) ----
    def _upload_reference_audio(self, ref_path: str) -> str:
        with self._lock:
            cached = self._uploaded_refs.get(ref_path)
        if cached:
            return cached
        p = Path(ref_path)
        if not p.is_file():
            raise FileNotFoundError(f"参考音频不存在: {ref_path}")
        body = p.read_bytes()
        safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", p.name) or "ref.wav"
        url = f"http://127.0.0.1:{self._port}/reference?name={urllib.parse.quote(safe_name)}"
        req = urllib.request.Request(url, data=body, method="POST")
        with _LOCAL_OPENER.open(req, timeout=15) as r:
            res = json.loads(r.read().decode("utf-8"))
        remote_path = str(res.get("path") or "").strip()
        if not remote_path:
            raise RuntimeError("上传参考音频到 gsv_server 失败")
        with self._lock:
            self._uploaded_refs[ref_path] = remote_path
        return remote_path

    # ---- Preset-Driven /tts Synthesis ----
    def _build_payload(
        self,
        text: str,
        lang: str,
        preset: Dict[str, Any],
        timeout_sec: float,
        rate_mul: float = 1.0,
    ) -> Dict[str, Any]:
        is_ja = str(lang or "zh").lower().startswith("ja")
        model_ver = str(preset.get("model_version") or "v5turbo").strip()
        voice = str(preset.get("voice") or "v5turbo").strip() or "v5turbo"
        split_method = str(preset.get("text_split_method") or "cut0").strip() or "cut0"

        with self._lock:
            opt = self._optimize_realtime

        if opt:
            # Unify default -> v5turbo (identical weights) to avoid ~2.5s voice reload penalty
            if voice == "default" and model_ver in ("v5turbo", ""):
                voice = "v5turbo"
            # Short live sentences should not be split with cut1 (4-sentence batch)
            if len(text) <= 70 and split_method != "cut0":
                split_method = "cut0"

        base_speed = float(preset.get("speed_factor") or 1.0)
        final_speed = round(max(0.6, min(1.8, base_speed * float(rate_mul or 1.0))), 3)

        dbcache = str(preset.get("dbcache") or "off").strip()
        if model_ver != "v5dev":
            dbcache = "off"

        skip_first = 1 if bool(preset.get("skip_first_step")) else 0

        prompt_txt = str(preset.get("prompt_text") or "").strip()
        if prompt_txt and prompt_txt[-1] not in "。！？.!?、，,":
            prompt_txt += "。"

        payload: Dict[str, Any] = {
            "text": text,
            "voice": voice,
            "text_lang": str(preset.get("text_lang") or ("all_ja" if is_ja else "all_zh")),
            "prompt_lang": str(preset.get("prompt_lang") or "all_ja"),
            "ref_audio_path": str(preset.get("ref_audio_path") or ""),
            "prompt_text": prompt_txt,
            "text_split_method": split_method,
            "top_k": int(preset.get("top_k") or 7),
            "top_p": float(preset.get("top_p") or 1.0),
            "temperature": float(preset.get("temperature") or 1.0),
            "speed_factor": final_speed,
            "repetition_penalty": float(preset.get("repetition_penalty") or 1.35),
            "seed": int(preset.get("seed") if preset.get("seed") is not None else -1),
            "sample_steps": int(preset.get("sample_steps") or 4),
            "dbcache": dbcache,
            "skip_first_step": skip_first,
            "timeout_ms": max(3000, int(timeout_sec * 1000)),
        }
        return payload

    def synthesize(
        self,
        text: str,
        lang: str = "zh",
        timeout: float = 8.0,
        rate_mul: float = 1.0,
    ) -> Tuple[bytes, str, str]:
        """Synthesize text using the matched GAG preset for `lang` ('zh' or 'ja').
        Returns (wav_bytes, 'audio/wav', preset_name). Raises RuntimeError on failure/timeout.
        """
        clean_text = str(text or "").strip()
        if not clean_text:
            raise RuntimeError("合成文本为空")

        if not self.is_ready():
            raise RuntimeError("GSV.CPP 后端未就绪")

        preset_name, preset = self.get_preset(lang)
        if not preset or not str(preset.get("ref_audio_path") or "").strip():
            raise RuntimeError(f"未在 GAG_config.json 找到可用的 {lang} 预设")

        payload = self._build_payload(clean_text, lang, preset, timeout_sec=timeout, rate_mul=rate_mul)
        url = f"http://127.0.0.1:{self._port}/tts"

        def _post(body_dict: Dict[str, Any]) -> Tuple[bytes, str]:
            req = urllib.request.Request(
                url,
                data=json.dumps(body_dict, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with _LOCAL_OPENER.open(req, timeout=timeout) as resp:
                data = resp.read()
                ctype = (resp.headers.get("Content-Type") or "audio/wav").split(";")[0].strip() or "audio/wav"
                return data, ctype

        try:
            data, ctype = _post(payload)
        except urllib.error.HTTPError as he:
            err_body = ""
            try:
                err_body = he.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            if he.code == 400 and ("not under an allowed directory" in err_body or "ref_audio" in err_body):
                # Fallback: upload reference audio into server's allowed temp dir
                uploaded = self._upload_reference_audio(payload["ref_audio_path"])
                payload["ref_audio_path"] = uploaded
                data, ctype = _post(payload)
            else:
                raise RuntimeError(f"GSV.CPP HTTP {he.code}: {err_body[:160]}")
        except Exception as e:
            raise RuntimeError(f"GSV.CPP 请求失败: {e}")

        if not data or len(data) < 64 or ctype.startswith(("application/json", "text/")):
            raise RuntimeError(f"GSV.CPP 返回了非音频内容 ({ctype}, {len(data)}B)")
        if "wav" in ctype.lower() or data[:4] == b"RIFF":
            data = _pad_wav_silence(data, lead_ms=240, trail_ms=80)
        return data, ctype, preset_name
