# -*- coding: utf-8 -*-
"""
Local Live2D-grade VTuber Studio server for Seven (Nanako).
Includes built-in 100% offline webcam face tracking (OpenCV YuNet + OpenSeeFace ONNX 66-point)
with live MJPEG preview, neutral calibration, and real-time SSE sync to OBS Browser Source.
"""

import argparse
import base64
from collections import OrderedDict, deque
import ctypes
import json
import math
import mimetypes
import queue
import random
import re
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np
import onnxruntime as ort

_APP_DIR_STR = str(Path(__file__).resolve().parent)
if _APP_DIR_STR not in sys.path:
    sys.path.insert(0, _APP_DIR_STR)

import requests
from bili_danmaku import BiliDanmakuClient, UA as BILI_UA, _parse_cookie_dict, bili_qr_generate, bili_qr_poll
from gsv_manager import DEFAULT_GSV_ROOT, GsvManager
from media_monitor import AudioSpectrumMonitor, WindowsMediaMonitor
from tts_announcer import DanmakuTTSAnnouncer, list_tts_voices
from ai_proxy import StudioAIProxy


APP_DIR = Path(__file__).resolve().parent
PARTS_DIR = (APP_DIR / "assets" / "avatar_parts") if (APP_DIR / "assets" / "avatar_parts").is_dir() else (APP_DIR.parent / "02_精修拆件PNG")
PARTS_TRIM_CACHE_DIR = APP_DIR / ".parts_trimmed_cache"
DEBUG_LOG_FILE = APP_DIR / "blackscreen_debug.log"
OVERLAY_ASSETS_DIR = APP_DIR / "overlay_assets"
USER_UPLOADS_DIR = APP_DIR / "user_uploads"
SCENES_FILE = APP_DIR / "scenes.json"
BILI_AUTH_FILE = APP_DIR / ".bili_auth.json"
MODELS_DIR = APP_DIR / "models"
YUNET_PATH = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
LM_PATH = MODELS_DIR / "lm_model1_opt.onnx"

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

def _default_backdrop_style() -> Dict[str, Any]:
    return {"blur": 0, "brightness": 100, "opacity": 1.0}


def default_scenes_config() -> Dict[str, Any]:
    return {
        "schemaVersion": 2,
        "activeScene": "art",
        "danmaku": {
            "roomId": "",
            "enabled": True,
            "showEnter": True,
            "fontSize": 13,
        },
        "scenes": {
            "art": {
                "name": "画画工坊",
                "splitEnabled": True,
                "splitPct": 80.5,
                "bottomBarEnabled": True,
                "mainHeightPct": 86.0,
                "chatSplitPct": 54.0,
                "corner": "right",
                "theme": "warm_gold",
                "showOrnaments": True,
                "sidebarBg": "/overlay_assets/bg_autumn.png",
                "sidebarBgStyle": _default_backdrop_style(),
                "bottomBarBg": "",
                "bottomBarBgStyle": _default_backdrop_style(),
                "mainBg": "",
                "mainBgStyle": _default_backdrop_style(),
                "items": [
                    {
                        "id": "art_key",
                        "type": "image",
                        "src": "/overlay_assets/black_key.png",
                        "x": 80.5,
                        "y": 50.0,
                        "w": 9.5,
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 12,
                    },
                    {
                        "id": "art_curry",
                        "type": "image",
                        "src": "/overlay_assets/curry_rice.png",
                        "x": 5.8,
                        "y": 8.2,
                        "w": 10.2,
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 5,
                    },
                    {
                        "id": "art_ciel",
                        "type": "image",
                        "src": "/overlay_assets/ciel_sensei_logo.png",
                        "x": 4.8,
                        "y": 93.0,
                        "w": 7.2,
                        "rot": 0,
                        "opacity": 0.95,
                        "zIndex": 6,
                    },
                    {
                        "id": "art_txt1",
                        "type": "text",
                        "text": "主播开麦不说话，有声音那就是室友",
                        "x": 9.6,
                        "y": 90.2,
                        "fontSize": 1.25,
                        "color": "#ffffff",
                        "align": "left",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 8,
                    },
                    {
                        "id": "art_txt2",
                        "type": "text",
                        "text": "纯粹自我监督~",
                        "x": 9.6,
                        "y": 95.2,
                        "fontSize": 1.65,
                        "color": "#ffffff",
                        "align": "left",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 8,
                    },
                    {
                        "id": "art_dm",
                        "type": "danmaku",
                        "x": 90.2,
                        "y": 29.0,
                        "w": 17.5,
                        "h": 50.0,
                        "fontSize": 13,
                        "fontFamily": "yahei",
                        "stylePreset": "warm_gold",
                        "bubbleOpacity": 0.72,
                        "color": "#f3f4f6",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 14,
                    },
                    {
                        "id": "art_music",
                        "type": "music",
                        "x": 62.0,
                        "y": 93.0,
                        "w": 22.0,
                        "h": 8.0,
                        "fontSize": 14,
                        "fontFamily": "yahei",
                        "stylePreset": "warm_gold",
                        "color": "#fef3c7",
                        "rot": 0,
                        "opacity": 0.96,
                        "zIndex": 14,
                    },
                    {
                        "id": "art_clock",
                        "type": "clock",
                        "x": 90.2,
                        "y": 5.5,
                        "w": 16.0,
                        "h": 6.0,
                        "fontSize": 14,
                        "fontFamily": "mono",
                        "stylePreset": "warm_gold",
                        "color": "#fde68a",
                        "rot": 0,
                        "opacity": 0.95,
                        "zIndex": 14,
                    },
                ],
            },
            "fgc": {
                "name": "格斗对战",
                "splitEnabled": True,
                "splitPct": 80.5,
                "bottomBarEnabled": True,
                "mainHeightPct": 87.0,
                "chatSplitPct": 54.0,
                "corner": "right",
                "theme": "crimson_subtle",
                "showOrnaments": True,
                "sidebarBg": "/overlay_assets/bg_crimson_moon.png",
                "sidebarBgStyle": _default_backdrop_style(),
                "bottomBarBg": "",
                "bottomBarBgStyle": _default_backdrop_style(),
                "mainBg": "",
                "mainBgStyle": _default_backdrop_style(),
                "items": [
                    {
                        "id": "fgc_key",
                        "type": "image",
                        "src": "/overlay_assets/black_key_crimson.png",
                        "x": 80.5,
                        "y": 50.0,
                        "w": 4.5,
                        "rot": 0,
                        "opacity": 0.95,
                        "zIndex": 12,
                    },
                    {
                        "id": "fgc_curry",
                        "type": "image",
                        "src": "/overlay_assets/curry_rice.png",
                        "x": 4.5,
                        "y": 6.5,
                        "w": 7.0,
                        "rot": 0,
                        "opacity": 0.92,
                        "zIndex": 5,
                    },
                    {
                        "id": "fgc_ciel",
                        "type": "image",
                        "src": "/overlay_assets/ciel_sensei_logo.png",
                        "x": 4.4,
                        "y": 93.5,
                        "w": 6.2,
                        "rot": 0,
                        "opacity": 0.92,
                        "zIndex": 6,
                    },
                    {
                        "id": "fgc_txt1",
                        "type": "text",
                        "text": "手柄 / 键盘动作 · 音乐播放器 · 格斗对战中",
                        "x": 8.8,
                        "y": 93.5,
                        "fontSize": 1.35,
                        "color": "#ffffff",
                        "align": "left",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 8,
                    },
                    {
                        "id": "fgc_dm",
                        "type": "danmaku",
                        "x": 90.2,
                        "y": 29.0,
                        "w": 17.5,
                        "h": 50.0,
                        "fontSize": 13,
                        "fontFamily": "yahei",
                        "stylePreset": "crimson",
                        "bubbleOpacity": 0.72,
                        "color": "#f3f4f6",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 14,
                    },
                    {
                        "id": "fgc_music",
                        "type": "music",
                        "x": 62.0,
                        "y": 93.5,
                        "w": 22.0,
                        "h": 7.8,
                        "fontSize": 14,
                        "fontFamily": "yahei",
                        "stylePreset": "crimson",
                        "color": "#fecaca",
                        "rot": 0,
                        "opacity": 0.96,
                        "zIndex": 14,
                    },
                    {
                        "id": "fgc_clock",
                        "type": "clock",
                        "x": 90.2,
                        "y": 5.5,
                        "w": 16.0,
                        "h": 6.0,
                        "fontSize": 14,
                        "fontFamily": "mono",
                        "stylePreset": "crimson",
                        "color": "#fca5a5",
                        "rot": 0,
                        "opacity": 0.95,
                        "zIndex": 14,
                    },
                ],
            },
            "brb": {
                "name": "开播待机",
                "splitEnabled": False,
                "splitPct": 80.5,
                "bottomBarEnabled": False,
                "mainHeightPct": 86.0,
                "chatSplitPct": 54.0,
                "corner": "right",
                "theme": "blue_moon",
                "showOrnaments": True,
                "sidebarBg": "",
                "sidebarBgStyle": _default_backdrop_style(),
                "bottomBarBg": "",
                "bottomBarBgStyle": _default_backdrop_style(),
                "mainBg": "/overlay_assets/bg_blue_moon.png",
                "mainBgStyle": _default_backdrop_style(),
                "items": [
                    {
                        "id": "brb_curry",
                        "type": "image",
                        "src": "/overlay_assets/curry_rice.png",
                        "x": 50.0,
                        "y": 36.0,
                        "w": 16.0,
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 5,
                    },
                    {
                        "id": "brb_txt1",
                        "type": "text",
                        "text": "STARTING SOON // 即将开播",
                        "x": 50.0,
                        "y": 66.0,
                        "fontSize": 1.6,
                        "color": "#dbeafe",
                        "align": "center",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 8,
                    },
                    {
                        "id": "brb_txt2",
                        "type": "text",
                        "text": "马上回来，先喝口水~",
                        "x": 50.0,
                        "y": 74.0,
                        "fontSize": 2.3,
                        "color": "#ffffff",
                        "align": "center",
                        "rot": 0,
                        "opacity": 1.0,
                        "zIndex": 8,
                    },
                    {
                        "id": "brb_music",
                        "type": "music",
                        "x": 50.0,
                        "y": 85.0,
                        "w": 26.0,
                        "h": 8.0,
                        "fontSize": 14,
                        "fontFamily": "yahei",
                        "stylePreset": "bili_gray",
                        "color": "#e0f2fe",
                        "rot": 0,
                        "opacity": 0.95,
                        "zIndex": 14,
                    },
                    {
                        "id": "brb_clock",
                        "type": "clock",
                        "x": 12.0,
                        "y": 8.0,
                        "w": 16.0,
                        "h": 6.0,
                        "fontSize": 14,
                        "fontFamily": "mono",
                        "stylePreset": "bili_gray",
                        "color": "#bae6fd",
                        "rot": 0,
                        "opacity": 0.95,
                        "zIndex": 14,
                    },
                ],
            },
        },
    }


def load_scenes_config() -> Dict[str, Any]:
    if SCENES_FILE.is_file():
        last_err = None
        for _ in range(3):
            try:
                data = json.loads(SCENES_FILE.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("scenes"), dict) and data["scenes"]:
                    if int(data.get("schemaVersion") or 1) < 2:
                        bak = APP_DIR / "scenes.v1.bak.json"
                        bak.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                        cfg = default_scenes_config()
                        if isinstance(data.get("danmaku"), dict):
                            cfg["danmaku"] = data["danmaku"]
                        save_scenes_config(cfg)
                        return cfg
                    if data.get("activeScene") not in data["scenes"]:
                        data["activeScene"] = next(iter(data["scenes"].keys()))
                    if not isinstance(data.get("danmaku"), dict):
                        data["danmaku"] = default_scenes_config()["danmaku"]
                    return data
                last_err = ValueError("scenes.json missing valid scenes dict")
            except Exception as e:
                last_err = e
                time.sleep(0.08)
        # Never overwrite an existing scenes.json on read/parse failure (preserves custom layouts & roomId)
        raise RuntimeError(f"Failed to read existing scenes.json safely: {last_err}")
    example_file = APP_DIR / "scenes.example.json"
    if example_file.is_file():
        try:
            cfg = json.loads(example_file.read_text(encoding="utf-8"))
            if isinstance(cfg, dict) and isinstance(cfg.get("scenes"), dict) and cfg["scenes"]:
                save_scenes_config(cfg)
                return cfg
        except Exception:
            pass
    cfg = default_scenes_config()
    save_scenes_config(cfg)
    return cfg


