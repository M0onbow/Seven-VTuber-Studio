"""
Windows Native Now-Playing Media Monitor (SMTC + EnumWindows fallback).
Zero third-party Python dependencies required.
"""

from __future__ import annotations

import base64
import colorsys
import ctypes
from ctypes import wintypes
import io
import json
import math
from pathlib import Path
import re
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.parse
import urllib.request
import warnings

try:
    import numpy as np
except Exception:
    np = None

try:
    import pyaudiowpatch as _pyaudio
except Exception:
    _pyaudio = None

try:
    from PIL import Image
except Exception:
    Image = None

_WIDDIT_OUTPUTS = Path(r"C:\Program Files\Now Playing\Outputs")
_COVER_CACHE: Dict[Tuple[str, str], Tuple[str, str]] = {}


_PS_SMTC_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await-WinRT($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}

$mgr = Await-WinRT ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])

$lastKey = ""
while ($true) {
    $title = ""
    $artist = ""
    $album = ""
    $status = "Stopped"
    $source = ""

    if ($mgr -ne $null) {
        $session = $mgr.GetCurrentSession()
        if ($session -ne $null) {
            $source = [string]$session.SourceAppUserModelId
            $pb = $session.GetPlaybackInfo()
            if ($pb -ne $null) {
                $status = [string]$pb.PlaybackStatus
            }
            $props = Await-WinRT ($session.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsMediaProperties])
            if ($props -ne $null) {
                $title = [string]$props.Title
                $artist = [string]$props.Artist
                $album = [string]$props.AlbumTitle
                $coverB64 = ""
                try {
                    if ($props.Thumbnail -ne $null) {
                        [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType=WindowsRuntime] | Out-Null
                        $stream = Await-WinRT ($props.Thumbnail.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
                        if ($stream -ne $null -and $stream.Size -gt 0 -and $stream.Size -le 524288) {
                            $reader = [Windows.Storage.Streams.DataReader]::new($stream.GetInputStreamAt(0))
                            Await-WinRT ($reader.LoadAsync([uint32]$stream.Size)) ([uint32]) | Out-Null
                            $bytes = [byte[]]::new([uint32]$stream.Size)
                            $reader.ReadBytes($bytes)
                            $coverB64 = [Convert]::ToBase64String($bytes)
                            $reader.Dispose()
                            $stream.Dispose()
                        }
                    }
                } catch {}
            }
        }
    }

    $key = "$title`n$artist`n$status`n$source`n$($coverB64.Length)"
    if ($key -ne $lastKey) {
        $lastKey = $key
        $obj = [ordered]@{
            title    = $title
            artist   = $artist
            album    = $album
            status   = $status
            source   = $source
            coverB64 = $coverB64
        }
        $json = $obj | ConvertTo-Json -Compress
        [Console]::Out.WriteLine($json)
        [Console]::Out.Flush()
    }
    Start-Sleep -Milliseconds 1500
}
"""


# Pure-Python ctypes fallback for desktop music players without SMTC
_PLAYER_EXES = {
    "cloudmusic.exe": "网易云音乐",
    "qqmusic.exe": "QQ音乐",
    "kugou.exe": "酷狗音乐",
    "kwmusic.exe": "酷我音乐",
    "spotify.exe": "Spotify",
    "foobar2000.exe": "foobar2000",
    "musicbee.exe": "MusicBee",
    "lx-music-desktop.exe": "LX Music",
}

_IGNORE_TITLES = {
    "网易云音乐",
    "云音乐",
    "迷你播放器",
    "发现音乐",
    "播客",
    "设置",
    "登录",
    "提示",
    "QQ音乐",
    "酷狗音乐",
    "酷我音乐",
    "Spotify",
    "Spotify Free",
    "Spotify Premium",
    "foobar2000",
    "LX Music",
    "洛雪音乐助手",
    "桌面歌词",
    "Mini",
}

_IGNORE_SUBSTRINGS = ("迷你播放器", "桌面歌词", "歌词", "miniplayer")


def _scan_desktop_players() -> Optional[Dict[str, Any]]:
    """Inspect all top-level windows of known desktop music players, scoring main song windows first."""
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
    except Exception:
        return None

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    candidates: List[Tuple[int, Dict[str, Any]]] = []

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _get_exe_name(pid: int) -> str:
        h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(512)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                full = buf.value
                return full.rsplit("\\", 1)[-1].lower()
        finally:
            kernel32.CloseHandle(h)
        return ""

    def _enum_cb(hwnd: int, _lparam: int) -> bool:
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0 or length > 260:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title_txt = buf.value.strip()
        if not title_txt or title_txt in _IGNORE_TITLES:
            return True
        lower_t = title_txt.lower()
        if any(sub in lower_t for sub in _IGNORE_SUBSTRINGS):
            return True
        # Require "Song - Artist" format so UI popups/mini-bars are never mistaken for songs
        if " - " not in title_txt:
            return True

        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return True
        exe = _get_exe_name(pid.value)
        if exe not in _PLAYER_EXES:
            return True

        cls_buf = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls_buf, 128)
        cls_name = cls_buf.value.strip()
        is_vis = bool(user32.IsWindowVisible(hwnd))

        score = 40
        if exe == "cloudmusic.exe" and cls_name == "OrpheusBrowserHost":
            score = 100
        elif exe == "qqmusic.exe" and "TXGuiFoundation" in cls_name:
            score = 95
        elif is_vis:
            score = 60

        parts = title_txt.split(" - ", 1)
        song = parts[0].strip()
        artist = parts[1].strip() or _PLAYER_EXES[exe]
        if not song or song in _IGNORE_TITLES:
            return True

        candidates.append(
            (
                score,
                {
                    "title": song,
                    "artist": artist,
                    "album": "",
                    "status": "Playing",
                    "source": exe,
                    "cover": "",
                },
            )
        )
        return True

    try:
        user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
    except Exception:
        return None
    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def _find_widdit_cover(title: str) -> Optional[Path]:
    """If Widdit Now Playing is installed and its Outputs/title.txt matches, return Outputs/cover.jpg."""
    if not title:
        return None
    try:
        cover_path = _WIDDIT_OUTPUTS / "cover.jpg"
        title_path = _WIDDIT_OUTPUTS / "title.txt"
        if not cover_path.is_file() or not title_path.is_file():
            return None
        w_title = title_path.read_text(encoding="utf-8", errors="ignore").strip().lower()
        cur = title.strip().lower()
        if w_title and (w_title in cur or cur in w_title):
            return cover_path
    except Exception:
        pass
    return None


def _process_cover_and_accent(
    raw_bytes: Optional[bytes],
    fallback_path: Optional[Path] = None,
) -> Tuple[str, str]:
    """Resize cover to 160x160 JPEG data URL and extract a vibrant dominant accent hex color."""
    default_accent = "#f5d08a"
    if Image is None:
        return "", default_accent
    img = None
    try:
        if raw_bytes:
            img = Image.open(io.BytesIO(raw_bytes))
        elif fallback_path and fallback_path.is_file():
            img = Image.open(fallback_path)
        if img is None:
            return "", default_accent

        img = img.convert("RGB")
        # Dominant vibrant accent from 16x16 sample
        small = img.resize((16, 16), Image.BILINEAR)
        best_score = -1.0
        best_rgb = (245, 208, 138)
        for r, g, b in small.getdata():
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if v < 0.16 or (v > 0.94 and s < 0.15):
                continue
            score = s * (1.0 - abs(v - 0.62))
            if score > best_score:
                best_score = score
                best_rgb = (r, g, b)
        # Gently lift brightness if too dark for dark-glass glow
        h, s, v = colorsys.rgb_to_hsv(best_rgb[0] / 255.0, best_rgb[1] / 255.0, best_rgb[2] / 255.0)
        if v < 0.62 and s > 0.15:
            v = 0.72
            rf, gf, bf = colorsys.hsv_to_rgb(h, max(s, 0.45), v)
            best_rgb = (int(rf * 255), int(gf * 255), int(bf * 255))
        accent = f"#{best_rgb[0]:02x}{best_rgb[1]:02x}{best_rgb[2]:02x}"

        # 160x160 JPEG thumbnail
        thumb = img.resize((160, 160), Image.LANCZOS)
        buf = io.BytesIO()
        thumb.save(buf, format="JPEG", quality=82, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", accent
    except Exception:
        return "", default_accent
    finally:
        if img is not None:
            try:
                img.close()
            except Exception:
                pass


def _fetch_itunes_cover(queries: List[str], headers: Dict[str, str]) -> Optional[bytes]:
    for q_raw in queries[:3]:
        try:
            q = urllib.parse.quote(q_raw)
            url = f"https://itunes.apple.com/search?term={q}&media=music&limit=1"
            req = urllib.request.Request(url, headers={"User-Agent": headers["User-Agent"]})
            with urllib.request.urlopen(req, timeout=3.5) as r:
                d = json.loads(r.read().decode("utf-8", errors="replace"))
            res = d.get("results") or []
            if not res:
                continue
            art = str(res[0].get("artworkUrl100") or res[0].get("artworkUrl60") or "").strip()
            if not art:
                continue
            art = art.replace("100x100bb", "300x300bb").replace("60x60bb", "300x300bb")
            with urllib.request.urlopen(urllib.request.Request(art, headers={"User-Agent": headers["User-Agent"]}), timeout=3.5) as ir:
                img_bytes = ir.read()
            if img_bytes and len(img_bytes) > 500:
                return img_bytes
        except Exception:
            continue
    return None


def _fetch_deezer_cover(queries: List[str], headers: Dict[str, str]) -> Optional[bytes]:
    for q_raw in queries[:2]:
        try:
            q = urllib.parse.quote(q_raw)
            url = f"https://api.deezer.com/search?q={q}&limit=1"
            req = urllib.request.Request(url, headers={"User-Agent": headers["User-Agent"]})
            with urllib.request.urlopen(req, timeout=3.5) as r:
                d = json.loads(r.read().decode("utf-8", errors="replace"))
            res = d.get("data") or []
            if not res:
                continue
            art = str(((res[0].get("album") or {}).get("cover_medium")) or "").strip()
            if not art:
                continue
            with urllib.request.urlopen(urllib.request.Request(art, headers={"User-Agent": headers["User-Agent"]}), timeout=3.5) as ir:
                img_bytes = ir.read()
            if img_bytes and len(img_bytes) > 500:
                return img_bytes
        except Exception:
            continue
    return None


def _fetch_netease_cover_bytes(queries: List[str], headers: Dict[str, str]) -> Optional[bytes]:
    try:
        sid = None
        for q_raw in queries:
            q = urllib.parse.quote(q_raw)
            u1 = f"https://music.163.com/api/search/get/web?csrf_token=&s={q}&type=1&offset=0&total=true&limit=1"
            req1 = urllib.request.Request(u1, headers=headers)
            with urllib.request.urlopen(req1, timeout=3.5) as r1:
                d1 = json.loads(r1.read().decode("utf-8", errors="replace"))
            songs = (d1.get("result") or {}).get("songs") or []
            if songs and songs[0].get("id"):
                sid = songs[0].get("id")
                break
        if not sid:
            return None
        u2 = f"https://music.163.com/api/song/detail/?id={sid}&ids=%5B{sid}%5D"
        req2 = urllib.request.Request(u2, headers=headers)
        with urllib.request.urlopen(req2, timeout=3.5) as r2:
            d2 = json.loads(r2.read().decode("utf-8", errors="replace"))
        detail_songs = d2.get("songs") or []
        pic_url = ""
        if detail_songs:
            pic_url = str(((detail_songs[0].get("album") or {}).get("picUrl")) or "").strip()
        if not pic_url:
            return None
        if pic_url.startswith("http://"):
            pic_url = "https://" + pic_url[len("http://"):]
        img_req = urllib.request.Request(pic_url + "?param=200y200", headers=headers)
        with urllib.request.urlopen(img_req, timeout=3.5) as r3:
            img_bytes = r3.read()
        if img_bytes and len(img_bytes) > 500:
            return img_bytes
    except Exception:
        pass
    return None


def _fetch_netease_cover(title: str, artist: str = "") -> Tuple[str, str]:
    """Fetch album cover thumbnail & accent color via 3-engine waterfall (iTunes -> NetEase -> Deezer)."""
    title_s = str(title or "").strip()
    artist_s = str(artist or "").strip()
    if not title_s:
        return "", "#f5d08a"
    key = (title_s.lower(), artist_s.lower())
    if key in _COVER_CACHE:
        return _COVER_CACHE[key]

    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"}
    clean_title = re.sub(r"[\(（\[【].*?[\)）\]】]", " ", title_s).strip()
    primary_title = re.split(r"[/|｜]", clean_title)[0].strip() if clean_title else title_s
    artist_main = artist_s.split("/")[0].strip() if artist_s and artist_s not in _PLAYER_EXES.values() else ""
    queries: List[str] = []
    for cand in (
        f"{clean_title} {artist_main}".strip() if clean_title and artist_main else "",
        f"{primary_title} {artist_main}".strip() if primary_title and artist_main else "",
        primary_title,
        clean_title,
        title_s,
    ):
        if cand and cand not in queries:
            queries.append(cand)

    img_bytes = (
        _fetch_itunes_cover(queries, headers)
        or _fetch_netease_cover_bytes(queries, headers)
        or _fetch_deezer_cover(queries, headers)
    )
    if img_bytes:
        cover_url, accent = _process_cover_and_accent(img_bytes)
        _COVER_CACHE[key] = (cover_url, accent)
        return cover_url, accent

    _COVER_CACHE[key] = ("", "#f5d08a")
    return _COVER_CACHE[key]


class AudioSpectrumMonitor:
    """Real-time Windows WASAPI Loopback 32-band logarithmic FFT spectrum with AGC & smooth decay."""

    NUM_BANDS = 32

    def __init__(self, on_spectrum: Optional[Callable[[Dict[str, Any]], None]] = None) -> None:
        self._on_spectrum = on_spectrum
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._bars: List[float] = [0.0] * self.NUM_BANDS
        self._level: float = 0.0
        self._last_sound_ts: float = 0.0
        self._test_until: float = 0.0
        self._was_active: bool = False

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
        self._thread = threading.Thread(target=self._loop, name="AudioSpectrumFFT", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._running = False

    def is_active(self) -> bool:
        now = time.time()
        with self._lock:
            if now < self._test_until:
                return True
            return (now - self._last_sound_ts) < 0.85

    def trigger_test_burst(self, duration_sec: float = 15.0) -> None:
        with self._lock:
            self._test_until = time.time() + max(1.0, float(duration_sec))

    def get_current(self) -> Dict[str, Any]:
        active = self.is_active()
        with self._lock:
            return {
                "bars": [round(v, 3) for v in self._bars],
                "active": active,
                "level": round(self._level, 3),
            }

    def _emit(self, bars: List[float], active: bool, level: float) -> None:
        with self._lock:
            self._bars = list(bars)
            self._level = level
        if self._on_spectrum:
            try:
                self._on_spectrum(
                    {
                        "bars": [round(v, 3) for v in bars],
                        "active": active,
                        "level": round(level, 3),
                    }
                )
            except Exception:
                pass

    def _loop(self) -> None:
        warnings.filterwarnings("ignore")
        block = 2048
        if np is None or _pyaudio is None:
            while True:
                time.sleep(0.1)
                with self._lock:
                    if not self._running:
                        break
            return

        window = np.hanning(block).astype(np.float32)
        smooth = np.zeros(self.NUM_BANDS, dtype=np.float32)
        # Perceptual band weighting: punchy bass/kick + lively vocal mids + controlled highs
        band_idx = np.linspace(0.0, 1.0, self.NUM_BANDS, dtype=np.float32)
        tilt = (1.15 + 0.55 * np.sin(band_idx * math.pi * 0.85) + 0.35 * band_idx).astype(np.float32)
        agc_env = 0.14

        while True:
            with self._lock:
                if not self._running:
                    break
            p = None
            stream = None
            try:
                p = _pyaudio.PyAudio()
                wasapi = p.get_host_api_info_by_type(_pyaudio.paWASAPI)
                def_spk = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
                spk_name = str(def_spk["name"])
                loop_dev = None
                for d in p.get_loopback_device_info_generator():
                    if spk_name in str(d.get("name", "")):
                        loop_dev = d
                        break
                if loop_dev is None:
                    raise RuntimeError("No WASAPI loopback device found")

                ch = max(1, int(loop_dev["maxInputChannels"]))
                sr = max(8000, int(loop_dev["defaultSampleRate"]))
                freqs = np.fft.rfftfreq(block, 1.0 / sr)
                edges = np.geomspace(42.0, min(13500.0, sr * 0.45), self.NUM_BANDS + 1)
                band_slices: List[Tuple[int, int]] = []
                for i in range(self.NUM_BANDS):
                    lo = int(np.searchsorted(freqs, edges[i]))
                    hi = int(np.searchsorted(freqs, edges[i + 1]))
                    if hi <= lo:
                        hi = min(len(freqs), lo + 1)
                    band_slices.append((lo, hi))

                buf_lock = threading.Lock()
                ring = np.zeros(block, dtype=np.float32)
                latest_ts: List[float] = [0.0]

                def _cb(in_data, frame_count, time_info, status):
                    try:
                        arr = np.frombuffer(in_data, dtype=np.float32)
                        if ch > 1 and len(arr) >= ch:
                            mat = arr.reshape(-1, ch)
                            if ch >= 2:
                                mono_f = (mat[:, 0] + mat[:, 1]) * 0.5
                                if float(np.max(np.abs(mono_f))) < 1e-5:
                                    mono_f = mat.mean(axis=1)
                            else:
                                mono_f = mat[:, 0]
                        else:
                            mono_f = arr
                        n = len(mono_f)
                        with buf_lock:
                            if n >= block:
                                ring[:] = mono_f[-block:]
                            elif n > 0:
                                ring[:-n] = ring[n:]
                                ring[-n:] = mono_f
                            latest_ts[0] = time.time()
                    except Exception:
                        pass
                    return (None, _pyaudio.paContinue)

                stream = p.open(
                    format=_pyaudio.paFloat32,
                    channels=ch,
                    rate=sr,
                    input=True,
                    input_device_index=int(loop_dev["index"]),
                    frames_per_buffer=1024,
                    stream_callback=_cb,
                )
                stream.start_stream()

                while True:
                    time.sleep(0.036)
                    with self._lock:
                        if not self._running:
                            return
                        test_until = self._test_until
                    now = time.time()
                    with buf_lock:
                        mono = ring.copy()
                        chunk_age = now - latest_ts[0]

                    rms = 0.0
                    if chunk_age < 0.25 and len(mono) == block:
                        rms = float(np.sqrt(np.mean(mono * mono)))

                    in_test = now < test_until
                    if rms > 0.00045:
                        with self._lock:
                            self._last_sound_ts = now
                        spec = np.abs(np.fft.rfft(mono * window)) / (block * 0.25)
                        raw_mags = np.zeros(self.NUM_BANDS, dtype=np.float32)
                        for i, (lo, hi) in enumerate(band_slices):
                            seg = spec[lo:hi]
                            if len(seg):
                                # Blend peak + mean so kick transients & vocal harmonics pop cleanly
                                raw_mags[i] = float(np.max(seg) * 0.55 + np.mean(seg) * 0.45)

                        # Dynamic AGC envelope
                        frame_peak = float(np.percentile(raw_mags, 92))
                        if frame_peak > agc_env:
                            agc_env = agc_env * 0.72 + frame_peak * 0.28
                        else:
                            agc_env = max(0.045, agc_env * 0.985 + frame_peak * 0.015)
                        norm_scale = 1.0 / max(agc_env, 0.045)

                        raw_bands = np.zeros(self.NUM_BANDS, dtype=np.float32)
                        for i in range(self.NUM_BANDS):
                            v = math.log1p(float(raw_mags[i]) * norm_scale * 4.2) / math.log1p(4.8)
                            raw_bands[i] = min(1.0, max(0.0, (v ** 1.12) * float(tilt[i]) * 0.86))

                        for i in range(self.NUM_BANDS):
                            alpha = 0.74 if raw_bands[i] > smooth[i] else 0.26
                            smooth[i] = smooth[i] * (1.0 - alpha) + raw_bands[i] * alpha

                        self._was_active = True
                        self._emit([float(x) for x in smooth], True, min(1.0, rms * 10.0))
                    elif in_test:
                        t = now * 5.6
                        beat = (0.5 + 0.5 * math.sin(now * 6.8)) ** 2.2
                        sim = []
                        for i in range(self.NUM_BANDS):
                            u = i / max(1, self.NUM_BANDS - 1)
                            bass = beat * math.exp(-u * 5.0) * 0.55
                            mid = (0.42 + 0.32 * math.sin(t + i * 0.36) + 0.16 * math.cos(t * 1.6 - i * 0.52)) * (1.0 - 0.25 * u)
                            sim.append(max(0.08, min(0.98, bass + mid)))
                        self._was_active = True
                        self._emit(sim, True, 0.55 + 0.25 * beat)
                    else:
                        smooth *= 0.72
                        still_moving = float(np.max(smooth)) > 0.018
                        if still_moving:
                            self._emit([float(x) for x in smooth], self.is_active(), rms * 8.0)
                        elif self._was_active:
                            smooth[:] = 0.0
                            self._was_active = False
                            self._emit([0.0] * self.NUM_BANDS, False, 0.0)
            except Exception:
                time.sleep(1.5)
            finally:
                if stream is not None:
                    try:
                        stream.stop_stream()
                        stream.close()
                    except Exception:
                        pass
                if p is not None:
                    try:
                        p.terminate()
                    except Exception:
                        pass


class WindowsMediaMonitor:
    """Monitors active Windows media playback via persistent SMTC + EnumWindows fallback."""

    def __init__(
        self,
        on_change: Optional[Callable[[Dict[str, Any]], None]] = None,
        is_audio_active: Optional[Callable[[], bool]] = None,
    ) -> None:
        self._on_change = on_change
        self._is_audio_active = is_audio_active
        self._lock = threading.Lock()
        self._running = False
        self._proc: Optional[subprocess.Popen] = None
        self._smtc_thread: Optional[threading.Thread] = None
        self._fallback_thread: Optional[threading.Thread] = None

        self._smtc_state: Dict[str, Any] = {
            "title": "",
            "artist": "",
            "album": "",
            "status": "Stopped",
            "source": "",
            "cover": "",
            "accent": "#f5d08a",
        }
        self._manual_state: Optional[Dict[str, Any]] = None
        self._manual_until: float = 0.0
        self._last_emitted_sig: Tuple[str, str, str, str] = ("", "", "Stopped", "")

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
        self._smtc_thread = threading.Thread(target=self._smtc_loop, name="SMTCMonitor", daemon=True)
        self._smtc_thread.start()
        self._fallback_thread = threading.Thread(target=self._fallback_loop, name="MediaFallback", daemon=True)
        self._fallback_thread.start()

    def stop(self) -> None:
        with self._lock:
            self._running = False
            proc = self._proc
            self._proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def get_current(self) -> Dict[str, Any]:
        with self._lock:
            if self._manual_state is not None and time.time() < self._manual_until:
                return dict(self._manual_state)
            self._manual_state = None
            return dict(self._smtc_state)

    def set_manual_override(
        self,
        title: str,
        artist: str = "",
        status: str = "Playing",
        duration_sec: float = 15.0,
        cover: str = "",
        accent: str = "",
    ) -> Dict[str, Any]:
        payload = {
            "title": str(title or "").strip(),
            "artist": str(artist or "").strip(),
            "album": "",
            "status": str(status or "Playing"),
            "source": "manual_test",
            "cover": cover or "/overlay_assets/bg_blue_moon.png",
            "accent": accent or "#60a5fa",
        }
        with self._lock:
            self._manual_state = payload
            self._manual_until = time.time() + max(1.0, float(duration_sec))
        self._emit(payload)
        return dict(payload)

    def _emit(self, state: Dict[str, Any]) -> None:
        sig = (
            state.get("title", ""),
            state.get("artist", ""),
            state.get("status", "Stopped"),
            state.get("source", ""),
        )
        with self._lock:
            if sig == self._last_emitted_sig:
                return
            self._last_emitted_sig = sig
        if self._on_change:
            try:
                self._on_change(dict(state))
            except Exception:
                pass

    def _smtc_loop(self) -> None:
        CREATE_NO_WINDOW = 0x08000000
        encoded = base64.b64encode(_PS_SMTC_SCRIPT.encode("utf-16le")).decode("ascii")
        cmd = [
            "powershell",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-EncodedCommand",
            encoded,
        ]
        while True:
            with self._lock:
                if not self._running:
                    break
            proc: Optional[subprocess.Popen] = None
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    creationflags=CREATE_NO_WINDOW,
                )
                with self._lock:
                    self._proc = proc
                assert proc.stdout is not None
                for raw_line in proc.stdout:
                    with self._lock:
                        if not self._running:
                            break
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except Exception:
                        continue
                    if not isinstance(data, dict):
                        continue
                    title = str(data.get("title") or "").strip()
                    artist = str(data.get("artist") or "").strip()
                    raw_cover: Optional[bytes] = None
                    cover_b64 = str(data.get("coverB64") or "").strip()
                    if cover_b64:
                        try:
                            raw_cover = base64.b64decode(cover_b64)
                        except Exception:
                            raw_cover = None
                    fb_path = None if raw_cover else _find_widdit_cover(title)
                    cover_url, accent = _process_cover_and_accent(raw_cover, fb_path)
                    if not cover_url and title:
                        cover_url, accent = _fetch_netease_cover(title, artist)
                    state = {
                        "title": title,
                        "artist": artist,
                        "album": str(data.get("album") or "").strip(),
                        "status": str(data.get("status") or "Stopped"),
                        "source": str(data.get("source") or ""),
                        "cover": cover_url,
                        "accent": accent,
                    }
                    with self._lock:
                        self._smtc_state = state
                        # If real playback starts, cancel manual test preview
                        if state["title"] and self._manual_state is not None:
                            self._manual_state = None
                    self._emit(self.get_current())
            except Exception:
                pass
            finally:
                if proc is not None:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                with self._lock:
                    if self._proc is proc:
                        self._proc = None
            with self._lock:
                if not self._running:
                    break
            time.sleep(2.0)

    def _fallback_loop(self) -> None:
        while True:
            time.sleep(1.2)
            with self._lock:
                if not self._running:
                    break
                if self._manual_state is not None and time.time() < self._manual_until:
                    continue
                if self._manual_state is not None and time.time() >= self._manual_until:
                    self._manual_state = None
                    cur = dict(self._smtc_state)
                else:
                    cur = dict(self._smtc_state)
            src_name = str(cur.get("source") or "")
            is_real_smtc = bool(
                cur.get("title")
                and cur.get("status") == "Playing"
                and not src_name.endswith(".exe")
                and src_name != "manual_test"
            )
            if is_real_smtc:
                continue
            fb = _scan_desktop_players()
            if fb is not None:
                if self._is_audio_active is not None:
                    fb["status"] = "Playing" if self._is_audio_active() else "Paused"
                same_song = (
                    fb.get("title") == cur.get("title")
                    and fb.get("artist") == cur.get("artist")
                    and bool(cur.get("cover"))
                )
                if same_song:
                    fb["cover"] = cur.get("cover", "")
                    fb["accent"] = cur.get("accent", "#f5d08a")
                else:
                    fb_path = _find_widdit_cover(fb.get("title", ""))
                    cover_url, accent = _process_cover_and_accent(None, fb_path)
                    if not cover_url and fb.get("title"):
                        cover_url, accent = _fetch_netease_cover(fb.get("title", ""), fb.get("artist", ""))
                    fb["cover"] = cover_url
                    fb["accent"] = accent
                with self._lock:
                    self._smtc_state = fb
                self._emit(fb)
            elif src_name.endswith(".exe"):
                # Desktop player closed/stopped
                empty = {
                    "title": "",
                    "artist": "",
                    "album": "",
                    "status": "Stopped",
                    "source": "",
                    "cover": "",
                    "accent": "#f5d08a",
                }
                with self._lock:
                    self._smtc_state = empty
                self._emit(empty)
            else:
                # Ensure expired manual override restores SMTC state
                self._emit(self.get_current())
