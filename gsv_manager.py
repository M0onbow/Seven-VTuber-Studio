# -*- coding: utf-8 -*-
"""
Resilient Headless GSV.CPP Backend Manager & Watchdog for Seven VTuber Studio.

Production Stability Architecture:
- Multi-device compute routing (`vulkan:0` RTX Safe Mode with GGML_VK_DISABLE_COOPMAT2=1,
  `vulkan:0:conservative` with full coopmat disabled, `vulkan:1` Intel iGPU off-dGPU isolation,
  and `cpu` 8-thread zero-VRAM mode).
- Strict serialized synthesis lock so concurrent requests never deadlock `gsv_server`.
- Immediate 504 / scheduler-hang circuit breaker: kills a wedged `gsv_server.exe` immediately
  to free the GPU Vulkan queue BEFORE it can accumulate into a Windows TDR (LiveKernelEvent 141)
  blackscreen reset, while the current utterance falls back seamlessly to Edge-TTS.
- Background Watchdog thread: detects unexpected crashes (e.g. 0xc0000005), reuses healthy
  text sidecar (:9882) for ~2s fast recovery, enforces restart rate-limits, and can
  automatically fail over from a saturated dGPU to an available iGPU (`vulkan:1`) after repeated
  dGPU hangs during heavy DX12 gaming.
- Automatic silent post-boot warmup (pre-loads `v5turbo` weights & compiles Vulkan shaders in
  the background so the first live utterance is warm and fast).
- Windows Job Object (KILL_ON_JOB_CLOSE) + `--parent-pid` + `atexit` clean VRAM release.
"""

import atexit
from collections import deque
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
DEFAULT_GSV_DEVICE = "vulkan:0"  # RTX 5060 Safe Mode (GGML_VK_DISABLE_COOPMAT2=1)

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


