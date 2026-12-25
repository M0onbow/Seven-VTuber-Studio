# -*- coding: utf-8 -*-
"""
Lightweight Bilibili Live Danmaku WebSocket client (READ-ONLY; WBI + buvid3 handshake).
Supports chat messages (DANMU_MSG), gifts (SEND_GIFT), Super Chat (SUPER_CHAT_MESSAGE),
and room entry notices (INTERACT_WORD / INTERACT_WORD_V2 / ENTRY_EFFECT).
Never logs or persists user cookies, and NEVER sends text danmaku to Bilibili.
"""

# Hard lock: this client is strictly read-only and must never call Bilibili send-danmaku APIs.
ALLOW_SEND_DANMAKU = False

import base64
import hashlib
import json
import re
import struct
import threading
import time
import urllib.parse
import zlib
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
import websocket

try:
    import brotli
except ImportError:
    brotli = None


UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]


def _get_mixin_key(orig: str) -> str:
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB if i < len(orig))[:32]


def _sign_wbi(params: Dict[str, Any], img_key: str, sub_key: str) -> Dict[str, Any]:
    mixin_key = _get_mixin_key(img_key + sub_key)
    curr_time = round(time.time())
    signed = dict(params)
    signed["wts"] = curr_time
    signed = dict(sorted(signed.items()))
    clean = {
        k: "".join(c for c in str(v) if c not in "!'()*")
        for k, v in signed.items()
    }
    query = urllib.parse.urlencode(clean)
    signed["w_rid"] = hashlib.md5((query + mixin_key).encode("utf-8")).hexdigest()
    return signed


def _now_str() -> str:
    return time.strftime("%H:%M:%S")


def _normalize_face(url: Any) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("http:"):
        return "https:" + u[5:]
    if u.startswith("https:"):
        return u
    return ""


def _parse_cookie_dict(raw_cookie: str) -> Dict[str, str]:
    c = str(raw_cookie or "").strip()
    if not c:
        return {}
    # If user pasted a bare SESSDATA value without any '='
    if "=" not in c and "\n" not in c and ":" not in c:
        return {"SESSDATA": c.strip("\"'")}

    out: Dict[str, str] = {}
    # Handle multi-line pasted HTTP headers (e.g. "Cookie: SESSDATA=...; ...")
    for raw_line in re.split(r"[\r\n]+", c):
        line = raw_line.strip()
        if not line:
            continue
        if re.match(r"^cookie\s*:", line, flags=re.IGNORECASE):
            line = re.sub(r"^cookie\s*:\s*", "", line, flags=re.IGNORECASE).strip()
        elif ":" in line and ("=" not in line or line.index(":") < line.index("=")):
            # Skip unrelated HTTP request headers like "Host: ..." or "User-Agent: ..."
            continue
        for part in line.split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                k = k.strip()
                v = v.strip().strip("\"'")
                if k and v and re.match(r"^[A-Za-z0-9_\-]+$", k):
                    out[k] = v

    # Regex fallback/supplement for core Bilibili auth keys in messy pastes
    for m in re.finditer(
        r"(?:^|[\s;,'\"])(SESSDATA|DedeUserID|DedeUserID__ckMd5|bili_jct|buvid3|buvid4|b_nut)\s*=\s*([^\s;,\"']+)",
        c,
    ):
        k, v = m.group(1), m.group(2).strip()
        if k and v and k not in out:
            out[k] = v

    return out