_SAVE_SCENES_LOCK = threading.Lock()


def save_scenes_config(cfg: Dict[str, Any]) -> None:
    payload = json.dumps(cfg, ensure_ascii=False, indent=2)
    with _SAVE_SCENES_LOCK:
        tmp = SCENES_FILE.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
        for attempt in range(4):
            try:
                tmp.replace(SCENES_FILE)
                return
            except PermissionError:
                if attempt == 3:
                    raise
                time.sleep(0.05)


STATE_LOCK = threading.Lock()
SCENES_VERSION = 1
SERVER_BOOT_ID = str(int(time.time() * 1000))
SHARED_STATE: Dict[str, Any] = {
    "serverBootId": SERVER_BOOT_ID,
    "pose": {
        "angleX": 0.0,
        "angleY": 0.0,
        "angleZ": 0.0,
        "headX": 0.0,
        "eyeLOpen": 1.0,
        "eyeROpen": 1.0,
        "eyeBallX": 0.0,
        "eyeBallY": 0.0,
        "browY": 0.0,
        "mouthOpen": 0.0,
        "mouthForm": 0.15,
        "bodyAngleX": 0.0,
    },
    "expressions": {
        "carrot": False,
        "smileEyes": False,
        "blush": False,
        "aiEmotion": "default",
    },
    "view": {
        "framing": "half",  # "half" or "full"
        "bg": "dark",
        "showTail": False,  # Default short-haired look (unicorn tail hidden)
        "zoom": 1.0,
        "panXNorm": 0.0,
        "panYNorm": 0.0,
    },
    "overlay": {
        "splitPct": 80.5,
        "corner": "right",
        "lineColor": "#ffffff",
        "lineWidth": 2,
        "lineOpacity": 0.65,
        "showOuter": True,
        "showChatSplit": False,
    },
    "scenesConfig": load_scenes_config(),
    "scenesVersion": SCENES_VERSION,
    "driving": "idle",
}

SSE_LOCK = threading.Lock()
SSE_CLIENTS: List[Tuple[queue.Queue, str]] = []


def _sse_offer(q: queue.Queue, frame: bytes, droppable: bool = False) -> bool:
    """Must be called with SSE_LOCK held. Keeps latest pose fresh on backlog; evicts dead clients."""
    if droppable and q.qsize() >= 20:
        return True
    try:
        q.put_nowait(frame)
        return True
    except queue.Full:
        while True:
            try:
                q.get_nowait()
            except queue.Empty:
                break
        try:
            q.put_nowait(None)
        except Exception:
            pass
        return False


def broadcast_sse_frame(frame_bytes: bytes, overlay_relevant: bool = True, droppable: bool = False) -> None:
    with SSE_LOCK:
        dead = []
        for item in SSE_CLIENTS:
            q, channel = item
            if not overlay_relevant and channel == "overlay":
                continue
            if not _sse_offer(q, frame_bytes, droppable=droppable):
                dead.append(item)
        for item in dead:
            if item in SSE_CLIENTS:
                SSE_CLIENTS.remove(item)


def broadcast_single_audio_event(
    event_name: str,
    meta: Dict[str, Any],
    prefer_channel: str = "obs_avatar",
    allow_secondary_dock: bool = False,
    overlay_relevant: bool = False,
) -> None:
    """Deliver an audio SSE event so AT MOST ONE player plays audio (eliminates duplicate-tab /
    duplicate-OBS-scene / dock+OBS echo).
    """
    with SSE_LOCK:
        clients_snapshot = list(SSE_CLIENTS)
        obs_clients = [c for c in clients_snapshot if c[1] == "obs_avatar"]
        dock_clients = [c for c in clients_snapshot if c[1] in ("dock", "all")]

        winner = None
        if prefer_channel == "obs_avatar":
            if obs_clients:
                winner = obs_clients[-1]
            elif dock_clients:
                winner = dock_clients[-1]
        else:
            if dock_clients:
                winner = dock_clients[-1]
            elif obs_clients:
                winner = obs_clients[-1]

        secondary_dock = None
        if allow_secondary_dock and winner is not None and winner[1] == "obs_avatar" and dock_clients:
            secondary_dock = dock_clients[-1]

        meta_play = dict(meta)
        meta_play["playAudio"] = True
        frame_play = (
            f"event: {event_name}\ndata: ".encode("utf-8")
            + json.dumps(meta_play, ensure_ascii=False).encode("utf-8")
            + b"\n\n"
        )

        meta_silent = dict(meta)
        meta_silent["playAudio"] = False
        frame_silent = (
            f"event: {event_name}\ndata: ".encode("utf-8")
            + json.dumps(meta_silent, ensure_ascii=False).encode("utf-8")
            + b"\n\n"
        )

        dead = []
        for item in clients_snapshot:
            q, channel = item
            if not overlay_relevant and channel == "overlay":
                continue
            frame = frame_play if (item is winner or item is secondary_dock) else frame_silent
            if not _sse_offer(q, frame, droppable=False):
                dead.append(item)
        for item in dead:
            if item in SSE_CLIENTS:
                SSE_CLIENTS.remove(item)