def _trim_safe_tts_text(text: str, max_chars: int = 72) -> str:
    """Clamp excessively long utterances at natural punctuation to prevent AR/VRAM timeouts."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_chars:
        return s
    # Look for a clean sentence boundary between 55% and 100% of max_chars
    lo = int(max_chars * 0.55)
    for sep in ("。", "！", "？", "!", "?", "；", ";", "，", "、", ","):
        idx = s.rfind(sep, lo, max_chars + 1)
        if idx >= lo:
            return s[: idx + 1].strip()
    return s[:max_chars].strip()


def _normalize_device_mode(raw: str) -> str:
    val = str(raw or "").strip().lower()
    if val in ("", "vulkan", "gpu", "dgpu", "0", "vulkan:0", "vulkan0", "safe"):
        return "vulkan:0"
    if val in ("vulkan:0:conservative", "conservative", "vulkan_conservative"):
        return "vulkan:0:conservative"
    if val in ("vulkan:1", "vulkan1", "igpu", "1"):
        return "vulkan:1"
    if val == "cpu":
        return "cpu"
    if re.match(r"^vulkan:\d+$", val):
        return val
    return "vulkan:0"


def _device_display_label(mode: str, devices: Optional[List[Dict[str, Any]]] = None) -> str:
    m = _normalize_device_mode(mode)
    if m == "cpu":
        return "CPU (8线程 · 零显存)"
    if m == "vulkan:0:conservative":
        return "独显保守模式 (禁全部CoopMat)"
    if m == "vulkan:1":
        if devices:
            for d in devices:
                if d.get("id") == "vulkan:1" and d.get("name"):
                    return f"核显 {d['name']} (防黑屏)"
        return "Intel 核显 (vulkan:1 · 防黑屏)"
    if m == "vulkan:0":
        if devices:
            for d in devices:
                if d.get("id") == "vulkan:0" and d.get("name"):
                    return f"{d['name']} (安全模式)"
        return "独显安全模式 (vulkan:0 · 禁CoopMat2)"
    return m


class GsvManager:
    """Supervises headless gsv.cpp server + sidecar with watchdog, hang circuit-breaker & warmup."""

    # Maximum automatic restarts within RESTART_WINDOW_SEC before pausing to protect GPU driver
    MAX_AUTO_RESTARTS_WINDOW = 4
    RESTART_WINDOW_SEC = 300.0
    # After this many dGPU hangs/crashes within window, auto-failover to iGPU (vulkan:1) if present
    DGPU_FAILOVER_THRESHOLD = 2

    def __init__(
        self,
        app_dir: Path,
        gsv_root: str = DEFAULT_GSV_ROOT,
        port: int = 9880,
        device: str = DEFAULT_GSV_DEVICE,
        optimize_realtime: bool = True,
        auto_failover_igpu: bool = True,
        on_status: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._app_dir = Path(app_dir)
        self._log_file = self._app_dir / "gsv_backend.log"
        self._gsv_log_dir = self._app_dir / "logs" / "gsv_cpp"
        self._on_status = on_status

        self._lock = threading.Lock()
        self._synth_lock = threading.Lock()
        self._gsv_root: Optional[Path] = _resolve_gsv_root(gsv_root)
        self._port: int = int(port or 9880)
        self._sidecar_port: int = self._port + 2
        self._configured_device: str = _normalize_device_mode(device)
        self._active_device: str = self._configured_device
        self._optimize_realtime: bool = bool(optimize_realtime)
        self._auto_failover_igpu: bool = bool(auto_failover_igpu)

        self._sidecar_proc: Optional[subprocess.Popen] = None
        self._server_proc: Optional[subprocess.Popen] = None
        self._reused_server: bool = False
        self._reused_sidecar: bool = False

        self._starting: bool = False
        self._ready: bool = False
        self._warming: bool = False
        self._warmed: bool = False
        self._last_error: str = ""
        self._stop_requested: bool = False
        self._start_thread: Optional[threading.Thread] = None
        self._watchdog_thread: Optional[threading.Thread] = None
        self._log_lock = threading.Lock()

        # Resilience telemetry
        self._consecutive_timeouts: int = 0
        self._auto_restart_count: int = 0
        self._restart_ts_window: deque = deque(maxlen=16)
        self._dgpu_hang_ts_window: deque = deque(maxlen=16)
        self._failover_active: bool = False
        self._recovery_in_progress: bool = False
        self._watchdog_paused: bool = False

        # Detected Vulkan / CPU devices cache
        self._devices_cache: List[Dict[str, Any]] = []
        self._has_igpu: bool = False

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
        self.probe_devices(force=True)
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

    # ---- Hardware Device Discovery ----
    def probe_devices(self, force: bool = False) -> List[Dict[str, Any]]:
        with self._lock:
            if self._devices_cache and not force:
                return list(self._devices_cache)
            root = self._gsv_root
        devices: List[Dict[str, Any]] = []
        has_igpu = False
        if root:
            server_exe = root / "runtime" / "gsv" / "gsv_server.exe"
            if server_exe.is_file():
                try:
                    env = os.environ.copy()
                    env["GGML_VK_DISABLE_COOPMAT2"] = "1"
                    proc_res = subprocess.run(
                        [str(server_exe), "--list-devices"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        cwd=str(root),
                        env=env,
                        timeout=8,
                        creationflags=CREATE_NO_WINDOW if IS_WIN else 0,
                        check=False,
                    )
                    out = (proc_res.stdout or b"").decode("utf-8", errors="replace")
                    for ln in out.splitlines():
                        m = re.match(r"^\s*#(\d+)\s+(GPU|iGPU)\s+Vulkan\d+\s+(.+?)\s*(?:\(([^)]+)\))?\s*$", ln)
                        if m:
                            idx, kind, name, mem = m.group(1), m.group(2), m.group(3).strip(), (m.group(4) or "").strip()
                            dev_id = f"vulkan:{idx}"
                            if kind.lower() == "igpu" or "intel" in name.lower():
                                has_igpu = True
                            devices.append({
                                "id": dev_id,
                                "kind": kind,
                                "name": name,
                                "mem": mem,
                            })
                        elif re.match(r"^\s*--\s+CPU\s+CPU\s+(.+)$", ln):
                            cm = re.match(r"^\s*--\s+CPU\s+CPU\s+(.+)$", ln)
                            devices.append({
                                "id": "cpu",
                                "kind": "CPU",
                                "name": cm.group(1).strip() if cm else "CPU",
                                "mem": "",
                            })
                except Exception as e:
                    self._log(f"[devices] probe error: {e}")

        if not devices:
            devices = [
                {"id": "vulkan:0", "kind": "GPU", "name": "主显卡 (Vulkan 0)", "mem": ""},
                {"id": "cpu", "kind": "CPU", "name": "CPU (8线程)", "mem": ""},
            ]
        with self._lock:
            self._devices_cache = devices
            self._has_igpu = has_igpu
        return list(devices)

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
        device: Optional[str] = None,
        auto_failover_igpu: Optional[bool] = None,
    ) -> bool:
        """Update runtime options. Returns True if device/port/root changed and server needs restart."""
        changed_root = False
        need_restart = False
        with self._lock:
            if gsv_root is not None and str(gsv_root).strip():
                resolved = _resolve_gsv_root(str(gsv_root).strip())
                if resolved and resolved != self._gsv_root:
                    self._gsv_root = resolved
                    changed_root = True
                    need_restart = True
            if port is not None and int(port) > 0:
                if int(port) != self._port:
                    self._uploaded_refs.clear()
                    self._port = int(port)
                    self._sidecar_port = self._port + 2
                    need_restart = True
            if optimize_realtime is not None:
                self._optimize_realtime = bool(optimize_realtime)
            if auto_failover_igpu is not None:
                self._auto_failover_igpu = bool(auto_failover_igpu)
            if device is not None and str(device).strip():
                norm_dev = _normalize_device_mode(device)
                if norm_dev != self._configured_device or norm_dev != self._active_device:
                    self._configured_device = norm_dev
                    self._active_device = norm_dev
                    self._failover_active = False
                    self._watchdog_paused = False
                    self._dgpu_hang_ts_window.clear()
                    self._restart_ts_window.clear()
                    need_restart = True
        if changed_root:
            self.reload_presets(force=True)
            self.probe_devices(force=True)
        self._emit_status()
        if need_restart:
            self._log(f"[gsv] options changed (device={self._active_device}), restarting server...")
            self.restart_server_only_async()
        return need_restart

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
        with self._lock:
            if self._recovery_in_progress or self._starting:
                return False
            srv_proc = self._server_proc
            reused = self._reused_server
        if srv_proc is not None and srv_proc.poll() is not None and not reused:
            with self._lock:
                self._ready = False
            return False
        h = self.check_health(timeout=1.2)
        ok = bool(h and h.get("ok"))
        with self._lock:
            self._ready = ok
            if ok:
                self._starting = False
                self._last_error = ""
        return ok

    # ---- Process Env & Launch ----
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

    def _build_server_cmd_and_env(self, root: Path, port: int, sc_port: int, mode: str) -> Tuple[List[str], Dict[str, str]]:
        server_exe = root / "runtime" / "gsv" / "gsv_server.exe"
        models_dir = root / "runtime" / "models"
        env = os.environ.copy()

        m = _normalize_device_mode(mode)
        extra_args: List[str] = []
        if m == "cpu":
            cli_dev = "cpu"
            extra_args.extend(["--threads", "8"])
        elif m == "vulkan:0:conservative":
            cli_dev = "vulkan:0"
            env["GGML_VK_DISABLE_COOPMAT2"] = "1"
            env["GGML_VK_DISABLE_COOPMAT"] = "1"
        elif m == "vulkan:0":
            cli_dev = "vulkan:0"
            # Disable experimental NVIDIA NV_coopmat2 (primary TDR 141 trigger on Blackwell + DX12)
            env["GGML_VK_DISABLE_COOPMAT2"] = "1"
        else:
            cli_dev = m  # e.g. "vulkan:1" (Intel iGPU)
            env["GGML_VK_DISABLE_COOPMAT2"] = "1"

        self._gsv_log_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            str(server_exe),
            "--models", str(models_dir.resolve()),
            "--device", cli_dev,
            "--host", "127.0.0.1",
            "--port", str(port),
            "--sidecar", f"127.0.0.1:{sc_port}",
            "--parent-pid", str(os.getpid()),
            "--allow-path", "*",
            "--log-dir", str(self._gsv_log_dir.resolve()),
            *extra_args,
        ]
        return cmd, env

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

    def _terminate_proc(self, proc: Optional[subprocess.Popen], label: str, wait_sec: float = 3.0) -> None:
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=wait_sec)
                except subprocess.TimeoutExpired:
                    self._log(f"[gsv] force-killing wedged {label} (pid={proc.pid})")
                    proc.kill()
                    try:
                        proc.wait(timeout=2)
                    except Exception:
                        pass
        except Exception:
            pass

    def _ensure_watchdog_running(self) -> None:
        with self._lock:
            if self._watchdog_thread is not None and self._watchdog_thread.is_alive():
                return
            t = threading.Thread(target=self._watchdog_loop, name="GsvWatchdog", daemon=True)
            self._watchdog_thread = t
            t.start()

    def _watchdog_loop(self) -> None:
        """Continuously monitors gsv_server & sidecar health and auto-recovers crashes."""
        while True:
            time.sleep(6.0)
            with self._lock:
                if self._stop_requested:
                    return
                if self._starting or self._recovery_in_progress or self._watchdog_paused:
                    continue
                srv_proc = self._server_proc
                sc_proc = self._sidecar_proc
                reused_srv = self._reused_server
                reused_sc = self._reused_sidecar

            # Check unexpected gsv_server crash exit
            if srv_proc is not None and not reused_srv and srv_proc.poll() is not None:
                rc = srv_proc.returncode
                rc_str = f"0x{rc & 0xFFFFFFFF:08X}" if isinstance(rc, int) and (rc < 0 or rc > 0xFFFF) else str(rc)
                self._log(f"[watchdog] detected gsv_server unexpected exit (code={rc_str})")
                self._trigger_recovery(f"gsv_server 崩溃退出 (code={rc_str})", is_dgpu_incident=True)
                continue

            # Check unexpected sidecar exit
            if sc_proc is not None and not reused_sc and sc_proc.poll() is not None:
                rc = sc_proc.returncode
                self._log(f"[watchdog] detected text_sidecar unexpected exit (code={rc}), restarting...")
                self._trigger_recovery(f"text_sidecar 意外退出 (code={rc})", is_dgpu_incident=False, restart_sidecar=True)

    def _trigger_recovery(self, reason: str, is_dgpu_incident: bool = True, restart_sidecar: bool = False) -> None:
        """Circuit-breaker & self-healing recovery (runs asynchronously so caller can fallback to Edge-TTS immediately)."""
        with self._lock:
            if self._stop_requested or self._recovery_in_progress:
                return
            self._recovery_in_progress = True
            self._ready = False
            self._warmed = False
            self._consecutive_timeouts = 0
            now = time.time()
            # Prune rolling windows
            while self._restart_ts_window and now - self._restart_ts_window[0] > self.RESTART_WINDOW_SEC:
                self._restart_ts_window.popleft()
            while self._dgpu_hang_ts_window and now - self._dgpu_hang_ts_window[0] > self.RESTART_WINDOW_SEC:
                self._dgpu_hang_ts_window.popleft()

            active_dev = self._active_device
            if is_dgpu_incident and active_dev.startswith("vulkan:0"):
                self._dgpu_hang_ts_window.append(now)

            # Auto-failover from saturated RTX dGPU to Intel iGPU (vulkan:1) after repeated hangs
            switched_to_igpu = False
            if (
                is_dgpu_incident
                and self._auto_failover_igpu
                and self._has_igpu
                and active_dev.startswith("vulkan:0")
                and len(self._dgpu_hang_ts_window) >= self.DGPU_FAILOVER_THRESHOLD
            ):
                self._active_device = "vulkan:1"
                self._failover_active = True
                switched_to_igpu = True
                self._last_error = "独显多次超时/崩溃，已自动热切换至 Intel 核显 (vulkan:1) 防黑屏保护"
                self._log("[watchdog] dGPU repeated hangs -> AUTO-FAILOVER to vulkan:1 (Intel iGPU)!")

            if len(self._restart_ts_window) >= self.MAX_AUTO_RESTARTS_WINDOW and not switched_to_igpu:
                self._watchdog_paused = True
                self._recovery_in_progress = False
                self._last_error = f"5分钟内已重启{len(self._restart_ts_window)}次，已暂停拉起并保持Edge-TTS兜底（建议切Intel核显）"
                self._log(f"[watchdog] rate-limit hit ({reason}); pausing auto-restart to protect GPU driver")
                srv_to_kill = self._server_proc
                self._server_proc = None
                self._emit_status()
                threading.Thread(target=self._terminate_proc, args=(srv_to_kill, "gsv_server", 2.0), daemon=True).start()
                return

            self._restart_ts_window.append(now)
            self._auto_restart_count += 1
            if not switched_to_igpu:
                self._last_error = f"熔断自愈中 ({reason})"
            srv_to_kill = self._server_proc
            sc_to_kill = self._sidecar_proc if restart_sidecar else None
            self._server_proc = None
            if restart_sidecar:
                self._sidecar_proc = None
            self._uploaded_refs.clear()

        self._emit_status()

        def _recover_worker() -> None:
            try:
                self._log(f"[watchdog] circuit-breaker firing: {reason} -> terminating wedged process...")
                # Kill wedged gsv_server IMMEDIATELY so GPU compute queue is released before TDR!
                self._terminate_proc(srv_to_kill, "gsv_server", wait_sec=2.0)
                if sc_to_kill is not None:
                    self._terminate_proc(sc_to_kill, "text_sidecar", wait_sec=2.0)
                # Let Vulkan driver flush & reclaim VRAM cleanly
                time.sleep(2.5)
                if self._stop_requested:
                    return
                with self._lock:
                    self._starting = True
                self._emit_status()
                self._start_worker(allow_reuse_server=False)
            finally:
                with self._lock:
                    self._recovery_in_progress = False
                self._emit_status()

        threading.Thread(target=_recover_worker, name="GsvRecovery", daemon=True).start()

    def start_async(self) -> None:
        """Start (or attach to existing) gsv.cpp backend without blocking server.py startup."""
        with self._lock:
            if self._starting:
                return
            self._stop_requested = False
            self._watchdog_paused = False
            self._starting = True
            self._last_error = ""
        self._emit_status()
        self._ensure_watchdog_running()
        self._start_thread = threading.Thread(
            target=self._start_worker, kwargs={"allow_reuse_server": True}, name="GsvStarter", daemon=True
        )
        self._start_thread.start()

    def _run_silent_warmup(self) -> None:
        """Pre-load v5turbo weights & compile first Vulkan shader silently in background."""
        with self._lock:
            if self._stop_requested or not self._ready or self._warming or self._warmed:
                return
            self._warming = True
            active_dev = self._active_device
        self._emit_status()
        try:
            preset_name, preset = self.get_preset("zh")
            if not preset or not str(preset.get("ref_audio_path") or "").strip():
                return
            t0 = time.perf_counter()
            warm_timeout = 35.0 if active_dev in ("vulkan:1", "cpu") else 18.0
            with self._synth_lock:
                if self._stop_requested:
                    return
                payload = self._build_payload("嗯。", "zh", preset, timeout_sec=warm_timeout, rate_mul=1.0)
                url = f"http://127.0.0.1:{self._port}/tts"
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with _LOCAL_OPENER.open(req, timeout=warm_timeout) as r:
                    _ = r.read()
            ms = int((time.perf_counter() - t0) * 1000)
            with self._lock:
                self._warmed = True
            self._log(f"[gsv] silent warmup OK ({preset_name}, device={active_dev}) in {ms} ms")
        except Exception as e:
            self._log(f"[gsv] silent warmup skipped/warn: {e}")
        finally:
            with self._lock:
                self._warming = False
            self._emit_status()

    def _start_worker(self, allow_reuse_server: bool = True) -> None:
        try:
            # 1. Reuse if port 9880 is already healthy (only on initial startup, never during crash recovery/device switch)
            if allow_reuse_server and self.check_health(timeout=1.6):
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
                active_dev = self._active_device

            if not root:
                raise FileNotFoundError("未找到 GSV.CPP 目录或 runtime/gsv/gsv_server.exe")

            server_exe = root / "runtime" / "gsv" / "gsv_server.exe"
            sidecar_py = root / "runtime" / "python" / "python.exe"
            sidecar_script = root / "runtime" / "frontend" / "text_sidecar.py"

            if not server_exe.is_file():
                raise FileNotFoundError(f"未找到 gsv_server.exe: {server_exe}")

            # 2. Start or reuse text sidecar (:9882)
            if sidecar_py.is_file() and sidecar_script.is_file():
                if self._sidecar_ready(timeout=1.4):
                    with self._lock:
                        if self._sidecar_proc is None or self._sidecar_proc.poll() is not None:
                            self._reused_sidecar = True
                    self._log(f"[gsv] reusing healthy sidecar on 127.0.0.1:{sc_port}")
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
                        time.sleep(0.6)
                    if sc_ok:
                        self._log(f"[gsv] sidecar ready on 127.0.0.1:{sc_port}")
                    else:
                        self._log("[gsv] warning: sidecar did not report ready within timeout")

            if self._stop_requested:
                return

            # 3. Start gsv_server.exe (:9880) with selected device & safe Vulkan env flags
            srv_cmd, srv_env = self._build_server_cmd_and_env(root, port, sc_port, active_dev)
            coop_note = (
                "DISABLE_COOPMAT+COOPMAT2"
                if srv_env.get("GGML_VK_DISABLE_COOPMAT") == "1"
                else ("DISABLE_COOPMAT2" if srv_env.get("GGML_VK_DISABLE_COOPMAT2") == "1" else "default")
            )
            self._log(f"[gsv] starting server (mode={active_dev}, vk={coop_note}): " + " ".join(srv_cmd))
            srv_proc = _spawn_hidden(srv_cmd, env=srv_env, cwd=str(root))
            with self._lock:
                self._server_proc = srv_proc
                self._reused_server = False
            self._attach_log_pump(srv_proc, "server")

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
                time.sleep(0.8)

            if not srv_ok:
                self._terminate_proc(srv_proc, "gsv_server", wait_sec=2.0)
                raise RuntimeError("gsv_server 启动超时（未通过 /health 检查）")

            with self._lock:
                self._ready = True
                self._starting = False
                self._consecutive_timeouts = 0
                if not self._failover_active:
                    self._last_error = ""
            self._log(f"[gsv] backend ready at http://127.0.0.1:{port} (mode={active_dev}, vk={coop_note})")
            self._emit_status()

            # Trigger non-blocking silent warmup so v5turbo weights & Vulkan shaders compile ahead of live speech
            threading.Thread(target=self._run_silent_warmup, name="GsvWarmup", daemon=True).start()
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
            procs = [(self._server_proc, "gsv_server"), (self._sidecar_proc, "text_sidecar")]
            self._server_proc = None
            self._sidecar_proc = None
            self._ready = False
            self._starting = False
            self._warming = False
            self._warmed = False
            self._recovery_in_progress = False
            self._uploaded_refs.clear()

        for proc, label in procs:
            self._terminate_proc(proc, label, wait_sec=4.0)
        self._log("[gsv] backend stopped")

    def restart_server_only_async(self) -> Dict[str, Any]:
        """Fast restart of gsv_server.exe while reusing the healthy text sidecar (~2s)."""
        with self._lock:
            self._stop_requested = False
            self._watchdog_paused = False
            self._ready = False
            self._warmed = False
            self._starting = True
            self._consecutive_timeouts = 0
            srv_to_kill = self._server_proc
            self._server_proc = None
            self._reused_server = False
            self._uploaded_refs.clear()
        self._emit_status()
        self._ensure_watchdog_running()

        def _do() -> None:
            self._terminate_proc(srv_to_kill, "gsv_server", wait_sec=2.5)
            time.sleep(1.0)
            self._start_worker(allow_reuse_server=False)

        threading.Thread(target=_do, name="GsvFastRestart", daemon=True).start()
        return {"ok": True, "status": self.status()}

    def restart_async(self) -> Dict[str, Any]:
        with self._lock:
            # Manual restart resets failover & backoff so user can return to configured device
            self._active_device = self._configured_device
            self._failover_active = False
            self._watchdog_paused = False
            self._dgpu_hang_ts_window.clear()
            self._restart_ts_window.clear()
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
            devs = list(self._devices_cache)
            return {
                "ready": bool(self._ready and (srv_alive or self._reused_server) and not self._recovery_in_progress),
                "starting": bool(self._starting or self._recovery_in_progress),
                "warming": bool(self._warming),
                "warmed": bool(self._warmed),
                "reused": bool(self._reused_server),
                "serverRunning": srv_alive or self._reused_server,
                "sidecarRunning": sc_alive or self._reused_sidecar,
                "port": self._port,
                "device": self._active_device,
                "configuredDevice": self._configured_device,
                "deviceLabel": _device_display_label(self._active_device, devs),
                "safeVulkan": self._active_device.startswith("vulkan:0"),
                "failoverActive": bool(self._failover_active),
                "autoFailoverIgpu": bool(self._auto_failover_igpu),
                "hasIgpu": bool(self._has_igpu),
                "devices": devs,
                "autoRestartCount": int(self._auto_restart_count),
                "watchdogPaused": bool(self._watchdog_paused),
                "gsvRoot": str(self._gsv_root) if self._gsv_root else "",
                "optimizeRealtime": self._optimize_realtime,
                "zhPreset": self._zh_preset_name,
                "jaPreset": self._ja_preset_name,
                "zhRefExists": bool(zh_p.get("ref_audio_path") and Path(str(zh_p["ref_audio_path"])).is_file()),
                "jaRefExists": bool(ja_p.get("ref_audio_path") and Path(str(ja_p["ref_audio_path"])).is_file()),
                "lastError": self._last_error,
            }

    # ---- Reference Upload Fallback ----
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

        safe_text = _trim_safe_tts_text(text, max_chars=72)

        if opt:
            if voice == "default" and model_ver in ("v5turbo", ""):
                voice = "v5turbo"
            if len(safe_text) <= 55:
                split_method = "cut0"
            elif split_method == "cut0":
                # For longer sentences (56~72 chars), cut by punctuation to keep Vulkan per-batch VRAM small
                split_method = "cut5"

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
            "text": safe_text,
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
        """Serialized preset-driven synthesis with immediate hang circuit-breaker & self-healing."""
        clean_text = _trim_safe_tts_text(str(text or "").strip(), max_chars=72)
        if not clean_text:
            raise RuntimeError("合成文本为空")

        if not self.is_ready():
            raise RuntimeError("GSV.CPP 后端未就绪或正在自愈重启")

        preset_name, preset = self.get_preset(lang)
        if not preset or not str(preset.get("ref_audio_path") or "").strip():
            raise RuntimeError(f"未在 GAG_config.json 找到可用的 {lang} 预设")

        with self._lock:
            active_dev = self._active_device

        # Adaptive minimum timeout when running on Intel iGPU or CPU so normal sentences never false-timeout
        eff_timeout = float(timeout or 8.0)
        if active_dev == "vulkan:1":
            eff_timeout = max(eff_timeout, 16.0)
        elif active_dev == "cpu":
            eff_timeout = max(eff_timeout, 18.0)
        else:
            eff_timeout = max(eff_timeout, 8.0)

        payload = self._build_payload(clean_text, lang, preset, timeout_sec=eff_timeout, rate_mul=rate_mul)
        url = f"http://127.0.0.1:{self._port}/tts"

        # Acquire strict serial synthesis lock so two utterances never pile onto Vulkan concurrently
        acquired = self._synth_lock.acquire(timeout=min(4.0, eff_timeout * 0.5))
        if not acquired:
            raise RuntimeError("GSV.CPP 上一句仍在合成中，本句已秒切 Edge-TTS")

        try:
            def _post(body_dict: Dict[str, Any]) -> Tuple[bytes, str]:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(body_dict, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                # Client HTTP socket timeout slightly above server timeout_ms so 504 returns cleanly
                with _LOCAL_OPENER.open(req, timeout=eff_timeout + 2.0) as resp:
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
                    uploaded = self._upload_reference_audio(payload["ref_audio_path"])
                    payload["ref_audio_path"] = uploaded
                    data, ctype = _post(payload)
                elif he.code in (504, 503, 500):
                    # 504 scheduler timeout means Vulkan worker thread may be wedged on GPU!
                    # Immediately trigger circuit breaker to kill & release GPU queue BEFORE TDR blackscreen!
                    with self._lock:
                        self._consecutive_timeouts += 1
                        ct = self._consecutive_timeouts
                    self._log(f"[gsv] HTTP {he.code} on {active_dev} (streak={ct}): {err_body[:120]}")
                    if he.code == 504 or ct >= 2:
                        self._trigger_recovery(f"HTTP {he.code} 推理卡死熔断", is_dgpu_incident=True)
                    raise RuntimeError(f"GSV.CPP HTTP {he.code}（已触发防黑屏熔断并自动重启）")
                else:
                    raise RuntimeError(f"GSV.CPP HTTP {he.code}: {err_body[:160]}")
            except Exception as e:
                err_s = str(e)
                is_hang_or_dead = any(
                    kw in err_s.lower()
                    for kw in ("timed out", "timeout", "refused", "reset", "closed", "aborted", "broken pipe")
                )
                if is_hang_or_dead:
                    with self._lock:
                        self._consecutive_timeouts += 1
                        ct = self._consecutive_timeouts
                    self._log(f"[gsv] transport timeout/disconnect on {active_dev} (streak={ct}): {err_s}")
                    self._trigger_recovery(f"推理超时/断连 ({err_s[:48]})", is_dgpu_incident=True)
                raise RuntimeError(f"GSV.CPP 请求失败: {err_s}")

            if not data or len(data) < 64 or ctype.startswith(("application/json", "text/")):
                raise RuntimeError(f"GSV.CPP 返回了非音频内容 ({ctype}, {len(data)}B)")

            # Healthy synthesis: reset consecutive timeout streak
            with self._lock:
                self._consecutive_timeouts = 0
                if not self._failover_active:
                    self._last_error = ""

            if "wav" in ctype.lower() or data[:4] == b"RIFF":
                data = _pad_wav_silence(data, lead_ms=240, trail_ms=80)
            return data, ctype, preset_name
        finally:
            self._synth_lock.release()