def _format_cookie_header(cookies: Dict[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in cookies.items() if k and v)


def _pb_read_varint(buf: bytes, pos: int) -> Tuple[int, int]:
    val = 0
    shift = 0
    n = len(buf)
    while pos < n:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7
        if shift > 63:
            break
    raise ValueError("Invalid varint")


def _pb_iter_fields(buf: bytes) -> List[Tuple[int, int, Any]]:
    fields: List[Tuple[int, int, Any]] = []
    pos = 0
    n = len(buf)
    while pos < n:
        tag, pos = _pb_read_varint(buf, pos)
        field_num = tag >> 3
        wire_type = tag & 0x7
        if wire_type == 0:
            val, pos = _pb_read_varint(buf, pos)
            fields.append((field_num, wire_type, val))
        elif wire_type == 1:
            if pos + 8 > n:
                break
            fields.append((field_num, wire_type, buf[pos : pos + 8]))
            pos += 8
        elif wire_type == 2:
            length, pos = _pb_read_varint(buf, pos)
            if pos + length > n:
                break
            fields.append((field_num, wire_type, buf[pos : pos + length]))
            pos += length
        elif wire_type == 5:
            if pos + 4 > n:
                break
            fields.append((field_num, wire_type, buf[pos : pos + 4]))
            pos += 4
        else:
            break
    return fields


def _decode_interact_word_v2(pb_b64: str) -> Optional[Tuple[int, str, int, str]]:
    """Best-effort decode of Bilibili INTERACT_WORD_V2 protobuf payload -> (uid, uname, msg_type, face)."""
    raw_b64 = str(pb_b64 or "").strip()
    if not raw_b64:
        return None
    try:
        buf = base64.b64decode(raw_b64)
        uid = 0
        uname = ""
        msg_type = 0
        face = ""
        for fnum, wtype, val in _pb_iter_fields(buf):
            if fnum == 1 and wtype == 0:
                uid = int(val)
            elif fnum == 2 and wtype == 2:
                uname = val.decode("utf-8", errors="ignore").strip()
            elif fnum == 5 and wtype == 0:
                msg_type = int(val)
            elif fnum == 22 and wtype == 2:
                # Nested uinfo -> field 2 (base) -> field 1 (name), field 2 (face)
                for ufnum, uwtype, uval in _pb_iter_fields(val):
                    if ufnum == 2 and uwtype == 2:
                        for bfnum, bwtype, bval in _pb_iter_fields(uval):
                            if bfnum == 1 and bwtype == 2 and not uname:
                                uname = bval.decode("utf-8", errors="ignore").strip()
                            elif bfnum == 2 and bwtype == 2 and not face:
                                face = _normalize_face(bval.decode("utf-8", errors="ignore"))
        if not uname and uid <= 0:
            return None
        return uid, uname or "访客", msg_type or 1, face
    except Exception:
        return None


def bili_qr_generate() -> Dict[str, Any]:
    """Request a Bilibili web login QR code and render it locally to SVG."""
    from qr_svg import make_qr_svg

    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Referer": "https://www.bilibili.com/",
        "Origin": "https://www.bilibili.com",
    })
    resp = s.get(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/generate",
        timeout=8,
    )
    data = resp.json()
    if data.get("code") != 0:
        return {"ok": False, "error": data.get("message") or "获取 B站登录二维码失败"}
    d = data.get("data") or {}
    qr_url = str(d.get("url") or "").strip()
    qr_key = str(d.get("qrcode_key") or "").strip()
    if not qr_url or not qr_key:
        return {"ok": False, "error": "B站返回了空的二维码数据"}
    svg = make_qr_svg(qr_url)
    return {"ok": True, "qrcodeKey": qr_key, "svg": svg}