def _pose_broadcast_bytes() -> bytes:
    """Compact ~350-byte pose/state frame without 10KB scenesConfig (cuts 30fps SSE traffic by 97%)."""
    return json.dumps(
        {
            "pose": SHARED_STATE["pose"],
            "expressions": SHARED_STATE["expressions"],
            "view": SHARED_STATE["view"],
            "driving": SHARED_STATE["driving"],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def broadcast_state(payload_bytes: bytes, overlay_relevant: bool = True) -> None:
    broadcast_sse_frame(
        b"data: " + payload_bytes + b"\n\n",
        overlay_relevant=overlay_relevant,
        droppable=not overlay_relevant,
    )


_PARTS_TRIM_LOCK = threading.Lock()
_PARTS_TRIM_META: Optional[Dict[str, Dict[str, Any]]] = None
_DEBUG_LOG_LOCK = threading.Lock()


def _append_debug_log(event: str, detail: Any = None, source: str = "client") -> None:
    try:
        line = json.dumps(
            {
                "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                "source": str(source or "client")[:32],
                "event": str(event or "unknown")[:64],
                "detail": detail,
            },
            ensure_ascii=False,
        )
        with _DEBUG_LOG_LOCK:
            if DEBUG_LOG_FILE.exists() and DEBUG_LOG_FILE.stat().st_size > 512 * 1024:
                try:
                    bak = DEBUG_LOG_FILE.with_suffix(".log.old")
                    DEBUG_LOG_FILE.replace(bak)
                except Exception:
                    pass
            with DEBUG_LOG_FILE.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception:
        pass


def _ensure_trimmed_parts() -> Dict[str, Dict[str, Any]]:
    """
    Losslessly auto-crop transparent margins of the 32 1752x2336 PNG parts into .parts_trimmed_cache/.
    Reduces decoded browser RGBA memory from ~500 MB to ~20 MB (96% savings) with zero pixel loss.
    """
    global _PARTS_TRIM_META
    with _PARTS_TRIM_LOCK:
        if _PARTS_TRIM_META is not None:
            return _PARTS_TRIM_META

        meta_file = PARTS_TRIM_CACHE_DIR / "meta.json"
        PARTS_TRIM_CACHE_DIR.mkdir(parents=True, exist_ok=True)

        # Build signature from source PNG filenames + mtimes + sizes (trimVer=2 uses alpha>=8 dust filter)
        src_files = sorted(PARTS_DIR.glob("*.png"))
        sig = {"_v": 3, **{p.name: [int(p.stat().st_mtime), p.stat().st_size] for p in src_files}}

        if meta_file.is_file():
            try:
                cached = json.loads(meta_file.read_text(encoding="utf-8"))
                if isinstance(cached, dict) and cached.get("sig") == sig and isinstance(cached.get("parts"), dict):
                    if all((PARTS_TRIM_CACHE_DIR / name).is_file() for name in cached["parts"]):
                        _PARTS_TRIM_META = cached["parts"]
                        return _PARTS_TRIM_META
            except Exception:
                pass

        from PIL import Image

        parts_meta: Dict[str, Dict[str, Any]] = {}
        for p in src_files:
            with Image.open(p) as raw_im:
                im = raw_im.convert("RGBA")
                full_w, full_h = im.size
                arr = np.array(im)
                alpha = arr[:, :, 3]
                ys, xs = np.where(alpha >= 8)
                if len(xs) == 0:
                    ox, oy, tw, th = 0, 0, 1, 1
                    cropped = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
                else:
                    x0 = max(0, int(xs.min()) - 2)
                    y0 = max(0, int(ys.min()) - 2)
                    x1 = min(full_w, int(xs.max()) + 3)
                    y1 = min(full_h, int(ys.max()) + 3)
                    ox, oy, tw, th = x0, y0, x1 - x0, y1 - y0
                    sub = arr[y0:y1, x0:x1].copy()
                    sub[sub[:, :, 3] < 8, 3] = 0
                    cropped = Image.fromarray(sub, mode="RGBA")
                out_path = PARTS_TRIM_CACHE_DIR / p.name
                cropped.save(out_path, format="PNG", optimize=False)
                parts_meta[p.name] = {
                    "ox": ox,
                    "oy": oy,
                    "w": tw,
                    "h": th,
                    "fullW": full_w,
                    "fullH": full_h,
                    "ver": f"{ox}_{oy}_{tw}_{th}_{int(p.stat().st_mtime)}_{int(p.stat().st_size)}",
                }

        try:
            meta_file.write_text(
                json.dumps({"sig": sig, "parts": parts_meta}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

        _PARTS_TRIM_META = parts_meta
        return _PARTS_TRIM_META


def _make_sample_avatar(bg1: str, bg2: str, ch: str) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{bg1}"/><stop offset="100%" stop-color="{bg2}"/>'
        f'</linearGradient></defs><circle cx="32" cy="32" r="32" fill="url(#g)"/>'
        f'<text x="32" y="41" text-anchor="middle" font-size="28" font-weight="700" '
        f'font-family="Microsoft YaHei,sans-serif" fill="#fff">{ch}</text></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


BILI_AUTH_LOCK = threading.Lock()


def _load_saved_bili_auth() -> Dict[str, Any]:
    with BILI_AUTH_LOCK:
        if not BILI_AUTH_FILE.exists():
            return {"cookie": "", "uname": ""}
        try:
            data = json.loads(BILI_AUTH_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    "cookie": str(data.get("cookie") or "").strip(),
                    "uname": str(data.get("uname") or "").strip(),
                }
        except Exception:
            pass
        return {"cookie": "", "uname": ""}


def _save_bili_auth(cookie: str, uname: str = "") -> None:
    c = str(cookie or "").strip()
    if not c:
        return
    with BILI_AUTH_LOCK:
        try:
            BILI_AUTH_FILE.write_text(
                json.dumps({"cookie": c, "uname": str(uname or "").strip()}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass


def _clear_bili_auth() -> None:
    with BILI_AUTH_LOCK:
        try:
            if BILI_AUTH_FILE.exists():
                BILI_AUTH_FILE.unlink()
        except Exception:
            pass


_AVATAR_CACHE_LOCK = threading.Lock()
_AVATAR_CACHE: OrderedDict = OrderedDict()
_AVATAR_CACHE_MAX = 200


def _fetch_bili_avatar_cached(raw_url: str) -> Optional[Tuple[bytes, str]]:
    u = str(raw_url or "").strip()
    if not u:
        return None
    parsed = urllib.parse.urlparse(u)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or not (host.endswith(".hdslb.com") or host.endswith(".bilibili.com")):
        return None
    with _AVATAR_CACHE_LOCK:
        hit = _AVATAR_CACHE.get(u)
        if hit is not None:
            _AVATAR_CACHE.move_to_end(u)
            return hit
    try:
        resp = requests.get(u, headers={"User-Agent": BILI_UA}, timeout=5)
        if resp.status_code == 200 and resp.content and len(resp.content) <= 2 * 1024 * 1024:
            ctype = resp.headers.get("Content-Type", "image/jpeg").split(";")[0].strip() or "image/jpeg"
            val = (resp.content, ctype)
            with _AVATAR_CACHE_LOCK:
                _AVATAR_CACHE[u] = val
                _AVATAR_CACHE.move_to_end(u)
                while len(_AVATAR_CACHE) > _AVATAR_CACHE_MAX:
                    _AVATAR_CACHE.popitem(last=False)
            return val
    except Exception:
        pass
    return None


DANMAKU_LOCK = threading.Lock()
DANMAKU_HISTORY: deque = deque(maxlen=35)
TEST_DANMAKU_SAMPLES = [
    {"kind": "chat", "user": "希耶尔学姐_埋葬机关第七位", "avatar": _make_sample_avatar("#3b82f6", "#1d4ed8", "希"), "text": "Seven，今天画画摸鱼还是打街霸呀？", "medalName": "第七圣典", "medalLevel": 18},
    {"kind": "enter", "user": "远野志贵", "avatar": _make_sample_avatar("#475569", "#1e293b", "志")},
    {"kind": "chat", "user": "爱尔奎特·布伦史塔德", "avatar": _make_sample_avatar("#f59e0b", "#d97706", "爱"), "text": "这个红柄黑键分割线好还原，头像和完整昵称都清楚多了！", "medalName": "真祖", "medalLevel": 21, "guard": 3},
    {"kind": "gift", "user": "远野家女仆翡翠", "avatar": _make_sample_avatar("#10b981", "#047857", "翡"), "action": "投喂", "gift": "辣味咖喱饭", "num": 2},
    {"kind": "sc", "user": "琥珀", "avatar": _make_sample_avatar("#ec4899", "#be185d", "琥"), "price": 30, "text": "加油直播！注意保护眼睛和手腕~"},
]
_test_dm_idx = 0


# Reserved subscriber hooks for future AI danmaku proxy / TTS voice mode
_DANMAKU_SUBSCRIBERS: List[Any] = []


def push_danmaku_item(item: Dict[str, Any]) -> None:
    with DANMAKU_LOCK:
        DANMAKU_HISTORY.append(item)
    data_bytes = json.dumps(item, ensure_ascii=False).encode("utf-8")
    broadcast_sse_frame(b"event: danmaku\ndata: " + data_bytes + b"\n\n")
    for sub in list(_DANMAKU_SUBSCRIBERS):
        try:
            sub(item)
        except Exception:
            pass


def _on_bili_status(st: Dict[str, Any]) -> None:
    saved = _load_saved_bili_auth()
    if st.get("loggedIn") and st.get("loginUser") and saved.get("cookie"):
        if saved.get("uname") != st.get("loginUser"):
            _save_bili_auth(saved["cookie"], str(st["loginUser"]))
            saved["uname"] = str(st["loginUser"])
    enriched = dict(st)
    enriched["hasSavedAuth"] = bool(saved.get("cookie"))
    enriched["savedUser"] = saved.get("uname") or ""
    frame = b"event: danmaku_status\ndata: " + json.dumps(enriched, ensure_ascii=False).encode("utf-8") + b"\n\n"
    broadcast_sse_frame(frame)


BILI_CLIENT = BiliDanmakuClient(on_message=push_danmaku_item, on_status=_on_bili_status)


def _on_tts_audio(meta: Dict[str, Any]) -> None:
    prefer = "obs_avatar" if meta.get("syncToObs") else "dock"
    broadcast_single_audio_event(
        "tts_audio",
        meta,
        prefer_channel=prefer,
        allow_secondary_dock=False,
        overlay_relevant=False,
    )


TTS_ANNOUNCER = DanmakuTTSAnnouncer(
    initial_config=SHARED_STATE["scenesConfig"].get("tts"),
    on_audio_ready=_on_tts_audio,
    get_api_key=lambda: STUDIO_AI.get_secret_key("audienceTtsApiKey") or STUDIO_AI.get_secret_key("apiKey"),
)

_EMOTION_TIMER_LOCK = threading.Lock()
_EMOTION_RESET_TIMER: Optional[threading.Timer] = None
_LAST_CAM_SOURCE: Union[int, str] = 0


def _set_ai_emotion(emotion: str, reset_sec: float = 5.0) -> None:
    global _EMOTION_RESET_TIMER
    emo = str(emotion or "default")
    with STATE_LOCK:
        SHARED_STATE["expressions"]["aiEmotion"] = emo
        snap = _pose_broadcast_bytes()
    broadcast_state(snap, overlay_relevant=False)

    with _EMOTION_TIMER_LOCK:
        if _EMOTION_RESET_TIMER is not None:
            try:
                _EMOTION_RESET_TIMER.cancel()
            except Exception:
                pass
            _EMOTION_RESET_TIMER = None
        if emo != "default" and reset_sec > 0:
            def _do_reset() -> None:
                with STATE_LOCK:
                    if SHARED_STATE["expressions"].get("aiEmotion") == emo:
                        SHARED_STATE["expressions"]["aiEmotion"] = "default"
                        s2 = _pose_broadcast_bytes()
                    else:
                        return
                broadcast_state(s2, overlay_relevant=False)

            _EMOTION_RESET_TIMER = threading.Timer(reset_sec, _do_reset)
            _EMOTION_RESET_TIMER.daemon = True
            _EMOTION_RESET_TIMER.start()


def _on_avatar_speech(meta: Dict[str, Any]) -> None:
    # Single-player routing: play uniquely on newest /?obs=1 (fallback to newest dock if OBS not connected).
    # Only allow simultaneous dock monitor if user explicitly enabled monitorAvatarInDock.
    broadcast_single_audio_event(
        "avatar_speech",
        meta,
        prefer_channel="obs_avatar",
        allow_secondary_dock=bool(meta.get("monitorInDock", False)),
        overlay_relevant=True,
    )


def _on_studio_status(st: Dict[str, Any]) -> None:
    raw = json.dumps(st, ensure_ascii=False).encode("utf-8")
    broadcast_sse_frame(b"event: studio_status\ndata: " + raw + b"\n\n", overlay_relevant=False)


def _apply_studio_mode_drivers(mode: str) -> None:
    # Persist mode into scenes.json
    with STATE_LOCK:
        cfg = SHARED_STATE["scenesConfig"]
        cfg["studio"] = STUDIO_AI.get_config_for_persist()
        save_scenes_config(cfg)

    if mode in ("semi", "auto"):
        if CAM_TRACKER.status().get("running"):
            CAM_TRACKER.stop()
        if not MOUSE_TRACKER.status().get("running"):
            MOUSE_TRACKER.start()
    elif mode == "mocap":
        if MOUSE_TRACKER.status().get("running"):
            MOUSE_TRACKER.stop()
        _set_ai_emotion("default", 0.0)
        broadcast_sse_frame(b"event: avatar_speech_clear\ndata: {}\n\n", overlay_relevant=True)
        if not CAM_TRACKER.status().get("running"):
            CAM_TRACKER.start(_LAST_CAM_SOURCE)


def _get_bili_uids() -> Tuple[int, int]:
    st = BILI_CLIENT.status()
    return int(st.get("loginUid") or 0), int(st.get("anchorUid") or 0)


def _get_bili_identity() -> Dict[str, Any]:
    st = BILI_CLIENT.status()
    login_uid = int(st.get("loginUid") or 0)
    anchor_uid = int(st.get("anchorUid") or 0)
    login_user = str(st.get("loginUser") or "").strip()
    anchor_uname = str(st.get("anchorUname") or "").strip()
    if login_uid <= 0 or not login_user:
        saved = _load_saved_bili_auth()
        if saved.get("cookie"):
            cdict = _parse_cookie_dict(saved["cookie"])
            if login_uid <= 0 and str(cdict.get("DedeUserID", "")).isdigit():
                login_uid = int(cdict["DedeUserID"])
        if not login_user and saved.get("uname"):
            login_user = str(saved["uname"]).strip()
    return {
        "loginUid": login_uid,
        "anchorUid": anchor_uid,
        "loginUser": login_user,
        "anchorUname": anchor_uname,
    }


_init_studio_cfg = SHARED_STATE["scenesConfig"].get("studio") or {}


def _on_gsv_status(_gsv_st: Dict[str, Any]) -> None:
    try:
        _on_studio_status(STUDIO_AI.get_status())
    except Exception:
        pass


GSV_MANAGER = GsvManager(
    app_dir=APP_DIR,
    gsv_root=str(_init_studio_cfg.get("gsvRoot") or DEFAULT_GSV_ROOT),
    port=int(_init_studio_cfg.get("gsvPort") or 9880),
    device=str(_init_studio_cfg.get("gsvDevice") or "vulkan:0"),
    optimize_realtime=bool(_init_studio_cfg.get("gsvOptimizeRealtime", True)),
    auto_failover_igpu=bool(_init_studio_cfg.get("gsvAutoFailoverIgpu", True)),
    on_status=_on_gsv_status,
)


STUDIO_AI = StudioAIProxy(
    app_dir=APP_DIR,
    initial_config=_init_studio_cfg,
    get_bili_uids=_get_bili_uids,
    get_bili_identity=_get_bili_identity,
    gsv_manager=GSV_MANAGER,
    on_mode_change=_apply_studio_mode_drivers,
    on_avatar_speech=_on_avatar_speech,
    on_emotion=_set_ai_emotion,
    on_status=_on_studio_status,
)
# Register STUDIO_AI BEFORE TTS_ANNOUNCER so host speech marks _handledByHostSpeech to avoid duplicate reading
_DANMAKU_SUBSCRIBERS.append(STUDIO_AI.on_danmaku)
_DANMAKU_SUBSCRIBERS.append(TTS_ANNOUNCER.on_danmaku)


def _on_audio_spectrum(spec: Dict[str, Any]) -> None:
    raw = json.dumps(spec, separators=(",", ":")).encode("utf-8")
    broadcast_sse_frame(b"event: audio_fft\ndata: " + raw + b"\n\n")


AUDIO_SPECTRUM = AudioSpectrumMonitor(on_spectrum=_on_audio_spectrum)


def _on_music_change(music_state: Dict[str, Any]) -> None:
    raw = json.dumps(music_state, ensure_ascii=False).encode("utf-8")
    broadcast_sse_frame(b"event: music\ndata: " + raw + b"\n\n")


MEDIA_MONITOR = WindowsMediaMonitor(on_change=_on_music_change, is_audio_active=AUDIO_SPECTRUM.is_active)


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def logit_arr(p: np.ndarray, factor: float = 16.0) -> np.ndarray:
    p = np.clip(p, 1e-7, 1.0 - 1e-7)
    return np.log(p / (1.0 - p)) / float(factor)


class OneEuroFilter:
    """Adaptive low-pass filter that stays smooth when still and responsive during fast motion."""

    def __init__(self, min_cutoff: float = 1.1, beta: float = 0.04, d_cutoff: float = 1.0) -> None:
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self._x_prev: Optional[float] = None
        self._dx_prev: float = 0.0
        self._t_prev: Optional[float] = None

    def reset(self) -> None:
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * max(cutoff, 1e-4))
        return 1.0 / (1.0 + tau / max(dt, 1e-4))

    def filter(self, x: float, t: Optional[float] = None) -> float:
        now = time.perf_counter() if t is None else float(t)
        if self._x_prev is None or self._t_prev is None:
            self._x_prev = float(x)
            self._dx_prev = 0.0
            self._t_prev = now
            return float(x)

        dt = max(now - self._t_prev, 1e-4)
        self._t_prev = now

        dx = (float(x) - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev
        self._dx_prev = dx_hat

        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * float(x) + (1.0 - a) * self._x_prev
        self._x_prev = x_hat
        return x_hat


def list_cameras() -> List[Dict[str, Any]]:
    """Enumerate available DirectShow cameras (laptop webcam, Phone Link virtual cam, etc.)."""
    devices: List[Dict[str, Any]] = []
    seen = set()
    try:
        from cv2_enumerate_cameras import enumerate_cameras

        for cam in enumerate_cameras(cv2.CAP_DSHOW):
            idx = int(cam.index)
            if idx in seen:
                continue
            seen.add(idx)
            devices.append({"index": idx, "name": str(cam.name)})
    except Exception:
        pass

    if not devices:
        for i in range(4):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            try:
                if cap.isOpened():
                    devices.append({"index": i, "name": f"摄像头 {i}"})
            finally:
                cap.release()

    devices.sort(key=lambda d: d["index"])
    return devices


class LocalCameraTracker:
    """Offline DirectShow webcam + YuNet + OpenSeeFace 66-point ONNX tracker."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._cap: Optional[cv2.VideoCapture] = None
        self._detector = None
        self._lm_sess: Optional[ort.InferenceSession] = None
        self._lm_input_name: str = ""

        self.face_detected = False
        self.fps = 0.0
        self.error = ""
        self._latest_jpeg: Optional[bytes] = None
        self._calibrate_frames = 8
        self._calib_samples: List[Tuple[float, float, float, float, float, float, float, float, float, float]] = []
        self._baseline = {
            "yaw": 0.0,
            "pitch": 0.0,
            "roll": 0.0,
            "ear_l": 0.28,
            "ear_r": 0.28,
            "brow": 0.36,
            "mar": 0.04,
            "cx": 0.5,
            "mouth_w": 0.60,
            "mouth_lift": 0.0,
        }
        self._mouth_deadzone = 0.045
        self._sync_blink = True
        self._blink_sensitivity = 0.74
        self._source: Union[int, str] = 0
        self._source_name: str = ""
        self._pnp_rvec: Optional[np.ndarray] = None
        self._pnp_tvec: Optional[np.ndarray] = None
        self._last_raw_euler: Optional[Tuple[float, float, float]] = None
        self._pnp_spike_count = 0
        self._filters: Dict[str, OneEuroFilter] = {
            "angleX": OneEuroFilter(1.5, 0.08),
            "angleY": OneEuroFilter(1.5, 0.08),
            "angleZ": OneEuroFilter(1.5, 0.08),
            "headX": OneEuroFilter(1.5, 0.08),
            "eyeBallX": OneEuroFilter(1.5, 0.08),
            "eyeBallY": OneEuroFilter(1.5, 0.08),
            "browY": OneEuroFilter(1.5, 0.08),
            "bodyAngleX": OneEuroFilter(1.5, 0.08),
            "eyeLOpen": OneEuroFilter(4.0, 0.15),
            "eyeROpen": OneEuroFilter(4.0, 0.15),
            "mouthOpen": OneEuroFilter(2.5, 0.10),
            "mouthForm": OneEuroFilter(2.5, 0.10),
        }
        self._smooth_pose = dict(SHARED_STATE["pose"])
        self._mic_mouth_override: Optional[float] = None
        self._mic_mouth_form_override: Optional[float] = None
        self._mic_mouth_ts: float = 0.0

    def set_mic_mouth(self, val: Optional[float], form_val: Optional[float] = None) -> None:
        with self._lock:
            self._mic_mouth_override = val
            self._mic_mouth_form_override = form_val
            self._mic_mouth_ts = time.time() if val is not None else 0.0

    def set_config(
        self,
        mouth_deadzone: Optional[float] = None,
        sync_blink: Optional[bool] = None,
        blink_sensitivity: Optional[float] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            if mouth_deadzone is not None:
                self._mouth_deadzone = clamp(float(mouth_deadzone), 0.01, 0.15)
            if sync_blink is not None:
                self._sync_blink = bool(sync_blink)
            if blink_sensitivity is not None:
                self._blink_sensitivity = clamp(float(blink_sensitivity), 0.55, 0.88)
            return {
                "ok": True,
                "mouthDeadzone": round(self._mouth_deadzone, 4),
                "syncBlink": self._sync_blink,
                "blinkSensitivity": round(self._blink_sensitivity, 3),
            }

    def _ensure_models(self) -> None:
        if self._detector is None:
            if not YUNET_PATH.is_file() or not LM_PATH.is_file():
                raise FileNotFoundError("未找到本地面部识别模型 (models/*.onnx)")
            buf = YUNET_PATH.read_bytes()
            self._detector = cv2.FaceDetectorYN.create("onnx", buf, b"", (640, 480), 0.65, 0.3, 5)
        if self._lm_sess is None:
            self._lm_sess = ort.InferenceSession(str(LM_PATH), providers=["CPUExecutionProvider"])
            self._lm_input_name = self._lm_sess.get_inputs()[0].name

    @staticmethod
    def _normalize_source(source: Union[int, str, None]) -> Union[int, str]:
        if isinstance(source, str):
            s = source.strip()
            if s.lower().startswith(("http://", "https://", "rtsp://")):
                return s
            try:
                return int(s)
            except ValueError:
                return 0
        if source is None:
            return 0
        return int(source)

    def start(self, source: Union[int, str] = 0) -> Dict[str, Any]:
        norm_source = self._normalize_source(source)
        if MOUSE_TRACKER.status()["running"]:
            MOUSE_TRACKER.stop()

        with self._lock:
            already = self._running and norm_source == self._source and (self._thread is not None and self._thread.is_alive())
            same_name = self._source_name
        if already:
            return {"ok": True, "already_running": True, "source": norm_source, "sourceName": same_name}

        if self._running:
            self.stop()

        with self._lock:
            self.error = ""
            try:
                self._ensure_models()
            except Exception as e:
                self.error = f"模型加载失败: {e}"
                return {"ok": False, "error": self.error}

            if isinstance(norm_source, str):
                cap = cv2.VideoCapture(norm_source)
                src_name = norm_source
            else:
                cap = cv2.VideoCapture(norm_source, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(norm_source)
                src_name = f"摄像头 {norm_source}"
                for d in list_cameras():
                    if d["index"] == norm_source:
                        src_name = d["name"]
                        break

            if not cap.isOpened():
                cap.release()
                self.error = f"无法打开摄像头 ({src_name})，请检查设备连接、系统隐私授权或是否被其他软件占用"
                return {"ok": False, "error": self.error}

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)

            self._cap = cap
            self._source = norm_source
            self._source_name = src_name
            self._running = True
            self.face_detected = False
            self._calib_samples = []
            self._calibrate_frames = 8
            self._latest_jpeg = None
            self._pnp_rvec = None
            self._pnp_tvec = None
            self._last_raw_euler = None
            self._pnp_spike_count = 0
            for f in self._filters.values():
                f.reset()

            with STATE_LOCK:
                SHARED_STATE["driving"] = "camera"
                snap = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
            broadcast_state(snap)

            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            return {"ok": True, "source": self._source, "sourceName": self._source_name}

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            was_running = self._running
            self._running = False
            t = self._thread
        if t and t.is_alive():
            t.join(timeout=2.0)
        with self._lock:
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception:
                    pass
                self._cap = None
            self.face_detected = False
            self.fps = 0.0
            self._latest_jpeg = None
            with STATE_LOCK:
                SHARED_STATE["driving"] = "idle"
                snap = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
            broadcast_state(snap)
        return {"ok": True, "was_running": was_running}

    def calibrate(self) -> Dict[str, Any]:
        with self._lock:
            self._calib_samples = []
            self._calibrate_frames = 8
        return {"ok": True}

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "running": self._running,
                "face_detected": self.face_detected,
                "fps": round(self.fps, 1),
                "source": self._source,
                "sourceName": self._source_name,
                "mouthDeadzone": round(self._mouth_deadzone, 4),
                "syncBlink": self._sync_blink,
                "blinkSensitivity": round(self._blink_sensitivity, 3),
                "error": self.error,
            }

    def get_latest_jpeg(self) -> Optional[bytes]:
        with self._lock:
            return self._latest_jpeg

    def _decode_landmarks(self, tensor: np.ndarray, box: Tuple[int, int, int, int]) -> Tuple[np.ndarray, float]:
        x1, y1, x2, y2 = box
        out_res_i = int(tensor.shape[1])  # 28
        out_res = float(out_res_i - 1)
        res = 223.0

        t_main = tensor[0:66].reshape((66, out_res_i * out_res_i))
        avg_conf = float(t_main.max(1).mean())
        t_m = t_main.argmax(1)
        indices = np.expand_dims(t_m, 1)
        t_off_x = np.take_along_axis(tensor[66:132].reshape((66, out_res_i * out_res_i)), indices, 1).reshape((66,))
        t_off_y = np.take_along_axis(tensor[132:198].reshape((66, out_res_i * out_res_i)), indices, 1).reshape((66,))
        t_off_x = res * logit_arr(t_off_x, 16.0)
        t_off_y = res * logit_arr(t_off_y, 16.0)

        scale_x = (x2 - x1) / 224.0
        scale_y = (y2 - y1) / 224.0
        lm_y = y1 + scale_y * (res * np.floor(t_m / out_res_i) / out_res + t_off_x)
        lm_x = x1 + scale_x * (res * (t_m % out_res_i) / out_res + t_off_y)
        return np.stack([lm_x, lm_y], axis=1), avg_conf

    def _compute_pose(self, pts: np.ndarray, frame_shape: Tuple[int, int] = (480, 640)) -> Tuple[Dict[str, float], float]:
        fh, fw = frame_shape[:2]
        # Viewer-left eye (36..41), viewer-right eye (42..47)
        eye_l_center = pts[36:42].mean(axis=0)
        eye_r_center = pts[42:48].mean(axis=0)
        eye_mid = (eye_l_center + eye_r_center) * 0.5
        eye_vec = eye_r_center - eye_l_center
        eye_dist = max(float(np.linalg.norm(eye_vec)), 12.0)

        # Orthogonal downward face axis (invariant to head roll)
        right_u = eye_vec / eye_dist
        down_u = np.array([-right_u[1], right_u[0]], dtype=np.float32)
        if down_u[1] < 0:
            down_u = -down_u

        # Direct 2D geometric head pose + PnP blend for snappy, reliable left/right turn, tilt, and sway
        left_cheek_x = float(pts[1, 0])
        right_cheek_x = float(pts[15, 0])
        face_w = max(right_cheek_x - left_cheek_x, eye_dist * 1.5)
        face_cx = (left_cheek_x + right_cheek_x) * 0.5
        geom_yaw = ((float(pts[30, 0]) - face_cx) / face_w) * 140.0
        geom_pitch = (0.42 - float(pts[30, 1] - eye_mid[1]) / max(float(pts[8, 1] - eye_mid[1]), 12.0)) * 110.0

        raw_yaw = geom_yaw
        raw_pitch = geom_pitch
        raw_roll = math.atan2(float(eye_vec[1]), float(eye_vec[0])) * 180.0 / math.pi
        raw_cx = float(eye_mid[0]) / max(float(fw), 1.0)
        try:
            model_3d = np.array(
                [
                    (0.0, 0.0, 0.0),          # 30 Nose tip
                    (0.0, 330.0, -65.0),      # 8  Chin
                    (-225.0, -170.0, -135.0), # 36 Left eye outer
                    (225.0, -170.0, -135.0),  # 45 Right eye outer
                    (-150.0, 150.0, -125.0),  # 48 Left mouth corner
                    (150.0, 150.0, -125.0),   # 54 Right mouth corner
                ],
                dtype=np.float64,
            )
            img_2d = np.array(
                [pts[30], pts[8], pts[36], pts[45], pts[48], pts[54]],
                dtype=np.float64,
            )
            cam_mtx = np.array(
                [[float(fw), 0.0, fw * 0.5], [0.0, float(fw), fh * 0.5], [0.0, 0.0, 1.0]],
                dtype=np.float64,
            )
            if self._pnp_rvec is not None and self._pnp_tvec is not None:
                ok_pnp, rvec, tvec = cv2.solvePnP(
                    model_3d,
                    img_2d,
                    cam_mtx,
                    np.zeros((4, 1)),
                    rvec=self._pnp_rvec.copy(),
                    tvec=self._pnp_tvec.copy(),
                    useExtrinsicGuess=True,
                    flags=cv2.SOLVEPNP_ITERATIVE,
                )
            else:
                ok_pnp, rvec, tvec = cv2.solvePnP(
                    model_3d, img_2d, cam_mtx, np.zeros((4, 1)), flags=cv2.SOLVEPNP_ITERATIVE
                )
            if ok_pnp:
                rmat, _ = cv2.Rodrigues(rvec)
                proj = np.hstack((rmat, tvec))
                euler = cv2.decomposeProjectionMatrix(proj)[6]
                p_deg = float(euler[0, 0])
                y_deg = float(euler[1, 0])
                # Normalize wrap-around near +-180 deg
                if p_deg > 90.0:
                    p_deg -= 180.0
                elif p_deg < -90.0:
                    p_deg += 180.0

                if self._last_raw_euler is not None:
                    lp, ly, _ = self._last_raw_euler
                    max_jump = max(abs(p_deg - lp), abs(y_deg - ly))
                    if max_jump > 35.0 and self._pnp_spike_count < 3:
                        self._pnp_spike_count += 1
                        p_deg, y_deg = lp, ly
                    else:
                        self._pnp_spike_count = 0
                        self._pnp_rvec = rvec
                        self._pnp_tvec = tvec
                        self._last_raw_euler = (p_deg, y_deg, raw_roll)
                else:
                    self._pnp_rvec = rvec
                    self._pnp_tvec = tvec
                    self._last_raw_euler = (p_deg, y_deg, raw_roll)

                raw_pitch = geom_pitch * 0.60 + p_deg * 0.40
                raw_yaw = geom_yaw * 0.72 + y_deg * 0.28
        except Exception:
            pass

        def ear(p: np.ndarray) -> float:
            v1 = float(np.linalg.norm(p[1] - p[5]))
            v2 = float(np.linalg.norm(p[2] - p[4]))
            h = max(float(np.linalg.norm(p[0] - p[3])), 4.0)
            return (v1 + v2) / (2.0 * h)

        ear_l = ear(pts[36:42])
        ear_r = ear(pts[42:48])

        brow_l_y = float(pts[19, 1])
        brow_r_y = float(pts[24, 1])
        raw_brow = ((float(eye_l_center[1]) - brow_l_y) + (float(eye_r_center[1]) - brow_r_y)) * 0.5 / eye_dist

        # Perpendicular inner-lip height & mouth form (width + corner lift)
        mouth_w = max(float(np.linalg.norm(pts[54] - pts[48])), 12.0)
        top_inner = float(np.dot(pts[60:63].mean(axis=0), down_u))
        bot_inner = float(np.dot(pts[63:66].mean(axis=0), down_u))
        inner_h = max(0.0, bot_inner - top_inner)
        mouth_ratio = inner_h / mouth_w
        mouth_w_ratio = mouth_w / eye_dist
        mouth_corner_y = float(np.dot((pts[48] + pts[54]) * 0.5, down_u))
        mouth_center_y = float(np.dot((pts[61] + pts[64]) * 0.5, down_u))
        mouth_lift = (mouth_center_y - mouth_corner_y) / mouth_w

        # Auto-calibrate neutral baseline (including closed-mouth MAR, mouth width/lift, horizontal center)
        if self._calibrate_frames > 0:
            self._calib_samples.append((raw_yaw, raw_pitch, raw_roll, ear_l, ear_r, raw_brow, mouth_ratio, raw_cx, mouth_w_ratio, mouth_lift))
            self._calibrate_frames -= 1
            if self._calibrate_frames == 0 and self._calib_samples:
                arr = np.median(np.array(self._calib_samples), axis=0)
                self._baseline["yaw"] = float(arr[0])
                self._baseline["pitch"] = float(arr[1])
                self._baseline["roll"] = float(arr[2])
                self._baseline["ear_l"] = max(float(arr[3]), 0.22)
                self._baseline["ear_r"] = max(float(arr[4]), 0.22)
                self._baseline["brow"] = float(arr[5])
                self._baseline["mar"] = clamp(float(arr[6]), 0.0, 0.14)
                self._baseline["cx"] = clamp(float(arr[7]), 0.2, 0.8)
                self._baseline["mouth_w"] = clamp(float(arr[8]), 0.35, 0.95)
                self._baseline["mouth_lift"] = clamp(float(arr[9]), -0.25, 0.25)

        b = self._baseline
        angle_x = clamp((raw_yaw - b["yaw"]) / 20.0, -1.0, 1.0)
        angle_y = clamp((raw_pitch - b["pitch"]) / 18.0, -1.0, 1.0)
        angle_z = clamp(-(raw_roll - b["roll"]) / 18.0, -1.0, 1.0)
        head_x = clamp((raw_cx - b["cx"]) / 0.14, -1.0, 1.0)
        body_angle_x = clamp(angle_x * 0.45 + head_x * 0.65, -1.0, 1.0)

        # Mild far-eye foreshortening compensation + responsive blink threshold
        pitch_down = max(0.0, -angle_y)
        ear_l_comp = ear_l * (1.0 + 0.08 * pitch_down + 0.12 * max(0.0, -angle_x))
        ear_r_comp = ear_r * (1.0 + 0.08 * pitch_down + 0.12 * max(0.0, angle_x))

        closed_l = b["ear_l"] * self._blink_sensitivity
        closed_r = b["ear_r"] * self._blink_sensitivity
        eye_r_open = clamp((ear_l_comp - closed_l) / max(b["ear_l"] * 0.94 - closed_l, 0.032), 0.0, 1.0)
        eye_l_open = clamp((ear_r_comp - closed_r) / max(b["ear_r"] * 0.94 - closed_r, 0.032), 0.0, 1.0)

        if eye_r_open > 0.88:
            eye_r_open = 1.0
        elif eye_r_open < 0.14:
            eye_r_open = 0.0
        if eye_l_open > 0.88:
            eye_l_open = 1.0
        elif eye_l_open < 0.14:
            eye_l_open = 0.0

        if self._sync_blink:
            if angle_x > 0.28:
                synced = eye_r_open
            elif angle_x < -0.28:
                synced = eye_l_open
            else:
                synced = (eye_l_open + eye_r_open) * 0.5
            eye_l_open = synced
            eye_r_open = synced

        # Closed-mouth deadzone + hard zero snap + mouth form (-1 round O/U .. +1 wide/smile I/E)
        mouth_open = clamp((mouth_ratio - (b["mar"] + self._mouth_deadzone)) / 0.24, 0.0, 1.0)
        if mouth_open < 0.06:
            mouth_open = 0.0
        mouth_form = clamp(
            (mouth_w_ratio - b["mouth_w"]) * 3.8 + (mouth_lift - b["mouth_lift"]) * 4.5,
            -1.0,
            1.0,
        )

        brow_y = clamp((raw_brow - b["brow"]) * 7.5, -0.6, 1.0)

        return (
            {
                "angleX": angle_x,
                "angleY": angle_y,
                "angleZ": angle_z,
                "headX": head_x,
                "eyeLOpen": eye_l_open,
                "eyeROpen": eye_r_open,
                "eyeBallX": clamp(angle_x * 0.7, -1.0, 1.0),
                "eyeBallY": clamp(-angle_y * 0.6, -1.0, 1.0),
                "browY": brow_y,
                "mouthOpen": mouth_open,
                "mouthForm": mouth_form,
                "bodyAngleX": body_angle_x,
            },
            mouth_ratio,
        )

    def _loop(self) -> None:
        smooth_box: Optional[List[float]] = None
        last_face_ts = time.perf_counter()
        last_ts = time.perf_counter()

        while True:
            with self._lock:
                if not self._running or self._cap is None:
                    break
                cap = self._cap

            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.02)
                continue

            # Mirror horizontally for natural VTuber experience
            frame = cv2.flip(frame, 1)
            fh, fw = frame.shape[:2]
            now_ts = time.perf_counter()

            try:
                self._detector.setInputSize((fw, fh))
                _, faces = self._detector.detect(frame)
            except Exception as e:
                with self._lock:
                    self.error = f"人脸检测异常: {e}"
                time.sleep(0.05)
                continue

            crop_box = None
            if faces is not None and len(faces) > 0:
                best = max(faces, key=lambda f: float(f[2] * f[3]))
                fx, fy, w_box, h_box = float(best[0]), float(best[1]), float(best[2]), float(best[3])
                cx = fx + w_box * 0.5
                cy = fy + h_box * 0.52
                half = max(w_box, h_box) * 0.68
                nx1 = max(0.0, cx - half)
                ny1 = max(0.0, cy - half)
                nx2 = min(float(fw), cx + half)
                ny2 = min(float(fh), cy + half)
                if nx2 - nx1 > 32 and ny2 - ny1 > 32:
                    last_face_ts = now_ts
                    new_box = [nx1, ny1, nx2, ny2]
                    if smooth_box is None:
                        smooth_box = new_box
                    else:
                        max_diff = max(abs(new_box[i] - smooth_box[i]) for i in range(4))
                        if max_diff >= 4.0:
                            alpha = 0.22
                            smooth_box = [smooth_box[i] * (1.0 - alpha) + new_box[i] * alpha for i in range(4)]
                    crop_box = (
                        int(round(smooth_box[0])),
                        int(round(smooth_box[1])),
                        int(round(smooth_box[2])),
                        int(round(smooth_box[3])),
                    )
            else:
                if now_ts - last_face_ts > 1.0:
                    smooth_box = None
                    self._pnp_rvec = None
                    self._pnp_tvec = None
                    self._last_raw_euler = None
                    self._pnp_spike_count = 0
                elif smooth_box is not None:
                    crop_box = (
                        int(round(smooth_box[0])),
                        int(round(smooth_box[1])),
                        int(round(smooth_box[2])),
                        int(round(smooth_box[3])),
                    )

            pts = None
            mar_val = 0.0
            avg_conf = 0.0
            if crop_box is not None and crop_box[2] - crop_box[0] > 32 and crop_box[3] - crop_box[1] > 32:
                try:
                    x1, y1, x2, y2 = crop_box
                    crop_rgb = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2RGB)
                    inp_img = cv2.resize(crop_rgb, (224, 224), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
                    inp_img = (inp_img - IMAGENET_MEAN) / IMAGENET_STD
                    inp_tensor = np.transpose(inp_img, (2, 0, 1))[None, ...]
                    out = self._lm_sess.run(None, {self._lm_input_name: inp_tensor})[0][0]
                    pts, avg_conf = self._decode_landmarks(out, crop_box)
                except Exception as exc:
                    print(f"[LocalCameraTracker] landmark error: {exc}", file=sys.stderr)
                    pts, avg_conf = None, 0.0

                if pts is not None and avg_conf >= 0.48:
                    new_pose, mar_val = self._compute_pose(pts, (fh, fw))

                    # Per-frame spike clamp + One-Euro adaptive filtering
                    for k, v in new_pose.items():
                        if k in ("eyeLOpen", "eyeROpen"):
                            filtered = self._filters[k].filter(v, now_ts)
                            if v <= 0.01:
                                filtered = 0.0
                            elif v >= 0.99:
                                filtered = 1.0
                            self._smooth_pose[k] = clamp(filtered, 0.0, 1.0)
                        else:
                            max_step = 0.35 if k == "mouthOpen" else 0.28
                            prev_v = self._smooth_pose.get(k, 0.0)
                            clamped_v = clamp(v, prev_v - max_step, prev_v + max_step)
                            self._smooth_pose[k] = self._filters[k].filter(clamped_v, now_ts)

                    if self._smooth_pose["mouthOpen"] < 0.04:
                        self._smooth_pose["mouthOpen"] = 0.0

                    with self._lock:
                        if self._mic_mouth_override is not None and (time.time() - self._mic_mouth_ts) > 1.0:
                            self._mic_mouth_override = None
                            self._mic_mouth_form_override = None
                        if self._mic_mouth_override is not None and self._mic_mouth_override > 0.02:
                            self._smooth_pose["mouthOpen"] = max(self._smooth_pose["mouthOpen"], self._mic_mouth_override)
                            if self._mic_mouth_form_override is not None:
                                self._smooth_pose["mouthForm"] = self._mic_mouth_form_override
                        self.face_detected = True

                    with STATE_LOCK:
                        SHARED_STATE["pose"].update({k: round(v, 4) for k, v in self._smooth_pose.items()})
                        SHARED_STATE["driving"] = "camera"
                        snap = _pose_broadcast_bytes()
                    broadcast_state(snap, overlay_relevant=False)
            else:
                with self._lock:
                    self.face_detected = False

            # Render compact 320x240 annotated preview JPEG
            prev = cv2.resize(frame, (320, 240))
            if pts is not None:
                sx, sy = 320.0 / fw, 240.0 / fh
                for idx in list(range(17, 27)) + [30] + list(range(36, 48)) + list(range(48, 60)):
                    px = int(round(pts[idx, 0] * sx))
                    py = int(round(pts[idx, 1] * sy))
                    cv2.circle(prev, (px, py), 1, (80, 240, 255), -1)
                for idx in range(60, 66):
                    px = int(round(pts[idx, 0] * sx))
                    py = int(round(pts[idx, 1] * sy))
                    cv2.circle(prev, (px, py), 1, (80, 255, 130), -1)
                ax = self._smooth_pose["angleX"]
                hx = self._smooth_pose.get("headX", 0.0)
                m_out = self._smooth_pose["mouthOpen"]
                eye_out = self._smooth_pose["eyeROpen"]
                cv2.putText(
                    prev,
                    f"X:{ax:+.2f} S:{hx:+.2f} E:{eye_out:.2f} M:{m_out:.2f}",
                    (8, 228),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.40,
                    (120, 255, 150) if avg_conf >= 0.48 else (80, 140, 255),
                    1,
                )
            else:
                cv2.putText(prev, "No face detected", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (100, 140, 255), 1)

            ok_jpg, jpg = cv2.imencode(".jpg", prev, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
            now = time.perf_counter()
            dt = max(now - last_ts, 1e-4)
            last_ts = now
            with self._lock:
                self.fps = self.fps * 0.85 + (1.0 / dt) * 0.15
                if ok_jpg:
                    self._latest_jpeg = jpg.tobytes()

            time.sleep(0.01)


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class GlobalMouseTracker:
    """Global Windows desktop cursor tracker so avatar follows the mouse even while gaming/working in other apps."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._sensitivity = 1.0
        self._mic_mouth_override: Optional[float] = None
        self._mic_mouth_form_override: Optional[float] = None
        self._mic_mouth_ts: float = 0.0
        self._filters: Dict[str, OneEuroFilter] = {
            k: OneEuroFilter(1.4, 0.05)
            for k in ("angleX", "angleY", "angleZ", "headX", "eyeBallX", "eyeBallY", "browY", "bodyAngleX")
        }

    def set_sensitivity(self, val: Optional[float]) -> float:
        with self._lock:
            if val is not None:
                self._sensitivity = clamp(float(val), 0.3, 1.8)
            return self._sensitivity

    def set_mic_mouth(self, val: Optional[float], form_val: Optional[float] = None) -> None:
        with self._lock:
            self._mic_mouth_override = val
            self._mic_mouth_form_override = form_val if val is not None else None
            self._mic_mouth_ts = time.time() if val is not None else 0.0

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "running": self._running,
                "sensitivity": round(self._sensitivity, 2),
            }

    def start(self) -> Dict[str, Any]:
        if CAM_TRACKER.status()["running"]:
            CAM_TRACKER.stop()

        with self._lock:
            if self._running and self._thread is not None and self._thread.is_alive():
                return {"ok": True, "already_running": True, "sensitivity": round(self._sensitivity, 2)}
            self._running = True
            for f in self._filters.values():
                f.reset()

            with STATE_LOCK:
                SHARED_STATE["driving"] = "mouse"
                snap = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
            broadcast_state(snap)

            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            return {"ok": True, "sensitivity": round(self._sensitivity, 2)}

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            was_running = self._running
            self._running = False
            t = self._thread
        if t and t.is_alive():
            t.join(timeout=1.5)
        with STATE_LOCK:
            if SHARED_STATE["driving"] == "mouse":
                SHARED_STATE["driving"] = "idle"
            snap = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
        broadcast_state(snap)
        return {"ok": True, "was_running": was_running}

    def _loop(self) -> None:
        pt = _POINT()
        user32 = ctypes.windll.user32
        next_blink = time.perf_counter() + random.uniform(2.4, 5.2)
        blink_start = -1.0

        err_logged = False
        while True:
            try:
                with self._lock:
                    if not self._running:
                        break
                    sens = self._sensitivity
                    if self._mic_mouth_override is not None and (time.time() - self._mic_mouth_ts) > 1.0:
                        self._mic_mouth_override = None
                        self._mic_mouth_form_override = None
                    mic_mouth = self._mic_mouth_override
                    mic_form = self._mic_mouth_form_override

                now = time.perf_counter()
                sw = max(int(user32.GetSystemMetrics(0)), 1920)
                sh = max(int(user32.GetSystemMetrics(1)), 1080)
                if user32.GetCursorPos(ctypes.byref(pt)):
                    mx = clamp((float(pt.x) / sw) * 2.0 - 1.0, -1.0, 1.0) * sens
                    my = clamp((float(pt.y) / sh) * 2.0 - 1.0, -1.0, 1.0) * sens
                else:
                    mx, my = 0.0, 0.0

                mx = clamp(mx, -1.0, 1.0)
                my = clamp(my, -1.0, 1.0)

                breath_yaw = math.sin(now * 0.85) * 0.06
                breath_pitch = math.sin(now * 1.15) * 0.05

                raw_pose = {
                    "angleX": clamp(mx * 0.72 + breath_yaw, -1.0, 1.0),
                    "angleY": clamp(-my * 0.55 + breath_pitch, -1.0, 1.0),
                    "angleZ": clamp(mx * 0.24 + math.sin(now * 0.7) * 0.05, -1.0, 1.0),
                    "headX": clamp(mx * 0.55, -1.0, 1.0),
                    "bodyAngleX": clamp(mx * 0.42 + breath_yaw * 0.8, -1.0, 1.0),
                    "eyeBallX": clamp(mx * 0.95, -1.0, 1.0),
                    "eyeBallY": clamp(my * 0.85, -1.0, 1.0),
                    "browY": clamp(-my * 0.18 + math.sin(now * 1.3) * 0.06, -0.5, 0.8),
                }

                if blink_start < 0.0 and now >= next_blink:
                    blink_start = now
                eye_open = 1.0
                if blink_start >= 0.0:
                    u = (now - blink_start) / 0.16
                    if u >= 1.0:
                        blink_start = -1.0
                        next_blink = now + random.uniform(2.4, 5.2)
                    else:
                        eye_open = (1.0 - u / 0.45) if u < 0.45 else ((u - 0.45) / 0.55)
                        eye_open = clamp(eye_open, 0.0, 1.0)

                pose_out = {k: round(self._filters[k].filter(v, now), 4) for k, v in raw_pose.items()}
                pose_out["eyeLOpen"] = round(eye_open, 3)
                pose_out["eyeROpen"] = round(eye_open, 3)
                pose_out["mouthOpen"] = round(clamp(mic_mouth, 0.0, 1.0), 3) if mic_mouth is not None else 0.0
                pose_out["mouthForm"] = round(clamp(mic_form, -1.0, 1.0), 3) if mic_form is not None else 0.15

                with STATE_LOCK:
                    SHARED_STATE["pose"].update(pose_out)
                    SHARED_STATE["driving"] = "mouse"
                    snap = _pose_broadcast_bytes()
                broadcast_state(snap, overlay_relevant=False)
                err_logged = False
            except Exception as exc:
                if not err_logged:
                    print(f"[GlobalMouseTracker] loop error: {exc}", file=sys.stderr)
                    err_logged = True

            time.sleep(0.033)


CAM_TRACKER = LocalCameraTracker()
MOUSE_TRACKER = GlobalMouseTracker()


class SevenHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 15

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_bytes(self, code: int, content_type: str, data: bytes, cache: str = "no-store") -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, code: int, obj: Any) -> None:
        self._send_bytes(code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path == "/favicon.ico":
            ico_path = OVERLAY_ASSETS_DIR / "favicon.ico"
            if ico_path.exists():
                self._send_bytes(200, "image/x-icon", ico_path.read_bytes(), cache="public, max-age=86400")
            else:
                self._send_bytes(204, "image/x-icon", b"", cache="public, max-age=86400")
            return

        if path == "/api/parts_meta":
            try:
                meta = _ensure_trimmed_parts()
                self._send_json(200, {"ok": True, "parts": meta})
            except Exception as e:
                self._send_json(500, {"ok": False, "error": str(e)})
            return

        if path == "/api/state":
            with STATE_LOCK:
                body = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
            self._send_bytes(200, "application/json; charset=utf-8", body)
            return

        if path == "/api/scenes":
            with STATE_LOCK:
                body = json.dumps(SHARED_STATE["scenesConfig"], ensure_ascii=False).encode("utf-8")
            self._send_bytes(200, "application/json; charset=utf-8", body)
            return

        if path == "/api/cam/devices":
            self._send_json(200, {"ok": True, "devices": list_cameras()})
            return

        if path == "/api/cam/status":
            self._send_json(200, CAM_TRACKER.status())
            return

        if path == "/api/mouse/status":
            self._send_json(200, MOUSE_TRACKER.status())
            return

        if path == "/api/bili_avatar":
            qs = urllib.parse.parse_qs(parsed.query)
            target_url = (qs.get("url") or [""])[0]
            hit = _fetch_bili_avatar_cached(target_url)
            if hit is None:
                self.send_response(404)
                self.end_headers()
                return
            data_bytes, ctype = hit
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "public, max-age=86400")
            self.send_header("Content-Length", str(len(data_bytes)))
            self.end_headers()
            self.wfile.write(data_bytes)
            return

        if path == "/api/danmaku/qr/poll":
            qs = urllib.parse.parse_qs(parsed.query)
            qr_key = (qs.get("key") or [""])[0].strip()
            req_room = (qs.get("roomId") or [""])[0].strip()
            try:
                res = bili_qr_poll(qr_key)
            except Exception as e:
                self._send_json(500, {"ok": False, "error": f"轮询扫码状态失败: {e}"})
                return

            if not res.get("ok"):
                self._send_json(400, {"ok": False, "error": res.get("error") or "轮询失败"})
                return

            if res.get("status") == "success":
                cookie = str(res.get("cookie") or "").strip()
                uname = str(res.get("uname") or "").strip()
                _save_bili_auth(cookie, uname)

                cur_st = BILI_CLIENT.status()
                with STATE_LOCK:
                    saved_room = str((SHARED_STATE["scenesConfig"].get("danmaku") or {}).get("roomId") or "").strip()
                room_id = req_room or str(cur_st.get("roomId") or "").strip() or saved_room
                reconnected_room = ""
                if room_id.isdigit() and int(room_id) > 0:
                    conn_res = BILI_CLIENT.connect(room_id, cookie)
                    if conn_res.get("ok"):
                        reconnected_room = room_id
                        with STATE_LOCK:
                            cfg = SHARED_STATE["scenesConfig"]
                            dm_cfg = cfg.setdefault("danmaku", {"roomId": "", "enabled": True, "showEnter": True, "fontSize": 13})
                            if dm_cfg.get("roomId") != room_id:
                                dm_cfg["roomId"] = room_id
                                save_scenes_config(cfg)
                _on_bili_status(BILI_CLIENT.status())
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "status": "success",
                        "code": 0,
                        "uname": uname,
                        "reconnectedRoom": reconnected_room,
                    },
                )
                return

            self._send_json(
                200,
                {
                    "ok": True,
                    "status": res.get("status", "waiting"),
                    "code": res.get("code", 86101),
                    "message": res.get("message", ""),
                },
            )
            return

        if path == "/api/danmaku/status":
            st = BILI_CLIENT.status()
            saved = _load_saved_bili_auth()
            with STATE_LOCK:
                dm_cfg = dict(SHARED_STATE["scenesConfig"].get("danmaku") or {})
            st.update(dm_cfg)
            st["hasSavedAuth"] = bool(saved.get("cookie"))
            st["savedUser"] = saved.get("uname") or ""
            self._send_json(200, st)
            return

        if path == "/api/music":
            self._send_json(200, MEDIA_MONITOR.get_current())
            return

        if path == "/api/audio/spectrum":
            self._send_json(200, AUDIO_SPECTRUM.get_current())
            return

        if path == "/api/tts/status":
            self._send_json(200, TTS_ANNOUNCER.get_config())
            return

        if path == "/api/studio/status":
            self._send_json(200, STUDIO_AI.get_status())
            return

        if path == "/api/gsv/status":
            self._send_json(200, GSV_MANAGER.status())
            return

        if path == "/api/studio/audio":
            qs = urllib.parse.parse_qs(parsed.query)
            aid = (qs.get("id") or [""])[0].strip()
            hit = STUDIO_AI.get_audio(aid)
            if hit is None:
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            data_bytes, ctype = hit
            self._send_bytes(200, ctype, data_bytes, cache="no-store")
            return

        if path == "/api/knowledge":
            self._send_json(200, {"ok": True, **STUDIO_AI.get_kb()})
            return

        if path == "/api/tts/audio":
            qs = urllib.parse.parse_qs(parsed.query)
            aid = (qs.get("id") or [""])[0].strip()
            hit = TTS_ANNOUNCER.get_audio(aid)
            if hit is None:
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            data_bytes, ctype = hit
            self._send_bytes(200, ctype, data_bytes, cache="no-store")
            return

        if path == "/api/proxy/status":
            self._send_json(
                200,
                {
                    "ok": True,
                    "enabled": False,
                    "implemented": False,
                    "mode": "reserved",
                    "ttsEngine": "none",
                    "note": "已预留无面捕 AI 弹幕代理与语音播报接口位（待选定语音模型后启用）",
                },
            )
            return

        if path == "/api/cam/stream":
            try:
                self.connection.settimeout(None)
            except Exception:
                pass
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            try:
                while CAM_TRACKER.status()["running"]:
                    jpg = CAM_TRACKER.get_latest_jpeg()
                    if jpg is not None:
                        hdr = (
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            + f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii")
                        )
                        self.wfile.write(hdr + jpg + b"\r\n")
                        self.wfile.flush()
                    time.sleep(0.04)
            except Exception:
                pass
            return

        if path == "/api/events":
            try:
                self.connection.settimeout(12.0)
            except Exception:
                pass
            qs = urllib.parse.parse_qs(parsed.query)
            channel = (qs.get("channel") or ["all"])[0]
            if channel not in ("all", "overlay", "obs_avatar", "dock"):
                channel = "all"

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            q: queue.Queue = queue.Queue(maxsize=128)
            client_entry = (q, channel)
            with SSE_LOCK:
                SSE_CLIENTS.append(client_entry)

            try:
                with STATE_LOCK:
                    init_bytes = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
                self.wfile.write(b"data: " + init_bytes + b"\n\n")
                with DANMAKU_LOCK:
                    hist_bytes = json.dumps(list(DANMAKU_HISTORY), ensure_ascii=False).encode("utf-8")
                self.wfile.write(b"event: danmaku_history\ndata: " + hist_bytes + b"\n\n")
                music_bytes = json.dumps(MEDIA_MONITOR.get_current(), ensure_ascii=False).encode("utf-8")
                self.wfile.write(b"event: music\ndata: " + music_bytes + b"\n\n")
                self.wfile.flush()

                last_ping = time.monotonic()
                while True:
                    try:
                        msg = q.get(timeout=5.0)
                        if msg is None:
                            break
                        self.wfile.write(msg)
                        self.wfile.flush()
                        now_m = time.monotonic()
                        if now_m - last_ping >= 15.0:
                            last_ping = now_m
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                    except queue.Empty:
                        now_m = time.monotonic()
                        if now_m - last_ping >= 15.0:
                            last_ping = now_m
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
            except Exception:
                pass
            finally:
                self.close_connection = True
                with SSE_LOCK:
                    if client_entry in SSE_CLIENTS:
                        SSE_CLIENTS.remove(client_entry)
            return

        if path.startswith("/overlay_assets/"):
            rel = path[len("/overlay_assets/"):].lstrip("/")
            if not rel or "\\" in rel or ".." in rel or rel.startswith("/"):
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            target = (OVERLAY_ASSETS_DIR / rel).resolve()
            if OVERLAY_ASSETS_DIR.resolve() not in target.parents or not target.is_file():
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            ctype = "image/jpeg" if target.suffix.lower() in (".jpg", ".jpeg") else ("image/webp" if target.suffix.lower() == ".webp" else "image/png")
            self._send_bytes(200, ctype, target.read_bytes(), cache="public, max-age=3600")
            return

        if path.startswith("/user_uploads/"):
            rel = path[len("/user_uploads/"):].lstrip("/")
            if not rel or "/" in rel or "\\" in rel or ".." in rel:
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            target = (USER_UPLOADS_DIR / rel).resolve()
            if USER_UPLOADS_DIR.resolve() not in target.parents or not target.is_file():
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            self._send_bytes(200, ctype or "application/octet-stream", target.read_bytes(), cache="public, max-age=3600")
            return

        if path.startswith("/parts_trimmed/"):
            rel = path[len("/parts_trimmed/"):].lstrip("/")
            if not rel or "/" in rel or "\\" in rel or ".." in rel:
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            try:
                _ensure_trimmed_parts()
            except Exception:
                pass
            target = (PARTS_TRIM_CACHE_DIR / rel).resolve()
            if PARTS_TRIM_CACHE_DIR.resolve() not in target.parents or not target.is_file():
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            self._send_bytes(200, "image/png", target.read_bytes(), cache="no-store, no-cache, must-revalidate")
            return

        if path.startswith("/parts/"):
            rel = path[len("/parts/"):].lstrip("/")
            if not rel or "/" in rel or "\\" in rel or ".." in rel:
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            target = (PARTS_DIR / rel).resolve()
            if PARTS_DIR.resolve() not in target.parents or not target.is_file():
                self._send_bytes(404, "text/plain", b"Not Found")
                return
            self._send_bytes(200, "image/png", target.read_bytes(), cache="no-store, no-cache, must-revalidate")
            return

        if path in ("/", "/index.html"):
            target = APP_DIR / "index.html"
            self._send_bytes(200, "text/html; charset=utf-8", target.read_bytes(), cache="no-store, no-cache, must-revalidate")
            return

        if path in ("/overlay", "/overlay.html"):
            target = APP_DIR / "overlay.html"
            if target.is_file():
                self._send_bytes(200, "text/html; charset=utf-8", target.read_bytes(), cache="no-store, no-cache, must-revalidate")
                return

        if path in ("/music_preview", "/music_preview.html"):
            target = APP_DIR / "music_preview.html"
            if target.is_file():
                self._send_bytes(200, "text/html; charset=utf-8", target.read_bytes(), cache="no-store, no-cache, must-revalidate")
                return

        if path in ("/engine.js", "/style.css", "/overlay.js", "/overlay.css"):
            target = APP_DIR / path.lstrip("/")
            if target.is_file():
                ctype, _ = mimetypes.guess_type(str(target))
                if path.endswith(".js"):
                    ctype = "application/javascript; charset=utf-8"
                elif path.endswith(".css"):
                    ctype = "text/css; charset=utf-8"
                self._send_bytes(200, ctype or "application/octet-stream", target.read_bytes(), cache="no-store, no-cache, must-revalidate")
                return

        self._send_bytes(404, "text/plain", b"Not Found")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/debug/log":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            if isinstance(body, dict):
                _append_debug_log(
                    event=str(body.get("event") or "client_event"),
                    detail=body.get("detail"),
                    source=str(body.get("source") or "web"),
                )
            self._send_json(200, {"ok": True})
            return

        if path == "/api/cam/start":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = CAM_TRACKER.start(body.get("source", 0))
            self._send_json(200 if res.get("ok") else 500, res)
            return

        if path == "/api/cam/stop":
            res = CAM_TRACKER.stop()
            self._send_json(200, res)
            return

        if path == "/api/cam/calibrate":
            res = CAM_TRACKER.calibrate()
            self._send_json(200, res)
            return

        if path == "/api/mouse/start":
            res = MOUSE_TRACKER.start()
            self._send_json(200 if res.get("ok") else 500, res)
            return

        if path == "/api/mouse/stop":
            res = MOUSE_TRACKER.stop()
            self._send_json(200, res)
            return

        if path == "/api/cam/config":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                cfg = json.loads(raw.decode("utf-8"))
            except Exception:
                cfg = {}
            res = CAM_TRACKER.set_config(
                mouth_deadzone=cfg.get("mouthDeadzone"),
                sync_blink=cfg.get("syncBlink"),
                blink_sensitivity=cfg.get("blinkSensitivity"),
            )
            sens = MOUSE_TRACKER.set_sensitivity(cfg.get("mouseSensitivity"))
            res["mouseSensitivity"] = round(sens, 2)
            self._send_json(200, res)
            return

        if path == "/api/scenes":
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2 * 1024 * 1024:
                self._send_json(400, {"ok": False, "error": "Invalid payload size"})
                return
            raw = self.rfile.read(length)
            try:
                incoming = json.loads(raw.decode("utf-8"))
            except Exception:
                self._send_json(400, {"ok": False, "error": "Invalid JSON"})
                return

            with STATE_LOCK:
                cfg = SHARED_STATE["scenesConfig"]
                if incoming.get("reset") is True:
                    scene_id = incoming.get("sceneId")
                    defaults = default_scenes_config()
                    if isinstance(scene_id, str) and scene_id in defaults["scenes"]:
                        cfg["scenes"][scene_id] = defaults["scenes"][scene_id]
                    else:
                        self._send_json(400, {"ok": False, "error": "拒绝整库重置：请指定有效的单个 sceneId"})
                        return
                else:
                    if isinstance(incoming.get("scenes"), dict) and incoming["scenes"]:
                        cfg["scenes"] = incoming["scenes"]
                    if isinstance(incoming.get("sceneId"), str) and isinstance(incoming.get("sceneData"), dict):
                        cfg["scenes"][incoming["sceneId"]] = incoming["sceneData"]
                    if isinstance(incoming.get("activeScene"), str) and incoming["activeScene"] in cfg["scenes"]:
                        cfg["activeScene"] = incoming["activeScene"]

                global SCENES_VERSION
                SCENES_VERSION += 1
                SHARED_STATE["scenesConfig"] = cfg
                SHARED_STATE["scenesVersion"] = SCENES_VERSION
                save_scenes_config(cfg)
                snapshot = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")

            broadcast_state(snapshot, overlay_relevant=True)
            self._send_json(200, {"ok": True, "scenesConfig": cfg, "scenesVersion": SCENES_VERSION})
            return

        if path == "/api/upload":
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 20 * 1024 * 1024:
                self._send_json(400, {"ok": False, "error": "文件过大或无效（最大支持 15MB 图片）"})
                return
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
                filename = str(body.get("filename", "image.png"))
                data_url = str(body.get("dataUrl", ""))
                if "," not in data_url:
                    raise ValueError("Invalid dataUrl")
                header, b64 = data_url.split(",", 1)
                img_bytes = base64.b64decode(b64)
            except Exception as e:
                self._send_json(400, {"ok": False, "error": f"解析图片失败: {e}"})
                return

            ext = Path(filename).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                if "jpeg" in header or "jpg" in header:
                    ext = ".jpg"
                elif "webp" in header:
                    ext = ".webp"
                elif "gif" in header:
                    ext = ".gif"
                else:
                    ext = ".png"

            stem = re.sub(r"[^A-Za-z0-9_\-\u4e00-\u9fff]+", "_", Path(filename).stem).strip("_") or "img"
            saved_name = f"{int(time.time() * 1000)}_{stem[:32]}{ext}"
            USER_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            (USER_UPLOADS_DIR / saved_name).write_bytes(img_bytes)
            self._send_json(200, {"ok": True, "url": f"/user_uploads/{saved_name}"})
            return

        if path == "/api/danmaku/qr/start":
            try:
                res = bili_qr_generate()
            except Exception as e:
                self._send_json(500, {"ok": False, "error": f"生成登录二维码失败: {e}"})
                return
            self._send_json(200 if res.get("ok") else 500, res)
            return

        if path == "/api/danmaku/connect":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 16384 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            room_id = str(body.get("roomId", "")).strip()
            cookie = str(body.get("cookie", "")).strip()
            remember = body.get("remember", True)
            if cookie:
                if remember:
                    _save_bili_auth(cookie)
            else:
                saved = _load_saved_bili_auth()
                cookie = saved.get("cookie", "")
            res = BILI_CLIENT.connect(room_id, cookie)
            if res.get("ok"):
                with STATE_LOCK:
                    cfg = SHARED_STATE["scenesConfig"]
                    dm_cfg = cfg.setdefault("danmaku", {"roomId": "", "enabled": True, "showEnter": True, "fontSize": 13})
                    dm_cfg["roomId"] = room_id
                    save_scenes_config(cfg)
                    snapshot = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
                broadcast_state(snapshot)
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/danmaku/auth/clear":
            _clear_bili_auth()
            _on_bili_status(BILI_CLIENT.status())
            self._send_json(200, {"ok": True})
            return

        if path == "/api/danmaku/disconnect":
            res = BILI_CLIENT.disconnect()
            self._send_json(200, res)
            return

        if path == "/api/danmaku/config":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            with STATE_LOCK:
                cfg = SHARED_STATE["scenesConfig"]
                dm_cfg = cfg.setdefault("danmaku", {"roomId": "", "enabled": True, "showEnter": True, "fontSize": 13})
                if "enabled" in body:
                    dm_cfg["enabled"] = bool(body["enabled"])
                if "showEnter" in body:
                    dm_cfg["showEnter"] = bool(body["showEnter"])
                if "fontSize" in body:
                    dm_cfg["fontSize"] = int(clamp(float(body["fontSize"]), 11, 20))
                save_scenes_config(cfg)
                snapshot = json.dumps(SHARED_STATE, ensure_ascii=False).encode("utf-8")
            broadcast_state(snapshot)
            self._send_json(200, {"ok": True, "danmaku": dm_cfg})
            return

        if path == "/api/danmaku/test":
            global _test_dm_idx
            sample = dict(TEST_DANMAKU_SAMPLES[_test_dm_idx % len(TEST_DANMAKU_SAMPLES)])
            _test_dm_idx += 1
            sample["id"] = f"test_{int(time.time() * 1000)}_{_test_dm_idx}"
            sample["ts"] = int(time.time() * 1000)
            sample["time"] = time.strftime("%H:%M:%S")
            push_danmaku_item(sample)
            self._send_json(200, {"ok": True, "item": sample})
            return

        if path == "/api/studio/mode":
            global _LAST_CAM_SOURCE
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            if isinstance(body, dict) and "camSource" in body and body["camSource"] is not None:
                _LAST_CAM_SOURCE = body["camSource"]
            res = STUDIO_AI.set_mode(str((body or {}).get("mode") or ""))
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/studio/config":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 65536 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            st = STUDIO_AI.update_config(body if isinstance(body, dict) else {})
            with STATE_LOCK:
                cfg = SHARED_STATE["scenesConfig"]
                cfg["studio"] = STUDIO_AI.get_config_for_persist()
                save_scenes_config(cfg)
            self._send_json(200, {"ok": True, "status": st})
            return

        if path == "/api/studio/speak":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = STUDIO_AI.speak_as_host(str((body or {}).get("text") or ""), source="dock")
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/studio/test_ai":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = STUDIO_AI.test_ai_reply(str((body or {}).get("text") or ""))
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/studio/clear":
            STUDIO_AI.clear_queues()
            _set_ai_emotion("default", 0.0)
            broadcast_sse_frame(b"event: avatar_speech_clear\ndata: {}\n\n", overlay_relevant=True)
            self._send_json(200, {"ok": True})
            return

        if path == "/api/studio/speech_done":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            hold_sec = float((body or {}).get("holdSec") or STUDIO_AI.get_status().get("bubbleHoldSec") or 2.5)
            payload = json.dumps({"holdSec": hold_sec}, ensure_ascii=False).encode("utf-8")
            broadcast_sse_frame(b"event: avatar_speech_done\ndata: " + payload + b"\n\n", overlay_relevant=True)
            self._send_json(200, {"ok": True})
            return

        if path == "/api/gsv/restart":
            res = GSV_MANAGER.restart_async()
            self._send_json(200, res)
            return

        if path == "/api/knowledge/faq":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 16384 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = STUDIO_AI.upsert_faq(body if isinstance(body, dict) else {})
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/knowledge/faq/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = STUDIO_AI.delete_faq(str((body or {}).get("id") or ""))
            self._send_json(200, res)
            return

        if path == "/api/knowledge/doc":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 512 * 1024 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = STUDIO_AI.add_doc(str((body or {}).get("name") or ""), str((body or {}).get("content") or ""))
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/knowledge/doc/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            res = STUDIO_AI.delete_doc(str((body or {}).get("id") or ""))
            self._send_json(200, res)
            return

        if path == "/api/proxy/llm/models":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            b = body if isinstance(body, dict) else {}
            res = STUDIO_AI.fetch_llm_models(
                provider=b.get("aiProvider") or b.get("provider"),
                base_url=b.get("aiBaseUrl") if "aiBaseUrl" in b else b.get("baseUrl"),
                api_key=b.get("apiKey"),
            )
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/proxy/llm/test":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            b = body if isinstance(body, dict) else {}
            res = STUDIO_AI.test_llm_connection(
                provider=b.get("aiProvider") or b.get("provider"),
                base_url=b.get("aiBaseUrl") if "aiBaseUrl" in b else b.get("baseUrl"),
                model=b.get("aiModel") or b.get("model"),
                api_key=b.get("apiKey"),
            )
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/tts/voices":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            b = body if isinstance(body, dict) else {}
            channel = str(b.get("channel") or "audience").lower()
            engine = str(b.get("engine") or ("edge" if channel == "audience" else STUDIO_AI.get_status().get("avatarEngine", "edge")))
            api_url = str(b.get("apiUrl") or "")
            api_key = str(b.get("apiKey") or "").strip()
            if not api_key:
                if channel == "avatar":
                    api_key = STUDIO_AI.get_secret_key("avatarTtsApiKey") or STUDIO_AI.get_secret_key("apiKey")
                else:
                    api_key = STUDIO_AI.get_secret_key("audienceTtsApiKey") or STUDIO_AI.get_secret_key("apiKey")
            res = list_tts_voices(engine=engine, api_url=api_url, api_key=api_key)
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/tts/config":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 8192 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            b = body if isinstance(body, dict) else {}
            if "apiKey" in b:
                STUDIO_AI.save_secret_key("audienceTtsApiKey", str(b.get("apiKey") or ""))
                b = {k: v for k, v in b.items() if k != "apiKey"}
            updated = TTS_ANNOUNCER.update_config(b)
            updated.pop("apiKey", None)
            with STATE_LOCK:
                cfg = SHARED_STATE["scenesConfig"]
                cfg["tts"] = updated
                save_scenes_config(cfg)
            self._send_json(200, {"ok": True, "tts": TTS_ANNOUNCER.get_config()})
            return

        if path == "/api/tts/test":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            b = body if isinstance(body, dict) else {}
            channel = str(b.get("channel") or "audience").lower()
            if channel == "avatar":
                res = STUDIO_AI.test_avatar_tts_sync(b.get("text"), lang=str(b.get("lang") or "zh"))
            else:
                res = TTS_ANNOUNCER.test_sync(b.get("text"))
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if path == "/api/tts/clear":
            TTS_ANNOUNCER.clear_queue()
            broadcast_sse_frame(b"event: tts_clear\ndata: {}\n\n", overlay_relevant=False)
            self._send_json(200, {"ok": True})
            return

        if path == "/api/danmaku/clear":
            with DANMAKU_LOCK:
                DANMAKU_HISTORY.clear()
            broadcast_sse_frame(b"event: danmaku_clear\ndata: {}\n\n")
            self._send_json(200, {"ok": True})
            return

        if path == "/api/music/test":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if 0 < length <= 4096 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = {}
            title = str(body.get("title") or "月姫 -A piece of blue glass moon- / 生命線")
            artist = str(body.get("artist") or "ReoNa (测试播放预览)")
            res = MEDIA_MONITOR.set_manual_override(title=title, artist=artist, status="Playing", duration_sec=15.0)
            AUDIO_SPECTRUM.trigger_test_burst(15.0)
            self._send_json(200, {"ok": True, "music": res})
            return

        if path != "/api/state":
            self._send_bytes(404, "text/plain", b"Not Found")
            return

        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 65536:
            self._send_bytes(400, "text/plain", b"Bad Request")
            return

        raw = self.rfile.read(length)
        try:
            incoming = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_bytes(400, "text/plain", b"Invalid JSON")
            return

        if "micMouth" in incoming:
            val = incoming["micMouth"]
            fval = float(val) if val is not None else None
            fform = incoming.get("micMouthForm")
            fform_val = float(fform) if fform is not None else None
            CAM_TRACKER.set_mic_mouth(fval, fform_val)
            MOUSE_TRACKER.set_mic_mouth(fval, fform_val)

        global _EMOTION_RESET_TIMER
        req_manual_emo = None
        if isinstance(incoming.get("setAiEmotion"), str):
            cand = incoming["setAiEmotion"].strip()
            if cand in ("default", "happy", "serious", "smug", "aggrieved", "sweat", "angry", "deadpan"):
                req_manual_emo = cand
        if req_manual_emo is not None or incoming.get("resetAiEmotion") is True:
            # Cancel pending auto-reset timer OUTSIDE STATE_LOCK to prevent lock inversion
            with _EMOTION_TIMER_LOCK:
                if _EMOTION_RESET_TIMER is not None:
                    try:
                        _EMOTION_RESET_TIMER.cancel()
                    except Exception:
                        pass
                    _EMOTION_RESET_TIMER = None

        overlay_relevant = False
        with STATE_LOCK:
            auto_driven = SHARED_STATE["driving"] in ("camera", "mouse")
            if isinstance(incoming.get("pose"), dict) and not auto_driven:
                SHARED_STATE["pose"].update(incoming["pose"])
            if isinstance(incoming.get("expressions"), dict) or req_manual_emo is not None or incoming.get("resetAiEmotion") is True:
                inc_exp = {k: v for k, v in (incoming.get("expressions") or {}).items() if k != "aiEmotion"}
                if incoming.get("resetAiEmotion") is True:
                    inc_exp["aiEmotion"] = "default"
                if req_manual_emo is not None:
                    inc_exp["aiEmotion"] = req_manual_emo
                if any(SHARED_STATE["expressions"].get(k) != v for k, v in inc_exp.items()):
                    overlay_relevant = True
                SHARED_STATE["expressions"].update(inc_exp)
            for key in ("view", "overlay"):
                if isinstance(incoming.get(key), dict):
                    if any(SHARED_STATE[key].get(k) != v for k, v in incoming[key].items()):
                        overlay_relevant = True
                    SHARED_STATE[key].update(incoming[key])
            if isinstance(incoming.get("driving"), str) and not auto_driven:
                SHARED_STATE["driving"] = incoming["driving"]
            snapshot = _pose_broadcast_bytes()

        broadcast_state(snapshot, overlay_relevant=overlay_relevant)
        self._send_bytes(200, "application/json; charset=utf-8", b'{"ok":true}')


def main() -> None:
    parser = argparse.ArgumentParser(description="Seven VTuber Studio 本地可动皮套驱动端")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-gsv", action="store_true", help="跳过自动拉起 GSV.CPP 本地推理后端")
    parser.add_argument("--no-bili-auto", action="store_true", help="跳过启动时自动连接已保存的 B站直播间")
    args = parser.parse_args()

    if not PARTS_DIR.is_dir():
        print(f"[ERROR] 未找到拆件目录: {PARTS_DIR}", file=sys.stderr)
        sys.exit(1)
    USER_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((args.host, args.port), SevenHandler)
    url = f"http://{args.host}:{args.port}/"
    obs_url = f"http://{args.host}:{args.port}/?obs=1"
    ov_url = f"http://{args.host}:{args.port}/overlay"
    edit_url = f"http://{args.host}:{args.port}/overlay?edit=1"
    print("=== Seven VTuber Studio 已启动 ===")
    print(f"  主控台地址   : {url}")
    print(f"  皮套透明源   : {obs_url}")
    print(f"  直播场景源   : {ov_url}")
    print(f"  场景编辑器   : {edit_url}")
    print("  按 Ctrl+C 停止服务")

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    AUDIO_SPECTRUM.start()
    MEDIA_MONITOR.start()
    TTS_ANNOUNCER.start()
    STUDIO_AI.start()

    if not args.no_gsv:
        GSV_MANAGER.start_async()

    if not args.no_bili_auto:
        with STATE_LOCK:
            saved_room = str((SHARED_STATE["scenesConfig"].get("danmaku") or {}).get("roomId") or "").strip()
        if saved_room.isdigit() and int(saved_room) > 0:
            saved_auth = _load_saved_bili_auth()
            print(f"  自动连接 B站直播间 : {saved_room} ({'已加载本地登录态' if saved_auth.get('cookie') else '游客模式'})")
            BILI_CLIENT.connect(saved_room, saved_auth.get("cookie") or "")

    # Sync initial mouse tracker for semi / auto mode
    if STUDIO_AI.get_mode() in ("semi", "auto") and not MOUSE_TRACKER.status().get("running"):
        MOUSE_TRACKER.start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭服务并释放显存...")
    finally:
        STUDIO_AI.stop()
        TTS_ANNOUNCER.stop()
        GSV_MANAGER.stop()
        MEDIA_MONITOR.stop()
        AUDIO_SPECTRUM.stop()
        BILI_CLIENT.disconnect()
        CAM_TRACKER.stop()
        MOUSE_TRACKER.stop()
        try:
            server.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