def bili_qr_poll(qrcode_key: str) -> Dict[str, Any]:
    """Poll Bilibili QR login status. Never logs cookie secrets."""
    key = str(qrcode_key or "").strip()
    if not key:
        return {"ok": False, "error": "缺少 qrcodeKey"}

    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Referer": "https://www.bilibili.com/",
        "Origin": "https://www.bilibili.com",
    })
    resp = s.get(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/poll",
        params={"qrcode_key": key},
        timeout=8,
    )
    payload = resp.json()
    if payload.get("code") != 0:
        return {"ok": False, "error": payload.get("message") or "轮询扫码状态失败"}

    d = payload.get("data") or {}
    code = int(d.get("code") if d.get("code") is not None else -1)
    msg = str(d.get("message") or "")

    if code == 86101:
        return {"ok": True, "status": "waiting", "code": code, "message": "请使用 B站手机 App 扫码"}
    if code == 86090:
        return {"ok": True, "status": "scanned", "code": code, "message": "已扫码，请在手机上点击确认登录"}
    if code == 86038:
        return {"ok": True, "status": "expired", "code": code, "message": "二维码已过期，请点击刷新"}
    if code != 0:
        return {"ok": True, "status": "error", "code": code, "message": msg or f"扫码状态异常 ({code})"}

    # Login succeeded (code == 0): collect cookies from response jar + redirect URL query
    cookies: Dict[str, str] = {}
    for k, v in resp.cookies.items():
        if k and v:
            cookies[str(k)] = str(v)
    for k, v in s.cookies.items():
        if k and v and k not in cookies:
            cookies[str(k)] = str(v)

    redirect_url = str(d.get("url") or "").strip()
    if redirect_url:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(redirect_url).query)
        for k in ("SESSDATA", "DedeUserID", "DedeUserID__ckMd5", "bili_jct"):
            vals = qs.get(k)
            if vals and vals[0] and k not in cookies:
                cookies[k] = vals[0]

    # Ensure buvid3 is present
    if "buvid3" not in cookies:
        try:
            r_spi = s.get("https://api.bilibili.com/x/frontend/finger/spi", timeout=6).json()
            b3 = str((r_spi.get("data") or {}).get("b_3") or "").strip()
            if b3:
                cookies["buvid3"] = b3
        except Exception:
            pass

    if not cookies.get("SESSDATA"):
        return {"ok": False, "error": "扫码成功但未获取到 SESSDATA，请重试"}

    # Fetch logged-in username via /x/web-interface/nav
    uname = ""
    cookie_header = _format_cookie_header(cookies)
    try:
        r_nav = s.get(
            "https://api.bilibili.com/x/web-interface/nav",
            headers={"Cookie": cookie_header},
            timeout=6,
        ).json()
        nav_data = r_nav.get("data") or {}
        if r_nav.get("code") == 0 and nav_data.get("isLogin"):
            uname = str(nav_data.get("uname") or "").strip()
            if nav_data.get("mid") and "DedeUserID" not in cookies:
                cookies["DedeUserID"] = str(nav_data["mid"])
                cookie_header = _format_cookie_header(cookies)
    except Exception:
        pass

    return {
        "ok": True,
        "status": "success",
        "code": 0,
        "cookie": cookie_header,
        "uname": uname,
    }


class BiliDanmakuClient:
    def __init__(
        self,
        on_message: Callable[[Dict[str, Any]], None],
        on_status: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._on_message = on_message
        self._on_status = on_status
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._ws: Optional[websocket.WebSocketApp] = None

        self._room_id_input: str = ""
        self._real_room_id: int = 0
        self._anchor_uid: int = 0
        self._anchor_uname: str = ""
        self._cookie: str = ""
        self._connected: bool = False
        self._connecting: bool = False
        self._logged_in: bool = False
        self._login_uid: int = 0
        self._login_uname: str = ""
        self._popularity: int = 0
        self._error: str = ""
        self._enter_seen: Dict[str, float] = {}

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "roomId": self._room_id_input,
                "realRoomId": self._real_room_id,
                "anchorUid": self._anchor_uid,
                "anchorUname": self._anchor_uname,
                "connected": self._connected,
                "connecting": self._connecting,
                "loggedIn": self._logged_in,
                "loginUid": self._login_uid,
                "loginUser": self._login_uname,
                "authExpired": bool(self._connected and not self._logged_in and bool(self._cookie)),
                "popularity": self._popularity,
                "error": self._error,
            }

    def _emit_status(self) -> None:
        if self._on_status:
            try:
                self._on_status(self.status())
            except Exception:
                pass

    def connect(self, room_id: str, cookie: str = "") -> Dict[str, Any]:
        clean_room = str(room_id or "").strip()
        if not clean_room.isdigit() or int(clean_room) <= 0:
            return {"ok": False, "error": "请输入有效的纯数字 B站直播间号"}

        self.disconnect()
        with self._lock:
            self._room_id_input = clean_room
            self._real_room_id = 0
            self._cookie = str(cookie or "").strip()
            self._connected = False
            self._connecting = True
            self._logged_in = False
            self._login_uname = ""
            self._error = ""
            self._stop_event.clear()

        self._emit_status()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        return {"ok": True, "roomId": clean_room}

    def disconnect(self) -> Dict[str, Any]:
        self._stop_event.set()
        with self._lock:
            ws = self._ws
            t = self._thread
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        if t is not None and t.is_alive() and threading.current_thread() != t:
            t.join(timeout=2.5)
        with self._lock:
            self._ws = None
            self._connected = False
            self._connecting = False
            self._logged_in = False
            self._login_uname = ""
            self._error = ""
        self._emit_status()
        return {"ok": True}

    def _build_session(self) -> Tuple[requests.Session, Dict[str, str], int]:
        s = requests.Session()
        s.headers.update({
            "User-Agent": UA,
            "Referer": "https://live.bilibili.com/",
            "Origin": "https://live.bilibili.com",
        })
        uid = 0
        with self._lock:
            raw_cookie = self._cookie
        cdict = _parse_cookie_dict(raw_cookie)
        if cdict:
            s.headers["Cookie"] = _format_cookie_header(cdict)
            if str(cdict.get("DedeUserID", "")).isdigit():
                uid = int(cdict["DedeUserID"])
        return s, cdict, uid

    def _fetch_ws_params(self) -> Tuple[int, str, str, str, int, bool, str]:
        s, cdict, uid = self._build_session()
        with self._lock:
            room_str = self._room_id_input

        # 1. Resolve short room ID to real room ID & room owner (anchor) UID
        r_init = s.get(
            f"https://api.live.bilibili.com/room/v1/Room/room_init?id={room_str}",
            timeout=6,
        ).json()
        if r_init.get("code") != 0 or not r_init.get("data", {}).get("room_id"):
            raise RuntimeError(r_init.get("msg") or "未找到该直播间")
        real_id = int(r_init["data"]["room_id"])
        anchor_uid = int(r_init["data"].get("uid") or 0)
        anchor_uname = ""
        if anchor_uid > 0:
            try:
                r_master = s.get(
                    f"https://api.live.bilibili.com/live_user/v1/Master/info?uid={anchor_uid}",
                    timeout=4,
                ).json()
                anchor_uname = str(((r_master.get("data") or {}).get("info") or {}).get("uname") or "").strip()
            except Exception:
                pass
        with self._lock:
            self._anchor_uid = anchor_uid
            if anchor_uname:
                self._anchor_uname = anchor_uname

        # 2. Fetch buvid3
        buvid3 = ""
        try:
            r_spi = s.get("https://api.bilibili.com/x/frontend/finger/spi", timeout=6).json()
            buvid3 = str(r_spi.get("data", {}).get("b_3") or "")
        except Exception:
            pass
        if not buvid3:
            buvid3 = str(cdict.get("buvid3") or "")
        if buvid3:
            cdict["buvid3"] = buvid3
            s.headers["Cookie"] = _format_cookie_header(cdict)

        # 3. Fetch WBI keys + real logged-in UID from /nav, then sign getDanmuInfo
        ws_url = "wss://broadcastlv.chat.bilibili.com:443/sub"
        token = ""
        logged_in = False
        login_uname = ""
        try:
            r_nav = s.get("https://api.bilibili.com/x/web-interface/nav", timeout=6).json()
            nav_data = r_nav.get("data") or {}
            if r_nav.get("code") == 0 and nav_data.get("isLogin") and nav_data.get("mid"):
                uid = int(nav_data["mid"])
                logged_in = True
                login_uname = str(nav_data.get("uname") or "")
                cdict["DedeUserID"] = str(uid)
                s.headers["Cookie"] = _format_cookie_header(cdict)
            wbi_img = nav_data.get("wbi_img") or {}
            img_key = str(wbi_img.get("img_url", "")).rsplit("/", 1)[-1].split(".")[0]
            sub_key = str(wbi_img.get("sub_url", "")).rsplit("/", 1)[-1].split(".")[0]
            params: Dict[str, Any] = {"id": real_id, "type": 0}
            if img_key and sub_key:
                params = _sign_wbi(params, img_key, sub_key)
            r_dm = s.get(
                "https://api.live.bilibili.com/xlive/web-room/v1/index/getDanmuInfo",
                params=params,
                timeout=6,
            ).json()
            if r_dm.get("code") == 0:
                data = r_dm.get("data", {})
                token = str(data.get("token") or "")
                hosts = data.get("host_list") or []
                if hosts:
                    h = hosts[0]
                    host_name = h.get("host") or "broadcastlv.chat.bilibili.com"
                    wss_port = int(h.get("wss_port") or 443)
                    ws_url = f"wss://{host_name}:{wss_port}/sub"
        except Exception:
            pass

        return real_id, ws_url, token, buvid3, uid, logged_in, login_uname

    @staticmethod
    def _pack(body: bytes, op: int, proto: int = 1) -> bytes:
        header = struct.pack(">IHHII", 16 + len(body), 16, proto, op, 1)
        return header + body

    def _parse_packets(self, data: bytes) -> None:
        offset = 0
        total = len(data)
        while offset + 16 <= total:
            pkt_len, hdr_len, proto, op, _ = struct.unpack(">IHHII", data[offset : offset + 16])
            if pkt_len < 16 or offset + pkt_len > total:
                break
            body = data[offset + hdr_len : offset + pkt_len]
            offset += pkt_len

            if proto == 2:
                try:
                    self._parse_packets(zlib.decompress(body))
                except Exception:
                    pass
                continue
            if proto == 3 and brotli is not None:
                try:
                    self._parse_packets(brotli.decompress(body))
                except Exception:
                    pass
                continue

            if op == 8:
                with self._lock:
                    self._connected = True
                    self._connecting = False
                    self._error = ""
                    rid = self._real_room_id
                    li = self._logged_in
                    lu = self._login_uname
                self._emit_status()
                if li:
                    note = f"连接成功（房间 {rid} · 已登录 {lu}，完整昵称与头像已启用）"
                elif bool(self._cookie):
                    note = f"连接成功（房间 {rid} · 登录态已过期，请点击主控台扫码重新登录）"
                else:
                    note = f"连接成功（房间 {rid} · 游客模式：点击主控台「B站扫码登录」可显示完整昵称与头像）"
                self._on_message({
                    "id": f"sys_{int(time.time() * 1000)}",
                    "kind": "system",
                    "text": note,
                    "time": _now_str(),
                })
            elif op == 3 and len(body) >= 4:
                pop = struct.unpack(">I", body[:4])[0]
                with self._lock:
                    self._popularity = int(pop)
                self._emit_status()
            elif op == 5:
                try:
                    payload = json.loads(body.decode("utf-8", errors="ignore"))
                    self._handle_cmd(payload)
                except Exception:
                    pass

    def _handle_cmd(self, payload: Dict[str, Any]) -> None:
        cmd = str(payload.get("cmd") or "")
        if cmd.startswith("DANMU_MSG"):
            info = payload.get("info") or []
            if len(info) < 3:
                return
            text = str(info[1] or "")
            user_info = info[2] or []
            uid = 0
            if len(user_info) > 0:
                raw_u0 = user_info[0]
                if isinstance(raw_u0, (int, float)):
                    uid = int(raw_u0)
                elif isinstance(raw_u0, str) and raw_u0.strip().isdigit():
                    uid = int(raw_u0.strip())
            user = str(user_info[1]) if len(user_info) > 1 else "观众"
            is_admin = bool(user_info[2]) if len(user_info) > 2 else False
            medal = info[3] if len(info) > 3 and isinstance(info[3], list) else []
            medal_level = int(medal[0]) if len(medal) >= 2 and isinstance(medal[0], (int, float)) else 0
            medal_name = str(medal[1]) if len(medal) >= 2 else ""
            guard = int(info[7]) if len(info) > 7 and isinstance(info[7], (int, float)) else 0

            avatar = ""
            if len(info) > 0 and isinstance(info[0], list) and len(info[0]) > 15 and isinstance(info[0][15], dict):
                u_meta = info[0][15].get("user") or {}
                if uid <= 0:
                    meta_uid = u_meta.get("uid")
                    if isinstance(meta_uid, (int, float)) and int(meta_uid) > 0:
                        uid = int(meta_uid)
                    elif isinstance(meta_uid, str) and meta_uid.strip().isdigit():
                        uid = int(meta_uid.strip())
                u_base = u_meta.get("base") or {}
                meta_name = str(u_base.get("name") or "").strip()
                if meta_name and ("***" not in meta_name or "***" in user or not user):
                    user = meta_name
                avatar = _normalize_face(u_base.get("face"))

            self._on_message({
                "id": f"dm_{int(time.time() * 1000)}_{id(payload) % 10000}",
                "kind": "chat",
                "uid": uid,
                "user": user,
                "avatar": avatar,
                "text": text,
                "medalName": medal_name,
                "medalLevel": medal_level,
                "guard": guard,
                "isAdmin": is_admin,
                "ts": int(time.time() * 1000),
                "time": _now_str(),
            })
        elif cmd == "SEND_GIFT":
            d = payload.get("data") or {}
            self._on_message({
                "id": f"gf_{int(time.time() * 1000)}_{id(payload) % 10000}",
                "kind": "gift",
                "uid": int(d.get("uid") or 0),
                "user": str(d.get("uname") or "老板"),
                "avatar": _normalize_face(d.get("face")),
                "action": str(d.get("action") or "投喂"),
                "gift": str(d.get("giftName") or "礼物"),
                "num": int(d.get("num") or 1),
                "ts": int(time.time() * 1000),
                "time": _now_str(),
            })
        elif cmd == "SUPER_CHAT_MESSAGE":
            d = payload.get("data") or {}
            uinfo = d.get("user_info") or {}
            self._on_message({
                "id": f"sc_{int(time.time() * 1000)}_{id(payload) % 10000}",
                "kind": "sc",
                "uid": int(d.get("uid") or 0),
                "user": str(uinfo.get("uname") or "醒目留言"),
                "avatar": _normalize_face(uinfo.get("face")),
                "text": str(d.get("message") or ""),
                "price": int(d.get("price") or 0),
                "ts": int(time.time() * 1000),
                "time": _now_str(),
            })
        elif cmd == "INTERACT_WORD":
            d = payload.get("data") or {}
            if int(d.get("msg_type") or 0) == 1:
                u_base = (d.get("uinfo") or {}).get("base") or {}
                uid = int(d.get("uid") or 0)
                uname = str(d.get("uname") or u_base.get("name") or "访客").strip()
                self._emit_enter_throttled(uid, uname, _normalize_face(u_base.get("face")), guard=0, vip=False)
        elif cmd == "INTERACT_WORD_V2":
            d = payload.get("data") or {}
            decoded = _decode_interact_word_v2(str(d.get("pb") or ""))
            if decoded is not None:
                uid, uname, msg_type, face = decoded
                if msg_type == 1:
                    self._emit_enter_throttled(uid, uname, face, guard=0, vip=False)
        elif cmd == "ENTRY_EFFECT":
            d = payload.get("data") or {}
            uid = int(d.get("uid") or 0)
            copy_writing = str(d.get("copy_writing") or "")
            m = re.search(r"<%([^%>]+)%>", copy_writing)
            u_base = (d.get("uinfo") or {}).get("base") or {}
            uname = (m.group(1).strip() if m else "") or str(u_base.get("name") or "").strip() or "贵宾"
            face = _normalize_face(d.get("face") or u_base.get("face"))
            guard = int(d.get("privilege_type") or 0)
            self._emit_enter_throttled(uid, uname, face, guard=guard, vip=True)

    def _emit_enter_throttled(
        self,
        uid: int,
        uname: str,
        avatar: str,
        guard: int = 0,
        vip: bool = False,
    ) -> None:
        key = str(uid) if uid > 0 else f"n:{uname}"
        now = time.time()
        with self._lock:
            last = self._enter_seen.get(key, 0.0)
            if now - last < 60.0:
                return
            self._enter_seen[key] = now
            if len(self._enter_seen) > 500:
                cutoff = now - 180.0
                self._enter_seen = {k: v for k, v in self._enter_seen.items() if v >= cutoff}
        self._on_message({
            "id": f"in_{int(now * 1000)}_{abs(hash(key)) % 10000}",
            "kind": "enter",
            "uid": uid,
            "user": uname or "访客",
            "avatar": avatar,
            "guard": guard,
            "isVipEntry": bool(vip or guard > 0),
            "ts": int(now * 1000),
            "time": _now_str(),
        })

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                real_id, ws_url, token, buvid3, uid, logged_in, login_uname = self._fetch_ws_params()
                with self._lock:
                    self._real_room_id = real_id
                    self._logged_in = logged_in
                    # Preserve cookie DedeUserID even if /nav transiently timed out
                    self._login_uid = int(uid) if int(uid or 0) > 0 else 0
                    self._login_uname = login_uname
                self._emit_status()
            except Exception as e:
                with self._lock:
                    self._connected = False
                    self._connecting = False
                    self._error = str(e)
                self._emit_status()
                if self._stop_event.wait(3.0):
                    break
                continue

            hb_stop = threading.Event()

            def on_open(ws: websocket.WebSocketApp) -> None:
                proto_ver = 3 if brotli is not None else 2
                auth_obj = {
                    "uid": uid,
                    "roomid": real_id,
                    "protover": proto_ver,
                    "platform": "web",
                    "type": 2,
                    "key": token,
                    "buvid": buvid3,
                }
                auth_bytes = json.dumps(auth_obj, separators=(",", ":")).encode("utf-8")
                ws.send(self._pack(auth_bytes, op=7, proto=1), opcode=websocket.ABNF.OPCODE_BINARY)

                def heartbeat() -> None:
                    while not hb_stop.wait(30.0) and not self._stop_event.is_set():
                        try:
                            ws.send(self._pack(b"[object Object]", op=2, proto=1), opcode=websocket.ABNF.OPCODE_BINARY)
                        except Exception:
                            break

                threading.Thread(target=heartbeat, daemon=True).start()

            def on_message(_ws: websocket.WebSocketApp, message: Any) -> None:
                if isinstance(message, (bytes, bytearray)):
                    self._parse_packets(bytes(message))

            def on_error(_ws: websocket.WebSocketApp, err: Any) -> None:
                with self._lock:
                    self._error = f"弹幕连接异常: {err}"

            def on_close(_ws: websocket.WebSocketApp, *_args: Any) -> None:
                hb_stop.set()
                with self._lock:
                    self._connected = False
                self._emit_status()

            ws_app = websocket.WebSocketApp(
                ws_url,
                header=[
                    f"User-Agent: {UA}",
                    "Origin: https://live.bilibili.com",
                ],
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close,
            )
            with self._lock:
                self._ws = ws_app

            ws_app.run_forever()
            hb_stop.set()

            if self._stop_event.is_set():
                break
            with self._lock:
                self._connecting = True
            self._emit_status()
            if self._stop_event.wait(3.0):
                break
