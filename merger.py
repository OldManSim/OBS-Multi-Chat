import os, socket, ssl, webbrowser, threading, time, json, re, urllib.request, urllib.parse, asyncio, subprocess, queue, atexit, signal, hashlib, base64, secrets
from collections import deque, OrderedDict
from datetime import datetime, timezone, timedelta
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import pytchat
import websockets
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

APP_VERSION = "v1.3.0"
GITHUB_URL = "https://github.com/OldManSim/OBS-Multi-Chat"

# ================= DEFAULT SETTINGS (Overridable in UI Settings -> Connections / Macros) =================
TWITCH_CHANNEL = ""
TWITCH_TOKEN = ""

# Optional Kick Settings (Set Redirect URI in Kick Dev App to: http://localhost:8000/kick_callback)
KICK_CHANNEL = ""
KICK_CLIENT_ID = ""
KICK_CLIENT_SECRET = ""
KICK_TOKEN = ""

# Bot Automation Engine: "mixitup", "streamerbot", or "streamelements" (StreamElements / Streamlabs / !commands)
BOT_PLATFORM = "mixitup"
MIU_API_BASE = "http://localhost:8911/api/v2"
SB_API_BASE = "http://127.0.0.1:7474"

IGNORED_USERS = []
BOT_USERS = ["nightbot", "streamelements", "streamlabs", "moobot", "fossabot", "mixitup", "wizebot", "kickbot", "botrix"]
BOT_FADE_SECONDS = 8

QUICK_MACROS = [
    {"label": "Discord", "text": "!discord"},
    {"label": "Socials", "text": "!socials"},
    {"label": "Rules", "text": "!rules"},
    {"label": "Lurk", "text": "!lurk"},
    {"label": "Commands", "text": "!commands"}
]
REWARD_TO_MIU_COMMAND = {}
ALERT_TO_MIU_COMMAND = {
    "SUPER CHAT": "",
    "GIFT": "",
    "STICKER": "",
    "MEMBER": "",
    "GIFT MEMBER": "",
    "FOLLOW": "",
    "SUB": "",
    "GIFT SUB": "",
    "RESUB": "",
    "BITS": "",
    "KICKS": "",
    "STREAK": "Twitch Channel Watch Streak",
    "RAID": "NONE"
}
# =========================================================================================================

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
TW_ID_BASE = "https://id.twitch.tv"
TW_API_BASE = "https://api.twitch.tv"
TW_WS_URL = "wss://eventsub.wss.twitch.tv/ws"
KICK_ID_BASE = "https://id.kick.com"
KICK_API_BASE = "https://api.kick.com"
KICK_WEB_BASE = "https://kick.com"
DEFAULT_KICK_REDIRECT_URI = "http://localhost:8000/kick_callback"
KICK_SCOPES = "user:read channel:read channel:write chat:write events:subscribe moderation:ban kicks:read channel:rewards:read ads:read"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
SECRET_FILE = os.path.join(BASE_DIR, "client_secret.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")
KICK_TOKEN_FILE = os.path.join(BASE_DIR, "kick_token.json")
ACTIVITY_FILE = os.path.join(BASE_DIR, "activity_history.json")
ERROR_LOG_FILE = os.path.join(BASE_DIR, "error_log.txt")
SYSTEM_SENDERS = {"Token Error", "API Error", "Error", "YouTube Send Error", "YouTube Mod Error", "YouTube Auth Error", "Kick Error", "Duplicate Stream", "YouTube Auto-Find", "Raid", "Twitch Command", "Kick Command"}

DEFAULT_RAID_CROSS_MSG = "🎉 {streamer} just got raided over on Twitch with {viewers} viewers! Please be patient while we welcome and thank them!"

runtime_cfg = {
    "twitch_channel": TWITCH_CHANNEL.strip().lower(),
    "twitch_token": TWITCH_TOKEN.replace("oauth:", "").strip(),
    "kick_channel": KICK_CHANNEL.strip().lower(),
    "kick_client_id": KICK_CLIENT_ID.strip(),
    "kick_client_secret": KICK_CLIENT_SECRET.strip(),
    "kick_redirect_uri": DEFAULT_KICK_REDIRECT_URI,
    "bot_platform": str(BOT_PLATFORM or "mixitup").strip().lower(),
    "ignored_users": [u.strip().lower().lstrip("@") for u in IGNORED_USERS if u.strip()],
    "bot_users": [b.strip().lower().lstrip("@") for b in BOT_USERS if b.strip()],
    "macros": [dict(m) for m in QUICK_MACROS],
    "yt1_vid": "",
    "yt2_vid": "",
    "raid_crosspost": False,
    "raid_cross_msg": DEFAULT_RAID_CROSS_MSG,
    "save_error_log": True,
    "user_notes": {},
    "recent_raids": [],
    "ui_cfg": {}
}

import importlib.metadata

update_cache = {"ts": 0, "data": None}
def check_for_updates(force=False):
    now = time.time()
    if not force and update_cache["data"] and (now - update_cache["ts"] < 1800):
        return update_cache["data"]
    gh_api = urllib.parse.urlunparse(("https", "api." + "github.com", "/repos/OldManSim/OBS-Multi-Chat/releases/latest", "", "", ""))
    latest_ver = APP_VERSION
    release_url = GITHUB_URL
    update_avail = False
    try:
        req = urllib.request.Request(gh_api, headers={"Accept": "application/vnd.github+json", "User-Agent": "OBS-Multi-Chat"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            rel = json.loads(resp.read().decode("utf-8"))
        tag = str(rel.get("tag_name") or "").strip()
        if tag:
            latest_ver = tag
            release_url = str(rel.get("html_url") or GITHUB_URL)
            def _vtuple(v):
                return tuple(int(x) for x in re.findall(r"\d+", v))
            if _vtuple(tag) > _vtuple(APP_VERSION):
                update_avail = True
    except Exception:
        pass
    pkgs = []
    for pkg in ("pytchat", "websockets", "cryptography", "google-api-python-client"):
        cur_v = "missing"
        lat_v = ""
        outdated = False
        try:
            cur_v = importlib.metadata.version(pkg)
        except Exception:
            cur_v = "missing"
        try:
            pypi_u = urllib.parse.urlunparse(("https", "pypi.org", f"/pypi/{pkg}/json", "", "", ""))
            req = urllib.request.Request(pypi_u, headers={"Accept": "application/json", "User-Agent": "OBS-Multi-Chat"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                pdata = json.loads(resp.read().decode("utf-8"))
            lat_v = str((pdata.get("info") or {}).get("version") or "")
            if cur_v != "missing" and lat_v and cur_v != lat_v:
                outdated = True
        except Exception:
            pass
        pkgs.append({"name": pkg, "current": cur_v, "latest": lat_v, "outdated": outdated})
    res = {"current_version": APP_VERSION, "latest_version": latest_ver, "update_available": update_avail, "release_url": release_url, "packages": pkgs}
    update_cache["ts"] = now
    update_cache["data"] = res
    return res

def load_runtime_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if "twitch_channel" in data:
                    runtime_cfg["twitch_channel"] = str(data["twitch_channel"]).strip().lower()
                if "twitch_token" in data:
                    runtime_cfg["twitch_token"] = str(data["twitch_token"]).replace("oauth:", "").strip()
                if "kick_channel" in data:
                    runtime_cfg["kick_channel"] = str(data["kick_channel"]).strip().lower()
                if "kick_client_id" in data:
                    runtime_cfg["kick_client_id"] = str(data["kick_client_id"]).strip()
                if "kick_client_secret" in data:
                    runtime_cfg["kick_client_secret"] = str(data["kick_client_secret"]).strip()
                if data.get("kick_redirect_uri"):
                    runtime_cfg["kick_redirect_uri"] = str(data["kick_redirect_uri"]).strip()
                if "bot_platform" in data:
                    bp = str(data["bot_platform"]).strip().lower()
                    runtime_cfg["bot_platform"] = "streamelements" if bp == "none" else bp
                if isinstance(data.get("ignored_users"), list):
                    runtime_cfg["ignored_users"] = [str(u).strip().lower().lstrip("@") for u in data["ignored_users"] if str(u).strip()]
                if isinstance(data.get("bot_users"), list):
                    runtime_cfg["bot_users"] = [str(b).strip().lower().lstrip("@") for b in data["bot_users"] if str(b).strip()]
                if isinstance(data.get("macros"), list):
                    runtime_cfg["macros"] = [{"label": str(m.get("label", "")).strip(), "text": str(m.get("text", "")).strip()} for m in data["macros"] if str(m.get("label", "")).strip() and str(m.get("text", "")).strip()]
                if "yt1_vid" in data:
                    runtime_cfg["yt1_vid"] = str(data["yt1_vid"]).strip()
                if "yt2_vid" in data:
                    runtime_cfg["yt2_vid"] = str(data["yt2_vid"]).strip()
                if "raid_crosspost" in data:
                    runtime_cfg["raid_crosspost"] = bool(data["raid_crosspost"])
                if "save_error_log" in data:
                    runtime_cfg["save_error_log"] = bool(data["save_error_log"])
                if isinstance(data.get("ui_cfg"), dict):
                    runtime_cfg["ui_cfg"] = data["ui_cfg"]
                if isinstance(data.get("user_notes"), dict):
                    runtime_cfg["user_notes"] = {str(k).lower(): str(v)[:300] for k, v in data["user_notes"].items() if str(v).strip()}
                if isinstance(data.get("recent_raids"), list):
                    runtime_cfg["recent_raids"] = [str(x).strip() for x in data["recent_raids"] if str(x).strip()][:8]
                if "raid_cross_msg" in data and str(data["raid_cross_msg"]).strip():
                    runtime_cfg["raid_cross_msg"] = str(data["raid_cross_msg"]).strip()
        except Exception:
            pass

def log_error(source, detail):
    if not runtime_cfg.get("save_error_log"):
        return
    try:
        clean = re.sub(r"(oauth:|Bearer\s+)[A-Za-z0-9_\-\.]+", r"\1[REDACTED]", str(detail))
        clean = re.sub(r"[\r\n]+", " ", clean).strip()[:600]
        now_ts = time.time()
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{stamp}] [{int(now_ts)}] [{source}] {clean}\n"
        kept = []
        if os.path.exists(ERROR_LOG_FILE):
            with open(ERROR_LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
                for ln in f:
                    m = re.match(r"^\[[^\]]+\]\s*\[(\d+)\]", ln)
                    if not m or (now_ts - int(m.group(1))) < 604800:
                        kept.append(ln)
        kept.append(line)
        raw_out = "".join(kept[-400:])
        if len(raw_out) > 512000:
            raw_out = raw_out[-512000:]
        with open(ERROR_LOG_FILE, "w", encoding="utf-8") as f:
            f.write(raw_out)
    except Exception:
        pass

def save_runtime_config():
    try:
        os.makedirs(BASE_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(runtime_cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_FILE)
    except Exception:
        pass

load_runtime_config()

_id_lock = threading.Lock()
_last_id = 0

def next_id():
    global _last_id
    with _id_lock:
        now_ms = int(time.time() * 1000)
        if now_ms <= _last_id:
            now_ms = _last_id + 1
        _last_id = now_ms
        return now_ms

def load_activities():
    if os.path.exists(ACTIVITY_FILE):
        try:
            with open(ACTIVITY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    cleaned = data[-200:]
                    seen_ids = set()
                    for item in cleaned:
                        raw_id = int(item.get("id", 0))
                        if raw_id > 9007199254740991:
                            raw_id = raw_id // 1000000
                        if raw_id <= 0:
                            raw_id = int(time.time() * 1000)
                        while raw_id in seen_ids:
                            raw_id += 1
                        seen_ids.add(raw_id)
                        item["id"] = raw_id
                    return cleaned
        except Exception:
            pass
    return []

def save_activities(act_list):
    try:
        os.makedirs(BASE_DIR, exist_ok=True)
        tmp_file = ACTIVITY_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump([a for a in act_list if a.get("persist", True)][-200:], f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, ACTIVITY_FILE)
    except Exception:
        pass

def _on_exit(*_args):
    if lock.acquire(timeout=1.0):
        try:
            save_activities(activities)
        finally:
            lock.release()

atexit.register(_on_exit)
try:
    signal.signal(signal.SIGTERM, lambda s, f: (_on_exit(), os._exit(0)))
except Exception:
    pass

messages, activities, deleted_ids = [], load_activities(), []
pinned_msg = None
state_rev = 1
SERVER_BOOT_ID = int(time.time() * 1000)
act_reset_id = 0
tts_enabled = False
tts_volume = 100
tts_queue = queue.Queue()
chat_modes = {"slow": False, "emote": False, "sub": False, "shield": False}
ad_state = {"tw": {"active_until": 0, "next_at": 0, "duration": 0, "snooze_count": None, "snooze_refresh_at": 0}, "kick": {"active_until": 0, "next_at": 0, "duration": 0}}
yt_ban_ids = OrderedDict()
user_info_cache = OrderedDict()
twitch_badge_map = {}
third_party_emotes = {}
yt_member_emotes = {}
picker_emotes = []
session_raiders = set()
active_viewers = {"TW": OrderedDict(), "YT1": OrderedDict(), "YT2": OrderedDict(), "KICK": OrderedDict()}
active_bots = OrderedDict()

lock = threading.Lock()
irc_lock = threading.Lock()
yt_lock = threading.Lock()
kick_lock = threading.Lock()
kick_pkce = {"verifier": "", "state": ""}

active_yt = {
    "yt1": {"vid": None, "chat_id": None, "title": "", "connected": False, "started_at": None, "seen": deque(maxlen=2500)},
    "yt2": {"vid": None, "chat_id": None, "title": "", "connected": False, "started_at": None, "seen": deque(maxlen=2500)}
}
kick_state = {
    "slug": runtime_cfg["kick_channel"],
    "client_id": runtime_cfg["kick_client_id"],
    "client_secret": runtime_cfg["kick_client_secret"],
    "token": KICK_TOKEN.replace("Bearer ", "").strip(),
    "refresh_token": "",
    "expires_at": 0,
    "broadcaster_id": None,
    "chatroom_id": None,
    "live": False,
    "viewers": None,
    "started_at": None,
    "title": "",
    "seen": deque(maxlen=2500)
}
twitch_sock, yt_creds, _yt_service = None, None, None
tw_auth = {"client_id": None, "user_id": None, "scopes": [], "token": runtime_cfg["twitch_token"]}

def _iso_to_epoch(iso_str):
    if not iso_str:
        return None
    try:
        s = str(iso_str).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        elif " " in s and "+" not in s and "T" not in s:
            s = s.replace(" ", "T") + "+00:00"
        return int(datetime.fromisoformat(s).timestamp())
    except Exception:
        return None

def track_viewer(platform, username, login="", user_id="", roles=None, is_lurker=False):
    plat = str(platform or "").upper()
    if plat not in active_viewers:
        return
    clean_login = (login or username or "").strip().lower().lstrip("@")
    disp = (username or login or "").strip()
    if not clean_login or not disp:
        return
    if clean_login in runtime_cfg["ignored_users"]:
        return
    if clean_login in runtime_cfg["bot_users"]:
        with lock:
            bkey = f"{plat}:{clean_login}"
            active_bots[bkey] = {"user": disp, "login": clean_login, "platform": plat, "ts": time.time()}
            active_bots.move_to_end(bkey)
            while len(active_bots) > 100:
                active_bots.popitem(last=False)
        return
    if "host" in (roles or []):
        return
    if plat == "TW" and clean_login == runtime_cfg["twitch_channel"]:
        return
    if plat == "KICK" and kick_state["slug"] and clean_login == kick_state["slug"]:
        return
    with lock:
        bucket = active_viewers[plat]
        prev = bucket.get(clean_login)
        final_lurker = bool(is_lurker) and (prev.get("lurker", True) if prev else True)
        final_roles = list(roles or []) if roles else (prev.get("roles", []) if prev else [])
        final_uid = str(user_id or "") or (prev.get("user_id", "") if prev else "")
        bucket[clean_login] = {
            "user": disp,
            "login": clean_login,
            "user_id": final_uid,
            "roles": final_roles,
            "lurker": final_lurker,
            "ts": time.time()
        }
        bucket.move_to_end(clean_login)
        while len(bucket) > 250:
            bucket.popitem(last=False)

def remove_viewer(platform, login="", user_id=""):
    plat = str(platform or "").upper()
    if plat not in active_viewers:
        return
    clean_login = (login or "").strip().lower().lstrip("@")
    uid = str(user_id or "")
    with lock:
        bucket = active_viewers[plat]
        if clean_login and clean_login in bucket:
            del bucket[clean_login]
        if uid:
            for k in [k for k, v in bucket.items() if v.get("user_id") == uid]:
                del bucket[k]

def sync_silent_viewers():
    bid = tw_auth.get("user_id")
    if bid:
        res = twitch_helix("GET", "chat/chatters", {"broadcaster_id": bid, "moderator_id": bid, "first": 100}, return_json=True, silent=True)
        for u in ((res or {}).get("data") or []):
            ulogin = u.get("user_login", "")
            uname = u.get("user_name") or ulogin
            uid = u.get("user_id", "")
            if ulogin:
                track_viewer("TW", uname, ulogin, uid, is_lurker=True)
    if runtime_cfg["bot_platform"] == "mixitup":
        try:
            req = urllib.request.Request(f"{MIU_API_BASE}/users?skip=0&pageSize=100")
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ulist = data.get("Users", data) if isinstance(data, dict) else data
            if isinstance(ulist, list):
                for u in ulist:
                    if not isinstance(u, dict):
                        continue
                    uname = str(u.get("Username") or u.get("DisplayName") or "").strip()
                    if not uname:
                        continue
                    plat_raw = str(u.get("Platform") or "Twitch").lower()
                    plat_key = "KICK" if "kick" in plat_raw else ("YT1" if "youtube" in plat_raw else "TW")
                    track_viewer(plat_key, uname, uname.lower(), str(u.get("PlatformID") or ""), is_lurker=True)
        except Exception:
            pass

def get_viewer_roster(include_lurkers=True):
    now = time.time()
    out = {}
    with lock:
        for plat, bucket in active_viewers.items():
            stale = [k for k, v in bucket.items() if now - v.get("ts", 0) > 2700]
            for k in stale:
                del bucket[k]
            rows_p = [
                {"user": v["user"], "login": v["login"], "user_id": v["user_id"], "roles": v["roles"], "lurker": bool(v.get("lurker"))}
                for v in reversed(list(bucket.values()))
                if include_lurkers or not v.get("lurker")
            ]
            rows_p.sort(key=lambda x: 1 if x["lurker"] else 0)
            out[plat] = rows_p
        stale_bots = [k for k, v in active_bots.items() if now - v.get("ts", 0) > 2700]
        for k in stale_bots:
            del active_bots[k]
        out["BOTS"] = [
            {"user": v["user"], "login": v["login"], "platform": v["platform"]}
            for v in reversed(list(active_bots.values()))
        ]
    return out
def send_twitch_irc(raw_line):
    with irc_lock:
        sock = twitch_sock
        if not sock:
            return False
        try:
            sock.sendall(raw_line.encode("utf-8"))
            return True
        except Exception:
            try:
                sock.close()
            except Exception:
                pass
            return False

def load_twitch_badges():
    uid = tw_auth.get("user_id")
    if not uid:
        return
    new_badges = {}
    for ep, params in [("chat/badges/global", None), ("chat/badges", {"broadcaster_id": uid})]:
        res = twitch_helix("GET", ep, params, return_json=True, silent=True)
        if res and "data" in res:
            for bset in res["data"]:
                sid = bset.get("set_id", "")
                for ver in bset.get("versions", []):
                    vid = ver.get("id", "")
                    img = ver.get("image_url_1x") or ver.get("image_url_2x")
                    if sid and vid and img:
                        new_badges[f"{sid}/{vid}"] = {"url": img, "title": ver.get("title", sid)}
    with lock:
        twitch_badge_map.clear()
        twitch_badge_map.update(new_badges)

YOUTUBE_BUILTIN_EMOTES = [
    ("😂", "Reactions"), ("❤️", "Reactions"), ("🔥", "Reactions"), ("👏", "Reactions"),
    ("😭", "Reactions"), ("🤯", "Reactions"), ("😎", "Reactions"), ("🫡", "Reactions"),
    ("💀", "Reactions"), ("🥳", "Reactions"), ("👀", "Reactions"), ("💯", "Reactions"),
    ("🎮", "Gaming & Hype"), ("🚀", "Gaming & Hype"), ("👑", "Gaming & Hype"), ("⚡", "Gaming & Hype"),
    ("🎉", "Gaming & Hype"), ("🙌", "Gaming & Hype"), ("💎", "Gaming & Hype"), ("🤝", "Gaming & Hype")
]

def load_third_party_emotes():
    uid = tw_auth.get("user_id")
    plist, seen, new_map = [], set(), {}
    def add_pick(code, url, src, sub="General", insert_str="", glyph=""):
        key = f"{src}:{sub}:{code}"
        if code and (url or glyph) and key not in seen:
            seen.add(key)
            plist.append({"code": code, "url": url, "glyph": glyph, "src": src, "sub": sub, "ins": insert_str or code})
    if uid:
        res_ch = twitch_helix("GET", "chat/emotes", {"broadcaster_id": uid}, return_json=True, silent=True)
        if res_ch and "data" in res_ch:
            for e in res_ch["data"]:
                code, u = e.get("name"), e.get("images", {}).get("url_1x")
                etype = str(e.get("emote_type") or "").lower()
                if etype == "follower":
                    sub = "Follower"
                elif etype == "bitstier":
                    sub = "Bits Tier"
                elif etype in ("subscriptions", "sub"):
                    sub = "Subscriber"
                else:
                    sub = "Channel / Special"
                add_pick(code, u, "Twitch", sub)
        res_gl = twitch_helix("GET", "chat/emotes/global", None, return_json=True, silent=True)
        if res_gl and "data" in res_gl:
            for e in res_gl["data"]:
                code, u = e.get("name"), e.get("images", {}).get("url_1x")
                add_pick(code, u, "Twitch", "Global Twitch")
    if kick_state.get("slug"):
        try:
            k_url = f"{KICK_WEB_BASE}/emotes/{urllib.parse.quote(kick_state['slug'])}"
            k_req = urllib.request.Request(k_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"})
            with urllib.request.urlopen(k_req, timeout=5) as resp:
                kdata = json.loads(resp.read().decode("utf-8"))
            groups = kdata if isinstance(kdata, list) else (kdata.get("data") or [])
            for grp in groups:
                gname = str(grp.get("name") or "").strip()
                sub = "Channel Emotes" if (gname.lower() == kick_state["slug"] or grp.get("user_id")) else (gname or "Kick Global")
                for e in (grp.get("emotes") or []):
                    eid, ename = e.get("id"), e.get("name")
                    if eid and ename:
                        eu = f"https://files.kick.com/emotes/{eid}/fullsize"
                        add_pick(ename, eu, "Kick", sub, f"[emote:{eid}:{ename}]")
        except Exception:
            pass
    with lock:
        yt_mem_snap = dict(yt_member_emotes)
    for ycode, yurl in yt_mem_snap.items():
        add_pick(ycode, yurl, "YouTube", "Channel Member Emotes", ycode)
    for yt_emo, yt_sub in YOUTUBE_BUILTIN_EMOTES:
        add_pick(yt_emo, "", "YouTube", yt_sub, yt_emo, glyph=yt_emo)
    stv_sets = [("Global Set", "https://7tv.io/v3/emote-sets/global")]
    if kick_state.get("broadcaster_id"):
        stv_sets.insert(0, ("Kick Channel", f"https://7tv.io/v3/users/kick/{kick_state['broadcaster_id']}"))
    if uid:
        stv_sets.insert(0, ("Twitch Channel", f"https://7tv.io/v3/users/twitch/{uid}"))
    for sub_lbl, url in stv_sets:
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                elist = data.get("emotes") or data.get("emote_set", {}).get("emotes") or []
                for e in elist:
                    name, eid = e.get("name"), e.get("id")
                    if name and eid:
                        u = f"https://cdn.7tv.app/emote/{eid}/1x.webp"
                        new_map[name] = u
                        add_pick(name, u, "7TV", sub_lbl)
        except Exception:
            pass
    bttv_sets = [("Global Set", "https://api.betterttv.net/3/cached/emotes/global")]
    if uid:
        bttv_sets.insert(0, ("Channel Set", f"https://api.betterttv.net/3/cached/users/twitch/{uid}"))
    for sub_lbl, url in bttv_sets:
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                elist = data if isinstance(data, list) else (data.get("channelEmotes", []) + data.get("sharedEmotes", []))
                for e in elist:
                    code, eid = e.get("code"), e.get("id")
                    if code and eid:
                        u = f"https://cdn.betterttv.net/emote/{eid}/1x"
                        new_map[code] = u
                        add_pick(code, u, "BTTV", sub_lbl)
        except Exception:
            pass
    ffz_sets = [("Global Set", "https://api.frankerfacez.com/v1/set/global")]
    if uid:
        ffz_sets.insert(0, ("Channel Set", f"https://api.frankerfacez.com/v1/room/id/{uid}"))
    for sub_lbl, url in ffz_sets:
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for s in data.get("sets", {}).values():
                    for e in s.get("emoticons", []):
                        name, urls = e.get("name"), e.get("urls", {})
                        u = urls.get("1") or urls.get("2")
                        if name and u:
                            full_u = ("https:" + u) if u.startswith("//") else u
                            new_map[name] = full_u
                            add_pick(name, full_u, "FFZ", sub_lbl)
        except Exception:
            pass
    with lock:
        third_party_emotes.clear()
        third_party_emotes.update(new_map)
        picker_emotes[:] = plist

def init_twitch_api():
    tw_auth["token"] = runtime_cfg["twitch_token"]
    if not tw_auth["token"]:
        tw_auth["client_id"] = None
        tw_auth["user_id"] = None
        tw_auth["scopes"] = []
        return
    try:
        req = urllib.request.Request(f"{TW_ID_BASE}/oauth2/validate")
        req.add_header("Authorization", f"OAuth {tw_auth['token']}")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            tw_auth["client_id"] = data.get("client_id")
            tw_auth["user_id"] = data.get("user_id")
            tw_auth["scopes"] = data.get("scopes") or []
        threading.Thread(target=load_twitch_badges, daemon=True).start()
        threading.Thread(target=load_third_party_emotes, daemon=True).start()
    except Exception as e:
        add_msg("TW", "#9147ff", "Token Error", f"Could not validate Twitch token: {e}", is_system=True)

def twitch_helix(method, endpoint, params=None, body=None, return_json=False, silent=False):
    if not tw_auth["client_id"] or not tw_auth["user_id"]:
        return None if return_json else False
    url = f"{TW_API_BASE}/helix/{endpoint}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8") if body else None, method=method)
    req.add_header("Authorization", f"Bearer {tw_auth['token']}")
    req.add_header("Client-Id", tw_auth["client_id"])
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = resp.read().decode("utf-8")
            return (json.loads(raw) if raw else {}) if return_json else True
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="ignore")
        if not silent:
            add_msg("TW", "#9147ff", "API Error", f"{endpoint} ({e.code}): {err_msg or e.reason}", is_system=True)
        return None if return_json else False
    except Exception as e:
        if not silent:
            add_msg("TW", "#9147ff", "API Error", f"{endpoint}: {e}", is_system=True)
        return None if return_json else False

def load_kick_creds():
    kick_state["slug"] = runtime_cfg["kick_channel"]
    kick_state["client_id"] = runtime_cfg["kick_client_id"]
    kick_state["client_secret"] = runtime_cfg["kick_client_secret"]
    if os.path.exists(KICK_TOKEN_FILE):
        try:
            with open(KICK_TOKEN_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if data.get("access_token"):
                    kick_state["token"] = data["access_token"].replace("Bearer ", "").strip()
                if data.get("refresh_token"):
                    kick_state["refresh_token"] = data["refresh_token"].strip()
                if data.get("expires_at"):
                    kick_state["expires_at"] = float(data["expires_at"])
        except Exception:
            pass
    if kick_state.get("refresh_token") and kick_state.get("expires_at", 0) < time.time() + 120:
        refresh_kick_token()

def save_kick_creds(tok_data):
    try:
        os.makedirs(BASE_DIR, exist_ok=True)
        access = str(tok_data.get("access_token") or kick_state.get("token") or "").replace("Bearer ", "").strip()
        refresh = str(tok_data.get("refresh_token") or kick_state.get("refresh_token") or "").strip()
        exp_in = int(tok_data.get("expires_in") or 7200)
        exp_at = time.time() + max(exp_in - 60, 60)
        kick_state["token"] = access
        kick_state["refresh_token"] = refresh
        kick_state["expires_at"] = exp_at
        tmp = KICK_TOKEN_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"access_token": access, "refresh_token": refresh, "expires_at": exp_at}, f, indent=2)
        os.replace(tmp, KICK_TOKEN_FILE)
    except Exception:
        pass

def refresh_kick_token():
    cid = kick_state.get("client_id", "")
    csec = kick_state.get("client_secret", "")
    rtok = kick_state.get("refresh_token", "")
    if not (cid and csec and rtok):
        return False
    with kick_lock:
        try:
            form = urllib.parse.urlencode({
                "grant_type": "refresh_token",
                "client_id": cid,
                "client_secret": csec,
                "refresh_token": rtok
            }).encode("utf-8")
            req = urllib.request.Request(f"{KICK_ID_BASE}/oauth/token", data=form, method="POST")
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            req.add_header("Accept", "application/json")
            req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
            with urllib.request.urlopen(req, timeout=8) as resp:
                tok_data = json.loads(resp.read().decode("utf-8"))
            if tok_data.get("access_token"):
                save_kick_creds(tok_data)
                return True
        except Exception as e:
            add_msg("KICK", "#53fc18", "Kick Error", f"Token refresh failed (visit http://localhost:8000/kick_auth): {e}", is_system=True)
    return False

def build_kick_auth_url():
    cid = kick_state.get("client_id", "")
    if not cid:
        return None
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(24)
    kick_pkce["verifier"] = verifier
    kick_pkce["state"] = state
    qs = urllib.parse.urlencode({
        "response_type": "code",
        "client_id": cid,
        "redirect_uri": runtime_cfg.get("kick_redirect_uri") or DEFAULT_KICK_REDIRECT_URI,
        "scope": KICK_SCOPES,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state
    })
    return f"{KICK_ID_BASE}/oauth/authorize?{qs}"

def exchange_kick_code(code, state):
    if not code or not kick_pkce.get("verifier"):
        return False, "Missing authorization code or PKCE session. Start from /kick_auth."
    if state and kick_pkce.get("state") and state != kick_pkce["state"]:
        return False, "State mismatch—please try /kick_auth again."
    try:
        form = urllib.parse.urlencode({
            "grant_type": "authorization_code",
            "client_id": kick_state["client_id"],
            "client_secret": kick_state["client_secret"],
            "redirect_uri": runtime_cfg.get("kick_redirect_uri") or DEFAULT_KICK_REDIRECT_URI,
            "code": code,
            "code_verifier": kick_pkce["verifier"]
        }).encode("utf-8")
        req = urllib.request.Request(f"{KICK_ID_BASE}/oauth/token", data=form, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        req.add_header("Accept", "application/json")
        req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
        with urllib.request.urlopen(req, timeout=8) as resp:
            tok_data = json.loads(resp.read().decode("utf-8"))
        if tok_data.get("access_token"):
            save_kick_creds(tok_data)
            threading.Thread(target=refresh_kick_channel_info, daemon=True).start()
            return True, "Kick connected and kick_token.json saved!"
        return False, f"Unexpected Kick response: {tok_data}"
    except urllib.error.HTTPError as e:
        return False, f"Kick token exchange error ({e.code}): {e.read().decode('utf-8', errors='ignore')}"
    except Exception as e:
        return False, f"Kick token exchange failed: {e}"

def kick_api(method, endpoint, params=None, body=None, return_json=False, silent=False, _retried=False):
    if kick_state.get("refresh_token") and kick_state.get("expires_at", 0) < time.time() + 60:
        refresh_kick_token()
    tok = kick_state.get("token", "")
    if not tok:
        return None if return_json else False
    url = f"{KICK_API_BASE}/public/v1/{endpoint.lstrip('/')}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8") if body else None, method=method)
    req.add_header("Authorization", f"Bearer {tok}")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = resp.read().decode("utf-8")
            return (json.loads(raw) if raw else {}) if return_json else True
    except urllib.error.HTTPError as e:
        if e.code == 401 and not _retried and refresh_kick_token():
            return kick_api(method, endpoint, params=params, body=body, return_json=return_json, silent=silent, _retried=True)
        err_msg = e.read().decode("utf-8", errors="ignore")
        if not silent:
            add_msg("KICK", "#53fc18", "Kick Error", f"{endpoint} ({e.code}): {err_msg or e.reason}", is_system=True)
        return None if return_json else False
    except Exception as e:
        if not silent:
            add_msg("KICK", "#53fc18", "Kick Error", f"{endpoint}: {e}", is_system=True)
        return None if return_json else False
def snooze_twitch_ad():
    bid = tw_auth.get("user_id")
    if not bid:
        return False, "Twitch not connected."
    res = twitch_helix("POST", "channels/snooze_next_ad", {"broadcaster_id": bid}, return_json=True, silent=True)
    items = (res or {}).get("data") or []
    if items:
        item = items[0]
        sc = int(item.get("snooze_count") or 0)
        nxt = _iso_to_epoch(item.get("next_ad_at")) or 0
        ad_state["tw"]["snooze_count"] = sc
        if nxt > 0:
            ad_state["tw"]["next_at"] = nxt
        add_msg("TW", "#9147ff", "Twitch Ads", f"Snoozed next ad by 5m ({sc} snooze(s) left).", is_alert=True, alert_bg="#0284c7")
        return True, f"Snoozed ({sc} left)"
    log_error("TW_ADS", "Failed to snooze Twitch ad (0 snoozes left or no scheduled ad).")
    return False, "Cannot snooze right now (0 left or no ad scheduled)."

def refresh_ad_schedules():
    now = int(time.time())
    bid = tw_auth.get("user_id")
    if bid:
        res = twitch_helix("GET", "channels/ads", {"broadcaster_id": bid}, return_json=True, silent=True)
        items = (res or {}).get("data") or []
        if items:
            ad = items[0]
            dur = int(ad.get("duration") or 0)
            nxt = _iso_to_epoch(ad.get("next_ad_at")) or 0
            if ad.get("snooze_count") is not None:
                ad_state["tw"]["snooze_count"] = int(ad["snooze_count"])
            if ad.get("snooze_refresh_at"):
                ad_state["tw"]["snooze_refresh_at"] = _iso_to_epoch(ad["snooze_refresh_at"]) or 0
            if nxt > 0:
                if nxt <= now < (nxt + dur):
                    ad_state["tw"]["active_until"] = nxt + dur
                    ad_state["tw"]["next_at"] = 0
                    ad_state["tw"]["duration"] = dur
                elif nxt > now:
                    ad_state["tw"]["next_at"] = nxt
                    ad_state["tw"]["duration"] = dur
                    if ad_state["tw"]["active_until"] <= now:
                        ad_state["tw"]["active_until"] = 0
                else:
                    ad_state["tw"]["next_at"] = 0
                    if ad_state["tw"]["active_until"] <= now:
                        ad_state["tw"]["active_until"] = 0
    if kick_state.get("token") and kick_state.get("live"):
        kres = kick_api("GET", "ads/ad-break-status", return_json=True, silent=True)
        kdata = (kres or {}).get("data") or kres or {}
        if isinstance(kdata, list) and kdata:
            kdata = kdata[0]
        if isinstance(kdata, dict):
            is_act = bool(kdata.get("is_active") or kdata.get("active"))
            rem = int(kdata.get("remaining_seconds") or kdata.get("remaining") or kdata.get("duration") or 0)
            nxt_ep = _iso_to_epoch(kdata.get("next_ad_at") or kdata.get("scheduled_at")) or 0
            if is_act and rem > 0:
                ad_state["kick"]["active_until"] = now + rem
                ad_state["kick"]["next_at"] = 0
                ad_state["kick"]["duration"] = rem
            elif nxt_ep > now:
                ad_state["kick"]["next_at"] = nxt_ep
                if ad_state["kick"]["active_until"] <= now:
                    ad_state["kick"]["active_until"] = 0
            else:
                ad_state["kick"]["next_at"] = 0
                if ad_state["kick"]["active_until"] <= now:
                    ad_state["kick"]["active_until"] = 0

def fetch_kick_rewards():
    out = []
    seen = set()
    def add_rew(title, cost, color):
        t = str(title or "").strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append({"platform": "KICK", "title": t, "cost": cost or 0, "color": color or "#53fc18"})
    if kick_state.get("token"):
        for ep, params in [("channels/rewards", None), ("channels/rewards", {"broadcaster_user_id": kick_state["broadcaster_id"]} if kick_state.get("broadcaster_id") else None), ("rewards", None)]:
            if ep == "channels/rewards" and params is None and out:
                continue
            kres = kick_api("GET", ep, params=params, return_json=True, silent=True)
            for kr in ((kres or {}).get("data") or []):
                if kr.get("is_enabled", True):
                    add_rew(kr.get("title"), kr.get("cost"), kr.get("background_color"))
            if out:
                break
    if not out and kick_state.get("slug"):
        try:
            url = f"{KICK_WEB_BASE}/api/v2/channels/{urllib.parse.quote(kick_state['slug'])}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for kr in (data.get("channel_points") or data.get("rewards") or []):
                if isinstance(kr, dict) and kr.get("is_enabled", True):
                    add_rew(kr.get("title"), kr.get("cost"), kr.get("background_color"))
        except Exception:
            pass
    return sorted(out, key=lambda x: int(x["cost"]) if str(x["cost"]).isdigit() else 0)

def refresh_kick_channel_info():
    slug = kick_state.get("slug", "")
    if not slug:
        kick_state["live"] = False
        kick_state["viewers"] = None
        kick_state["started_at"] = None
        kick_state["title"] = ""
        return
    try:
        url = f"{KICK_WEB_BASE}/api/v2/channels/{urllib.parse.quote(slug)}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, dict):
            if data.get("id"):
                kick_state["broadcaster_id"] = data["id"]
            cr = data.get("chatroom") or {}
            if cr.get("id"):
                kick_state["chatroom_id"] = cr["id"]
            ls = data.get("livestream")
            if isinstance(ls, dict) and ls.get("is_live"):
                kick_state["live"] = True
                kick_state["viewers"] = int(ls.get("viewer_count") or 0)
                kick_state["title"] = ls.get("session_title") or ""
                kick_state["started_at"] = _iso_to_epoch(ls.get("created_at") or ls.get("start_time"))
            else:
                kick_state["live"] = False
                kick_state["viewers"] = None
                kick_state["started_at"] = None
                kick_state["title"] = ""
    except Exception:
        if kick_state.get("token"):
            res = kick_api("GET", "channels", {"slug": slug}, return_json=True, silent=True)
            items = (res or {}).get("data") or []
            if items:
                ch = items[0]
                kick_state["broadcaster_id"] = ch.get("broadcaster_user_id") or kick_state["broadcaster_id"]
                st = ch.get("stream") or {}
                if st.get("is_live"):
                    kick_state["live"] = True
                    kick_state["viewers"] = int(st.get("viewer_count") or 0)
                    kick_state["title"] = ch.get("stream_title") or ""
                    kick_state["started_at"] = _iso_to_epoch(st.get("started_at"))
                else:
                    kick_state["live"] = False
                    kick_state["viewers"] = None
                    kick_state["started_at"] = None

def kick_worker():
    last_slug = ""
    while True:
        slug = kick_state.get("slug", "")
        if not slug:
            time.sleep(60)
            continue
        if slug != last_slug:
            last_slug = slug
            refresh_kick_channel_info()
            threading.Thread(target=load_third_party_emotes, daemon=True).start()
        else:
            refresh_kick_channel_info()
        time.sleep(20)

def parse_kick_roles(sender_obj):
    if not isinstance(sender_obj, dict):
        return []
    roles = []
    ident = sender_obj.get("identity") or {}
    badges = ident.get("badges") or sender_obj.get("badges") or []
    for b in badges:
        btype = str(b.get("type", "")).lower() if isinstance(b, dict) else str(b).lower()
        if btype in ("broadcaster", "owner") and "host" not in roles:
            roles.append("host")
        elif btype in ("moderator", "mod") and "mod" not in roles:
            roles.append("mod")
        elif btype in ("vip", "og") and "vip" not in roles:
            roles.append("vip")
        elif btype in ("subscriber", "sub", "founder", "gifted") and "sub" not in roles:
            roles.append("sub")
    return roles

def _detect_so_command(platform, sender_name, text):
    m = re.match(r"^\s*!(?:so|shoutout)\s+@?([a-zA-Z0-9_.-]+)", str(text or ""), re.IGNORECASE)
    if m:
        target = m.group(1)
        add_activity(platform, target, "SHOUTOUT", f"shouted out @{target} (by {sender_name})!", "#9147ff", persist=False, show_in_chat=False)

def _crosspost_twitch_raid(raider_name, viewers):
    if not runtime_cfg.get("raid_crosspost"):
        return
    tpl = runtime_cfg.get("raid_cross_msg") or DEFAULT_RAID_CROSS_MSG
    streamer_lbl = runtime_cfg.get("twitch_channel") or "Streamer"
    msg = tpl.replace("{streamer}", streamer_lbl).replace("{raider}", str(raider_name)).replace("{viewers}", str(viewers))
    msg = re.sub(r"[\r\n]+", " ", msg).strip()
    if not msg:
        return
    yt = get_yt_client()
    for slot in ["yt1", "yt2"]:
        cid = active_yt[slot]["chat_id"]
        if active_yt[slot]["vid"] and yt and cid:
            try:
                with yt_lock:
                    yt.liveChatMessages().insert(part="snippet", body={"snippet": {"liveChatId": cid, "type": "textMessageEvent", "textMessageDetails": {"messageText": msg[:200]}}}).execute()
            except Exception:
                pass
    if kick_state.get("token") and kick_state.get("live"):
        k_body = {"content": msg[:500], "type": "user"}
        if kick_state.get("broadcaster_id"):
            k_body["broadcaster_user_id"] = int(kick_state["broadcaster_id"])
        kick_api("POST", "chat", body=k_body, silent=True)

kick_pub_key_pem = ""
def verify_kick_webhook_sig(headers, raw_bytes):
    global kick_pub_key_pem
    sig_b64 = headers.get("Kick-Event-Signature", "")
    msg_id = headers.get("Kick-Event-Message-Id", "")
    msg_ts = headers.get("Kick-Event-Message-Timestamp", "")
    if not (sig_b64 and msg_id and msg_ts):
        return False
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        if not kick_pub_key_pem:
            req = urllib.request.Request(f"{KICK_API_BASE}/public/v1/public-key", headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                kd = json.loads(resp.read().decode("utf-8"))
            kick_pub_key_pem = ((kd.get("data") or {}).get("public_key") or kd.get("public_key") or "").strip()
        if not kick_pub_key_pem:
            return False
        pub = serialization.load_pem_public_key(kick_pub_key_pem.encode("utf-8"))
        signed_payload = f"{msg_id}.{msg_ts}.".encode("utf-8") + raw_bytes
        pub.verify(base64.b64decode(sig_b64), signed_payload, padding.PKCS1v15(), hashes.SHA256())
        return True
    except Exception:
        return False

def process_kick_event(ev_type, payload):
    et = str(ev_type or "").lower()
    data = payload.get("data", payload) if isinstance(payload, dict) else {}
    if not isinstance(data, dict):
        return
    if "chat.message.sent" in et or et == "chat":
        mid = str(data.get("message_id") or data.get("id") or "")
        if mid and mid in kick_state["seen"]:
            return
        if mid:
            kick_state["seen"].append(mid)
        sender = data.get("sender") or data.get("user") or {}
        uname = sender.get("username") or sender.get("display_name") or data.get("username") or "Viewer"
        slug = sender.get("slug") or uname.lower()
        uid = str(sender.get("user_id") or sender.get("id") or "")
        ident = sender.get("identity") or {}
        ncolor = ident.get("username_color") or sender.get("color") or "#53fc18"
        content = str(data.get("content") or data.get("message") or "")
        roles = parse_kick_roles(sender)
        rep = data.get("replies_to") or {}
        rep_u = (rep.get("sender") or {}).get("username", "") if isinstance(rep, dict) else ""
        rep_t = rep.get("content", "") if isinstance(rep, dict) else ""
        add_msg("KICK", "#53fc18", uname, content, mid, uid, roles, ncolor, login=slug, reply_user=rep_u, reply_text=rep_t)
        _detect_so_command("KICK", uname, content)
    elif "channel.followed" in et or et == "follow":
        follower = data.get("follower") or data.get("user") or {}
        uname = follower.get("username") or data.get("username") or "Someone"
        add_activity("KICK", uname, "FOLLOW", "followed on Kick!", "#16a34a")
    elif "channel.subscription.new" in et or et == "sub":
        sub_u = data.get("subscriber") or data.get("user") or {}
        uname = sub_u.get("username") or data.get("username") or "Someone"
        add_activity("KICK", uname, "SUB", "subscribed on Kick!", "#15803d")
    elif "channel.subscription.renewal" in et or et == "resub":
        sub_u = data.get("subscriber") or data.get("user") or {}
        uname = sub_u.get("username") or data.get("username") or "Someone"
        mos = data.get("duration") or data.get("months") or 1
        add_activity("KICK", uname, "RESUB", f"resubscribed on Kick ({mos} mo)!", "#15803d")
    elif "channel.subscription.gifts" in et or et == "giftsub":
        gifter = data.get("gifter") or data.get("user") or {}
        uname = "Anonymous" if data.get("is_anonymous") else (gifter.get("username") or data.get("username") or "Someone")
        giftees = data.get("giftees") or []
        cnt = len(giftees) if isinstance(giftees, list) and giftees else int(data.get("quantity") or data.get("total") or 1)
        add_activity("KICK", uname, "GIFT SUB", f"gifted {cnt} Kick sub(s)!", "#db2777")
    elif "kicks.gifted" in et or et == "kicks":
        sender = data.get("sender") or data.get("user") or {}
        uname = sender.get("username") or data.get("username") or "Someone"
        gift = data.get("gift") or {}
        amt = gift.get("amount") or data.get("amount") or 0
        gname = gift.get("name") or "Kicks"
        msg = data.get("message") or ""
        add_activity("KICK", uname, f"{amt} KICKS", f"sent {gname}" + (f": {msg}" if msg else "!"), "#65a30d", raw_msg=msg)
    elif "channel.reward.redemption" in et or et == "reward":
        redeemer = data.get("redeemer") or data.get("user") or {}
        uname = redeemer.get("username") or data.get("username") or "Viewer"
        rew = data.get("reward") or {}
        r_title = rew.get("title") or data.get("reward_title") or "Kick Reward"
        u_in = data.get("user_input") or ""
        add_activity("KICK", uname, "CHANNEL POINT", f"used {r_title}" + (f": {u_in}" if u_in else ""), "#65a30d", reward_title=r_title, raw_msg=u_in)
    elif "livestream.status.updated" in et:
        is_live = bool(data.get("is_live"))
        kick_state["live"] = is_live
        if is_live:
            kick_state["started_at"] = _iso_to_epoch(data.get("started_at")) or int(time.time())
        else:
            kick_state["started_at"] = None
            kick_state["viewers"] = None

def lookup_twitch_user(login_or_name):
    clean = login_or_name.lstrip("@").strip().lower()
    if not clean:
        return None
    res = twitch_helix("GET", "users", {"login": clean}, return_json=True, silent=True)
    data = res.get("data", []) if res else []
    return data[0] if data else None

def get_user_profile_card(platform, login, user_id):
    clean_login = (login or "").lstrip("@").strip().lower()
    cache_key = f"{platform}:{user_id or clean_login}"
    now = time.time()
    with lock:
        cached = user_info_cache.get(cache_key)
        if cached and (now - cached["ts"] < 300):
            user_info_cache.move_to_end(cache_key)
            return cached["data"]
    info = {"platform": platform, "login": clean_login, "user_id": user_id, "created_at": "", "followed_at": ""}
    if platform == "TW" and (user_id or clean_login):
        params = {"id": user_id} if user_id else {"login": clean_login}
        u_res = twitch_helix("GET", "users", params, return_json=True, silent=True)
        u_list = u_res.get("data", []) if u_res else []
        if u_list:
            u = u_list[0]
            info["user_id"] = u.get("id", user_id)
            info["login"] = u.get("login", clean_login)
            c_raw = u.get("created_at", "")
            if c_raw:
                info["created_at"] = c_raw[:10]
            bid = tw_auth.get("user_id")
            if bid and info["user_id"] and str(bid) != str(info["user_id"]):
                f_res = twitch_helix("GET", "channels/followers", {"broadcaster_id": bid, "user_id": info["user_id"]}, return_json=True, silent=True)
                f_list = f_res.get("data", []) if f_res else []
                if f_list and f_list[0].get("followed_at"):
                    info["followed_at"] = f_list[0]["followed_at"][:10]
    with lock:
        user_info_cache[cache_key] = {"ts": now, "data": info}
        if len(user_info_cache) > 100:
            user_info_cache.popitem(last=False)
    return info

def _norm_name(s):
    return re.sub(r"[^a-z0-9]+", "", str(s).replace("’", "'").replace("“", '"').replace("”", '"').strip().lower())

def fetch_bot_commands():
    engine = runtime_cfg["bot_platform"]
    out = []
    if engine == "streamerbot":
        req = urllib.request.Request(f"{SB_API_BASE}/GetActions")
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        actions = data.get("actions", data) if isinstance(data, dict) else data
        for act in (actions or []):
            if act.get("enabled", True):
                aname = str(act.get("name", "")).strip()
                if aname:
                    out.append({"label": aname[:18], "text": f"!sb:{aname}", "type": "Action"})
        return out
    if engine in ("streamelements", "none"):
        return [
            {"label": "Discord", "text": "!discord", "type": "Chat Command"},
            {"label": "Socials", "text": "!socials", "type": "Chat Command"},
            {"label": "Lurk", "text": "!lurk", "type": "Chat Command"},
            {"label": "Uptime", "text": "!uptime", "type": "Chat Command"},
            {"label": "Watchtime", "text": "!watchtime", "type": "Chat Command"},
            {"label": "Points", "text": "!points", "type": "Chat Command"},
            {"label": "Leaderboard", "text": "!top", "type": "Chat Command"},
            {"label": "Commands", "text": "!commands", "type": "Chat Command"}
        ]
    skip, page_size = 0, 250
    while True:
        req = urllib.request.Request(f"{MIU_API_BASE}/commands?skip={skip}&pageSize={page_size}")
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        batch = data.get("Commands", data) if isinstance(data, dict) else data
        if not batch:
            break
        for cmd in batch:
            if not cmd.get("IsEnabled", True):
                continue
            cname = str(cmd.get("Name", "")).strip()
            ctype = str(cmd.get("Type", "")).strip()
            trigs = cmd.get("Triggers") or []
            trig_txt = ""
            if isinstance(trigs, list) and trigs:
                t0 = str(trigs[0]).strip()
                if t0:
                    trig_txt = t0 if t0.startswith("!") else f"!{t0}"
            if not trig_txt and "chat" in ctype.lower() and cname:
                trig_txt = cname if cname.startswith("!") else f"!{cname.split()[0].lower()}"
            if trig_txt and cname:
                out.append({"label": cname[:18], "text": trig_txt, "type": ctype or "Command"})
        if len(batch) < page_size:
            break
        skip += page_size
    return out

def trigger_streamerbot_action(action_name, args="", username="", special_ids=None):
    req = urllib.request.Request(f"{SB_API_BASE}/GetActions")
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    actions = data.get("actions", data) if isinstance(data, dict) else data
    exact_target, norm_target = action_name.strip().lower(), _norm_name(action_name)
    chosen_id = None
    for act in (actions or []):
        if not act.get("enabled", True):
            continue
        aname = str(act.get("name", "")).strip()
        if aname.lower() == exact_target or _norm_name(aname) == norm_target:
            chosen_id = act.get("id")
            break
    if not chosen_id:
        near = [str(a.get("name", "")) for a in (actions or []) if norm_target and (norm_target in _norm_name(a.get("name", "")) or _norm_name(a.get("name", "")) in norm_target)][:5]
        raise Exception(f"No Streamer.bot action found named '{action_name}'." + (f" Closest: {', '.join(near)}" if near else ""))
    sb_args = {
        "user": str(username or runtime_cfg["twitch_channel"]),
        "rawInput": str(args or ""),
        "rewardName": str(action_name)
    }
    if isinstance(special_ids, dict):
        for k, v in special_ids.items():
            sb_args[str(k)] = str(v)
    payload = {
        "action": {"id": chosen_id, "name": action_name},
        "args": sb_args
    }
    post_req = urllib.request.Request(
        f"{SB_API_BASE}/DoAction",
        data=json.dumps(payload).encode("utf-8"),
        method="POST"
    )
    post_req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(post_req, timeout=5):
        pass

def trigger_bot_command(reward_title, args="", prefer_type="", username="", special_ids=None, plat="TW"):
    engine = runtime_cfg["bot_platform"]
    raw_target = REWARD_TO_MIU_COMMAND.get(reward_title, reward_title).strip()
    if engine in ("streamelements", "none"):
        chat_cmd = raw_target if raw_target.startswith("!") else f"!{raw_target.lower().replace(' ', '')}"
        full_line = f"{chat_cmd} {args}".strip()[:500]
        if runtime_cfg["twitch_channel"]:
            send_twitch_irc(f"PRIVMSG #{runtime_cfg['twitch_channel']} :{full_line}\r\n")
        if kick_state.get("token") and str(plat).upper() == "KICK":
            kick_api("POST", "chat", body={"content": full_line, "type": "user"}, silent=True)
        return
    if engine == "streamerbot":
        trigger_streamerbot_action(raw_target, args=args, username=username, special_ids=special_ids)
        return
    exact_target, norm_target = raw_target.lower(), _norm_name(raw_target)
    all_commands, skip, page_size = [], 0, 250
    while True:
        req = urllib.request.Request(f"{MIU_API_BASE}/commands?skip={skip}&pageSize={page_size}")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        batch = data.get("Commands", data) if isinstance(data, dict) else data
        if not batch:
            break
        all_commands.extend(batch)
        if len(batch) < page_size:
            break
        skip += page_size
    match_id, fallback_id = None, None
    for cmd in all_commands:
        if not cmd.get("IsEnabled", True):
            continue
        c_name, c_type = str(cmd.get("Name", "")).strip(), str(cmd.get("Type", "")).lower()
        if c_name.lower() == exact_target or _norm_name(c_name) == norm_target:
            if not fallback_id:
                fallback_id = cmd.get("ID")
            if prefer_type and prefer_type in c_type:
                match_id = cmd.get("ID")
                break
            elif not prefer_type and ("channelpoint" in c_type or "reward" in c_type or "event" in c_type):
                match_id = cmd.get("ID")
                break
    chosen_id = match_id or fallback_id
    if not chosen_id:
        near = [str(c.get("Name", "")) for c in all_commands if norm_target and (norm_target in _norm_name(c.get("Name", "")) or _norm_name(c.get("Name", "")) in norm_target)][:5]
        raise Exception(f"No Mix It Up command found named '{raw_target}'." + (f" Closest: {', '.join(near)}" if near else ""))
    miu_plat = "Kick" if str(plat).upper() == "KICK" else "Twitch"
    payload = {
        "Platform": miu_plat,
        "Arguments": str(args),
        "IgnoreRequirements": False
    }
    if username:
        payload["Username"] = str(username)
    if special_ids:
        payload["SpecialIdentifiers"] = special_ids
    post_req = urllib.request.Request(
        f"{MIU_API_BASE}/commands/{chosen_id}",
        data=json.dumps(payload).encode("utf-8"),
        method="POST"
    )
    post_req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(post_req, timeout=5):
            pass
    except Exception:
        if miu_plat != "Twitch":
            payload["Platform"] = "Twitch"
            post_req2 = urllib.request.Request(f"{MIU_API_BASE}/commands/{chosen_id}", data=json.dumps(payload).encode("utf-8"), method="POST")
            post_req2.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(post_req2, timeout=5):
                pass
        else:
            raise

def init_youtube_creds():
    creds = None
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception:
            creds = None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds or not creds.valid:
            creds = InstalledAppFlow.from_client_secrets_file(SECRET_FILE, SCOPES).run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return creds

def get_yt_client():
    global _yt_service
    if not yt_creds:
        return None
    with yt_lock:
        if yt_creds.expired and yt_creds.refresh_token:
            try:
                yt_creds.refresh(Request())
                with open(TOKEN_FILE, "w") as f:
                    f.write(yt_creds.to_json())
                _yt_service = None
            except Exception:
                pass
        if _yt_service is None:
            _yt_service = build("youtube", "v3", credentials=yt_creds, cache_discovery=False)
        return _yt_service

def get_live_counts():
    refresh_ad_schedules()
    counts = {
        "tw": None, "tw_start": None,
        "yt1": None, "yt1_title": active_yt["yt1"]["title"], "yt1_start": active_yt["yt1"]["started_at"], "yt1_connected": bool(active_yt["yt1"]["vid"] and active_yt["yt1"]["connected"]),
        "yt2": None, "yt2_title": active_yt["yt2"]["title"], "yt2_start": active_yt["yt2"]["started_at"], "yt2_connected": bool(active_yt["yt2"]["vid"] and active_yt["yt2"]["connected"]),
        "kick": kick_state["viewers"] if kick_state["live"] else None,
        "kick_title": kick_state["title"],
        "kick_start": kick_state["started_at"] if kick_state["live"] else None,
        "kick_configured": bool(kick_state["slug"]),
        "ads": {"tw": dict(ad_state["tw"]), "kick": dict(ad_state["kick"])}
    }
    bid = tw_auth.get("user_id")
    if bid:
        res = twitch_helix("GET", "streams", {"user_id": bid}, return_json=True, silent=True)
        if res and res.get("data"):
            st = res["data"][0]
            counts["tw"] = st.get("viewer_count", 0)
            counts["tw_start"] = _iso_to_epoch(st.get("started_at"))
    yt = get_yt_client()
    vids = [active_yt[s]["vid"] for s in ["yt1", "yt2"] if active_yt[s]["vid"]]
    vmap = {}
    if yt and vids:
        try:
            with yt_lock:
                res = yt.videos().list(part="liveStreamingDetails", id=",".join(vids)).execute()
            vmap = {item["id"]: item.get("liveStreamingDetails", {}) for item in res.get("items", [])}
        except Exception:
            pass
    for s in ["yt1", "yt2"]:
        v = active_yt[s]["vid"]
        if v:
            details = vmap.get(v) or {}
            if details.get("actualEndTime"):
                active_yt[s]["vid"] = None
                active_yt[s]["chat_id"] = None
                active_yt[s]["connected"] = False
                active_yt[s]["started_at"] = None
                runtime_cfg[f"{s}_vid"] = ""
                save_runtime_config()
                continue
            actual_start = _iso_to_epoch(details.get("actualStartTime"))
            if actual_start:
                active_yt[s]["started_at"] = actual_start
                counts[f"{s}_start"] = actual_start
            if details.get("concurrentViewers") is not None:
                counts[s] = int(details["concurrentViewers"])
            elif active_yt[s]["connected"] and actual_start:
                counts[s] = 0
    return counts

def _is_vertical_yt(item, stream_map):
    snip = item.get("snippet", {})
    txt = f"{snip.get('title', '')} {snip.get('description', '')}".lower()
    if any(k in txt for k in ["vertical", "vert", "shorts", "#shorts", "9:16", "portrait"]):
        return True
    bs_id = item.get("contentDetails", {}).get("boundStreamId", "")
    st = stream_map.get(bs_id) or {}
    cdn = st.get("cdn", {})
    res_str = str(cdn.get("resolution", "")).lower()
    if "1080x1920" in res_str or "720x1280" in res_str or "vertical" in res_str:
        return True
    return False

def find_my_yt_broadcasts():
    yt = get_yt_client()
    if not yt:
        return []
    found, seen, bound_ids = [], set(), []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=12)
    for status in ["active", "upcoming"]:
        try:
            with yt_lock:
                res = yt.liveBroadcasts().list(part="id,snippet,contentDetails,status", broadcastStatus=status, broadcastType="all", maxResults=15).execute()
            for item in res.get("items", []):
                vid = item.get("id")
                if not vid or vid in seen:
                    continue
                snip = item.get("snippet", {})
                sched_str = snip.get("scheduledStartTime", "")
                if status == "upcoming":
                    if not sched_str:
                        continue
                    try:
                        sched_dt = datetime.fromisoformat(sched_str.replace("Z", "+00:00"))
                        if sched_dt < cutoff:
                            continue
                    except Exception:
                        pass
                seen.add(vid)
                bs_id = item.get("contentDetails", {}).get("boundStreamId", "")
                if bs_id:
                    bound_ids.append(bs_id)
                found.append({"vid": vid, "title": snip.get("title", vid), "status": status, "sched": sched_str, "raw": item})
        except Exception as e:
            add_msg("YT1", "#ff0033", "YouTube Auto-Find", f"Lookup error ({status}): {e}", is_system=True)
    stream_map = {}
    if bound_ids:
        try:
            with yt_lock:
                sres = yt.liveStreams().list(part="id,cdn", id=",".join(bound_ids[:10])).execute()
            stream_map = {s["id"]: s for s in sres.get("items", [])}
        except Exception:
            pass
    found.sort(key=lambda x: (0 if x["status"] == "active" else 1, x["sched"]))
    top = found[:2]
    top.sort(key=lambda x: 1 if _is_vertical_yt(x["raw"], stream_map) else 0)
    return top
def bump_state():
    global state_rev
    state_rev += 1

def parse_twitch_emotes(emotes_tag):
    emote_map = {}
    if not emotes_tag:
        return emote_map
    for part in emotes_tag.split("/"):
        if ":" not in part:
            continue
        eid, positions = part.split(":", 1)
        for pos in positions.split(","):
            if "-" in pos:
                s, e = pos.split("-", 1)
                emote_map[(int(s), int(e))] = f"https://static-cdn.jtvnw.net/emoticons/v2/{eid}/default/dark/1.0"
    return emote_map

def parse_twitch_badge_list(badges_tag):
    if not badges_tag:
        return []
    out = []
    with lock:
        bmap = dict(twitch_badge_map)
    for item in badges_tag.split(","):
        if item in bmap:
            out.append(bmap[item])
    return out

def build_rich_text(text, tw_emote_positions=None, yt_runs=None):
    if yt_runs:
        out = []
        with lock:
            local_emotes = dict(third_party_emotes)
        for r in yt_runs:
            if isinstance(r, dict) and r.get("url"):
                out.append({"t": "e", "alt": r.get("txt", ""), "url": r["url"]})
            else:
                chunk = r.get("txt", "") if isinstance(r, dict) else str(r)
                for tok in re.split(r"(\s+)", chunk):
                    if tok in local_emotes:
                        out.append({"t": "e", "alt": tok, "url": local_emotes[tok]})
                    elif tok:
                        out.append({"t": "s", "v": tok})
        return out
    segments = []
    if tw_emote_positions:
        idx = 0
        for (s, e), url in sorted(tw_emote_positions.items()):
            if s > idx:
                segments.append(("text", text[idx:s]))
            segments.append(("emote", (text[s:e+1], url)))
            idx = e + 1
        if idx < len(text):
            segments.append(("text", text[idx:]))
    else:
        segments.append(("text", text))
    out = []
    with lock:
        local_emotes = dict(third_party_emotes)
    for kind, val in segments:
        if kind == "emote":
            out.append({"t": "e", "alt": val[0], "url": val[1]})
        else:
            for tok in re.split(r"(\s+)", val):
                m_kick = re.fullmatch(r"\[emote:(\d+):([^\]]+)\]", tok)
                if m_kick:
                    kid, kname = m_kick.group(1), m_kick.group(2)
                    kurl = f"https://files.kick.com/emotes/{kid}/fullsize"
                    out.append({"t": "e", "alt": kname, "url": kurl})
                elif tok in local_emotes:
                    out.append({"t": "e", "alt": tok, "url": local_emotes[tok]})
                elif tok:
                    out.append({"t": "s", "v": tok})
    return out

def tts_worker():
    ps_proc = None
    last_vol = -1
    while True:
        item = tts_queue.get()
        if isinstance(item, tuple) and item[0] == "VOL":
            vol_val = max(0, min(100, int(item[1])))
            try:
                if ps_proc and ps_proc.poll() is None:
                    ps_proc.stdin.write(f"__VOL__:{vol_val}\n")
                    ps_proc.stdin.flush()
                    last_vol = vol_val
            except Exception:
                ps_proc = None
            continue
        if not tts_enabled:
            continue
        clean = re.sub(r"https?://\S+", "link", str(item))
        clean = re.sub(r"[^\w\s.,!?'-]", "", clean).strip()
        if not clean:
            continue
        try:
            if ps_proc is None or ps_proc.poll() is not None:
                init_cmd = "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; while ($line = [Console]::In.ReadLine()) { if ($line.StartsWith('__VOL__:')) { $s.Volume = [int]$line.Substring(8) } else { $s.Speak($line) } }"
                ps_proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", init_cmd],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=0x08000000, text=True, encoding="utf-8"
                )
                last_vol = -1
            if tts_volume != last_vol:
                ps_proc.stdin.write(f"__VOL__:{max(0, min(100, int(tts_volume)))}\n")
                last_vol = tts_volume
            ps_proc.stdin.write(clean + "\n")
            ps_proc.stdin.flush()
        except Exception:
            ps_proc = None

def enqueue_tts(text):
    if tts_enabled and tts_queue.qsize() < 15:
        tts_queue.put(text)

def add_msg(platform, plat_color, user, text, msg_id="", user_id="", roles=None, name_color=None, is_alert=False, alert_bg="", is_automod=False, is_system=False, emotes_tag="", login="", is_first=False, reply_user="", reply_text="", badge_imgs=None, yt_runs=None, is_action=False):
    clean_u = (login or user).lower().lstrip("@")
    if clean_u in runtime_cfg["ignored_users"]:
        return
    if str(text or "").startswith("\U0001f4cc PINNED ("):
        return
    if user in SYSTEM_SENDERS:
        is_system = True
        log_error(f"{platform}:{user}", text)
    is_bot = clean_u in runtime_cfg["bot_users"]
    if not is_alert and not is_system:
        track_viewer(platform, user, clean_u, user_id, roles, is_lurker=is_bot)
    tw_ch = runtime_cfg["twitch_channel"]
    is_mention = (not is_alert and not is_system and ((tw_ch and tw_ch in text.lower()) or (kick_state["slug"] and kick_state["slug"] in text.lower())))
    is_raider = False
    if not is_alert and not is_system and platform == "TW" and clean_u in session_raiders:
        session_raiders.discard(clean_u)
        is_raider = True
    rich = build_rich_text(text, parse_twitch_emotes(emotes_tag), yt_runs=yt_runs) if not is_alert else [{"t": "s", "v": text}]
    ts_str = time.strftime("%I:%M %p").lstrip("0")
    date_str = time.strftime("%b %d").replace(" 0", " ")
    mid_num = next_id()
    with lock:
        messages.append({
            "id": mid_num, "ts": ts_str, "date": date_str,
            "platform": platform, "plat_color": plat_color, "name_color": name_color or plat_color,
            "user": user, "login": clean_u, "text": text, "rich": rich, "msg_id": msg_id, "user_id": user_id,
            "roles": roles or [], "badges": badge_imgs or [], "is_alert": is_alert, "alert_bg": alert_bg,
            "is_automod": is_automod, "is_system": is_system, "is_bot": is_bot, "is_mention": is_mention,
            "is_first": bool(is_first), "is_raider": is_raider, "is_action": bool(is_action),
            "reply_user": reply_user, "reply_text": reply_text
        })
        if len(messages) > 150:
            del messages[:-150]
        if deleted_ids:
            oldest_id = messages[0]["id"]
            deleted_ids[:] = [i for i in deleted_ids if i >= oldest_id]
        bump_state()
    if not is_system and not is_bot and "host" not in (roles or []):
        spoken = f"{user} {text}" if is_alert else f"{user} says {text}"
        enqueue_tts(spoken)

def mark_deleted(msg_id="", user_id="", internal_id=0):
    with lock:
        for m in messages:
            if (internal_id and m.get("id") == internal_id) or (msg_id and m.get("msg_id") == msg_id) or (user_id and m.get("user_id") == user_id):
                if m["id"] not in deleted_ids:
                    deleted_ids.append(m["id"])
        if len(deleted_ids) > 200:
            del deleted_ids[:-200]
        bump_state()

def unmark_deleted(user_id=""):
    if not user_id:
        return
    with lock:
        uid_map = {m["id"] for m in messages if m.get("user_id") == user_id}
        deleted_ids[:] = [i for i in deleted_ids if i not in uid_map]
        bump_state()

def add_activity(platform, user, badge_text, detail, color, persist=True, show_in_chat=True, reward_title="", raw_msg=""):
    if user.lower().lstrip("@") in runtime_cfg["ignored_users"]:
        return
    now_str = time.strftime("%b %d, %I:%M %p").replace(" 0", " ")
    aid_num = next_id()
    with lock:
        activities.append({
            "id": aid_num, "platform": platform, "user": user, "badge": badge_text,
            "detail": detail, "color": color, "time": now_str, "persist": persist,
            "reward_title": reward_title, "raw_msg": raw_msg
        })
        if len(activities) > 200:
            del activities[:-200]
        if persist:
            save_activities(activities)
        bump_state()
    if badge_text == "BOT ERROR":
        log_error(f"{platform}:BOT", detail)
    if show_in_chat:
        add_msg(platform, color, user, f"[{badge_text}] {detail}".strip(), roles=[], name_color="#ffffff", is_alert=True, alert_bg=color)

def parse_twitch_roles(tags):
    b_str = tags.get("badges", "")
    if "broadcaster/" in b_str:
        return ["host"]
    roles = []
    if "moderator/" in b_str:
        roles.append("mod")
    if "vip/" in b_str:
        roles.append("vip")
    if "subscriber/" in b_str or "founder/" in b_str:
        roles.append("sub")
    return roles

def update_stream_info(title_txt="", game_txt="", targets=None):
    tgts = targets or {"tw": True, "yt1": True, "yt2": True, "kick": True}
    title_clean = str(title_txt or "").strip()
    game_clean = str(game_txt or "").strip()
    updated = []
    if tgts.get("tw") and tw_auth.get("user_id"):
        bid = tw_auth["user_id"]
        body = {}
        if title_clean:
            body["title"] = title_clean[:140]
        if game_clean:
            g_res = twitch_helix("GET", "games", {"name": game_clean}, return_json=True, silent=True)
            g_list = (g_res or {}).get("data") or []
            if not g_list:
                s_res = twitch_helix("GET", "search/categories", {"query": game_clean, "first": 1}, return_json=True, silent=True)
                g_list = (s_res or {}).get("data") or []
            if g_list:
                body["game_id"] = g_list[0]["id"]
        if body and twitch_helix("PATCH", "channels", {"broadcaster_id": bid}, body):
            updated.append("Twitch")
    if tgts.get("kick") and kick_state.get("token"):
        kbody = {}
        if title_clean:
            kbody["stream_title"] = title_clean[:140]
        if game_clean:
            kc_res = kick_api("GET", "categories", {"q": game_clean}, return_json=True, silent=True)
            kc_list = (kc_res or {}).get("data") or []
            if kc_list and kc_list[0].get("id"):
                kbody["category_id"] = kc_list[0]["id"]
        if kbody and kick_api("PATCH", "channels", body=kbody, silent=True):
            if title_clean:
                kick_state["title"] = title_clean
            updated.append("Kick")
    yt = get_yt_client()
    for slot, lbl in [("yt1", "YouTube (Horiz)"), ("yt2", "YouTube (Vert)")]:
        vid = active_yt[slot]["vid"]
        if tgts.get(slot) and yt and vid and title_clean:
            try:
                with yt_lock:
                    bres = yt.liveBroadcasts().list(part="snippet", id=vid).execute()
                    items = bres.get("items") or []
                    if items:
                        snip = items[0]["snippet"]
                        snip["title"] = title_clean[:100]
                        yt.liveBroadcasts().update(part="snippet", body={"id": vid, "snippet": snip}).execute()
                        active_yt[slot]["title"] = title_clean[:100]
                        updated.append(lbl)
            except Exception as e:
                add_msg(slot.upper(), "#ff0033", "YouTube Send Error", f"Title update failed: {e}", is_system=True)
    if updated:
        parts = []
        if title_clean:
            parts.append(f"Title: {title_clean}")
        if game_clean:
            parts.append(f"Category: {game_clean}")
        add_msg("TW", "#9147ff", "Stream Info", f"Updated {', '.join(updated)} ({' | '.join(parts)})", is_alert=True, alert_bg="#7e22ce")
    return updated

def execute_twitch_slash(raw_text):
    parts = raw_text.strip().split(None, 1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""
    bid = tw_auth.get("user_id")
    tw_ch = runtime_cfg["twitch_channel"]
    if not bid:
        add_msg("TW", "#9147ff", "Twitch Command", "Twitch API not initialized.", is_system=True)
        return

    if cmd == "/raid":
        u = lookup_twitch_user(arg)
        if not u:
            add_activity("TW", arg or "Unknown", "RAID OFFLINE", f"Could not find Twitch channel '{arg}'.", "#dc2626", persist=True, show_in_chat=False)
            add_msg("TW", "#9147ff", "Raid", f"Could not find Twitch user '{arg}'.", is_system=True)
            return
        t_disp = u.get("display_name", arg)
        url = f"{TW_API_BASE}/helix/raids?" + urllib.parse.urlencode({"from_broadcaster_id": bid, "to_broadcaster_id": u["id"]})
        req = urllib.request.Request(url, method="POST")
        req.add_header("Authorization", f"Bearer {tw_auth['token']}")
        req.add_header("Client-Id", tw_auth["client_id"])
        try:
            with urllib.request.urlopen(req, timeout=6):
                pass
            rr = [x for x in runtime_cfg.get("recent_raids", []) if x.lower() != t_disp.lower()]
            runtime_cfg["recent_raids"] = ([t_disp] + rr)[:6]
            save_runtime_config()
            add_activity("TW", t_disp, "OUTGOING RAID", f"Raid started to {t_disp}! (90s countdown)", "#059669", persist=True, show_in_chat=False)
            add_msg("TW", "#10b981", "Raid", f"\U0001f680 Outgoing raid started to {t_disp}! (90s countdown)", is_alert=True, alert_bg="#059669")
        except urllib.error.HTTPError as e:
            err_raw = e.read().decode("utf-8", errors="ignore")
            low_e = err_raw.lower()
            if "cannot be raided" in low_e or "disabled" in low_e:
                add_activity("TW", t_disp, "RAID BLOCKED", f"{t_disp} has raids disabled! (Do not raid)", "#dc2626", persist=True, show_in_chat=False)
            elif "offline" in low_e or "not live" in low_e:
                add_activity("TW", t_disp, "RAID OFFLINE", f"{t_disp} is offline on Twitch.", "#d97706", persist=True, show_in_chat=False)
            else:
                add_activity("TW", t_disp, "RAID ERROR", f"Raid to {t_disp} failed ({e.code}): {err_raw[:140]}", "#dc2626", persist=True, show_in_chat=False)
            add_msg("TW", "#dc2626", "Raid", f"Raid to {t_disp} rejected: {err_raw or e.reason}", is_system=True)
        except Exception as e:
            add_activity("TW", t_disp, "RAID ERROR", f"Raid to {t_disp} failed: {e}", "#dc2626", persist=True, show_in_chat=False)
            add_msg("TW", "#dc2626", "Raid", f"Raid error: {e}", is_system=True)
    elif cmd == "/unraid":
        if twitch_helix("DELETE", "raids", {"broadcaster_id": bid}):
            add_msg("TW", "#9147ff", "Raid", "Outgoing Twitch raid cancelled.", is_alert=True, alert_bg="#b45309")
    elif cmd == "/title" and arg:
        if twitch_helix("PATCH", "channels", {"broadcaster_id": bid}, {"title": arg}):
            add_msg("TW", "#9147ff", "Twitch Command", f"Stream title updated to: {arg}", is_alert=True, alert_bg="#7e22ce")
        if kick_state.get("token"):
            kick_api("PATCH", "channels", body={"stream_title": arg}, silent=True)
    elif cmd == "/game" and arg:
        g_res = twitch_helix("GET", "games", {"name": arg}, return_json=True, silent=True)
        g_list = g_res.get("data", []) if g_res else []
        if not g_list:
            s_res = twitch_helix("GET", "search/categories", {"query": arg, "first": 1}, return_json=True, silent=True)
            g_list = s_res.get("data", []) if s_res else []
        if not g_list:
            add_msg("TW", "#9147ff", "Twitch Command", f"Category '{arg}' not found.", is_system=True)
            return
        if twitch_helix("PATCH", "channels", {"broadcaster_id": bid}, {"game_id": g_list[0]["id"]}):
            add_msg("TW", "#9147ff", "Twitch Command", f"Category changed to: {g_list[0]['name']}", is_alert=True, alert_bg="#7e22ce")
        if kick_state.get("token"):
            kc_res = kick_api("GET", "categories", {"q": arg}, return_json=True, silent=True)
            kc_list = (kc_res or {}).get("data") or []
            if kc_list and kc_list[0].get("id"):
                kick_api("PATCH", "channels", body={"category_id": kc_list[0]["id"]}, silent=True)
    elif cmd == "/marker":
        m_res = twitch_helix("POST", "streams/markers", body={"user_id": bid, "description": arg[:140]}, return_json=True)
        if m_res and m_res.get("data"):
            pos = m_res["data"][0].get("position_seconds", 0)
            add_msg("TW", "#9147ff", "Twitch Command", f"Stream marker created at {pos}s" + (f" ({arg})" if arg else ""), is_alert=True, alert_bg="#0284c7")
    elif cmd == "/commercial":
        sec = int(arg) if arg.isdigit() else 30
        if twitch_helix("POST", "channels/commercial", body={"broadcaster_id": bid, "length": sec}, return_json=True) is not None:
            ad_state["tw"]["active_until"] = int(time.time()) + sec
            ad_state["tw"]["duration"] = sec
            add_activity("TW", "Twitch Ads", "AD BREAK", f"Started {sec}s commercial break!", "#0284c7", persist=False, show_in_chat=False)
            add_msg("TW", "#9147ff", "Twitch Command", f"Started {sec}s commercial break.", is_alert=True, alert_bg="#0284c7")
    elif cmd in ["/announce", "/announceblue", "/announcegreen", "/announceorange", "/announcepurple"] and arg:
        cmap = {"/announce": "primary", "/announceblue": "blue", "/announcegreen": "green", "/announceorange": "orange", "/announcepurple": "purple"}
        twitch_helix("POST", "chat/announcements", {"broadcaster_id": bid, "moderator_id": bid}, {"message": arg[:500], "color": cmap[cmd]})
    elif cmd == "/clear":
        global pinned_msg
        with lock:
            pinned_msg = None
            bump_state()
        twitch_helix("DELETE", "moderation/chat", {"broadcaster_id": bid, "moderator_id": bid})
        if kick_state.get("token"):
            kick_api("POST", "chat", body={"content": "/clear", "type": "bot"}, silent=True)
    elif cmd in ["/shield", "/shieldoff"]:
        val = (cmd == "/shield")
        if twitch_helix("PUT", "moderation/shield_mode", {"broadcaster_id": bid, "moderator_id": bid}, {"is_active": val}):
            chat_modes["shield"] = val
            bump_state()
            add_msg("TW", "#9147ff", "Twitch Command", f"Shield Mode {'enabled' if val else 'disabled'}.", is_alert=True, alert_bg="#b45309")
    elif cmd in ["/slow", "/slowoff"]:
        val = (cmd == "/slow")
        sec = int(arg) if (val and arg.isdigit()) else 10
        if twitch_helix("PATCH", "chat/settings", {"broadcaster_id": bid, "moderator_id": bid}, {"slow_mode": val, "slow_mode_wait_time": sec}):
            chat_modes["slow"] = val
            bump_state()
            add_msg("TW", "#9147ff", "Twitch Command", f"Slow Mode {'enabled (' + str(sec) + 's)' if val else 'disabled'}.", is_alert=True, alert_bg="#7e22ce")
        if kick_state.get("token"):
            kick_api("POST", "chat", body={"content": f"/slow {sec}" if val else "/slowoff", "type": "bot"}, silent=True)
    elif cmd in ["/emoteonly", "/emoteonlyoff"]:
        val = (cmd == "/emoteonly")
        if twitch_helix("PATCH", "chat/settings", {"broadcaster_id": bid, "moderator_id": bid}, {"emote_mode": val}):
            chat_modes["emote"] = val
            bump_state()
            add_msg("TW", "#9147ff", "Twitch Command", f"Emote-Only Mode {'enabled' if val else 'disabled'}.", is_alert=True, alert_bg="#7e22ce")
        if kick_state.get("token"):
            kick_api("POST", "chat", body={"content": "/emoteonly" if val else "/emoteonlyoff", "type": "bot"}, silent=True)
    elif cmd in ["/subscribers", "/subscribersoff"]:
        val = (cmd == "/subscribers")
        if twitch_helix("PATCH", "chat/settings", {"broadcaster_id": bid, "moderator_id": bid}, {"subscriber_mode": val}):
            chat_modes["sub"] = val
            bump_state()
            add_msg("TW", "#9147ff", "Twitch Command", f"Sub-Only Mode {'enabled' if val else 'disabled'}.", is_alert=True, alert_bg="#7e22ce")
        if kick_state.get("token"):
            kick_api("POST", "chat", body={"content": "/subscribers" if val else "/subscribersoff", "type": "bot"}, silent=True)
    elif cmd in ["/followers", "/followersoff"]:
        val = (cmd == "/followers")
        mins = int(arg) if (val and arg.isdigit()) else 10
        if twitch_helix("PATCH", "chat/settings", {"broadcaster_id": bid, "moderator_id": bid}, {"follower_mode": val, "follower_mode_duration": mins}):
            add_msg("TW", "#9147ff", "Twitch Command", f"Follower-Only Mode {'enabled (' + str(mins) + 'm)' if val else 'disabled'}.", is_alert=True, alert_bg="#7e22ce")
    elif cmd in ["/uniquechat", "/uniquechatoff"]:
        val = (cmd == "/uniquechat")
        if twitch_helix("PATCH", "chat/settings", {"broadcaster_id": bid, "moderator_id": bid}, {"unique_chat_mode": val}):
            add_msg("TW", "#9147ff", "Twitch Command", f"Unique-Chat (R9K) {'enabled' if val else 'disabled'}.", is_alert=True, alert_bg="#7e22ce")
    elif cmd == "/shoutout" and arg:
        u = lookup_twitch_user(arg)
        if u:
            send_twitch_irc(f"PRIVMSG #{tw_ch} :!so @{u['login']}\r\n")
            twitch_helix("POST", "chat/shoutouts", {"from_broadcaster_id": bid, "to_broadcaster_id": u["id"], "moderator_id": bid}, silent=True)
            add_activity("TW", u.get("display_name", arg), "SHOUTOUT", f"shouted out @{u['login']}!", "#9147ff", persist=False, show_in_chat=True)
    elif cmd == "/ban" and arg:
        sub = arg.split(None, 1)
        u = lookup_twitch_user(sub[0])
        if u and twitch_helix("POST", "moderation/bans", {"broadcaster_id": bid, "moderator_id": bid}, {"data": {"user_id": u["id"], "reason": sub[1] if len(sub) > 1 else ""}}):
            mark_deleted(user_id=u["id"])
            remove_viewer("TW", u["login"], u["id"])
            add_msg("TW", "#9147ff", "Twitch Command", f"Banned @{u['login']}.", is_alert=True, alert_bg="#dc2626")
    elif cmd == "/unban" and arg:
        u = lookup_twitch_user(arg)
        if u and twitch_helix("DELETE", "moderation/bans", {"broadcaster_id": bid, "moderator_id": bid, "user_id": u["id"]}):
            unmark_deleted(user_id=u["id"])
            add_msg("TW", "#9147ff", "Twitch Command", f"Unbanned @{u['login']}.", is_alert=True, alert_bg="#15803d")
    elif cmd == "/timeout" and arg:
        sub = arg.split()
        u = lookup_twitch_user(sub[0])
        dur = int(sub[1]) if (len(sub) > 1 and sub[1].isdigit()) else 300
        if u and twitch_helix("POST", "moderation/bans", {"broadcaster_id": bid, "moderator_id": bid}, {"data": {"user_id": u["id"], "duration": dur}}):
            mark_deleted(user_id=u["id"])
            add_msg("TW", "#9147ff", "Twitch Command", f"Timed out @{u['login']} for {dur}s.", is_alert=True, alert_bg="#d97706")
    elif cmd in ["/vip", "/unvip"] and arg:
        u = lookup_twitch_user(arg)
        if u and twitch_helix("POST" if cmd == "/vip" else "DELETE", "channels/vips", {"broadcaster_id": bid, "user_id": u["id"]}):
            add_msg("TW", "#9147ff", "Twitch Command", f"{'Added VIP:' if cmd == '/vip' else 'Removed VIP:'} @{u['login']}", is_alert=True, alert_bg="#7e22ce")
    elif cmd in ["/mod", "/unmod"] and arg:
        u = lookup_twitch_user(arg)
        if u and twitch_helix("POST" if cmd == "/mod" else "DELETE", "moderation/moderators", {"broadcaster_id": bid, "user_id": u["id"]}):
            add_msg("TW", "#9147ff", "Twitch Command", f"{'Added Mod:' if cmd == '/mod' else 'Removed Mod:'} @{u['login']}", is_alert=True, alert_bg="#15803d")
    elif cmd == "/w" and arg:
        sub = arg.split(None, 1)
        if len(sub) == 2:
            u = lookup_twitch_user(sub[0])
            if u and twitch_helix("POST", "whispers", {"from_user_id": bid, "to_user_id": u["id"]}, {"message": sub[1][:500]}):
                add_msg("TW", "#9147ff", "Twitch Command", f"Whispered @{u['login']}: {sub[1]}", is_alert=True, alert_bg="#7e22ce")
    else:
        add_msg("TW", "#9147ff", "Twitch Command", f"Unsupported or incomplete command: {raw_text}", is_system=True)

async def eventsub_loop():
    ws_url = TW_WS_URL
    last_bid = None
    while True:
        try:
            async with websockets.connect(ws_url, ping_interval=20, ping_timeout=20) as ws:
                welcome = json.loads(await ws.recv())
                sid = welcome["payload"]["session"]["id"]
                bid = tw_auth["user_id"]
                last_bid = bid
                if bid and ws_url == (TW_WS_URL):
                    subs = [
                        ("channel.channel_points_custom_reward_redemption.add", "1", {"broadcaster_user_id": bid}),
                        ("channel.follow", "2", {"broadcaster_user_id": bid, "moderator_user_id": bid}),
                        ("channel.subscribe", "1", {"broadcaster_user_id": bid}),
                        ("channel.subscription.gift", "1", {"broadcaster_user_id": bid}),
                        ("channel.subscription.message", "1", {"broadcaster_user_id": bid}),
                        ("channel.cheer", "1", {"broadcaster_user_id": bid}),
                        ("channel.raid", "1", {"to_broadcaster_user_id": bid}),
                        ("channel.raid", "1", {"from_broadcaster_user_id": bid}),
                        ("channel.hype_train.begin", "1", {"broadcaster_user_id": bid}),
                        ("channel.ad_break.begin", "1", {"broadcaster_user_id": bid}),
                        ("automod.message.hold", "2", {"broadcaster_user_id": bid, "moderator_user_id": bid}),
                    ]
                    for s_type, ver, cond in subs:
                        twitch_helix("POST", "eventsub/subscriptions", body={"type": s_type, "version": ver, "condition": cond, "transport": {"method": "websocket", "session_id": sid}}, silent=True)
                ws_url = TW_WS_URL
                while True:
                    if tw_auth["user_id"] != last_bid:
                        break
                    msg = json.loads(await ws.recv())
                    mtype = msg.get("metadata", {}).get("message_type")
                    if mtype == "session_reconnect":
                        ws_url = msg["payload"]["session"]["reconnect_url"]
                        break
                    elif mtype == "notification":
                        sub_type, ev = msg["metadata"]["subscription_type"], msg["payload"]["event"]
                        if sub_type == "channel.channel_points_custom_reward_redemption.add":
                            r_title = ev.get("reward", {}).get("title", "Reward")
                            u_in = ev.get("user_input", "")
                            add_activity("TW", ev.get("user_name", "Viewer"), "CHANNEL POINT", f"used {r_title}" + (f": {u_in}" if u_in else ""), "#9333ea", reward_title=r_title, raw_msg=u_in)
                        elif sub_type == "channel.follow":
                            add_activity("TW", ev.get("user_name", "Someone"), "FOLLOW", "followed on Twitch!", "#7c3aed")
                        elif sub_type == "channel.subscribe" and not ev.get("is_gift"):
                            add_activity("TW", ev.get("user_name", "Someone"), f"TIER {ev.get('tier', '1000')[0]} SUB", "subscribed!", "#2563eb")
                        elif sub_type == "channel.subscription.gift":
                            u_name = "Anonymous" if ev.get("is_anonymous") else ev.get("user_name", "Someone")
                            add_activity("TW", u_name, "GIFT SUB", f"gifted {ev.get('total', 1)} sub(s)!", "#db2777")
                        elif sub_type == "channel.subscription.message":
                            txt = ev.get("message", {}).get("text", "")
                            add_activity("TW", ev.get("user_name", "Someone"), "RESUB", f"resubscribed ({ev.get('cumulative_months', 1)} mo)" + (f": {txt}" if txt else "!"), "#2563eb", raw_msg=txt)
                        elif sub_type == "channel.cheer":
                            u_name = "Anonymous" if ev.get("is_anonymous") else ev.get("user_name", "Someone")
                            c_msg = ev.get("message", "")
                            add_activity("TW", u_name, f"{ev.get('bits', 0)} BITS", c_msg, "#d97706", raw_msg=c_msg)
                        elif sub_type == "channel.raid":
                            if str(ev.get("from_broadcaster_user_id", "")) == str(bid):
                                to_name = ev.get("to_broadcaster_user_name", "Someone")
                                v_cnt = ev.get("viewers", 0)
                                add_activity("TW", to_name, "OUTGOING RAID", f"Raided {to_name} with {v_cnt} viewers!", "#059669", show_in_chat=False)
                                add_msg("TW", "#10b981", "Raid", f"🎉 Outgoing raid to {to_name} completed ({v_cnt} viewers)!", is_alert=True, alert_bg="#059669")
                            else:
                                r_login = ev.get("from_broadcaster_user_login", "").lower()
                                r_disp = ev.get("from_broadcaster_user_name", "Someone")
                                r_views = ev.get("viewers", 0)
                                if r_login:
                                    session_raiders.add(r_login)
                                add_activity("TW", r_disp, "RAID", f"raided with {r_views} viewers!", "#059669")
                                threading.Thread(target=_crosspost_twitch_raid, args=(r_disp, r_views), daemon=True).start()
                        elif sub_type == "channel.hype_train.begin":
                            add_activity("TW", "Twitch", "HYPE TRAIN", f"Level {ev.get('level', 1)} Hype Train started!", "#ea580c")
                        elif sub_type == "channel.ad_break.begin":
                            dur = int(ev.get("duration_seconds") or 30)
                            ad_state["tw"]["active_until"] = int(time.time()) + dur
                            ad_state["tw"]["duration"] = dur
                            ad_state["tw"]["next_at"] = 0
                            add_activity("TW", "Twitch Ads", "AD BREAK", f"{dur}s commercial break started!", "#0284c7", persist=False, show_in_chat=False)
                        elif sub_type == "automod.message.hold":
                            add_msg("TW", "#f59e0b", ev.get("user_name", "Viewer"), f"[AutoMod Held] {ev.get('message', {}).get('text', '')}", ev.get("message_id", ""), ev.get("user_id", ""), [], "#fbbf24", is_alert=True, alert_bg="#b45309", is_automod=True)
        except Exception:
            ws_url = TW_WS_URL
            await asyncio.sleep(5)

def start_eventsub_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(eventsub_loop())

def _unescape_irc_tag(val):
    return val.replace(r"\s", " ").replace(r"\:", ";").replace(r"\\", "\\").replace(r"\r", "").replace(r"\n", " ")

def _parse_irc_tags(line):
    tags = {}
    if line.startswith("@"):
        tag_str, line = line[1:].split(" ", 1)
        for pair in tag_str.split(";"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                tags[k] = v
    return tags, line

def twitch_worker():
    global twitch_sock
    while True:
        ch = runtime_cfg["twitch_channel"]
        raw_tok = runtime_cfg["twitch_token"]
        if not raw_tok or not ch:
            time.sleep(3)
            continue
        tok = f"oauth:{raw_tok}"
        sock = None
        try:
            raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            raw_sock.settimeout(75)
            ctx = ssl.create_default_context()
            sock = ctx.wrap_socket(raw_sock, server_hostname="irc.chat.twitch.tv")
            sock.connect(("irc.chat.twitch.tv", 6697))
            sock.sendall(b"CAP REQ :twitch.tv/tags twitch.tv/commands\r\n")
            sock.sendall(f"PASS {tok}\r\n".encode("utf-8"))
            sock.sendall(f"NICK {ch}\r\n".encode("utf-8"))
            sock.sendall(f"JOIN #{ch}\r\n".encode("utf-8"))
            with irc_lock:
                twitch_sock = sock
            buf = ""
            last_ping = time.time()
            while runtime_cfg["twitch_channel"] == ch and runtime_cfg["twitch_token"] == raw_tok:
                if time.time() - last_ping > 60:
                    send_twitch_irc("PING :tmi.twitch.tv\r\n")
                    last_ping = time.time()
                try:
                    data = sock.recv(4096).decode("utf-8", errors="ignore")
                    if not data:
                        break
                except socket.timeout:
                    send_twitch_irc("PING :tmi.twitch.tv\r\n")
                    last_ping = time.time()
                    continue
                buf += data
                while "\r\n" in buf:
                    line, buf = buf.split("\r\n", 1)
                    if line.startswith("PING"):
                        send_twitch_irc("PONG :tmi.twitch.tv\r\n")
                    elif " RECONNECT" in line:
                        raise ConnectionResetError("Twitch IRC requested reconnect")
                    elif "USERSTATE" in line:
                        m = re.search(r"(?:^|;)id=([^;\s]+)", line)
                        if m:
                            real_id = m.group(1)
                            with lock:
                                for prev in reversed(messages):
                                    if prev.get("platform") == "TW" and "host" in prev.get("roles", []) and not prev.get("msg_id"):
                                        prev["msg_id"] = real_id
                                        break
                    elif "CLEARMSG" in line:
                        m = re.search(r"target-msg-id=([^;\s]+)", line)
                        if m:
                            mark_deleted(msg_id=m.group(1))
                    elif "CLEARCHAT" in line:
                        m = re.search(r"target-user-id=([^;\s]+)", line)
                        if m:
                            mark_deleted(user_id=m.group(1))
                            remove_viewer("TW", user_id=m.group(1))
                    elif "USERNOTICE" in line:
                        tags, rest = _parse_irc_tags(line)
                        msg_type = tags.get("msg-id", "")
                        d_name = tags.get("display-name") or tags.get("login") or "Viewer"
                        sys_msg = _unescape_irc_tag(tags.get("system-msg", ""))
                        user_msg = rest.split("USERNOTICE", 1)[1].split(":", 1)[1] if ":" in rest.split("USERNOTICE", 1)[1] else ""
                        if msg_type == "announcement":
                            add_msg("TW", "#9147ff", d_name, f"[Announcement] {user_msg}", tags.get("id", ""), tags.get("user-id", ""), parse_twitch_roles(tags), "#c084fc", is_alert=True, alert_bg="#7e22ce", badge_imgs=parse_twitch_badge_list(tags.get("badges", "")))
                        elif msg_type == "viewermilestone":
                            streak_detail = sys_msg or f"reached a watch streak! {user_msg}".strip()
                            add_activity("TW", d_name, "STREAK", streak_detail, "#0284c7", raw_msg=user_msg)
                    elif "PRIVMSG" in line:
                        tags, rest = _parse_irc_tags(line)
                        login = rest.split("!", 1)[0][1:]
                        if login.lower() in runtime_cfg["ignored_users"]:
                            continue
                        if not tags.get("bits"):
                            is_first = tags.get("first-msg") == "1"
                            rep_u = _unescape_irc_tag(tags.get("reply-parent-display-name", ""))
                            rep_t = _unescape_irc_tag(tags.get("reply-parent-msg-body", ""))
                            msg_body = rest.split("PRIVMSG", 1)[1].split(":", 1)[1]
                            is_act = msg_body.startswith("\x01ACTION ")
                            if is_act:
                                msg_body = msg_body[8:]
                            msg_body = msg_body.rstrip("\x01")
                            disp_u = tags.get("display-name") or login
                            add_msg("TW", "#9147ff", disp_u, msg_body, tags.get("id", ""), tags.get("user-id", ""), parse_twitch_roles(tags), tags.get("color") or "#a970ff", emotes_tag=tags.get("emotes", ""), login=login, is_first=is_first, reply_user=rep_u, reply_text=rep_t, badge_imgs=parse_twitch_badge_list(tags.get("badges", "")), is_action=is_act)
                            _detect_so_command("TW", disp_u, msg_body)
        except Exception:
            pass
        finally:
            with irc_lock:
                if twitch_sock is sock:
                    twitch_sock = None
            if sock:
                try:
                    sock.close()
                except Exception:
                    pass
            time.sleep(2)

def fetch_yt_title(video_id):
    try:
        oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        with urllib.request.urlopen(oembed_url, timeout=4) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            title = info.get("title", "").strip()
            if title:
                return title
    except Exception:
        pass
    return None

def _parse_pytchat_runs(c):
    ex = getattr(c, "messageEx", None)
    if not ex or not isinstance(ex, list):
        return None
    runs = []
    added_emote = False
    for part in ex:
        if isinstance(part, dict) and part.get("url"):
            txt = part.get("txt", "")
            u = part["url"]
            runs.append({"txt": txt, "url": u})
            if txt.startswith(":") and txt.endswith(":") and "ggpht.com" in u:
                with lock:
                    if txt not in yt_member_emotes:
                        yt_member_emotes[txt] = u
                        added_emote = True
        elif isinstance(part, str):
            runs.append({"txt": part})
    if added_emote:
        threading.Thread(target=load_third_party_emotes, daemon=True).start()
    return runs if runs else None

YT_NAME_COLORS = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#2dd4bf", "#fb923c", "#60a5fa", "#c084fc", "#4ade80", "#facc15", "#f87171"]
def yt_user_color(name):
    s = str(name or "Viewer")
    h = sum((i + 1) * ord(ch) for i, ch in enumerate(s))
    return YT_NAME_COLORS[h % len(YT_NAME_COLORS)]

def yt_api_poll_loop(yt, slot, video_id, chat_id):
    slot_upper = slot.upper()
    page_token = None
    seen_ids = active_yt[slot]["seen"]
    first_pass = (len(seen_ids) == 0)
    while active_yt[slot]["vid"] == video_id and yt and chat_id:
        try:
            with yt_lock:
                req = yt.liveChatMessages().list(liveChatId=chat_id, part="snippet,authorDetails", pageToken=page_token, maxResults=200)
                res = req.execute()
            active_yt[slot]["connected"] = True
            page_token = res.get("nextPageToken")
            for item in res.get("items", []):
                mid = item.get("id")
                if mid in seen_ids:
                    continue
                seen_ids.append(mid)
                if first_pass:
                    continue
                snip, auth = item.get("snippet", {}), item.get("authorDetails", {})
                author_name = auth.get("displayName", "Viewer")
                mtype = snip.get("type", "textMessageEvent")
                if mtype == "superChatEvent":
                    sc = snip.get("superChatDetails", {})
                    sc_msg = sc.get("userComment", "")
                    add_activity(slot_upper, author_name, f"SUPER CHAT {sc.get('amountDisplayString', '')}", sc_msg, "#dc2626", raw_msg=sc_msg)
                elif mtype == "giftEvent":
                    gd = snip.get("giftDetails", {})
                    g_name = gd.get("giftName", "Jewels Gift")
                    g_cnt = gd.get("giftCount", 1)
                    g_detail = f"sent {g_cnt}x {g_name}!" if g_cnt > 1 else f"sent {g_name}!"
                    add_activity(slot_upper, author_name, "GIFT", g_detail, "#ec4899", raw_msg=g_detail)
                elif mtype == "superStickerEvent":
                    ss = snip.get("superStickerDetails", {})
                    add_activity(slot_upper, author_name, f"STICKER {ss.get('amountDisplayString', '')}", "sent a Super Sticker!", "#e11d48")
                elif mtype == "newSponsorEvent":
                    add_activity(slot_upper, author_name, "MEMBER", snip.get("displayMessage", "became a channel member!"), "#0d9488")
                elif mtype == "memberMilestoneChatEvent":
                    ms = snip.get("memberMilestoneChatDetails", {})
                    ms_msg = ms.get("userComment", "")
                    ms_months = ms.get("memberMonth", 1)
                    add_activity(slot_upper, author_name, f"MEMBER ({ms_months} MO)", ms_msg or f"celebrated {ms_months} months!", "#0d9488", raw_msg=ms_msg)
                elif mtype in ["membershipGiftingEvent", "giftMembershipReceivedEvent"]:
                    add_activity(slot_upper, author_name, "GIFT MEMBER", snip.get("displayMessage", "gifted a channel membership!"), "#0891b2")
                elif mtype == "messageDeletedEvent":
                    del_id = snip.get("messageDeletedDetails", {}).get("deletedMessageId", "")
                    if del_id:
                        mark_deleted(msg_id=del_id)
                elif mtype == "userBannedEvent":
                    ban_uid = snip.get("userBannedDetails", {}).get("bannedUserDetails", {}).get("channelId", "")
                    if ban_uid:
                        mark_deleted(user_id=ban_uid)
                        remove_viewer(slot_upper, user_id=ban_uid)
                elif mtype == "messageHeldForReview" or snip.get("hasDisplayContent") is False:
                    held_txt = snip.get("displayMessage") or (snip.get("textMessageDetails") or {}).get("messageText") or "(Held message)"
                    add_msg(slot_upper, "#f59e0b", author_name, f"[YT Held] {held_txt}", mid, auth.get("channelId", ""), [], "#fbbf24", is_alert=True, alert_bg="#b45309", is_automod=True)
                elif mtype == "textMessageEvent":
                    roles = (["host"] if auth.get("isChatOwner") else []) + (["mod"] if auth.get("isChatModerator") else []) + (["sub"] if auth.get("isChatSponsor") else [])
                    add_msg(slot_upper, "#ff0033", author_name, snip.get("displayMessage", ""), mid, auth.get("channelId", ""), roles, yt_user_color(author_name))
            first_pass = False
            time.sleep(max(res.get("pollingIntervalMillis", 4000) / 1000.0, 4.5))
        except Exception as e:
            active_yt[slot]["connected"] = False
            add_msg(slot_upper, "#ff0033", "Error", f"{slot_upper} API poll error (retrying): {e}", is_system=True)
            time.sleep(5)

def yt_worker(slot, video_id):
    slot_upper = slot.upper()
    label_short = "YT H" if slot == "yt1" else "YT V"
    announced = False
    seen_ids = active_yt[slot]["seen"]
    while active_yt[slot]["vid"] == video_id:
        yt = get_yt_client()
        chat = None
        try:
            stream_title = fetch_yt_title(video_id) or video_id
            if yt:
                try:
                    with yt_lock:
                        items = yt.videos().list(part="snippet,liveStreamingDetails", id=video_id).execute().get("items", [])
                    if items:
                        ls = items[0].get("liveStreamingDetails", {})
                        if ls.get("actualEndTime"):
                            active_yt[slot]["vid"] = None
                            runtime_cfg[f"{slot}_vid"] = ""
                            save_runtime_config()
                            break
                        active_yt[slot]["chat_id"] = ls.get("activeLiveChatId")
                        actual_st = _iso_to_epoch(ls.get("actualStartTime"))
                        if actual_st:
                            active_yt[slot]["started_at"] = actual_st
                        api_title = items[0].get("snippet", {}).get("title", "")
                        if api_title:
                            stream_title = api_title
                except Exception:
                    pass
            active_yt[slot]["title"] = stream_title
            try:
                chat = pytchat.create(video_id=video_id, interruptable=False, topchat_only=False)
            except Exception:
                chat = None

            if chat and chat.is_alive():
                active_yt[slot]["connected"] = True
                if not announced:
                    add_activity(slot_upper, label_short, "CONNECTED", f"{stream_title} (Live Chat)", "#16a34a", persist=False, show_in_chat=False)
                    announced = True
                while chat.is_alive() and active_yt[slot]["vid"] == video_id:
                    for c in chat.get().sync_items():
                        cid_str = getattr(c, "id", "")
                        if cid_str and cid_str in seen_ids:
                            continue
                        if cid_str:
                            seen_ids.append(cid_str)
                        c_type = getattr(c, "type", "textMessage")
                        author_name = getattr(c.author, "name", "Viewer")
                        msg_txt = str(getattr(c, "message", "") or "")
                        if c_type == "superChat":
                            add_activity(slot_upper, author_name, f"SUPER CHAT {getattr(c, 'amountString', '')}", msg_txt, "#dc2626", raw_msg=msg_txt)
                        elif c_type == "superSticker":
                            add_activity(slot_upper, author_name, f"STICKER {getattr(c, 'amountString', '')}", "sent a Super Sticker!", "#e11d48")
                        elif c_type == "newSponsor":
                            add_activity(slot_upper, author_name, "MEMBER", msg_txt or "became a channel member!", "#0d9488")
                        elif c_type in ["membershipGifting", "giftMembershipReceived"]:
                            add_activity(slot_upper, author_name, "GIFT MEMBER", msg_txt or "gifted a channel membership!", "#0891b2")
                        elif getattr(c, "amountString", ""):
                            amt = getattr(c, "amountString", "")
                            add_activity(slot_upper, author_name, f"GIFT {amt}".strip(), msg_txt or "sent a YouTube gift!", "#ec4899", raw_msg=msg_txt)
                        else:
                            roles = ["host"] if getattr(c.author, "isChatOwner", False) else (["mod"] if getattr(c.author, "isChatModerator", False) else []) + (["sub"] if getattr(c.author, "isChatSponsor", False) else [])
                            add_msg(slot_upper, "#ff0033", author_name, msg_txt, cid_str, getattr(c.author, "channelId", ""), roles, yt_user_color(author_name), yt_runs=_parse_pytchat_runs(c))
                    time.sleep(0.5)
                active_yt[slot]["connected"] = False
            elif yt and active_yt[slot]["chat_id"]:
                active_yt[slot]["connected"] = True
                if not announced:
                    add_activity(slot_upper, label_short, "CONNECTED", f"{stream_title} (API Live Chat)", "#16a34a", persist=False, show_in_chat=False)
                    announced = True
                yt_api_poll_loop(yt, slot, video_id, active_yt[slot]["chat_id"])
            else:
                active_yt[slot]["connected"] = False
                if not announced:
                    add_msg(slot_upper, "#ff0033", "Error", f"{label_short} waiting to connect (retrying automatically)...", is_system=True)
                    announced = True
        except Exception as e:
            active_yt[slot]["connected"] = False
            add_msg(slot_upper, "#ff0033", "Error", f"{label_short} reconnecting after error: {e}", is_system=True)
        finally:
            if chat:
                try:
                    chat.terminate()
                except Exception:
                    pass
        if active_yt[slot]["vid"] == video_id:
            time.sleep(4)
    active_yt[slot]["connected"] = False
    active_yt[slot]["started_at"] = None
    active_yt[slot]["title"] = ""

def extract_id(val):
    m = re.search(r"(?:v=|youtu\.be/|live/)([a-zA-Z0-9_-]{11})", val)
    return m.group(1) if m else val.strip()
SHARED_ASSETS = r"""<meta charset="utf-8"><link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA2NCA2NCI+PGNpcmNsZSBjeD0iMzIiIGN5PSIzMiIgcj0iMzAiIGZpbGw9IiMxODE4MWIiIHN0cm9rZT0iI2ZmZmZmZiIgc3Ryb2tlLXdpZHRoPSI0Ii8+PHBhdGggZmlsbD0iI2ZmZmZmZiIgZD0iTTMyIDEwYTExIDExIDAgMCAwLTguNiAxNy44IDExIDExIDAgMCAxIDExLjQtNC42QTExIDExIDAgMCAwIDMyIDEwem0tMTguOCAyNS41YTExIDExIDAgMCAwIDE5LjcgNS4yIDExIDExIDAgMCAxLTkuNy03LjYgMTEgMTEgMCAwIDAtMTAgMi40em0zNy42IDBhMTEgMTEgMCAwIDAtMTAtMi40IDExIDExIDAgMCAxLTkuNyA3LjYgMTEgMTEgMCAwIDAgMTkuNy01LjJ6Ii8+PGNpcmNsZSBjeD0iMzIiIGN5PSIzMiIgcj0iNSIgZmlsbD0iI2ZmZmZmZiIvPjwvc3ZnPg==">
<style>
  .plat-logo { display: inline-flex; align-items: center; justify-content: center; margin-right: 4px; vertical-align: text-bottom; position: relative; }
  .yt-num { position: absolute; right: -2px; bottom: -2px; background: rgba(0,0,0,0.88); color: #fff; font-size: 6.5px; font-weight: bold; padding: 0 1.5px; border-radius: 2px; line-height: 1; pointer-events: none; }
  .icon-badge { display: inline-flex; align-items: center; justify-content: center; width: 15px; height: 15px; border-radius: 3px; margin-right: 3px; vertical-align: text-bottom; }
  .tw-badge { width: 15px; height: 15px; margin-right: 3px; vertical-align: text-bottom; border-radius: 2px; }
  .user { font-weight: bold; margin-right: 5px; }
  .emote { height: 1.35em; width: auto; vertical-align: middle; margin: -2px 1px; }
  .action-msg { font-style: italic; }
</style>
<script>
  const PLATFORMS = {
    TW: '<span class="plat-logo" title="Twitch"><svg width="15" height="15" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span>',
    YT1: '<span class="plat-logo" title="YouTube (Horizontal)"><svg width="16" height="14" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">H</span></span>',
    YT2: '<span class="plat-logo" title="YouTube (Vertical)"><svg width="16" height="14" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">V</span></span>',
    YT_PLAIN: '<span class="plat-logo" title="YouTube"><svg width="16" height="14" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg></span>',
    KICK: '<span class="plat-logo" title="Kick"><svg width="14" height="14" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span>'
  };
  const ICONS = {
    host: '<span class="icon-badge" title="Channel Owner" style="background:#e91916"><svg width="11" height="11" viewBox="0 0 24 24" fill="#fff"><path d="M21 6h-7.59l3.29-3.29L16 2l-4 4-4-4-.71.71L10.59 6H3a2 2 0 0 0-2 2v12c0 1.1.9 2 2 2h18c1.1 0 2-.9 2-2V8a2 2 0 0 0-2-2zm0 14H3V8h18v12z"/></svg></span>',
    mod: '<span class="icon-badge" title="Moderator" style="background:#00ad03"><svg width="11" height="11" viewBox="0 0 24 24" fill="#fff"><path d="M6.92 5H5l9 9 1-.94m4.96 6.06l-.84.84a.996.996 0 0 1-1.41 0l-3.12-3.12-2.68 2.66-1.41-1.41 1.42-1.42L3 7.75V3h4.75l8.92 8.92 1.42-1.42 1.41 1.41-2.67 2.67 3.12 3.12c.4.4.4 1.03.01 1.42z"/></svg></span>',
    vip: '<span class="icon-badge" title="VIP" style="background:#e005b9"><svg width="11" height="11" viewBox="0 0 24 24" fill="#fff"><path d="M12 2L2 9l10 13L22 9 12 2z"/></svg></span>',
    sub: '<span class="icon-badge" title="Subscriber / Member" style="background:#8205b4"><svg width="11" height="11" viewBox="0 0 24 24" fill="#fff"><path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"/></svg></span>'
  };
  function escHtml(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
  function escJs(s) { return String(s).replace(/\\/g,'\\\\').replace(/'/g,"\\'").replace(/"/g,'&quot;'); }
  function safeColor(c) { return /^#[0-9a-fA-F]{3,8}$/.test(String(c || '').trim()) ? String(c).trim() : '#efeff1'; }
  function safeUrl(u) { return /^https:\/\//.test(String(u || '').trim()) ? escHtml(String(u).trim()) : ''; }
  function platFullName(p) { return p === 'TW' ? 'Twitch' : (p === 'YT1' ? 'YouTube (Horiz)' : (p === 'YT2' ? 'YouTube (Vert)' : (p === 'KICK' ? 'Kick' : p))); }
  function badgePrefix(m) {
    const plat = PLATFORMS[m.platform] || '';
    if (m.badges && m.badges.length) {
      return plat + m.badges.map(b => `<img class="tw-badge" src="${safeUrl(b.url)}" alt="${escHtml(b.title)}" title="${escHtml(b.title)}">`).join('');
    }
    return plat + (m.roles || []).map(r => ICONS[r] || '').join('');
  }
  function renderRich(m) {
    const html = (!m.rich || !m.rich.length)
      ? escHtml(m.text)
      : m.rich.map(p => p.t === 'e' ? `<img class="emote" src="${safeUrl(p.url)}" alt="${escHtml(p.alt)}" title="${escHtml(p.alt)}">` : escHtml(p.v)).join('');
    return m.is_action ? `<span class="action-msg" style="color:${safeColor(m.name_color)}">${html}</span>` : html;
  }
  function actCategory(badge) {
    const b = String(badge || '').toUpperCase();
    if (b.includes('SUPER CHAT') || (b.includes('GIFT') && !b.includes('SUB') && !b.includes('MEMBER')) || b.includes('STICKER') || b.includes('BITS') || b.includes('KICKS')) return 'gifts';
    if (b.includes('CHANNEL POINT')) return 'cp';
    if (b.includes('SUB') || b.includes('MEMBER')) return 'subs';
    if (b.includes('FOLLOW') || b.includes('RAID') || b.includes('SHOUTOUT') || b.includes('STREAK') || b.includes('HYPE')) return 'social';
    return 'other';
  }
  function actTypeKey(badge) {
    const b = String(badge || '').toUpperCase();
    if (b.includes('FOLLOW')) return 'follow';
    if (b.includes('GIFT SUB') || b.includes('GIFT MEMBER')) return 'giftsub';
    if (b.includes('SUB') || b.includes('MEMBER')) return 'sub';
    if (b.includes('CHANNEL POINT')) return 'cp';
    if (b.includes('RAID')) return 'raid';
    if (b.includes('SHOUTOUT')) return 'so';
    if (b.includes('BITS') || b.includes('SUPER CHAT') || b.includes('STICKER') || b.includes('KICKS') || b.includes('GIFT')) return 'money';
    if (b.includes('HYPE') || b.includes('STREAK')) return 'hype';
    return 'sys';
  }
</script>
"""

def build_dock_page(show_act=True):
    act_block = '<div id="actSection"><div class="act-hdr"><span>ACTIVITY FEED</span><div style="display:flex;align-items:center;gap:6px;"><select id="actFilter" onchange="applyActFilter()"><option value="all">All</option><option value="gifts">Super Chats/Gifts/Kicks</option><option value="cp">Channel Points</option><option value="subs">Subs/Members</option><option value="social">Follows/Raids/SO</option><option value="other">Bot / System</option></select><span class="act-tog" title="Shrink Activity Feed" onclick="stepActH(-35)">&#8722;</span><span class="act-tog" title="Expand Activity Feed" onclick="stepActH(35)">+</span><span class="act-clr" onclick="clearAct()">Clear</span><span class="act-tog" title="Activity Feed Settings" onclick="openActSettings()">⚙</span><span class="act-tog" id="actTog" onclick="toggleAct()">Hide</span></div></div><div id="actFeed"><div class="act-empty" id="actEmpty">Waiting for events...</div></div><div id="actResizeBar" title="Drag up or down to resize Activity Feed"></div></div>' if show_act else ''
    return rf"""<!DOCTYPE html><html><head>{SHARED_ASSETS}<style>
    :root {{ --chat-font: 13px; --chat-family: sans-serif; --msg-pad: 5px 8px; --ts-disp: none; --accent: #9147ff; --mention-bg: rgba(234, 179, 8, 0.16); --first-bg: rgba(20, 184, 166, 0.14); --raid-bg: rgba(16, 185, 129, 0.16); }}
  #chatFilterBar {{ display:flex; gap:4px; align-items:center; padding:3px 6px; background:#121216; border-bottom:1px solid #26262c; flex-shrink:0; }}
  .cf-pill {{ font-size:9.5px; font-weight:bold; padding:1px 6px; border-radius:10px; background:#1f1f25; color:#a1a1aa; border:1px solid #32323b; cursor:pointer; }}
  .cf-pill:hover {{ color:#fff; border-color:var(--accent); }}
  .cf-pill.active {{ background:var(--accent); color:#fff; border-color:var(--accent); }}
  .rchip {{ display:inline-flex; align-items:center; gap:3px; padding:1px 6px; background:#23232b; border:1px solid #3f3f46; border-radius:10px; font-size:9.5px; color:#e4e4e7; cursor:pointer; }}
  .rchip:hover {{ border-color:#10b981; color:#fff; }}
  body.row-cards .msg {{ margin:3px 6px; border-radius:6px; border:1px solid #2b2b34; }}
  body.row-flat .msg {{ background:transparent !important; border-bottom:1px solid #222228; }}
  body {{ margin:0; background:#18181b; color:#efeff1; font-family:sans-serif; font-size:13px; display:flex; flex-direction:column; height:100vh; position:relative; overflow:hidden; }}
  .bar {{ display:flex; gap:4px; padding:4px 6px; background:#0e0e10; border-bottom:1px solid #26262c; align-items:center; flex-wrap:wrap; }}
  input[type=text], input[type=password], select.cfg-inp {{ flex:1; min-width:0; background:#1f1f23; color:#fff; border:1px solid #333; padding:4px 6px; font-size:11px; border-radius:2px; }}
  #replyText {{ flex:8; min-width:110px; }}
  body:not(.drag-unlocked) #replyInputRow .flex-spacer {{ flex:0; min-width:0; width:0; padding:0; margin:0; overflow:hidden; }}
  button {{ background:var(--accent); color:#fff; border:none; padding:4px 7px; font-size:11px; font-weight:bold; cursor:pointer; border-radius:2px; }}
  .disc-btn {{ background:#27272a; color:#a1a1aa; padding:4px 5px; font-size:10px; }} .disc-btn:hover {{ background:#dc2626; color:#fff; }}
  .swap-btn {{ background:#27272a; color:#e4e4e7; border:1px solid #3f3f46; padding:3px 6px; font-size:11px; }} .swap-btn:hover {{ background:#9147ff; color:#fff; border-color:#a970ff; }}
  .yt-act-btn {{ background:#b91c1c; transition:background 0.2s; display:inline-flex; align-items:center; }} .yt-act-btn:hover {{ background:#dc2626; }}
  .yt-act-btn.ok {{ background:#15803d; }} .yt-act-btn.ok:hover {{ background:#16a34a; }}
  .cust-btn {{ background:#27272a; color:#e4e4e7; border:1px solid #3f3f46; padding:3px 7px; font-size:11px; }} .cust-btn:hover {{ background:#9147ff; border-color:#a970ff; color:#fff; }}
  .top-right-grp {{ margin-left:auto; display:inline-flex; align-items:center; gap:4px; }}
  .flex-spacer {{ flex:1; min-width:8px; height:18px; display:inline-flex; align-items:center; justify-content:center; border-radius:3px; }}
  body.drag-unlocked .flex-spacer {{ min-width:44px; background:rgba(145,71,255,0.12); border:1px dashed #71717a; }}
  .bar, .status-bar, .bottom-ctrl-row, .reply-row, #actSection, #pinBanner, #mainArea, .reply-box {{ position:relative; }}
  .panel-pill {{ display:none; position:absolute; top:2px; left:50%; transform:translateX(-50%); background:rgba(24,24,27,0.96); border:1px solid #a855f7; border-radius:4px; padding:1px 6px; z-index:45; gap:4px; align-items:center; font-size:9.5px; font-weight:bold; color:#e9d5ff; box-shadow:0 2px 8px rgba(0,0,0,0.85); white-space:nowrap; }}
  body.drag-unlocked .panel-pill {{ display:inline-flex; }}
  body.drag-unlocked [data-nudge-item] {{ outline:1px dashed #71717a; }}
  body.drag-unlocked [data-nudge-item="panel"] {{ outline:2px dashed #a855f7; outline-offset:-2px; box-shadow:inset 0 0 0 1px rgba(168,85,247,0.2); }}
  .nudge-pill {{ display:none; align-items:center; gap:0; background:rgba(24,24,27,0.92); border:1px solid #52525b; border-radius:2px; padding:0; margin-left:2px; z-index:20; }}
  body.drag-unlocked .nudge-pill {{ display:inline-flex; }}
  .nudge-btn {{ background:transparent; color:#f4f4f5; border:none; padding:0 2px; font-size:7.5px; font-weight:bold; cursor:pointer; line-height:1.15; }} .nudge-btn:hover {{ background:#3f3f46; }}
  body.light-theme {{ background:#f4f4f5; color:#18181b; }}
  body.light-theme .bar, body.light-theme .reply-box, body.light-theme .vd-hdr {{ background:#e4e4e7; border-color:#d4d4d8; color:#18181b; }}
  body.light-theme .status-bar, body.light-theme .act-hdr, body.light-theme #actFeed, body.light-theme #viewerDrawer, body.light-theme .cust-sec {{ background:#ffffff; border-color:#d4d4d8; color:#27272a; }}
  body.light-theme .live-pill, body.light-theme .send-group, body.light-theme .mode-btn, body.light-theme .cust-btn, body.light-theme .cp-btn, body.light-theme .ptab, body.light-theme .stab, body.light-theme .vd-sec-hdr {{ background:#f4f4f5; border-color:#d4d4d8; color:#18181b; }}
  body.light-theme .stat-val, body.light-theme .cust-chk, body.light-theme .vd-user {{ color:#18181b; }}
  body.light-theme .msg {{ background:#ffffff; color:#18181b; }} body.light-theme .msg:nth-child(even) {{ background:#f8fafc; }} body.light-theme .msg:hover {{ background:#e2e8f0; }}
  body.light-theme .act-row {{ border-color:#e4e4e7; color:#18181b; }} body.light-theme .act-row span {{ color:#3f3f46 !important; }}
  body.light-theme .popup-menu, body.light-theme #userCard {{ background:#ffffff; border-color:#a1a1aa; color:#18181b; }}
  body.light-theme input[type=text], body.light-theme input[type=password], body.light-theme select.cfg-inp, body.light-theme .act-hdr select {{ background:#ffffff; color:#18181b; border-color:#cbd5e1; }}
  body.light-theme .nudge-pill {{ background:rgba(244,244,245,0.95); border-color:#a1a1aa; }}
  body.light-theme .nudge-btn {{ color:#18181b; }} body.light-theme .nudge-btn:hover {{ background:#e4e4e7; }}
  #raidBarPill {{ display:inline-flex; align-items:center; gap:4px; padding:2px 6px; border-radius:3px; background:#23232a; color:#a1a1aa; border:1px solid #32323b; font-size:10px; font-weight:bold; font-variant-numeric:tabular-nums; transition:background 0.25s, color 0.25s; cursor:pointer; }}
  #raidBarPill:hover {{ border-color:#10b981; color:#fff; }}
  #raidBarPill.active {{ background:#15803d; color:#fff; border-color:#22c55e; box-shadow:0 0 8px rgba(34,197,94,0.45); cursor:default; }}
  #raidBarPill.sent {{ background:#dc2626; color:#fff; border-color:#ef4444; box-shadow:0 0 8px rgba(239,68,68,0.55); cursor:default; }}
  #raidBarPill .raid-x {{ background:rgba(0,0,0,0.38); color:#fff; border:none; border-radius:2px; padding:1px 5px; font-size:9.5px; cursor:pointer; }} #raidBarPill .raid-x:hover {{ background:#000; }}
  #raidBarNow {{ opacity:0.45; pointer-events:none; cursor:not-allowed; transition:background 0.25s, opacity 0.25s, box-shadow 0.25s; }}
  #raidBarNow.ready {{ opacity:1; pointer-events:auto; cursor:pointer; background:#10b981 !important; color:#052e16 !important; font-weight:bold; box-shadow:0 0 8px rgba(16,185,129,0.85); }}
  .status-bar {{ display:flex; gap:4px; align-items:center; padding:3px 6px; background:#121216; border-bottom:1px solid #2c2c34; font-size:10.5px; color:#adadb8; flex-wrap:wrap; }}
  .live-pill {{ display:inline-flex; align-items:center; gap:4px; padding:2px 6px; border-radius:3px; background:#1f1f25; font-weight:bold; border:1px solid #2c2c35; }}
  .live-pill .plat-logo {{ margin-right:0; }}
  .ad-group {{ display:inline-flex; align-items:center; gap:4px; }}
  .yt-bar-grp {{ margin-left:auto; display:inline-flex; align-items:center; gap:4px; }}
  .ord-btn {{ background:#27272a; color:#d4d4d8; border:1px solid #3f3f46; border-radius:2px; font-size:9px; padding:0 4px; cursor:pointer; line-height:1.4; }}
  .ord-btn:hover {{ background:#9147ff; color:#fff; border-color:#a970ff; }}
  .plat-ord-row {{ display:flex; align-items:center; justify-content:space-between; padding:2px 4px; background:#19191f; border:1px solid #27272a; border-radius:3px; }}
  #viewerDock.left-side {{ order:-1; }}
  #viewerDock.left-side #viewerTab {{ border-radius:0 6px 6px 0; border-left:none; border-right:1px solid #3f3f46; box-shadow:2px 0 8px rgba(0,0,0,0.5); }}
  #viewerDock.left-side #viewerDrawer {{ border-left:none; border-right:1px solid #2c2c34; }}
  #setupBanner {{ display:none; align-items:center; justify-content:space-between; gap:6px; padding:5px 8px; background:rgba(145,71,255,0.22); border-bottom:1px solid #9147ff; font-size:11px; color:#f4f4f5; }}
  .ad-pill {{ display:inline-flex; align-items:center; gap:3px; padding:2px 6px; border-radius:3px; background:#23232a; color:#71717a; border:1px solid #32323b; font-size:10px; font-weight:bold; font-variant-numeric:tabular-nums; }}
  .ad-pill .plat-logo {{ margin-right:0; }}
  .ad-pill.warn {{ background:rgba(234,179,8,0.26); color:#fde047; border-color:#eab308; box-shadow:0 0 6px rgba(234,179,8,0.45); }}
  .ad-pill.active {{ background:rgba(22,163,74,0.28); color:#86efac; border-color:#22c55e; box-shadow:0 0 6px rgba(34,197,94,0.45); }}
  .ad-pill.over {{ background:rgba(220,38,38,0.32); color:#fca5a5; border-color:#ef4444; box-shadow:0 0 8px rgba(239,68,68,0.55); }}
  .ad-pill.neutral {{ background:#23232a !important; color:#e4e4e7 !important; border-color:#3f3f46 !important; box-shadow:none !important; }}
  .snz-btn {{ display:inline-flex; align-items:center; background:#23232a; color:#71717a; border:1px solid #32323b; border-radius:3px; padding:2px 6px; font-size:10px; font-weight:bold; cursor:not-allowed; pointer-events:none; transition:background 0.2s, color 0.2s, border-color 0.2s, box-shadow 0.2s; }} .snz-btn.ready {{ background:#9147ff; color:#fff; border-color:#c084fc; box-shadow:0 0 8px rgba(145,71,255,0.65); cursor:pointer; pointer-events:auto; }} .snz-btn.ready:hover {{ background:#772ce8; }}
  .dot {{ width:7px; height:7px; border-radius:50%; background:#ef4444; box-shadow:0 0 4px rgba(239,68,68,0.65); flex-shrink:0; }}
  .dot.on {{ background:#22c55e; box-shadow:0 0 5px #22c55e; }}
  .stat-val {{ cursor:pointer; padding:0 2px; border-radius:2px; color:#f4f4f5; }} .stat-val:hover {{ background:#32323c; color:#fff; }}
  .uptime-val {{ cursor:pointer; font-size:9.5px; color:#a1a1aa; padding:0 3px; border-left:1px solid #333; margin-left:1px; font-variant-numeric:tabular-nums; }}
  .uptime-val:hover {{ color:#fff; background:#27272a; border-radius:2px; }}
  .total-pill {{ background:#23232b; border-color:#4b5563; cursor:pointer; color:#f4f4f5; }} .total-pill:hover {{ border-color:#9147ff; }}
  .eye-ico {{ display:inline-flex; align-items:center; color:#a1a1aa; }}
  .act-hdr {{ background:#121215; border-bottom:1px solid #2c2c34; padding:3px 8px; font-size:10px; font-weight:bold; color:#adadb8; display:flex; justify-content:space-between; align-items:center; user-select:none; }}
  .act-hdr select {{ background:#1f1f23; color:#efeff1; border:1px solid #3f3f46; font-size:9.5px; padding:1px 3px; border-radius:2px; }}
  .act-tog {{ cursor:pointer; color:#bf94ff; }} .act-clr {{ cursor:pointer; color:#71717a; }} .act-clr:hover {{ color:#f87171; }}
  #actSection {{ display:flex; flex-direction:column; flex-shrink:0; }}
  #actFeed {{ height:115px; min-height:42px; max-height:65vh; flex:none; overflow-y:auto; background:#131317; display:flex; flex-direction:column; }}
  #actResizeBar {{ display:none; height:8px; background:#23232b; border-top:1px solid #32323c; border-bottom:1px solid #32323c; cursor:ns-resize; touch-action:none; user-select:none; align-items:center; justify-content:center; flex-shrink:0; }} #actResizeBar:hover {{ background:#9147ff; }} #actResizeBar::after {{ content:""; width:36px; height:2px; background:#a1a1aa; border-radius:2px; }}
  body.drag-unlocked #actResizeBar {{ display:flex; }} #actResizeBar:hover {{ background:#9147ff; }} #actResizeBar::after {{ content:""; width:32px; height:2px; background:#71717a; border-radius:2px; }}
  .act-empty {{ padding:12px; text-align:center; font-size:11px; color:#71717a; }}
  .act-row {{ padding:4px 8px; font-size:11.5px; border-bottom:1px solid #1f1f25; display:flex; align-items:center; gap:5px; flex-shrink:0; min-height:22px; }}
  .act-badge {{ font-size:9px; font-weight:bold; padding:1px 4px; border-radius:2px; color:#fff; white-space:nowrap; }}
  .act-time {{ font-size:9.5px; color:#71717a; margin-left:auto; white-space:nowrap; }}
  .rep-btn {{ font-size:10px; padding:0 4px; background:#27272a; color:#a1a1aa; border:none; border-radius:2px; cursor:pointer; }}
  .rep-btn:hover {{ background:#9147ff; color:#fff; }}
  #pinBanner {{ display:none; align-items:center; gap:6px; padding:5px 8px; background:linear-gradient(90deg, rgba(145,71,255,0.24), rgba(39,39,42,0.95)); border-bottom:1px solid #9147ff; font-size:11.5px; z-index:16; }}
  #pinBanner .pin-body {{ flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:#f4f4f5; }}
  #pinBanner .pin-unpin {{ background:#27272a; color:#d4d4d8; border:1px solid #3f3f46; font-size:9.5px; padding:1px 6px; border-radius:3px; cursor:pointer; }}
  #pinBanner .pin-unpin:hover {{ background:#dc2626; color:#fff; }}
  #raidToast {{ display:none; position:fixed; top:38px; left:8px; right:8px; background:linear-gradient(90deg,#059669,#10b981); color:#fff; padding:8px 10px; border-radius:5px; font-size:12px; font-weight:bold; z-index:40; box-shadow:0 4px 12px rgba(0,0,0,0.7); align-items:center; justify-content:space-between; }}
  #raidToast button {{ background:#dc2626; color:#fff; font-size:10px; padding:2px 6px; border-radius:3px; }}
  #userCard {{ display:none; position:fixed; top:68px; left:10px; right:10px; background:#18181b; border:1px solid #9147ff; border-radius:6px; padding:9px; z-index:45; box-shadow:0 6px 18px rgba(0,0,0,0.85); font-size:11.5px; }}
  .uc-hdr {{ display:flex; align-items:center; gap:8px; margin-bottom:4px; }}
  .uc-meta {{ font-size:10px; color:#a1a1aa; }}
  .uc-date {{ font-size:9.5px; font-weight:bold; color:#bf94ff; margin-bottom:3px; text-transform:uppercase; letter-spacing:0.4px; }}
  .uc-hist {{ max-height:84px; overflow-y:auto; background:#111114; border:1px solid #27272a; border-radius:4px; padding:5px 6px; font-size:10.5px; color:#d4d4d8; margin:5px 0; }}
  .uc-line {{ padding:2px 0; border-bottom:1px solid #1c1c21; }} .uc-line:last-child {{ border-bottom:none; }}
  .uc-ts {{ font-size:9.5px; color:#71717a; margin-right:5px; }}
  .uc-acts {{ display:flex; gap:4px; flex-wrap:wrap; }}
  #mainArea {{ flex:1; display:flex; flex-direction:row; overflow:hidden; position:relative; }}
  #feedWrap {{ flex:1; position:relative; display:flex; flex-direction:column; overflow:hidden; min-width:0; }}
  #feed {{ flex:1; overflow-y:auto; padding:4px 0; display:flex; flex-direction:column; font-size:var(--chat-font); font-family:var(--chat-family); }}
  #pausePill {{ display:none; position:absolute; bottom:8px; left:50%; transform:translateX(-50%); background:rgba(145,71,255,0.95); color:#fff; font-size:11px; font-weight:bold; padding:4px 12px; border-radius:12px; cursor:pointer; box-shadow:0 2px 8px rgba(0,0,0,0.6); z-index:15; white-space:nowrap; }}
  #viewerDock {{ display:flex; flex-direction:row; align-items:stretch; flex-shrink:0; position:relative; z-index:18; }}
  #viewerTab {{ align-self:center; background:#1f1f27; border:1px solid #3f3f46; border-right:none; border-radius:6px 0 0 6px; padding:8px 4px; cursor:pointer; display:flex; flex-direction:column; align-items:center; gap:4px; color:#d4d4d8; box-shadow:-2px 0 8px rgba(0,0,0,0.5); transition:background 0.15s; user-select:none; }}
  #viewerTab:hover, #viewerTab.open {{ background:#9147ff; color:#fff; border-color:#a970ff; }}
  .vtab-lbl {{ writing-mode:vertical-rl; transform:rotate(180deg); font-size:10px; font-weight:bold; letter-spacing:0.6px; text-transform:uppercase; }}
  #viewerDrawer {{ width:160px; background:#121216; border-left:1px solid #2c2c34; display:none; flex-direction:column; overflow:hidden; }}
  #viewerDrawer.open {{ display:flex; }}
  .vd-hdr {{ padding:5px 7px; background:#0e0e10; border-bottom:1px solid #26262c; font-size:10px; font-weight:bold; color:#adadb8; letter-spacing:0.4px; }}
  .vd-body {{ flex:1; overflow-y:auto; padding:5px 6px; display:flex; flex-direction:column; gap:8px; }}
  .vd-sec-hdr {{ font-size:9.5px; font-weight:bold; color:#e4e4e7; display:flex; align-items:center; gap:4px; padding:2px 4px; background:#19191f; border-radius:3px; border-left:3px solid #71717a; margin-bottom:2px; letter-spacing:0.3px; }}
  .vd-sec-hdr .plat-logo {{ margin-right:0; }}
  .vd-cnt {{ margin-left:auto; font-size:9px; color:#d4d4d8; background:#27272a; padding:0 5px; border-radius:8px; }}
  .vd-empty {{ font-size:10px; color:#71717a; padding:2px 6px; font-style:italic; }}
  .vd-user {{ font-size:11px; padding:2px 5px; border-radius:3px; cursor:pointer; color:#d4d4d8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; display:flex; align-items:center; gap:4px; }}
  .vd-user:hover {{ background:#27272a; color:#fff; }}
  .vd-user.lurker {{ color:#8e8e98; font-style:italic; }}
  .msg {{ line-height:1.42; word-wrap:break-word; padding:var(--msg-pad); background:#18181b; transition:opacity 0.6s ease; }}
  .msg:nth-child(even) {{ background:#202025; }} .msg:hover {{ background:#2c2c34; }}
  .msg-ts {{ display:var(--ts-disp); font-size:10px; color:#71717a; margin-right:4px; font-variant-numeric:tabular-nums; }}
  .msg.bot-row {{ opacity:0.85; border-left:2px solid #52525b; }}
  .msg.mention-row {{ background:var(--mention-bg) !important; border-left:3px solid #eab308; }}
  .msg.first-row {{ background:var(--first-bg) !important; border-left:3px solid #14b8a6; }}
  .msg.raider-row {{ background:var(--raid-bg) !important; border-left:3px solid #10b981; }}
  .msg.deleted-row {{ opacity:0.45; }} .msg.deleted-row .msg-body {{ text-decoration:line-through; }}
  .msg.alert-card {{ border-left:4px solid #fff; margin:2px 4px; border-radius:3px; font-weight:500; }}
  .reply-ctx {{ font-size:10.5px; color:#a1a1aa; margin-bottom:2px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
  .qol-pill {{ font-size:9px; font-weight:bold; padding:1px 4px; border-radius:2px; color:#fff; margin-right:4px; vertical-align:middle; letter-spacing:0.3px; }}
  .qol-new {{ background:#0d9488; }} .qol-raid {{ background:#059669; }}
  .user.clickable {{ cursor:pointer; }} .user.clickable:hover {{ text-decoration:underline; }}
  .mod-btns {{ display:none; margin-left:6px; }} .msg:hover .mod-btns, .msg.automod-row .mod-btns, .msg.deleted-row .mod-btns {{ display:inline; }}
  .mbtn {{ font-size:10px; padding:1px 4px; margin-left:2px; background:#3a3a44; color:#fff; border:none; cursor:pointer; border-radius:2px; }}
  .mbtn.rep:hover, .mbtn.pin:hover {{ background:#9147ff; }} .mbtn.app {{ background:#15803d; }} .mbtn.undo {{ background:#0284c7; }} .mbtn.del:hover {{ background:#d97706; }} .mbtn.to:hover {{ background:#2563eb; }} .mbtn.ban:hover {{ background:#dc2626; }}
  .reply-box {{ background:#0e0e10; border-top:1px solid #333; padding:5px 6px; display:flex; flex-direction:column; gap:4px; position:relative; }}
  #replyBanner {{ display:none; font-size:10.5px; color:#d8b4fe; background:#27272a; padding:2px 6px; border-radius:3px; justify-content:space-between; align-items:center; }}
  .bottom-ctrl-row {{ display:flex; gap:4px; font-size:10.5px; color:#adadb8; align-items:center; flex-wrap:wrap; }}
  .send-group {{ display:inline-flex; align-items:center; gap:2px; background:#141418; padding:1px 4px; border-radius:3px; border:1px solid #27272a; }}
  .send-lbl {{ font-size:9.5px; font-weight:bold; color:#a1a1aa; margin-right:2px; }}
  .tgt-chk {{ display:inline-flex; align-items:center; gap:1px; cursor:pointer; padding:1px 3px; border-radius:2px; }}
  .tgt-chk:hover {{ background:#27272a; }}
  .tgt-chk input {{ margin:0 1px 0 0; }}
  .tgt-chk .plat-logo {{ margin-right:0; }}
  .all-pill {{ font-size:9px; font-weight:bold; padding:1px 5px; background:#27272a; color:#a1a1aa; border:1px solid #3f3f46; border-radius:2px; cursor:pointer; margin-left:2px; transition:background 0.15s, color 0.15s; }}
  .all-pill:hover {{ border-color:#60a5fa; color:#fff; }}
  .all-pill.on {{ background:#2563eb; color:#fff; border-color:#60a5fa; }}
  .mod-btns-bottom {{ display:flex; gap:3px; align-items:center; }}
  .mode-btn {{ font-size:9.5px; padding:1px 5px; background:#27272a; color:#d4d4d8; border:1px solid #3f3f46; border-radius:2px; cursor:pointer; }}
  .mode-btn.on {{ background:#9147ff; color:#fff; border-color:#a970ff; }}
  .mode-btn.shield.on {{ background:#dc2626; color:#fff; border-color:#f87171; }}
  .mode-btn.clr:hover {{ background:#dc2626; color:#fff; }}
  .reply-row {{ display:flex; gap:4px; align-items:center; }}
  #charCount {{ font-size:10px; color:#71717a; white-space:nowrap; }}
  .cp-btn {{ background:#2f2f35; color:#fff; padding:3px 5px; display:inline-flex; align-items:center; justify-content:center; border-radius:3px; }} .cp-btn:hover {{ background:#9147ff; }}
  .cp-btn.tts-on {{ background:#15803d; }}
  .tts-wrap {{ position:relative; display:inline-flex; align-items:center; }}
  #ttsVolPop {{ display:none; position:absolute; bottom:28px; left:50%; transform:translateX(-50%); background:#18181b; border:1px solid #9147ff; border-radius:5px; padding:6px 4px; flex-direction:column; align-items:center; gap:4px; z-index:35; box-shadow:0 -4px 12px rgba(0,0,0,0.85); width:26px; }}
  .tts-wrap.show-vol #ttsVolPop {{ display:flex; }}
  #ttsVolSlider {{ writing-mode:vertical-lr; direction:rtl; width:14px; height:72px; accent-color:#22c55e; cursor:pointer; margin:0; }}
  #ttsVolLbl {{ font-size:8.5px; font-weight:bold; color:#d4d4d8; }}
  .popup-menu {{ display:none; position:absolute; bottom:66px; left:4px; right:4px; max-height:310px; overflow-y:auto; background:#18181b; border:1px solid #9147ff; border-radius:4px; padding:6px; z-index:25; box-shadow:0 -4px 14px rgba(0,0,0,0.85); }}
  #custMenu {{ top:32px; bottom:auto; left:auto; right:6px; width:min(350px, calc(100vw - 12px)); max-height:calc(100vh - 76px); padding:7px; }}
  .plat-tabs {{ display:flex; gap:3px; margin:4px 0; border-bottom:1px solid #27272a; padding-bottom:4px; flex-wrap:wrap; }}
  #custMenu .plat-tabs {{ flex-wrap:nowrap; gap:2px; }}
  #custMenu .plat-tabs .ptab {{ flex:1; justify-content:center; padding:2px 3px; font-size:9.5px; white-space:nowrap; }}
  .help-lnk {{ color:#bf94ff; text-decoration:none; font-size:9.5px; padding:1px 5px; border:1px solid #3f3f46; border-radius:3px; background:#23232b; }} .help-lnk:hover {{ background:#9147ff; color:#fff; border-color:#a970ff; }}
  .ver-tag {{ font-size:9px; color:#a1a1aa; background:#23232b; padding:1px 5px; border-radius:3px; border:1px solid #2e2e36; }}
  .ptab {{ font-size:10px; font-weight:bold; padding:2px 6px; background:#23232a; color:#a1a1aa; border:1px solid #333; border-radius:3px; cursor:pointer; display:inline-flex; align-items:center; gap:3px; }}
  .ptab .plat-logo {{ margin-right:0; }}
  .ptab:hover {{ color:#fff; border-color:#71717a; }}
  .ptab.active {{ background:#9147ff; color:#fff; border-color:#a970ff; }}
  .sub-tabs {{ display:flex; gap:4px; margin-bottom:6px; }}
  .stab {{ flex:1; background:#1c1c22; color:#a1a1aa; border:1px solid #2e2e36; border-radius:4px; padding:3px 6px; font-size:10px; font-weight:bold; cursor:pointer; }}
  .stab.active {{ background:#2e2e38; color:#fff; border-color:#9147ff; }}
  .ptab.kick.active {{ background:#15803d; color:#fff; border-color:#53fc18; }}
  .ptab.yt.active {{ background:#dc2626; color:#fff; border-color:#ff0033; }}
  .cust-stack {{ display:flex; flex-direction:column; gap:5px; margin-top:4px; }}
  .cust-sec {{ background:#121216; border:1px solid #27272a; border-radius:4px; padding:5px 6px; }}
  .cust-sec-title {{ font-size:9.5px; font-weight:bold; color:#bf94ff; text-transform:uppercase; letter-spacing:0.4px; margin-bottom:4px; display:block; }}
  details.cust-det summary {{ font-size:10px; font-weight:bold; color:#bf94ff; cursor:pointer; user-select:none; list-style:none; display:flex; align-items:center; justify-content:space-between; }} details.cust-det summary::-webkit-details-marker {{ display:none; }} details.cust-det[open] summary {{ margin-bottom:5px; }}
  .cust-2col {{ display:grid; grid-template-columns:1fr 1fr; gap:3px 8px; font-size:10.5px; }}
  .cust-chk {{ display:flex; align-items:center; gap:4px; cursor:pointer; color:#e4e4e7; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
  .cust-chk input {{ margin:0; accent-color:#9147ff; }}
  .conn-row {{ display:flex; flex-direction:column; gap:2px; margin-bottom:5px; }}
  .conn-lbl {{ font-size:9.5px; color:#a1a1aa; font-weight:bold; }}
  .mac-edit-row {{ display:flex; align-items:center; gap:4px; padding:3px 5px; background:#19191f; border:1px solid #27272a; border-radius:3px; font-size:10.5px; }}
  .bot-cmd-row {{ display:flex; align-items:center; justify-content:space-between; gap:4px; padding:3px 5px; border-bottom:1px solid #222228; font-size:10.5px; }}
  .bot-cmd-row:last-child {{ border-bottom:none; }}
  .cmd-item {{ padding:5px 7px; border-radius:3px; cursor:pointer; display:flex; flex-direction:column; gap:1px; border-bottom:1px solid #26262c; }}
  .cmd-item:hover, .cmd-item.sel {{ background:#32264d; }}
  .cmd-name {{ font-size:11.5px; font-weight:bold; color:#e9d5ff; display:flex; align-items:center; gap:5px; }}
  .cmd-desc {{ font-size:10px; color:#a1a1aa; }}
  .cp-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:3px; margin-top:4px; }}
  .cp-item {{ background:#26262c; border:1px solid #333; border-radius:2px; padding:4px 5px; text-align:left; cursor:pointer; color:#fff; display:flex; flex-direction:column; overflow:hidden; }}
  .cp-title {{ font-size:10px; font-weight:bold; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }} .cp-cost {{ font-size:9px; color:#bf94ff; }}
  .em-sub-hdr {{ font-size:9.5px; font-weight:bold; color:#a1a1aa; text-transform:uppercase; letter-spacing:0.4px; margin:5px 0 3px; padding-bottom:2px; border-bottom:1px solid #27272a; }}
  .em-grid {{ display:grid; grid-template-columns:repeat(6,1fr); gap:3px; }}
  .em-item {{ background:#26262c; border:1px solid #333; border-radius:2px; padding:4px 2px; cursor:pointer; color:#fff; display:flex; flex-direction:column; align-items:center; justify-content:center; overflow:hidden; }}
  .em-item:hover {{ border-color:#9147ff; background:#32323a; }}
  .em-item img {{ height:24px; width:auto; max-width:100%; object-fit:contain; }}
  .em-code {{ font-size:8.5px; color:#adadb8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:100%; margin-top:2px; }}

  body.drag-unlocked #topBar,
  body.drag-unlocked #statusBar,
  body.drag-unlocked #actSection,
  body.drag-unlocked #pinBanner,
  body.drag-unlocked #mainArea,
  body.drag-unlocked #replyBox {{
    outline: 2px dashed #a855f7 !important;
    outline-offset: -2px !important;
    position: relative !important;
  }}
  .sec-move-bar {{
    display: none;
    position: absolute;
    top: 2px;
    left: 50%;
    transform: translateX(-50%);
    background: #18181b;
    border: 1px solid #a855f7;
    border-radius: 4px;
    padding: 1px 7px;
    z-index: 9999;
    gap: 5px;
    align-items: center;
    font-size: 10px;
    font-weight: bold;
    color: #f3e8ff;
    box-shadow: 0 2px 8px rgba(0,0,0,0.9);
    pointer-events: auto;
  }}
  body.drag-unlocked .sec-move-bar {{ display: inline-flex !important; }}
  .sec-move-btn {{
    background: #7e22ce;
    color: #fff;
    border: none;
    border-radius: 3px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: bold;
    cursor: pointer;
  }}
  .sec-move-btn:hover {{ background: #a855f7; }}

</style></head><body>
  <div id="raidToast"><span id="raidToastText">🚀 Twitch Raid Started!</span><button onclick="cancelRaid()">Cancel Raid</button></div>
  <div id="userCard"></div>
  <div class="bar" id="topBar">
    <span class="ad-pill" id="adPillTW" title="Twitch Ad Status (Grey = Idle, Yellow = &lt;2m Warning, Green = Active, Red = Ads Over)"><span class="plat-logo"><svg width="11" height="11" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span><span id="adTxtTW">ADS</span></span>
    <button type="button" class="snz-btn" id="btnSnoozeTW" disabled title="Snooze next Twitch ad break by 5m (lights up when live with upcoming ad)" onclick="snoozeTwAd()">Snooze +5m</button>
    <span class="ad-pill" id="adPillKICK" title="Kick Ad Status (Grey = Idle, Yellow = &lt;2m Warning, Green = Active, Red = Ads Over)"><span class="plat-logo"><svg width="11" height="11" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span><span id="adTxtKICK">ADS</span></span>
    <div id="raidBarPill" title="Start or manage Twitch Raid" onclick="toggleRaidMenu()"><span id="raidBarTxt">&#128640; RAID</span><button type="button" id="raidBarNow" class="raid-x" style="display:none;" disabled title="Unlocks after 30s ? opens Twitch Stream Manager & target channel" onclick="event.stopPropagation();raidNow()">Raid Now</button><button type="button" id="raidBarCancel" class="raid-x" style="display:none;" title="Cancel Outgoing Twitch Raid" onclick="event.stopPropagation();cancelRaid()">Cancel</button></div>
    <span class="flex-spacer" id="spTop1" title="Empty Spacer (moves items left/right)"></span>
    <span class="flex-spacer" id="spTop2" title="Empty Spacer (moves items left/right)"></span>
    <button class="cust-btn" id="lockLayoutBtn" title="Lock / Unlock Rearrange Layout" onclick="toggleDragLock()">&#128274;</button>
    <button class="cust-btn" id="btnSettings" title="Customize Layout, Connections &amp; Bots" onclick="toggleCustomize()">&#9881; Settings</button>
  </div>
  <div class="status-bar" id="statusBar">
    <span class="live-pill total-pill" id="pillTOTAL" title="Grand Total Live Viewers (Click to hide/show)" onclick="toggleHideStat('total_v')"><span class="eye-ico"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg></span><span class="stat-val" id="cntTOTAL">-</span></span>
    <span class="live-pill" id="pillTW" data-plat="TW" title="Twitch Status"><span class="dot" id="dotTW"></span><span class="plat-logo"><svg width="13" height="13" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span><span class="stat-val" id="cntTW" data-stat="views" title="Click to hide/show Twitch viewers" onclick="toggleHideStat('tw_v')">-</span><span class="uptime-val" id="upTW" data-stat="uptime" title="Click to hide/show Twitch live timer" onclick="toggleHideStat('tw_t')">--:--</span></span>
    <span class="live-pill" id="pillYT1" data-plat="YT1" title="YouTube (Horizontal) Status"><span class="dot" id="dotYT1"></span><span class="plat-logo"><svg width="16" height="14" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">H</span></span><span class="stat-val" id="cntYT1" data-stat="views" title="Click to hide/show YouTube (Horiz) viewers" onclick="toggleHideStat('yt1_v')">-</span><span class="uptime-val" id="upYT1" data-stat="uptime" title="Click to hide/show YouTube (Horiz) live timer" onclick="toggleHideStat('yt1_t')">--:--</span></span>
    <span class="live-pill" id="pillYT2" data-plat="YT2" title="YouTube (Vertical) Status"><span class="dot" id="dotYT2"></span><span class="plat-logo"><svg width="16" height="14" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">V</span></span><span class="stat-val" id="cntYT2" data-stat="views" title="Click to hide/show YouTube (Vert) viewers" onclick="toggleHideStat('yt2_v')">-</span><span class="uptime-val" id="upYT2" data-stat="uptime" title="Click to hide/show YouTube (Vert) live timer" onclick="toggleHideStat('yt2_t')">--:--</span></span>
    <span class="live-pill" id="pillKICK" data-plat="KICK" title="Kick Status"><span class="dot" id="dotKICK"></span><span class="plat-logo"><svg width="13" height="13" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span><span class="stat-val" id="cntKICK" data-stat="views" title="Click to hide/show Kick viewers" onclick="toggleHideStat('kick_v')">-</span><span class="uptime-val" id="upKICK" data-stat="uptime" title="Click to hide/show Kick live timer" onclick="toggleHideStat('kick_t')">--:--</span></span>
    <span class="flex-spacer" id="spSt1" title="Empty Spacer"></span>
    <span class="flex-spacer" id="spSt2" title="Empty Spacer"></span>
    <button class="yt-act-btn" data-ytctrl="1" id="autoYtBtn" title="Auto-find active YouTube chats (Red = Off, Green = Connected)" onclick="autoFindYT()"><svg width="13" height="11" viewBox="0 0 24 24" style="vertical-align:-1px;margin-right:3px;"><path fill="#fff" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#cc0000" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>Auto</button>
    <button class="swap-btn" id="swapYtBtn" data-ytctrl="1" title="Swap YouTube Horizontal ↔ Vertical streams" onclick="swapYT()">⇄</button>
    <button class="yt-act-btn" id="mergeYtBtn" data-ytctrl="1" title="Merge saved YouTube URLs from Settings → Platforms → YouTube" onclick="connectYT()"><svg width="13" height="11" viewBox="0 0 24 24" style="vertical-align:-1px;margin-right:3px;"><path fill="#fff" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#cc0000" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>Merge</button>
  </div>
  <div id="setupBanner"><span id="setupBannerTxt">👋 Welcome! Connect Twitch or Kick to get started.</span><div style="display:flex;gap:4px;"><button type="button" onclick="openConnSetup()">Open Setup</button><button type="button" class="disc-btn" onclick="dismissSetup()">✕</button></div></div>
  {act_block}
  <div id="pinBanner"><span>📌</span><span class="pin-body" id="pinBody"></span><button type="button" class="pin-unpin" onclick="unpinMsg()">Unpin</button></div>
  <div id="mainArea" onclick="closePopups('');closeUserCard()">
    <div id="feedWrap">
      <div id="chatFilterBar"><span style="font-size:9.5px;font-weight:bold;color:#71717a;margin-right:2px;">FILTER:</span><button type="button" class="cf-pill active" id="cfAll" onclick="setChatFilter('all')">All</button><button type="button" class="cf-pill" id="cfMentions" onclick="setChatFilter('mentions')">@Mentions</button><button type="button" class="cf-pill" id="cfFirst" onclick="setChatFilter('first')">First-Time</button><button type="button" class="cf-pill" id="cfStaff" onclick="setChatFilter('staff')">Mods / VIPs</button></div>
      <div id="feed" onscroll="checkScroll()"></div>
      <div id="pausePill" onclick="event.stopPropagation();jumpBottom()">Paused — Jump to latest ↓</div>
    </div>
    <div id="viewerDock" onclick="event.stopPropagation()">
      <div id="viewerTab" title="Toggle Viewer List" onclick="toggleViewerDrawer()"><span>👥</span><span class="vtab-lbl">Viewer List</span></div>
      <div id="viewerDrawer">
        <div class="vd-hdr"><span>VIEWER LIST</span></div>
        <div class="vd-body" id="viewerListBody"></div>
      </div>
    </div>
  </div>
  <div id="custMenu" class="popup-menu">
    <div style="font-size:10.5px;font-weight:bold;color:#e4e4e7;display:flex;justify-content:space-between;align-items:center;"><span style="display:inline-flex;align-items:center;gap:5px;">⚙ Settings <span class="ver-tag">{APP_VERSION}</span></span><span style="display:inline-flex;align-items:center;gap:6px;"><a class="help-lnk" href="{GITHUB_URL}" target="_blank" rel="noopener" title="Open setup guide &amp; docs on GitHub">Help</a><span style="cursor:pointer;padding:0 3px;" onclick="toggleCustomize()">✕</span></span></div>
    <div class="plat-tabs">
      <button type="button" class="ptab active" id="tabSetGen" onclick="switchSettingsTab('gen')">General</button>
      <button type="button" class="ptab" id="tabSetVis" onclick="switchSettingsTab('vis')">Visuals</button>
      <button type="button" class="ptab" id="tabSetPlat" onclick="switchSettingsTab('plat')">Platforms</button>
      <button type="button" class="ptab" id="tabSetOv" onclick="switchSettingsTab('ov')">Overlays</button>
      <button type="button" class="ptab" id="tabSetAct" onclick="switchSettingsTab('act')">Activity</button>
      <button type="button" class="ptab" id="tabSetMac" onclick="switchSettingsTab('mac')">Bots</button>
    </div>
    <div id="paneSetGen" class="cust-stack">
      <div class="cust-sec">
        <span class="cust-sec-title">Active Platforms</span>
        <div class="cust-2col">
          <label class="cust-chk"><input type="checkbox" id="cfgPlatTW" checked onchange="toggleMasterPlat('TW', this.checked)"> <span class="plat-logo" title="Twitch"><svg width="13" height="13" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span> Twitch</label>
          <label class="cust-chk"><input type="checkbox" id="cfgPlatYT1" checked onchange="toggleMasterPlat('YT1', this.checked)"> <span class="plat-logo" title="YouTube (Horiz)"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">H</span></span> YT Horiz</label>
          <label class="cust-chk"><input type="checkbox" id="cfgPlatYT2" checked onchange="toggleMasterPlat('YT2', this.checked)"> <span class="plat-logo" title="YouTube (Vert)"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">V</span></span> YT Vert</label>
          <label class="cust-chk"><input type="checkbox" id="cfgPlatKICK" checked onchange="toggleMasterPlat('KICK', this.checked)"> <span class="plat-logo" title="Kick"><svg width="13" height="13" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span> Kick</label>
        </div>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Quick OBS / Meld Dock URLs</span>
        <div style="display:flex;gap:4px;">
          <button type="button" style="flex:1;font-size:10px;padding:3px;" onclick="copyDockPath('/','Full Dock')">Copy Full (/)</button>
          <button type="button" style="flex:1;font-size:10px;padding:3px;" onclick="copyDockPath('/chat','Chat Only')">Copy Chat</button>
          <button type="button" style="flex:1;font-size:10px;padding:3px;" onclick="copyDockPath('/activity','Activity')">Copy Activity</button>
        </div>
        <div id="dockCopyMsg" style="font-size:9.5px;color:#22c55e;margin-top:2px;"></div>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Viewer List</span>
        <div class="cust-2col">
          <label class="conn-lbl">Sidebar Position<select id="cfgVListSideGen" class="cfg-inp" onchange="document.getElementById('cfgVListSide').value=this.value;saveUiCfg()"><option value="right">Right Edge</option><option value="left">Left Edge</option><option value="hide">Hidden</option></select></label>
          <div style="display:flex;flex-direction:column;gap:3px;justify-content:center;">
            <label class="cust-chk"><input type="checkbox" id="cfgVListBOTS" checked onchange="saveUiCfg()"> Show Bots</label>
            <label class="cust-chk"><input type="checkbox" id="cfgShowLurkers" checked onchange="saveUiCfg();fetchViewers()"> Non-Chatters</label>
          </div>
        </div>
      </div>
      <div class="cust-sec">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;"><span class="cust-sec-title" style="margin:0;">Updates &amp; Diagnostics</span><div style="display:flex;gap:4px;"><button type="button" style="font-size:9.5px;padding:2px 5px;" onclick="copyErrorLog()">Copy Log</button><button type="button" style="font-size:9.5px;padding:2px 5px;" onclick="runUpdateCheck(true)">Check Updates</button></div></div>
        <div id="updStatusBox" style="font-size:10px;color:#a1a1aa;margin-bottom:4px;">Checking version &amp; dependencies...</div>
        <label class="cust-chk"><input type="checkbox" id="inpSaveErrLog" checked onchange="toggleSaveErrLog(this.checked)"> Save Error Log (error_log.txt, auto-clears in 7d)</label>
      </div>
      <button type="button" class="disc-btn" style="font-size:10.5px;padding:4px;" onclick="resetUiCfg()">Reset All Layout &amp; Visuals</button>
    </div>
    <div id="paneSetVis" class="cust-stack" style="display:none;">
      <div class="cust-sec">
        <span class="cust-sec-title">Quick Layout Preset</span>
        <div style="display:flex;gap:4px;">
          <select id="cfgLayoutPreset" class="cfg-inp">
            <option value="balanced">Default (Balanced Dock)</option>
            <option value="compact">Compact Streamer Dock</option>
            <option value="popout">Pop-Out Window (Activity Bottom)</option>
            <option value="minimal">Minimal (Chat &amp; Input Only)</option>
          </select>
          <button type="button" style="font-size:10px;padding:3px 8px;" onclick="applyLayoutPreset()">Apply</button>
        </div>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Look, Font &amp; Ad Timers</span>
        <div class="cust-2col">
          <label class="conn-lbl">Theme<select id="cfgTheme" class="cfg-inp" onchange="saveUiCfg()"><option value="dark">Dark Mode</option><option value="light">Light Mode</option></select></label>
          <label class="conn-lbl">Row Density<select id="cfgDensitySel" class="cfg-inp" onchange="document.getElementById('cfgCompactChat').checked=(this.value==='compact');saveUiCfg()"><option value="comfy">Comfortable</option><option value="compact">Compact</option></select></label>
          <label class="conn-lbl">Font Family<select id="cfgFontFamily" class="cfg-inp" onchange="saveUiCfg()"><option value="sans-serif">Default Sans</option><option value="'Segoe UI', Tahoma, sans-serif">Modern UI</option><option value="'Trebuchet MS', sans-serif">Rounded</option><option value="'Consolas', monospace">Monospace</option></select></label>
          <label class="conn-lbl">Font Size<select id="cfgFontSize" class="cfg-inp" onchange="saveUiCfg()"><option value="11">11px</option><option value="12">12px</option><option value="13">13px</option><option value="14">14px</option><option value="15">15px</option><option value="16">16px</option><option value="18">18px</option></select></label>
          <label class="conn-lbl">Twitch Ad Pill<select id="cfgAdStyleSel" class="cfg-inp" onchange="onAdStyleChange(this.value)"><option value="color">4-Stage Color</option><option value="neutral">Neutral Grey</option><option value="hide">Hidden</option></select></label>
          <label class="conn-lbl">Ad Snooze Btn<select id="cfgSnoozeStyleSel" class="cfg-inp" onchange="uiCfg.showSnooze=(this.value!=='hide');saveUiCfg()"><option value="show">Shown (Snooze +5m)</option><option value="hide">Hidden</option></select></label>
          <label class="conn-lbl">Row Style<select id="cfgRowStyle" class="cfg-inp" onchange="saveUiCfg()"><option value="striped">Classic Striped</option><option value="cards">Rounded Cards</option><option value="flat">Minimal Flat</option></select></label>
          <label class="conn-lbl">Accent Color<input type="color" id="cfgAccentColor" value="#9147ff" style="width:100%;height:24px;border:1px solid #3f3f46;background:#1f1f23;cursor:pointer;" onchange="saveUiCfg()"></label>
        </div>
        <div style="display:flex;gap:6px;align-items:center;margin-top:5px;font-size:10px;">
          <label class="cust-chk"><input type="color" id="cfgMentionCol" value="#eab308" style="width:20px;height:18px;border:none;background:none;" onchange="saveUiCfg()"> @Mention</label>
          <label class="cust-chk"><input type="color" id="cfgFirstCol" value="#14b8a6" style="width:20px;height:18px;border:none;background:none;" onchange="saveUiCfg()"> First-Time</label>
          <label class="cust-chk"><input type="color" id="cfgRaiderCol" value="#10b981" style="width:20px;height:18px;border:none;background:none;" onchange="saveUiCfg()"> Raider</label>
        </div>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Panel Placement</span>
        <div class="cust-2col">
          <label class="conn-lbl">Activity Feed<select id="cfgActPos" class="cfg-inp" onchange="if(uiCfg.customOrders)delete uiCfg.customOrders.panelZone;uiCfg.showActFeed=(this.value!=='hide');saveUiCfg()"><option value="top">Top (Above Chat)</option><option value="bottom">Bottom (Below Chat)</option><option value="hide">Hidden</option></select></label>
          <label class="conn-lbl">Pinned Banner<select id="cfgPinPos" class="cfg-inp" onchange="if(uiCfg.customOrders)delete uiCfg.customOrders.panelZone;uiCfg.showPin=(this.value!=='hide');saveUiCfg()"><option value="top">Top of Chat</option><option value="bottom">Bottom (Above Input)</option><option value="hide">Hidden</option></select></label>
          <label class="conn-lbl" style="grid-column:span 2;">Viewer List<select id="cfgVListSide" class="cfg-inp" onchange="uiCfg.showVList=(this.value!=='hide');saveUiCfg()"><option value="right">Right Edge</option><option value="left">Left Edge</option><option value="hide">Hidden</option></select></label>
        </div>
      </div>
      <details class="cust-sec cust-det">
        <summary><span>Fine-Tune Individual Buttons &amp; Bars</span><span>&#9662;</span></summary>
        <div class="cust-2col">
          <label class="cust-chk"><input type="checkbox" id="cfgShowStatusBar" checked onchange="saveUiCfg()"> Status Bar</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowYtBar" checked onchange="saveUiCfg()"> YT Buttons</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowViews" checked onchange="saveUiCfg()"> Viewers Count</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowTotal" checked onchange="saveUiCfg()"> Total Viewers</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowUptime" checked onchange="saveUiCfg()"> Uptime Timers</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowTargets" checked onchange="saveUiCfg()"> Send-To Pills</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowModBar" checked onchange="saveUiCfg()"> Mod Shortcuts</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowBtnCP" checked onchange="saveUiCfg()"> Channel Points</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowBtnEm" checked onchange="saveUiCfg()"> Emotes Button</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowBtnTools" checked onchange="saveUiCfg()"> Tools (&#129520;) Btn</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowScrollLock" checked onchange="saveUiCfg()"> Scroll Lock Btn</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowMarker" checked onchange="saveUiCfg()"> Marker (&#128681;) Btn</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowClip" checked onchange="saveUiCfg()"> Clip (&#127916;) Btn</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowPoll" checked onchange="saveUiCfg()"> Poll (&#128202;) Btn</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowFilterBar" checked onchange="saveUiCfg()"> Chat Filter Bar</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowCharCnt" checked onchange="saveUiCfg()"> Char Counter</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowTimestamps" onchange="saveUiCfg()"> Chat Timestamps</label>
          <label class="cust-chk"><input type="checkbox" id="cfgMentionChime" onchange="saveUiCfg()"> @Mention Chime</label>
          <label class="cust-chk"><input type="checkbox" id="cfgShowHints" checked onchange="saveUiCfg()"> Hover Hints</label>
          <label class="cust-chk"><input type="checkbox" id="actShowPlat" checked onchange="saveUiCfg()"> Activity Icons</label>
          <label class="cust-chk"><input type="checkbox" id="actShowTime" checked onchange="saveUiCfg()"> Activity Times</label>
          <label class="cust-chk"><input type="checkbox" id="actShowReplay" checked onchange="saveUiCfg()"> Replay (&#8635;) Btn</label>
          <label class="cust-chk"><input type="checkbox" id="actEchoChat" checked onchange="saveUiCfg()"> Echo Alerts in Chat</label>
        </div>
        <input type="checkbox" id="cfgCompactChat" style="display:none;">
        <input type="checkbox" id="cfgShowVList" style="display:none;">
        <input type="checkbox" id="cfgShowActFeed" style="display:none;">
        <input type="checkbox" id="cfgShowPin" style="display:none;">
        <input type="checkbox" id="cfgShowAdTW" style="display:none;">
        <input type="checkbox" id="cfgNeutralAds" style="display:none;">
        <input type="checkbox" id="cfgShowSnooze" style="display:none;">
        <input type="checkbox" id="cfgSpellSnooze" style="display:none;">
      </details>
      <details class="cust-sec cust-det">
        <summary><span>Platform Display Order</span><span>&#9662;</span></summary>
        <div id="platOrderList" style="display:flex;flex-direction:column;gap:3px;font-size:10.5px;"></div>
      </details>
    </div>
    <div id="paneSetOv" class="cust-stack" style="display:none;">
      <div class="cust-sec">
        <span class="cust-sec-title">Overlay Platform Filter</span>
        <div style="display:flex;gap:8px;flex-wrap:wrap;font-size:10.5px;">
          <label class="cust-chk"><input type="checkbox" id="ovShowTW" checked> <span class="plat-logo" title="Twitch"><svg width="13" height="13" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span></label>
          <label class="cust-chk"><input type="checkbox" id="ovShowYT1" checked> <span class="plat-logo" title="YouTube (Horiz)"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">H</span></span></label>
          <label class="cust-chk"><input type="checkbox" id="ovShowYT2" checked> <span class="plat-logo" title="YouTube (Vert)"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">V</span></span></label>
          <label class="cust-chk"><input type="checkbox" id="ovShowKICK" checked> <span class="plat-logo" title="Kick"><svg width="13" height="13" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span></label>
        </div>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Vertical Chat Overlay (/overlay)</span>
        <div style="display:flex;gap:6px;align-items:center;margin-bottom:5px;font-size:10px;">
          <span style="color:#a1a1aa;">Font(px):</span><input type="text" id="ovFont" value="16" style="max-width:38px;text-align:center;">
          <span style="color:#a1a1aa;">Fade(s):</span><input type="text" id="ovFade" value="0" style="max-width:38px;text-align:center;" title="0 = stay on screen">
        </div>
        <button type="button" style="width:100%;font-size:10.5px;" onclick="copyOvUrl('vert')">Copy Vertical Overlay URL</button>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Horizontal Ticker Overlay (/overlay_h)</span>
        <div style="display:flex;gap:6px;align-items:center;margin-bottom:5px;font-size:10px;">
          <span style="color:#a1a1aa;">Font:</span><input type="text" id="ovHFont" value="18" style="max-width:34px;text-align:center;">
          <span style="color:#a1a1aa;">Speed:</span><input type="text" id="ovHSpeed" value="55" style="max-width:34px;text-align:center;">
          <span style="color:#a1a1aa;">Idle(s):</span><input type="text" id="ovHIdle" value="150" style="max-width:38px;text-align:center;">
        </div>
        <button type="button" style="width:100%;font-size:10.5px;" onclick="copyOvUrl('horiz')">Copy Horizontal Overlay URL</button>
      </div>
      <span id="ovCopyMsg" style="font-size:10px;color:#22c55e;text-align:center;"></span>
    </div>
    <div id="paneSetPlat" class="cust-stack" style="display:none;">
      <div class="cust-sec" style="padding:4px 6px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:4px;font-size:10px;">
          <label class="cust-chk"><input type="checkbox" id="qPlatTW" checked onchange="toggleMasterPlat('TW', this.checked)"> <span class="plat-logo" title="Twitch"><svg width="13" height="13" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span></label>
          <label class="cust-chk"><input type="checkbox" id="qPlatYT1" checked onchange="toggleMasterPlat('YT1', this.checked)"> <span class="plat-logo" title="YouTube (Horiz)"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">H</span></span></label>
          <label class="cust-chk"><input type="checkbox" id="qPlatYT2" checked onchange="toggleMasterPlat('YT2', this.checked)"> <span class="plat-logo" title="YouTube (Vert)"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">V</span></span></label>
          <label class="cust-chk"><input type="checkbox" id="qPlatKICK" checked onchange="toggleMasterPlat('KICK', this.checked)"> <span class="plat-logo" title="Kick"><svg width="13" height="13" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span></label>
        </div>
      </div>
      <div class="sub-tabs" id="platSubTabsRow">
        <button type="button" class="stab active" id="subPlatTW" onclick="switchPlatSub('tw')"><span class="plat-logo" title="Twitch"><svg width="13" height="13" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></span>Twitch</button>
        <button type="button" class="stab" id="subPlatYT" onclick="switchPlatSub('yt')"><span class="plat-logo" title="YouTube"><svg width="15" height="13" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg></span>YouTube</button>
        <button type="button" class="stab" id="subPlatKICK" onclick="switchPlatSub('kick')"><span class="plat-logo" title="Kick"><svg width="13" height="13" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></span>Kick</button>
      </div>
      <div id="platBoxTW" class="cust-stack">
        <div class="cust-sec">
          <span class="cust-sec-title">Twitch Connection</span>
          <div class="conn-row"><span class="conn-lbl">Channel</span><input type="text" id="inpTwCh"></div>
          <div class="conn-row"><span class="conn-lbl">OAuth Token</span><input type="password" id="inpTwTok" placeholder="(leave blank to keep)"></div>
          <div style="margin-top:4px;">
            <label class="cust-chk"><input type="checkbox" id="cfgVListTW" checked onchange="saveUiCfg()"> Show Twitch in Viewer List</label>
          </div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Cross-Platform Raid Notice</span>
          <label class="cust-chk" style="margin-bottom:4px;"><input type="checkbox" id="inpRaidCross"> Auto-post Twitch raids to YT &amp; Kick</label>
          <div class="conn-row" style="margin-bottom:0;"><span class="conn-lbl">Message ({{streamer}}, {{raider}}, {{viewers}})</span><input type="text" id="inpRaidCrossMsg"></div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Update Twitch Title &amp; Category</span>
          <div class="conn-row"><span class="conn-lbl">Title</span><input type="text" id="siTwTitle" placeholder="New Twitch title..."></div>
          <div class="conn-row"><span class="conn-lbl">Category / Game</span><input type="text" id="siTwGame" placeholder="e.g. Just Chatting"></div>
          <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="updateSinglePlat('tw')">Update Twitch</button><span id="siMsgTW" style="font-size:10px;color:#22c55e;"></span></div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Test Twitch Alerts &amp; Chat</span>
          <div style="display:flex;gap:4px;flex-wrap:wrap;">
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_follow')">Follow</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_sub')">Sub</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_bits')">Bits</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_raid')">Raid</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#5b21b6;" onclick="sendTestAlert('tw_chat')">Chat</button>
          </div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="saveConnSettings()">Save &amp; Apply Twitch</button><span class="connSaveMsg" style="font-size:10px;color:#22c55e;"></span></div>
      </div>
      <div id="platBoxYT" class="cust-stack" style="display:none;">
        <div class="cust-sec">
          <span class="cust-sec-title">YouTube Streams (ID or URL)</span>
          <div class="conn-row"><span class="conn-lbl">Horizontal Stream</span><div style="display:flex;gap:4px;"><input type="text" id="inpYt1" placeholder="Video ID or URL"><button type="button" class="disc-btn" onclick="disconnectYT('yt1')">✕</button></div></div>
          <div class="conn-row"><span class="conn-lbl">Vertical Stream</span><div style="display:flex;gap:4px;"><input type="text" id="inpYt2" placeholder="Video ID or URL"><button type="button" class="disc-btn" onclick="disconnectYT('yt2')">✕</button></div></div>
          <div style="display:flex;gap:4px;margin-top:4px;"><button type="button" onclick="autoFindYT()">Auto-Find</button><button type="button" onclick="swapYT()">Swap H/V</button></div>
          <div class="cust-2col" style="margin-top:5px;">
            <label class="cust-chk"><input type="checkbox" id="cfgVListYT1" checked onchange="saveUiCfg()"> YT (Horiz) List</label>
            <label class="cust-chk"><input type="checkbox" id="cfgVListYT2" checked onchange="saveUiCfg()"> YT (Vert) List</label>
          </div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Update YouTube Live Title</span>
          <div class="conn-row"><span class="conn-lbl">Title</span><input type="text" id="siYtTitle" placeholder="New YouTube title..."></div>
          <div class="cust-2col" style="margin-bottom:4px;">
            <label class="cust-chk"><input type="checkbox" id="siYt1Chk" checked> Horizontal</label>
            <label class="cust-chk"><input type="checkbox" id="siYt2Chk" checked> Vertical</label>
          </div>
          <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="updateSinglePlat('yt')">Update YouTube</button><span id="siMsgYT" style="font-size:10px;color:#22c55e;"></span></div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Test YouTube Alerts &amp; Chat</span>
          <div style="display:flex;gap:4px;flex-wrap:wrap;">
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#dc2626;" onclick="sendTestAlert('yt_sc')">Super Chat</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#dc2626;" onclick="sendTestAlert('yt_mem')">Member</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#dc2626;" onclick="sendTestAlert('yt_gift')">Gift</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#991b1b;" onclick="sendTestAlert('yt_chat')">Chat</button>
          </div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="saveConnSettings()">Save &amp; Apply YouTube</button><span class="connSaveMsg" style="font-size:10px;color:#22c55e;"></span></div>
      </div>
      <div id="platBoxKICK" class="cust-stack" style="display:none;">
        <div class="cust-sec">
          <span class="cust-sec-title">Kick Connection</span>
          <div class="conn-row"><span class="conn-lbl">Kick Username</span><input type="text" id="inpKickCh"></div>
          <div class="conn-row"><span class="conn-lbl">Client ID</span><input type="text" id="inpKickCid"></div>
          <div class="conn-row"><span class="conn-lbl">Client Secret</span><input type="password" id="inpKickSec" placeholder="(leave blank to keep)"></div>
          <div class="conn-row"><span class="conn-lbl">OAuth Redirect URI (HTTPS domain or localhost)</span><input type="text" id="inpKickRedir" placeholder="http://localhost:8000/kick_callback"></div>
          <div style="display:flex;gap:4px;margin-top:4px;"><button type="button" onclick="saveConnSettings(true)">Save &amp; Authorize Kick</button><button type="button" class="disc-btn" onclick="discKick()">Disconnect</button></div>
          <div class="cust-2col" style="margin-top:5px;">
            <label class="cust-chk"><input type="checkbox" id="cfgShowAdKICK" checked onchange="saveUiCfg()"> Kick Ad Pill</label>
            <label class="cust-chk"><input type="checkbox" id="cfgVListKICK" checked onchange="saveUiCfg()"> Viewer List</label>
          </div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Update Kick Title &amp; Category</span>
          <div class="conn-row"><span class="conn-lbl">Title</span><input type="text" id="siKickTitle" placeholder="New Kick title..."></div>
          <div class="conn-row"><span class="conn-lbl">Category / Game</span><input type="text" id="siKickGame" placeholder="e.g. Just Chatting"></div>
          <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="updateSinglePlat('kick')">Update Kick</button><span id="siMsgKICK" style="font-size:10px;color:#22c55e;"></span></div>
        </div>
        <div class="cust-sec">
          <span class="cust-sec-title">Test Kick Alerts &amp; Chat</span>
          <div style="display:flex;gap:4px;flex-wrap:wrap;">
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#15803d;" onclick="sendTestAlert('kick_follow')">Follow</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#15803d;" onclick="sendTestAlert('kick_sub')">Sub</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#15803d;" onclick="sendTestAlert('kick_kicks')">Kicks</button>
            <button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#166534;" onclick="sendTestAlert('kick_chat')">Chat</button>
          </div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="saveConnSettings()">Save &amp; Apply Kick</button><span class="connSaveMsg" style="font-size:10px;color:#22c55e;"></span></div>
      </div>
    </div>
    <div id="paneSetAct" class="cust-stack" style="display:none;">
      <div class="cust-sec">
        <span class="cust-sec-title">Visible Activity Event Types</span>
        <div class="cust-2col">
          <label class="cust-chk"><input type="checkbox" id="actEvFollow" checked onchange="saveUiCfg()"> Follows</label>
          <label class="cust-chk"><input type="checkbox" id="actEvSub" checked onchange="saveUiCfg()"> Subs / Members</label>
          <label class="cust-chk"><input type="checkbox" id="actEvGiftSub" checked onchange="saveUiCfg()"> Gift Subs</label>
          <label class="cust-chk"><input type="checkbox" id="actEvMoney" checked onchange="saveUiCfg()"> Bits / SC / Kicks</label>
          <label class="cust-chk"><input type="checkbox" id="actEvCP" checked onchange="saveUiCfg()"> Channel Points</label>
          <label class="cust-chk"><input type="checkbox" id="actEvRaid" checked onchange="saveUiCfg()"> Raids</label>
          <label class="cust-chk"><input type="checkbox" id="actEvSO" checked onchange="saveUiCfg()"> Shoutouts (!so)</label>
          <label class="cust-chk"><input type="checkbox" id="actEvHype" checked onchange="saveUiCfg()"> Hype / Streaks</label>
          <label class="cust-chk" style="grid-column:span 2;"><input type="checkbox" id="actEvSys" checked onchange="saveUiCfg()"> Bot / System Status</label>
        </div>
      </div>
    </div>
    <div id="paneSetMac" class="cust-stack" style="display:none;">
      <div class="cust-sec">
        <span class="cust-sec-title">Bot Automation &amp; Filters</span>
        <div class="conn-row"><span class="conn-lbl">Bot Engine</span><select id="inpBotPlat" class="cfg-inp"><option value="mixitup">Mix It Up (Local)</option><option value="streamerbot">Streamer.bot (WS)</option><option value="streamelements">StreamElements</option></select></div>
        <div class="conn-row"><span class="conn-lbl">Bot Usernames (comma-separated)</span><input type="text" id="inpBotUsers" placeholder="nightbot, streamelements, mixitup"></div>
        <div class="conn-row"><span class="conn-lbl">Ignored Usernames (comma-separated)</span><input type="text" id="inpIgnUsers" placeholder="ignoreduser1, ignoreduser2"></div>
        <div style="display:flex;gap:6px;align-items:center;"><button type="button" onclick="saveConnSettings()">Save &amp; Apply Bots</button><span class="connSaveMsg" style="font-size:10px;color:#22c55e;"></span></div>
      </div>
      <div class="cust-sec">
        <span class="cust-sec-title">Add Custom Quick Macro</span>
        <div style="display:flex;gap:4px;margin-bottom:4px;">
          <input type="text" id="newMacLbl" placeholder="Label (e.g. Discord)" style="max-width:110px;">
          <input type="text" id="newMacTxt" placeholder="Text/Command (e.g. !discord)">
          <button type="button" onclick="addCustomMacro()">+ Add</button>
        </div>
        <div id="macEditList" style="display:flex;flex-direction:column;gap:3px;max-height:110px;overflow-y:auto;"></div>
      </div>
      <div class="cust-sec">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;"><span class="cust-sec-title" style="margin:0;">Import From Connected Bot</span><button type="button" style="font-size:10px;padding:2px 6px;" onclick="pullBotCommands()">↻ Fetch Commands</button></div>
        <input type="text" id="botCmdSearch" placeholder="Search bot commands..." oninput="renderBotCmdList()" style="width:100%;box-sizing:border-box;margin-bottom:4px;">
        <div id="botCmdList" style="max-height:125px;overflow-y:auto;background:#0e0e10;border:1px solid #27272a;border-radius:3px;padding:3px;">
          <div style="font-size:10px;color:#71717a;padding:6px;text-align:center;">Click "Fetch Commands" to pull from your bot.</div>
        </div>
      </div>
    </div>
  </div>
  <div id="raidMenu" class="popup-menu" style="top:32px;bottom:auto;left:6px;right:auto;width:min(330px,calc(100vw - 12px));">
    <div style="font-size:10.5px;font-weight:bold;color:#e4e4e7;display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;"><span>&#128640; Multi-Platform Raid &amp; Stream End</span><span style="cursor:pointer;padding:0 3px;" onclick="toggleRaidMenu()">&#10005;</span></div>
    <div class="cust-sec" style="margin-bottom:5px;">
      <span class="cust-sec-title">Send Raid / Shoutout</span>
      <input type="text" id="raidTargetInp" placeholder="Channel name or YouTube URL..." oninput="onRaidTargetInput()" style="width:100%;box-sizing:border-box;margin-bottom:4px;">
      <div id="raidTargetStatus" style="font-size:10px;color:#a1a1aa;min-height:14px;margin-bottom:4px;">Type a Twitch username to check LIVE status...</div>
      <div id="recentRaidsBox" style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:5px;"></div>
      <div class="cust-2col" style="margin-bottom:5px;">
        <label class="cust-chk"><input type="checkbox" id="raidChkTW" checked> Twitch (/raid)</label>
        <label class="cust-chk"><input type="checkbox" id="raidChkKICK"> Kick (/raid)</label>
        <label class="cust-chk"><input type="checkbox" id="raidChkYT1"> YT Horiz (Chat)</label>
        <label class="cust-chk"><input type="checkbox" id="raidChkYT2"> YT Vert (Chat)</label>
      </div>
      <div style="display:flex;gap:4px;margin-bottom:4px;">
        <input type="text" id="raidCustomMsgInp" placeholder="Raid msg ({{target}})..." onchange="saveRaidMsgPref()" style="font-size:10px;">
        <button type="button" style="font-size:9.5px;padding:3px 6px;" onclick="copyRaidMsg()">Copy Msg</button>
      </div>
      <label class="cust-chk" style="margin-bottom:4px;font-size:10px;color:#86efac;"><input type="checkbox" id="raidAutoPostMsg" onchange="saveRaidMsgPref()"> Auto-post raid message to Twitch chat</label>
      <label class="cust-chk" style="margin-bottom:6px;font-size:10px;color:#d8b4fe;"><input type="checkbox" id="raidOpenYtStudio" checked> Open YT Studio Live Control Room (for Live Redirect)</label>
      <div style="display:flex;gap:4px;align-items:center;">
        <button type="button" style="flex:1;background:#059669;" onclick="submitMultiRaid()">Launch Raid</button>
        <span id="raidMenuMsg" style="font-size:9.5px;color:#86efac;"></span>
      </div>
    </div>
    <div class="cust-sec">
      <span class="cust-sec-title">End YouTube Broadcasts</span>
      <div style="display:flex;gap:4px;">
        <button type="button" class="disc-btn" style="flex:1;color:#fca5a5;" onclick="endYtStreams(['yt1'])">End YT Horiz</button>
        <button type="button" class="disc-btn" style="flex:1;color:#fca5a5;" onclick="endYtStreams(['yt2'])">End YT Vert</button>
        <button type="button" class="disc-btn" style="flex:1;background:#991b1b;color:#fff;" onclick="endYtStreams(['yt1','yt2'])">End Both</button>
      </div>
    </div>
  </div>
  <div id="pollMenu" class="popup-menu">
    <div style="font-size:10.5px;font-weight:bold;color:#e4e4e7;display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;"><span>&#128202; Twitch Polls &amp; Predictions</span><span style="cursor:pointer;padding:0 3px;" onclick="togglePollMenu()">&#10005;</span></div>
    <div class="plat-tabs">
      <button type="button" class="ptab active" id="tabPPPoll" onclick="switchPPTab('poll')">Poll</button>
      <button type="button" class="ptab" id="tabPPPred" onclick="switchPPTab('pred')">Prediction</button>
    </div>
    <div id="activePPBox" style="margin-bottom:5px;"></div>
    <div id="panePPPoll" class="cust-stack">
      <input type="text" id="pollTitleInp" placeholder="Poll question (max 60 chars)...">
      <div class="cust-2col">
        <input type="text" id="pollOpt1" placeholder="Choice 1">
        <input type="text" id="pollOpt2" placeholder="Choice 2">
        <input type="text" id="pollOpt3" placeholder="Choice 3 (opt)">
        <input type="text" id="pollOpt4" placeholder="Choice 4 (opt)">
      </div>
      <div style="display:flex;gap:4px;align-items:center;">
        <select id="pollDurSel" class="cfg-inp"><option value="30">30s</option><option value="60" selected>60s</option><option value="120">2m</option><option value="300">5m</option></select>
        <button type="button" style="flex:2;" onclick="createPollOrPred('poll')">Start Poll</button>
      </div>
    </div>
    <div id="panePPPred" class="cust-stack" style="display:none;">
      <input type="text" id="predTitleInp" placeholder="Prediction question (max 45 chars)...">
      <div class="cust-2col">
        <input type="text" id="predOpt1" value="Yes" placeholder="Outcome 1 (Blue)">
        <input type="text" id="predOpt2" value="No" placeholder="Outcome 2 (Pink)">
      </div>
      <div style="display:flex;gap:4px;align-items:center;">
        <select id="predDurSel" class="cfg-inp"><option value="60">1m</option><option value="120" selected>2m</option><option value="300">5m</option></select>
        <button type="button" style="flex:2;" onclick="createPollOrPred('prediction')">Start Prediction</button>
      </div>
    </div>
  </div>
  <div id="cmdMenu" class="popup-menu"></div>
  <div id="cpMenu" class="popup-menu">
    <div style="font-size:10px;font-weight:bold;color:#adadb8;display:flex;justify-content:space-between;align-items:center;"><span>Channel Points</span><div style="display:flex;gap:8px;"><span style="cursor:pointer;color:#bf94ff;" title="Reload rewards" onclick="toggleCP(true)">↻</span><span style="cursor:pointer" onclick="toggleCP()">✕</span></div></div>
    <div class="plat-tabs" id="cpTabs"></div>
    <div class="cp-grid" id="cpList">Loading...</div>
  </div>
  <div id="emMenu" class="popup-menu">
    <div style="font-size:10px;font-weight:bold;color:#adadb8;display:flex;gap:4px;align-items:center;"><input type="text" id="emSearch" placeholder="Search emotes..." oninput="filterEmotes()"><span style="cursor:pointer;padding:0 4px;" onclick="toggleEmotes()">✕</span></div>
    <div class="plat-tabs" id="emTabs"></div>
    <div id="emBody">Loading...</div>
  </div>
  <div id="toolsMenu" class="popup-menu">
    <div style="font-size:10px;font-weight:bold;color:#adadb8;display:flex;justify-content:space-between;align-items:center;"><span>Stream Tools</span><span style="cursor:pointer;padding:0 3px;" onclick="toggleToolsMenu()">&#10005;</span></div>
    <div class="plat-tabs">
      <button type="button" class="ptab active" id="tabToolMac" onclick="switchToolTab('mac')">&#9889; Macros</button>
      <button type="button" class="ptab" id="tabToolTts" onclick="switchToolTab('tts')">&#128266; Chat TTS</button>
      <button type="button" class="ptab" id="tabToolTst" onclick="switchToolTab('tst')">&#129514; Quick Tests</button>
    </div>
    <div id="paneToolMac"><div class="cp-grid" id="macList">Loading...</div></div>
    <div id="paneToolTts" style="display:none;padding:4px 2px;">
      <div style="display:flex;align-items:center;gap:8px;">
        <button type="button" class="cp-btn" id="ttsBtn" style="padding:4px 8px;" onclick="toggleTTS()">&#128263; TTS Off</button>
        <input type="range" id="ttsVolSlider" min="0" max="100" value="100" style="flex:1;accent-color:#22c55e;cursor:pointer;" oninput="onTtsVolChange(this.value)">
        <span id="ttsVolLbl" style="font-size:10px;font-weight:bold;color:#e4e4e7;min-width:28px;">100%</span>
      </div>
    </div>
    <div id="paneToolTst" style="display:none;flex-direction:column;gap:4px;padding-top:2px;">
      <div style="display:flex;gap:3px;"><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_follow')">TW Follow</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_sub')">TW Sub</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#7c3aed;" onclick="sendTestAlert('tw_bits')">TW Bits</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#5b21b6;" onclick="sendTestAlert('tw_chat')">TW Chat</button></div>
      <div style="display:flex;gap:3px;"><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#dc2626;" onclick="sendTestAlert('yt_sc')">YT SuperChat</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#dc2626;" onclick="sendTestAlert('yt_mem')">YT Member</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#991b1b;" onclick="sendTestAlert('yt_chat')">YT Chat</button></div>
      <div style="display:flex;gap:3px;"><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#15803d;" onclick="sendTestAlert('kick_follow')">Kick Follow</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#15803d;" onclick="sendTestAlert('kick_kicks')">Kick Kicks</button><button type="button" style="flex:1;font-size:9.5px;padding:3px;background:#166534;" onclick="sendTestAlert('kick_chat')">Kick Chat</button></div>
    </div>
  </div>
  <div class="reply-box" id="replyBox">
    <div id="replyBanner"><span id="replyLabel">Replying...</span><span style="cursor:pointer;font-weight:bold;" onclick="clearReply()">✕</span></div>
    <div class="bottom-ctrl-row" id="bottomCtrlRow">
      <button class="cp-btn" id="btnCP" title="Channel Points" onclick="toggleCP()"><svg width="15" height="15" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#d4d4d8" stroke="#71717a" stroke-width="1.5"/><circle cx="12" cy="12" r="7.5" fill="none" stroke="#a1a1aa" stroke-width="0.8" stroke-dasharray="2,1.5"/><text x="12" y="15" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#27272a" font-family="sans-serif">25&cent;</text></svg></button>
      <button class="cp-btn" id="btnEm" title="Emotes" onclick="toggleEmotes()"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#facc15" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M8.5 14.5c1 1.5 2.2 2 3.5 2s2.5-.5 3.5-2" stroke-linecap="round"/><circle cx="9" cy="9.5" r="1" fill="#facc15"/><circle cx="15" cy="9.5" r="1" fill="#facc15"/></svg></button>
      <button class="cp-btn" id="btnTools" title="Tools: Quick Macros, Chat TTS &amp; Quick Tests" onclick="toggleToolsMenu()"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#bf94ff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg></button>
      <button class="cp-btn" id="btnMarker" title="Create Twitch Stream Marker" onclick="quickMarker()">&#128681;</button>
      <button class="cp-btn" id="btnClip" title="Create &amp; Copy 30s Twitch Clip" onclick="quickClip()">&#127916;</button>
      <button class="cp-btn" id="btnPoll" title="Twitch Polls &amp; Predictions" onclick="togglePollMenu()">&#128202;</button>
      <span class="flex-spacer" id="spBot1" title="Empty Spacer"></span>
      <span class="flex-spacer" id="spBot2" title="Empty Spacer"></span>
      <button class="mode-btn shield" id="modeShield" title="Toggle Shield Mode (Twitch)" onclick="toggleMode('shield')">&#128737; Shield</button>
      <button class="mode-btn" id="modeSlow" title="Toggle Slow Mode (Twitch + Kick)" onclick="toggleMode('slow')">Slow</button>
      <button class="mode-btn" id="modeEmote" title="Toggle Emote-Only Mode (Twitch + Kick)" onclick="toggleMode('emote')">Emote</button>
      <button class="mode-btn" id="modeSub" title="Toggle Sub-Only Mode (Twitch + Kick)" onclick="toggleMode('sub')">Sub</button>
      <button class="mode-btn clr" id="btnClearChat" title="Clear Chat (Twitch + Kick)" onclick="clearTwChat()">Clear</button>
    </div>
    <div class="reply-row" id="replyInputRow">
      <div class="send-group" id="sendGroup">
        <label class="tgt-chk" data-plat="TW" title="Send to Twitch"><input type="checkbox" id="sendTW" checked onchange="updateCharCount()"><svg width="12" height="12" viewBox="0 0 24 24"><path fill="#9147ff" d="M4.265 3 3 6.236v13.223h4.502V21l2.531.85 2.392-2.391h3.658l4.923-4.924V3H4.265zm15.052 10.691-2.813 2.814h-4.502l-2.391 2.391v-2.391H5.813V4.688h13.504v9.003z"/><path fill="#fff" d="M15.38 7.922h1.687v4.922H15.38zm-4.641 0h1.688v4.922h-1.688z"/></svg></label>
        <label class="tgt-chk" data-plat="YT1" title="Send to YouTube (Horizontal)"><input type="checkbox" id="sendYT1" checked onchange="updateCharCount()"><span class="plat-logo"><svg width="14" height="12" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">H</span></span></label>
        <label class="tgt-chk" data-plat="YT2" title="Send to YouTube (Vertical)"><input type="checkbox" id="sendYT2" checked onchange="updateCharCount()"><span class="plat-logo"><svg width="14" height="12" viewBox="0 0 24 24"><path fill="#ff0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg><span class="yt-num">V</span></span></label>
        <label class="tgt-chk" data-plat="KICK" title="Send to Kick"><input type="checkbox" id="sendKICK" checked onchange="updateCharCount()"><svg width="12" height="12" viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#53fc18"/><path fill="#0b0e0f" d="M6 5h4v5l4.5-5H19l-5.5 6.2L19.5 19h-4.7L10 13.5V19H6V5z"/></svg></label>
        <button type="button" id="allTargetsBtn" class="all-pill on" title="Toggle all visible platforms on/off" onclick="toggleAllTargets()">All</button>
      </div>
      <span id="charCount"></span>
      <span class="flex-spacer" id="spInp1" title="Empty Spacer"></span>
      <span class="flex-spacer" id="spInp2" title="Empty Spacer"></span>
      <input type="text" id="replyText" placeholder="Send a message, @mention, or /command..." oninput="onChatInput()" onkeydown="onChatKeyDown(event)">
      <button id="btnSendChat" onclick="sendMsg()">Chat</button>
      <button class="mode-btn" id="btnScrollLock" style="padding:3px 5px;display:inline-flex;align-items:center;" title="Lock / Unlock Chat Auto-Scroll" onclick="toggleScrollLock()"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/></svg></button>
    </div>
  </div>
  <script>
    const BOT_FADE_MS = {BOT_FADE_SECONDS * 1000};
    const ALL_SLASH_CMDS = [
      {{cmd:'/raid', scope:'channel:manage:raids', usage:'/raid [channel]', desc:'Send viewers to another Twitch channel'}},
      {{cmd:'/unraid', scope:'channel:manage:raids', usage:'/unraid', desc:'Cancel an active outgoing Twitch raid'}},
      {{cmd:'/shoutout', scope:'moderator:manage:shoutouts', usage:'/shoutout [username]', desc:'Send !so and trigger official Twitch shoutout'}},
      {{cmd:'/title', scope:'channel:manage:broadcast', usage:'/title [new title]', desc:'Update stream title (Twitch + Kick)'}},
      {{cmd:'/game', scope:'channel:manage:broadcast', usage:'/game [category]', desc:'Change stream category/game (Twitch + Kick)'}},
      {{cmd:'/marker', scope:'channel:manage:broadcast', usage:'/marker [note]', desc:'Create a VOD stream marker at current timestamp'}},
      {{cmd:'/commercial', scope:'channel:edit:commercial', usage:'/commercial [30|60|90|120|180]', desc:'Run a Twitch ad break'}},
      {{cmd:'/announce', scope:'moderator:manage:announcements', usage:'/announce [message]', desc:'Highlight a message in Twitch chat'}},
      {{cmd:'/announceblue', scope:'moderator:manage:announcements', usage:'/announceblue [message]', desc:'Blue highlighted Twitch announcement'}},
      {{cmd:'/announcegreen', scope:'moderator:manage:announcements', usage:'/announcegreen [message]', desc:'Green highlighted Twitch announcement'}},
      {{cmd:'/announceorange', scope:'moderator:manage:announcements', usage:'/announceorange [message]', desc:'Orange highlighted Twitch announcement'}},
      {{cmd:'/announcepurple', scope:'moderator:manage:announcements', usage:'/announcepurple [message]', desc:'Purple highlighted Twitch announcement'}},
      {{cmd:'/shield', scope:'moderator:manage:shield_mode', usage:'/shield', desc:'Activate Twitch Shield Mode'}},
      {{cmd:'/shieldoff', scope:'moderator:manage:shield_mode', usage:'/shieldoff', desc:'Deactivate Twitch Shield Mode'}},
      {{cmd:'/slow', scope:'moderator:manage:chat_settings', usage:'/slow [seconds]', desc:'Enable slow mode (Twitch + Kick)'}},
      {{cmd:'/slowoff', scope:'moderator:manage:chat_settings', usage:'/slowoff', desc:'Disable slow mode (Twitch + Kick)'}},
      {{cmd:'/emoteonly', scope:'moderator:manage:chat_settings', usage:'/emoteonly', desc:'Restrict chat to emotes only (Twitch + Kick)'}},
      {{cmd:'/emoteonlyoff', scope:'moderator:manage:chat_settings', usage:'/emoteonlyoff', desc:'Disable emote-only mode (Twitch + Kick)'}},
      {{cmd:'/subscribers', scope:'moderator:manage:chat_settings', usage:'/subscribers', desc:'Restrict chat to subscribers only (Twitch + Kick)'}},
      {{cmd:'/subscribersoff', scope:'moderator:manage:chat_settings', usage:'/subscribersoff', desc:'Disable subscriber-only mode (Twitch + Kick)'}},
      {{cmd:'/followers', scope:'moderator:manage:chat_settings', usage:'/followers [minutes]', desc:'Restrict chat to followers (default 10m)'}},
      {{cmd:'/followersoff', scope:'moderator:manage:chat_settings', usage:'/followersoff', desc:'Disable follower-only mode'}},
      {{cmd:'/uniquechat', scope:'moderator:manage:chat_settings', usage:'/uniquechat', desc:'Enable unique-chat (R9K) mode'}},
      {{cmd:'/uniquechatoff', scope:'moderator:manage:chat_settings', usage:'/uniquechatoff', desc:'Disable unique-chat mode'}},
      {{cmd:'/clear', scope:'moderator:manage:chat_messages', usage:'/clear', desc:'Clear chat history (Twitch + Kick)'}},
      {{cmd:'/timeout', scope:'moderator:manage:banned_users', usage:'/timeout [username] [seconds]', desc:'Temporarily ban a user (default 300s)'}},
      {{cmd:'/ban', scope:'moderator:manage:banned_users', usage:'/ban [username] [reason]', desc:'Permanently ban a user from Twitch chat'}},
      {{cmd:'/unban', scope:'moderator:manage:banned_users', usage:'/unban [username]', desc:'Lift a ban or timeout on Twitch'}},
      {{cmd:'/vip', scope:'channel:manage:vips', usage:'/vip [username]', desc:'Grant VIP status to a user'}},
      {{cmd:'/unvip', scope:'channel:manage:vips', usage:'/unvip [username]', desc:'Revoke VIP status from a user'}},
      {{cmd:'/mod', scope:'channel:manage:moderators', usage:'/mod [username]', desc:'Promote a user to channel moderator'}},
      {{cmd:'/unmod', scope:'channel:manage:moderators', usage:'/unmod [username]', desc:'Remove moderator status from a user'}},
      {{cmd:'/w', scope:'user:manage:whispers', usage:'/w [username] [message]', desc:'Send a Twitch whisper to a user'}}
    ];
    let activeSlashCmds = ALL_SLASH_CMDS;
    window.addEventListener('error', ev => {{
      const emp = document.getElementById('actEmpty');
      if (emp) emp.textContent = 'JS Error: ' + (ev.message || 'unknown');
      fetch('/log_error', {{method:'POST', body:JSON.stringify({{src:'UI_JS', msg:(ev.message||'') + ' @L' + (ev.lineno||0)}})}}).catch(()=>{{}});
    }});
    let lastMsgId = 0, lastActId = 0, lastStateRev = 0, lastResetId = -1, cpLoaded = false, allRewards = [], activeCpTab = 'TW', emLoaded = false, allEmotes = [], activeEmTab = 'Twitch', macLoaded = false, cachedMacros = [], pulledBotCmds = [], ttsOn = false, ttsVol = 100, ttsVolTimer = null, replyParentId = '', replyParentUser = '', raidToastTimer = null;
    let acMode = '', acMatches = [], acSelIdx = 0, sentHistory = [], histIdx = -1, recentChatters = [], sessionMsgs = [], unreadCount = 0, scrollLocked = false;
    const pageBootMs = Date.now() - 2000;
    let latestStats = {{tw:null, tw_start:null, yt1:null, yt1_start:null, yt2:null, yt2_start:null, kick:null, kick_start:null, ads:{{tw:{{}}, kick:{{}}}}}};
    let latestRoster = {{TW:[], YT1:[], YT2:[], KICK:[], BOTS:[]}};

    const DEFAULT_CFG = {{
      plats: {{TW:true, YT1:true, YT2:true, KICK:true}},
      platOrder: ['TW', 'YT1', 'YT2', 'KICK'],
      actPos: 'top',
      vlistSide: 'right',
      pinPos: 'top',
      vlistPlats: {{TW:true, YT1:true, YT2:true, KICK:true, BOTS:true}},
      showLurkers: true,
      showAdTW: true,
      showAdKICK: true,
      neutralAds: false,
      spellSnooze: false,
      showPin: true,
      actTypes: {{follow:true, sub:true, giftsub:true, money:true, cp:true, raid:true, so:true, hype:true, sys:true}},
      actShowPlat: true,
      actShowTime: true,
      actShowReplay: true,
      actEchoChat: true,
      showYtBar: true,
      showInfoBar: false,
      showStatusBar: true,
      showViews: true,
      showTotal: true,
      showUptime: true,
      showActFeed: true,
      showVList: true,
      showTargets: true,
      showModBar: true,
      showBtnCP: true,
      showBtnEm: true,
      showBtnMac: true,
      showBtnTTS: true,
      showBtnTest: true,
      showBtnTools: true,
      showScrollLock: true,
      showMarker: true,
      showClip: true,
      showPoll: true,
      showFilterBar: true,
      rowStyle: 'striped',
      accentColor: '#9147ff',
      mentionColor: '#eab308',
      firstColor: '#14b8a6',
      raiderColor: '#10b981',
      showSnooze: true,
      showHints: true,
      dragUnlocked: false,
      panelOrder: ['actSection', 'pinBanner', 'mainArea', 'replyBox'],
      customOrders: {{}},
      showCharCnt: true,
      showTimestamps: false,
      compactChat: false,
      mentionChime: false,
      theme: 'dark',
      fontFamily: 'sans-serif',
      fontSize: 13,
      hiddenStats: {{}},
      vlistOpen: false
    }};
    let uiCfg = JSON.parse(JSON.stringify(DEFAULT_CFG));
    try {{
      const saved = JSON.parse(localStorage.getItem('obsChatUiCfg') || 'null');
      if (saved && typeof saved === 'object') {{
        uiCfg = Object.assign({{}}, DEFAULT_CFG, saved);
        uiCfg.plats = Object.assign({{}}, DEFAULT_CFG.plats, saved.plats || {{}});
        const validP = ['TW', 'YT1', 'YT2', 'KICK'];
        const savedOrd = Array.isArray(saved.platOrder) ? saved.platOrder.filter(p => validP.includes(p)) : [];
        uiCfg.platOrder = [...savedOrd, ...validP.filter(p => !savedOrd.includes(p))];
        uiCfg.vlistPlats = Object.assign({{}}, DEFAULT_CFG.vlistPlats, saved.vlistPlats || saved.plats || {{}});
        uiCfg.hiddenStats = Object.assign({{}}, saved.hiddenStats || {{}});
        uiCfg.actTypes = Object.assign({{}}, DEFAULT_CFG.actTypes, saved.actTypes || {{}});
        uiCfg.customOrders = Object.assign({{}}, saved.customOrders || {{}});
        uiCfg.dragUnlocked = false;
      }}
    }} catch (e) {{}}

    function persistUiCfg() {{
      try {{ localStorage.setItem('obsChatUiCfg', JSON.stringify(uiCfg)); }} catch (e) {{}}
      fetch('/ui_cfg', {{method:'POST', body:JSON.stringify(uiCfg)}}).catch(() => {{}});
    }}
    (async function syncSharedUiCfg() {{
      try {{
        const remote = await (await fetch('/ui_cfg')).json();
        if (remote && typeof remote === 'object' && Object.keys(remote).length > 0) {{
          uiCfg = Object.assign({{}}, DEFAULT_CFG, remote);
          uiCfg.plats = Object.assign({{}}, DEFAULT_CFG.plats, remote.plats || {{}});
          uiCfg.vlistPlats = Object.assign({{}}, DEFAULT_CFG.vlistPlats, remote.vlistPlats || {{}});
          uiCfg.actTypes = Object.assign({{}}, DEFAULT_CFG.actTypes, remote.actTypes || {{}});
          uiCfg.hiddenStats = Object.assign({{}}, remote.hiddenStats || {{}});
          uiCfg.customOrders = Object.assign({{}}, remote.customOrders || {{}});
          uiCfg.dragUnlocked = false;
          try {{ localStorage.setItem('obsChatUiCfg', JSON.stringify(uiCfg)); }} catch (e) {{}}
          syncCfgInputs();
          applyUiCfg();
        }}
      }} catch (e) {{}}
    }})();
    function resetUiCfg() {{
      uiCfg = JSON.parse(JSON.stringify(DEFAULT_CFG));
      uiCfg.customOrders = {{}};
      persistUiCfg();
      syncCfgInputs();
      applyUiCfg();
    }}
    const PLAT_LABELS = {{TW:'Twitch', YT1:'YouTube (Horiz)', YT2:'YouTube (Vert)', KICK:'Kick'}};
    function copyDockPath(path, lbl) {{
      navigator.clipboard.writeText(location.origin + path).catch(() => {{}});
      const m = document.getElementById('dockCopyMsg');
      if (m) {{ m.textContent = lbl + ' URL copied (' + location.origin + path + ')'; setTimeout(() => {{ m.textContent = ''; }}, 3000); }}
    }}
    async function copyErrorLog() {{
      try {{
        const txt = await (await fetch('/error_log')).text();
        await navigator.clipboard.writeText(txt);
        const b = document.getElementById('updStatusBox');
        if (b) b.innerHTML = '<div style="color:#86efac;">Copied error_log.txt to clipboard!</div>';
      }} catch (e) {{}}
    }}
    function onAdStyleChange(val) {{
      uiCfg.showAdTW = (val !== 'hide');
      uiCfg.neutralAds = (val === 'neutral');
      saveUiCfg();
    }}
    function onSnoozeStyleChange(val) {{
      uiCfg.showSnooze = (val !== 'hide');
      uiCfg.spellSnooze = (val === 'spell');
      saveUiCfg();
    }}
    function applyLayoutPreset() {{
      const p = document.getElementById('cfgLayoutPreset')?.value || 'balanced';
      if (uiCfg.customOrders) delete uiCfg.customOrders.panelZone;
      if (p === 'balanced') {{
        uiCfg.compactChat = false; uiCfg.fontSize = 13; uiCfg.actPos = 'top'; uiCfg.showActFeed = true; uiCfg.showStatusBar = true; uiCfg.showModBar = true; uiCfg.showTargets = true; uiCfg.showVList = true;
      }} else if (p === 'compact') {{
        uiCfg.compactChat = true; uiCfg.fontSize = 12; uiCfg.actPos = 'top'; uiCfg.showActFeed = true; uiCfg.showStatusBar = true; uiCfg.showModBar = true; uiCfg.showTargets = true; uiCfg.showVList = true;
      }} else if (p === 'popout') {{
        uiCfg.compactChat = false; uiCfg.fontSize = 13; uiCfg.actPos = 'bottom'; uiCfg.showActFeed = true; uiCfg.showStatusBar = true; uiCfg.showModBar = true; uiCfg.showTargets = true; uiCfg.showVList = true;
      }} else if (p === 'minimal') {{
        uiCfg.compactChat = true; uiCfg.fontSize = 13; uiCfg.showActFeed = false; uiCfg.showStatusBar = false; uiCfg.showModBar = false; uiCfg.showTargets = false; uiCfg.showVList = false;
      }}
      persistUiCfg(); syncCfgInputs(); applyUiCfg();
    }}
    function renderPlatOrderList() {{
      const box = document.getElementById('platOrderList');
      if (!box) return;
      const ord = uiCfg.platOrder || ['TW', 'YT1', 'YT2', 'KICK'];
      box.innerHTML = ord.map((p, idx) => `
        <div class="plat-ord-row">
          <span style="color:#e4e4e7;">${{PLATFORMS[p]||""}}${{PLAT_LABELS[p]||p}}</span>
          <span style="display:inline-flex;gap:3px;">
            <button type="button" class="ord-btn" title="Move Up" ${{idx===0?'disabled':''}} onclick="movePlatOrder('${{p}}', -1)">▲</button>
            <button type="button" class="ord-btn" title="Move Down" ${{idx===ord.length-1?'disabled':''}} onclick="movePlatOrder('${{p}}', 1)">▼</button>
          </span>
        </div>`).join('');
    }}
    function movePlatOrder(plat, dir) {{
      const ord = [...(uiCfg.platOrder || ['TW', 'YT1', 'YT2', 'KICK'])];
      const i = ord.indexOf(plat);
      const j = i + dir;
      if (i < 0 || j < 0 || j >= ord.length) return;
      [ord[i], ord[j]] = [ord[j], ord[i]];
      uiCfg.platOrder = ord;
      persistUiCfg();
      ['TW','YT1','YT2','KICK'].forEach(p => {{ const c1 = document.getElementById('cfgPlat'+p); if(c1) c1.checked = !!uiCfg.plats[p]; const c2 = document.getElementById('qPlat'+p); if(c2) c2.checked = !!uiCfg.plats[p]; }});
      syncPlatSubVisibility();
      renderPlatOrderList();
      applyUiCfg();
    }}
    function toggleMasterPlat(plat, checked) {{
      uiCfg.plats[plat] = !!checked;
      uiCfg.vlistPlats[plat] = !!checked;
      const vChk = document.getElementById('cfgVList' + plat);
      if (vChk) vChk.checked = !!checked;
      persistUiCfg();
      syncCfgInputs();
      applyUiCfg();
    }}
    const BAR_ZONES = ['topBar', 'statusBar', 'bottomCtrlRow', 'replyInputRow'];
    const PANEL_NAMES = {{
      topBar: 'Top Bar',
      statusBar: 'Status Bar',
      actSection: 'Activity Feed',
      pinBanner: 'Pinned Banner',
      mainArea: 'Chat & Viewers',
      replyBox: 'Input Box'
    }};
    function applyUiCfg() {{
      document.body.classList.toggle('light-theme', uiCfg.theme === 'light');
      document.body.classList.toggle('row-cards', uiCfg.rowStyle === 'cards');
      document.body.classList.toggle('row-flat', uiCfg.rowStyle === 'flat');
      document.documentElement.style.setProperty('--accent', safeColor(uiCfg.accentColor || '#9147ff'));
      const hexToRgba = (h, a) => {{ const c = safeColor(h).replace('#',''); const n = parseInt(c.length===3?c.split('').map(x=>x+x).join(''):c.slice(0,6), 16); return `rgba(${{(n>>16)&255}}, ${{(n>>8)&255}}, ${{n&255}}, ${{a}})`; }};
      document.documentElement.style.setProperty('--mention-bg', hexToRgba(uiCfg.mentionColor || '#eab308', 0.18));
      document.documentElement.style.setProperty('--first-bg', hexToRgba(uiCfg.firstColor || '#14b8a6', 0.16));
      document.documentElement.style.setProperty('--raid-bg', hexToRgba(uiCfg.raiderColor || '#10b981', 0.18));
      document.documentElement.style.setProperty('--chat-font', uiCfg.fontSize + 'px');
      document.documentElement.style.setProperty('--chat-family', uiCfg.fontFamily || 'sans-serif');
      document.documentElement.style.setProperty('--msg-pad', uiCfg.compactChat ? '2px 8px' : '5px 8px');
      document.documentElement.style.setProperty('--ts-disp', uiCfg.showTimestamps ? 'inline' : 'none');
      const fVal = document.getElementById('cfgFontVal');
      if (fVal) fVal.textContent = uiCfg.fontSize + 'px';
      const ord = uiCfg.platOrder || ['TW', 'YT1', 'YT2', 'KICK'];
      ord.forEach(p => {{
        const pill = document.getElementById('pill' + p);
        if (pill) pill.style.order = '';
        const tgt = document.querySelector(`#sendGroup .tgt-chk[data-plat="${{p}}"]`);
        if (tgt) tgt.style.order = '';
      }});
      const totP = document.getElementById('pillTOTAL');
      if (totP) totP.style.order = '';
      const allB = document.getElementById('allTargetsBtn');
      if (allB) allB.style.order = '';
      const actSecEl = document.getElementById('actSection');
      const mainAreaEl = document.getElementById('mainArea');
      const replyBoxEl = document.querySelector('.reply-box');
      const hasCustomPanels = uiCfg.customOrders && Array.isArray(uiCfg.customOrders.panelZone) && uiCfg.customOrders.panelZone.length > 0;
      if (!hasCustomPanels && actSecEl && mainAreaEl && replyBoxEl) {{
        if (uiCfg.actPos === 'bottom') replyBoxEl.parentNode.insertBefore(actSecEl, replyBoxEl);
        else mainAreaEl.parentNode.insertBefore(actSecEl, document.getElementById('pinBanner') || mainAreaEl);
      }}
      const rBar = document.getElementById('actResizeBar'), aFeed = document.getElementById('actFeed');
      if (rBar && aFeed && actSecEl && mainAreaEl) {{
        const actBelowChat = !!(mainAreaEl.compareDocumentPosition(actSecEl) & Node.DOCUMENT_POSITION_FOLLOWING);
        if (actBelowChat) actSecEl.insertBefore(rBar, actSecEl.firstChild);
        else actSecEl.appendChild(rBar);
      }}
      const pinBanEl = document.getElementById('pinBanner');
      if (!hasCustomPanels && pinBanEl && mainAreaEl && replyBoxEl) {{
        if (uiCfg.pinPos === 'bottom') replyBoxEl.parentNode.insertBefore(pinBanEl, replyBoxEl);
        else mainAreaEl.parentNode.insertBefore(pinBanEl, mainAreaEl);
      }}
      const vDockEl = document.getElementById('viewerDock');
      if (vDockEl) vDockEl.classList.toggle('left-side', uiCfg.vlistSide === 'left');
      ord.forEach(p => {{
        const on = !!uiCfg.plats[p];
        document.querySelectorAll(`[data-plat="${{p}}"]`).forEach(el => {{ el.style.display = on ? '' : 'none'; }});
        const chk = document.getElementById('send' + p);
        if (chk && !on) chk.checked = false;
      }});
      const anyYt = (uiCfg.plats.YT1 || uiCfg.plats.YT2) && uiCfg.showYtBar;
      document.querySelectorAll('[data-ytctrl="1"]').forEach(el => {{
        const p = el.getAttribute('data-plat');
        el.style.display = (anyYt && (!p || uiCfg.plats[p])) ? '' : 'none';
      }});
      const swBtn = document.getElementById('swapYtBtn');
      if (swBtn) swBtn.style.display = (uiCfg.plats.YT1 && uiCfg.plats.YT2 && uiCfg.showYtBar) ? '' : 'none';
      const adTw = document.getElementById('adPillTW');
      if (adTw) adTw.style.display = (uiCfg.plats.TW && uiCfg.showAdTW) ? 'inline-flex' : 'none';
      const adKick = document.getElementById('adPillKICK');
      if (adKick) adKick.style.display = (uiCfg.plats.KICK && uiCfg.showAdKICK) ? 'inline-flex' : 'none';
      const infoBar = document.getElementById('streamInfoBar');
      if (infoBar) infoBar.style.display = uiCfg.showInfoBar ? 'flex' : 'none';
      const stBar = document.getElementById('statusBar');
      if (stBar) stBar.style.display = uiCfg.showStatusBar ? 'flex' : 'none';
      const actSec = document.getElementById('actSection');
      if (actSec) actSec.style.display = uiCfg.showActFeed ? 'flex' : 'none';
      const actBody = document.getElementById('actFeed');
      if (actBody && uiCfg.showActFeed && actBody.style.display === 'none') actBody.style.display = 'flex';
      const safeH = Math.max(80, Number(uiCfg.actFeedH || 115)); if (actBody) {{ actBody.style.height = safeH + 'px'; actBody.style.flexBasis = safeH + 'px'; }}
      document.querySelectorAll('[data-stat="views"]').forEach(el => {{ el.style.display = uiCfg.showViews ? '' : 'none'; }});
      document.querySelectorAll('[data-stat="uptime"]').forEach(el => {{ el.style.display = uiCfg.showUptime ? '' : 'none'; }});
      const totPill = document.getElementById('pillTOTAL');
      if (totPill) totPill.style.display = uiCfg.showTotal ? '' : 'none';
      const anyVListPlat = ['TW','YT1','YT2','KICK'].some(p => uiCfg.plats[p] && uiCfg.vlistPlats[p]) || !!uiCfg.vlistPlats.BOTS;
      const vTab = document.getElementById('viewerTab'), vDraw = document.getElementById('viewerDrawer');
      if (!uiCfg.showVList || !anyVListPlat) {{
        if (vTab) {{ vTab.style.display = 'none'; vTab.classList.remove('open'); }}
        if (vDraw) vDraw.classList.remove('open');
      }} else {{
        if (vTab) {{ vTab.style.display = 'flex'; vTab.classList.toggle('open', !!uiCfg.vlistOpen); }}
        if (vDraw) vDraw.classList.toggle('open', !!uiCfg.vlistOpen);
      }}
      const sGrp = document.getElementById('sendGroup');
      if (sGrp) sGrp.style.display = uiCfg.showTargets ? 'inline-flex' : 'none';
      ['modeShield','modeSlow','modeEmote','modeSub','btnClearChat'].forEach(id => {{ const el = document.getElementById(id); if (el) el.style.display = uiCfg.showModBar ? '' : 'none'; }});
      const bCtrl = document.getElementById('bottomCtrlRow');
      if (bCtrl) bCtrl.style.display = (uiCfg.showTargets || uiCfg.showModBar) ? 'flex' : 'none';
      document.getElementById('btnCP').style.display = uiCfg.showBtnCP ? 'inline-flex' : 'none';
      document.getElementById('btnEm').style.display = uiCfg.showBtnEm ? 'inline-flex' : 'none';
      const bScr0 = document.getElementById('btnScrollLock'); if (bScr0) bScr0.style.display = uiCfg.showScrollLock !== false ? 'inline-flex' : 'none';
      const bTls = document.getElementById('btnTools'); if (bTls) bTls.style.display = (uiCfg.showBtnMac || uiCfg.showBtnTTS || uiCfg.showBtnTest !== false) ? 'inline-flex' : 'none';
      const bMrk = document.getElementById('btnMarker'); if (bMrk) bMrk.style.display = uiCfg.showMarker !== false ? 'inline-flex' : 'none';
      const bClp = document.getElementById('btnClip'); if (bClp) bClp.style.display = uiCfg.showClip !== false ? 'inline-flex' : 'none';
      const bPol = document.getElementById('btnPoll'); if (bPol) bPol.style.display = uiCfg.showPoll !== false ? 'inline-flex' : 'none';
      const cfBar = document.getElementById('chatFilterBar'); if (cfBar) cfBar.style.display = uiCfg.showFilterBar !== false ? 'flex' : 'none';
      applyHoverHints();
      applyDragLayout();
      document.getElementById('charCount').style.display = uiCfg.showCharCnt ? '' : 'none';
      renderStatsUI();
      renderViewerDrawer();
      updateCharCount();
    }}
    function syncCfgInputs() {{
      ['TW','YT1','YT2','KICK'].forEach(p => {{ const c1 = document.getElementById('cfgPlat'+p); if(c1) c1.checked = !!uiCfg.plats[p]; const c2 = document.getElementById('qPlat'+p); if(c2) c2.checked = !!uiCfg.plats[p]; }});
      syncPlatSubVisibility();
      renderPlatOrderList();
      const densEl = document.getElementById('cfgDensitySel'); if (densEl) densEl.value = uiCfg.compactChat ? 'compact' : 'comfy';
      const adSel = document.getElementById('cfgAdStyleSel'); if (adSel) adSel.value = !uiCfg.showAdTW ? 'hide' : (uiCfg.neutralAds ? 'neutral' : 'color');
      const snzSel = document.getElementById('cfgSnoozeStyleSel'); if (snzSel) snzSel.value = uiCfg.showSnooze === false ? 'hide' : 'show';
      const actPosEl = document.getElementById('cfgActPos'); if (actPosEl) actPosEl.value = !uiCfg.showActFeed ? 'hide' : (uiCfg.actPos || 'top');
      const vSideEl = document.getElementById('cfgVListSide'); if (vSideEl) vSideEl.value = !uiCfg.showVList ? 'hide' : (uiCfg.vlistSide || 'right');
      const vSideGen = document.getElementById('cfgVListSideGen'); if (vSideGen) vSideGen.value = !uiCfg.showVList ? 'hide' : (uiCfg.vlistSide || 'right');
      const pinPosEl = document.getElementById('cfgPinPos'); if (pinPosEl) pinPosEl.value = !uiCfg.showPin ? 'hide' : (uiCfg.pinPos || 'top');
      document.getElementById('cfgVListTW').checked = !!uiCfg.vlistPlats.TW;
      document.getElementById('cfgVListYT1').checked = !!uiCfg.vlistPlats.YT1;
      document.getElementById('cfgVListYT2').checked = !!uiCfg.vlistPlats.YT2;
      document.getElementById('cfgVListKICK').checked = !!uiCfg.vlistPlats.KICK;
      document.getElementById('cfgVListBOTS').checked = uiCfg.vlistPlats.BOTS !== false;
      document.getElementById('cfgShowLurkers').checked = !!uiCfg.showLurkers;
      document.getElementById('cfgShowAdTW').checked = !!uiCfg.showAdTW;
      const naEl = document.getElementById('cfgNeutralAds'); if (naEl) naEl.checked = !!uiCfg.neutralAds;
      const ssEl = document.getElementById('cfgSpellSnooze'); if (ssEl) ssEl.checked = !!uiCfg.spellSnooze;
      document.getElementById('cfgShowAdKICK').checked = !!uiCfg.showAdKICK;
      document.getElementById('cfgShowPin').checked = !!uiCfg.showPin;
      ['follow','sub','giftsub','money','cp','raid','so','hype','sys'].forEach(k => {{
        const el = document.getElementById('actEv' + k.charAt(0).toUpperCase() + k.slice(1));
        if (el) el.checked = uiCfg.actTypes[k] !== false;
      }});
      document.getElementById('actShowPlat').checked = uiCfg.actShowPlat !== false;
      document.getElementById('actShowTime').checked = uiCfg.actShowTime !== false;
      document.getElementById('actShowReplay').checked = uiCfg.actShowReplay !== false;
      document.getElementById('actEchoChat').checked = uiCfg.actEchoChat !== false;
      document.getElementById('cfgShowYtBar').checked = !!uiCfg.showYtBar;
      const ibChk = document.getElementById('cfgShowInfoBar'); if (ibChk) ibChk.checked = !!uiCfg.showInfoBar;
      document.getElementById('cfgShowStatusBar').checked = !!uiCfg.showStatusBar;
      document.getElementById('cfgShowViews').checked = !!uiCfg.showViews;
      document.getElementById('cfgShowTotal').checked = !!uiCfg.showTotal;
      document.getElementById('cfgShowUptime').checked = !!uiCfg.showUptime;
      document.getElementById('cfgShowActFeed').checked = !!uiCfg.showActFeed;
      document.getElementById('cfgShowVList').checked = !!uiCfg.showVList;
      document.getElementById('cfgShowTargets').checked = !!uiCfg.showTargets;
      document.getElementById('cfgShowModBar').checked = !!uiCfg.showModBar;
      document.getElementById('cfgShowBtnCP').checked = !!uiCfg.showBtnCP;
      document.getElementById('cfgShowBtnEm').checked = !!uiCfg.showBtnEm;
      const cTls = document.getElementById('cfgShowBtnTools'); if (cTls) cTls.checked = uiCfg.showBtnTools !== false;
      const cScr = document.getElementById('cfgShowScrollLock'); if (cScr) cScr.checked = uiCfg.showScrollLock !== false;
      const cSnz = document.getElementById('cfgShowSnooze'); if (cSnz) cSnz.checked = uiCfg.showSnooze !== false;
      const cSpS = document.getElementById('cfgSpellSnooze'); if (cSpS) cSpS.checked = !!uiCfg.spellSnooze;
      const cHnt = document.getElementById('cfgShowHints'); if (cHnt) cHnt.checked = uiCfg.showHints !== false;
      document.getElementById('cfgShowCharCnt').checked = !!uiCfg.showCharCnt;
      document.getElementById('cfgShowTimestamps').checked = !!uiCfg.showTimestamps;
      document.getElementById('cfgCompactChat').checked = !!uiCfg.compactChat;
      document.getElementById('cfgMentionChime').checked = !!uiCfg.mentionChime;
      const thEl = document.getElementById('cfgTheme'); if (thEl) thEl.value = uiCfg.theme || 'dark';
      document.getElementById('cfgFontFamily').value = uiCfg.fontFamily || 'sans-serif';
      document.getElementById('cfgFontSize').value = uiCfg.fontSize || 13;
      const rsEl = document.getElementById('cfgRowStyle'); if (rsEl) rsEl.value = uiCfg.rowStyle || 'striped';
      const acEl = document.getElementById('cfgAccentColor'); if (acEl) acEl.value = safeColor(uiCfg.accentColor || '#9147ff');
      const mcEl = document.getElementById('cfgMentionCol'); if (mcEl) mcEl.value = safeColor(uiCfg.mentionColor || '#eab308');
      const fcEl = document.getElementById('cfgFirstCol'); if (fcEl) fcEl.value = safeColor(uiCfg.firstColor || '#14b8a6');
      const rcEl = document.getElementById('cfgRaiderCol'); if (rcEl) rcEl.value = safeColor(uiCfg.raiderColor || '#10b981');
      const cMrk = document.getElementById('cfgShowMarker'); if (cMrk) cMrk.checked = uiCfg.showMarker !== false;
      const cClp = document.getElementById('cfgShowClip'); if (cClp) cClp.checked = uiCfg.showClip !== false;
      const cPol = document.getElementById('cfgShowPoll'); if (cPol) cPol.checked = uiCfg.showPoll !== false;
      const cFlt = document.getElementById('cfgShowFilterBar'); if (cFlt) cFlt.checked = uiCfg.showFilterBar !== false;
    }}
    function saveUiCfg() {{
      const actPosEl = document.getElementById('cfgActPos'); if (actPosEl) uiCfg.actPos = actPosEl.value;
      const vSideEl = document.getElementById('cfgVListSide'); if (vSideEl) uiCfg.vlistSide = vSideEl.value;
      const pinPosEl = document.getElementById('cfgPinPos'); if (pinPosEl) uiCfg.pinPos = pinPosEl.value;
      uiCfg.vlistPlats.TW = document.getElementById('cfgVListTW').checked;
      uiCfg.vlistPlats.YT1 = document.getElementById('cfgVListYT1').checked;
      uiCfg.vlistPlats.YT2 = document.getElementById('cfgVListYT2').checked;
      uiCfg.vlistPlats.KICK = document.getElementById('cfgVListKICK').checked;
      uiCfg.vlistPlats.BOTS = document.getElementById('cfgVListBOTS').checked;
      uiCfg.showLurkers = document.getElementById('cfgShowLurkers').checked;
      uiCfg.showAdTW = document.getElementById('cfgShowAdTW').checked;
      const naEl2 = document.getElementById('cfgNeutralAds'); if (naEl2) uiCfg.neutralAds = naEl2.checked;
      const ssEl2 = document.getElementById('cfgSpellSnooze'); if (ssEl2) uiCfg.spellSnooze = ssEl2.checked;
      uiCfg.showAdKICK = document.getElementById('cfgShowAdKICK').checked;
      uiCfg.showPin = document.getElementById('cfgShowPin').checked;
      ['follow','sub','giftsub','money','cp','raid','so','hype','sys'].forEach(k => {{
        const el = document.getElementById('actEv' + k.charAt(0).toUpperCase() + k.slice(1));
        if (el) uiCfg.actTypes[k] = el.checked;
      }});
      uiCfg.actShowPlat = document.getElementById('actShowPlat').checked;
      uiCfg.actShowTime = document.getElementById('actShowTime').checked;
      uiCfg.actShowReplay = document.getElementById('actShowReplay').checked;
      uiCfg.actEchoChat = document.getElementById('actEchoChat').checked;
      applyActFilter();
      uiCfg.showYtBar = document.getElementById('cfgShowYtBar').checked;
      const ibChk2 = document.getElementById('cfgShowInfoBar'); if (ibChk2) uiCfg.showInfoBar = ibChk2.checked;
      uiCfg.showStatusBar = document.getElementById('cfgShowStatusBar').checked;
      uiCfg.showViews = document.getElementById('cfgShowViews').checked;
      uiCfg.showTotal = document.getElementById('cfgShowTotal').checked;
      uiCfg.showUptime = document.getElementById('cfgShowUptime').checked;
      uiCfg.showActFeed = document.getElementById('cfgShowActFeed').checked;
      uiCfg.showVList = document.getElementById('cfgShowVList').checked;
      uiCfg.showTargets = document.getElementById('cfgShowTargets').checked;
      uiCfg.showModBar = document.getElementById('cfgShowModBar').checked;
      uiCfg.showBtnCP = document.getElementById('cfgShowBtnCP').checked;
      uiCfg.showBtnEm = document.getElementById('cfgShowBtnEm').checked;
      const cTls = document.getElementById('cfgShowBtnTools'); if (cTls) uiCfg.showBtnTools = cTls.checked;
      const cScr = document.getElementById('cfgShowScrollLock'); if (cScr) uiCfg.showScrollLock = cScr.checked;
      const cSnz = document.getElementById('cfgShowSnooze'); if (cSnz) uiCfg.showSnooze = cSnz.checked;
      const cSpS = document.getElementById('cfgSpellSnooze'); if (cSpS) uiCfg.spellSnooze = cSpS.checked;
      const cHnt = document.getElementById('cfgShowHints'); if (cHnt) uiCfg.showHints = cHnt.checked;
      uiCfg.showCharCnt = document.getElementById('cfgShowCharCnt').checked;
      uiCfg.showTimestamps = document.getElementById('cfgShowTimestamps').checked;
      uiCfg.compactChat = document.getElementById('cfgCompactChat').checked;
      uiCfg.mentionChime = document.getElementById('cfgMentionChime').checked;
      const thEl = document.getElementById('cfgTheme'); if (thEl) uiCfg.theme = thEl.value || 'dark';
      uiCfg.fontFamily = document.getElementById('cfgFontFamily').value || 'sans-serif';
      uiCfg.fontSize = Number(document.getElementById('cfgFontSize').value || 13);
      const rsEl2 = document.getElementById('cfgRowStyle'); if (rsEl2) uiCfg.rowStyle = rsEl2.value || 'striped';
      const acEl2 = document.getElementById('cfgAccentColor'); if (acEl2) uiCfg.accentColor = acEl2.value || '#9147ff';
      const mcEl2 = document.getElementById('cfgMentionCol'); if (mcEl2) uiCfg.mentionColor = mcEl2.value || '#eab308';
      const fcEl2 = document.getElementById('cfgFirstCol'); if (fcEl2) uiCfg.firstColor = fcEl2.value || '#14b8a6';
      const rcEl2 = document.getElementById('cfgRaiderCol'); if (rcEl2) uiCfg.raiderColor = rcEl2.value || '#10b981';
      const cMrk2 = document.getElementById('cfgShowMarker'); if (cMrk2) uiCfg.showMarker = cMrk2.checked;
      const cClp2 = document.getElementById('cfgShowClip'); if (cClp2) uiCfg.showClip = cClp2.checked;
      const cPol2 = document.getElementById('cfgShowPoll'); if (cPol2) uiCfg.showPoll = cPol2.checked;
      const cFlt2 = document.getElementById('cfgShowFilterBar'); if (cFlt2) uiCfg.showFilterBar = cFlt2.checked;
      persistUiCfg();
      applyUiCfg();
    }}
    function copyOvUrl(kind) {{
      const isVert = kind === 'vert';
      const f = Number(document.getElementById(isVert ? 'ovFont' : 'ovHFont').value || (isVert ? 16 : 18));
      const fd = Number(document.getElementById('ovFade').value || 0);
      const spd = Number(document.getElementById('ovHSpeed').value || 55);
      const idl = Number(document.getElementById('ovHIdle').value || 150);
      const hidden = ['TW','YT1','YT2','KICK'].filter(p => !document.getElementById('ovShow'+p)?.checked);
      const base = location.origin + (isVert ? '/overlay' : '/overlay_h');
      const qs = new URLSearchParams();
      if (f > 0) qs.set('font', String(f));
      if (isVert && fd > 0) qs.set('fade', String(fd));
      if (!isVert && spd > 0 && spd !== 55) qs.set('speed', String(spd));
      if (!isVert && idl > 0 && idl !== 150) qs.set('idle', String(idl));
      if (hidden.length) qs.set('hide', hidden.join(','));
      const full = base + (qs.toString() ? ('?' + qs.toString()) : '');
      navigator.clipboard.writeText(full).catch(() => {{}});
      const el = document.getElementById('ovCopyMsg');
      if (el) {{ el.textContent = (isVert ? 'Vertical' : 'Horizontal') + ' URL Copied!'; setTimeout(() => {{ el.textContent = ''; }}, 2500); }}
    }}
    function syncPlatSubVisibility() {{
      const showTW = !!uiCfg.plats.TW;
      const showYT = !!(uiCfg.plats.YT1 || uiCfg.plats.YT2);
      const showKICK = !!uiCfg.plats.KICK;
      const bTW = document.getElementById('subPlatTW'), bYT = document.getElementById('subPlatYT'), bK = document.getElementById('subPlatKICK');
      if (bTW) bTW.style.display = showTW ? '' : 'none';
      if (bYT) bYT.style.display = showYT ? '' : 'none';
      if (bK) bK.style.display = showKICK ? '' : 'none';
      const activeSub = ['tw','yt','kick'].find(k => document.getElementById('subPlat'+k.toUpperCase())?.classList.contains('active'));
      const validMap = {{tw: showTW, yt: showYT, kick: showKICK}};
      if (!activeSub || !validMap[activeSub]) {{
        const nextSub = showTW ? 'tw' : (showYT ? 'yt' : (showKICK ? 'kick' : ''));
        if (nextSub) switchPlatSub(nextSub);
        else ['TW','YT','KICK'].forEach(k => {{ const p = document.getElementById('platBox'+k); if(p) p.style.display='none'; }});
      }}
    }}
    function switchPlatSub(sub) {{
      ['tw','yt','kick'].forEach(k => {{
        const b = document.getElementById('subPlat' + k.toUpperCase());
        const p = document.getElementById('platBox' + k.toUpperCase());
        if (b) b.classList.toggle('active', k === sub);
        if (p) p.style.display = k === sub ? 'flex' : 'none';
      }});
    }}
    function switchSettingsTab(tab) {{
      if (tab === 'cust') tab = 'gen';
      if (tab === 'conn') tab = 'plat';
      ['gen','vis','plat','ov','act','mac'].forEach(k => {{
        const b = document.getElementById('tabSet' + k.charAt(0).toUpperCase() + k.slice(1));
        const p = document.getElementById('paneSet' + k.charAt(0).toUpperCase() + k.slice(1));
        if (b) b.classList.toggle('active', k === tab);
        if (p) p.style.display = k === tab ? 'flex' : 'none';
      }});
      if (tab === 'plat' || tab === 'mac') loadConnSettings();
      if (tab === 'mac') renderMacroEditor();
    }}
    async function loadConnSettings() {{
      try {{
        const c = await (await fetch('/config')).json();
        document.getElementById('inpTwCh').value = c.twitch_channel || '';
        document.getElementById('inpKickCh').value = c.kick_channel || '';
        document.getElementById('inpKickCid').value = c.kick_client_id || '';
        const krEl = document.getElementById('inpKickRedir'); if (krEl) krEl.value = c.kick_redirect_uri || '';
        document.getElementById('inpBotPlat').value = c.bot_platform || 'mixitup';
        document.getElementById('inpBotUsers').value = (c.bot_users || []).join(', ');
        document.getElementById('inpIgnUsers').value = (c.ignored_users || []).join(', ');
        document.getElementById('inpRaidCross').checked = !!c.raid_crosspost;
        const elChk = document.getElementById('inpSaveErrLog'); if (elChk) elChk.checked = !!c.save_error_log;
        document.getElementById('inpRaidCrossMsg').value = c.raid_cross_msg || '';
        if (c.yt1) document.getElementById('inpYt1').value = c.yt1;
        if (c.yt2) document.getElementById('inpYt2').value = c.yt2;
      }} catch (e) {{}}
    }}
    async function saveConnSettings(openKickAuth) {{
      const payload = {{
        twitch_channel: document.getElementById('inpTwCh').value.trim(),
        twitch_token: document.getElementById('inpTwTok').value.trim(),
        kick_channel: document.getElementById('inpKickCh').value.trim(),
        kick_client_id: document.getElementById('inpKickCid').value.trim(),
        kick_client_secret: document.getElementById('inpKickSec').value.trim(),
        kick_redirect_uri: (document.getElementById('inpKickRedir')?.value || '').trim(),
        bot_platform: document.getElementById('inpBotPlat').value,
        bot_users: document.getElementById('inpBotUsers').value,
        ignored_users: document.getElementById('inpIgnUsers').value,
        raid_crosspost: document.getElementById('inpRaidCross').checked,
        raid_cross_msg: document.getElementById('inpRaidCrossMsg').value.trim()
      }};
      const res = await (await fetch('/config', {{method:'POST', body:JSON.stringify(payload)}})).json();
      document.getElementById('inpTwTok').value = '';
      document.getElementById('inpKickSec').value = '';
      cpLoaded = false; emLoaded = false;
      document.querySelectorAll('.connSaveMsg').forEach(el => {{ el.textContent = 'Saved & Applied!'; }}); setTimeout(() => {{ document.querySelectorAll('.connSaveMsg').forEach(el => {{ el.textContent = ''; }}); }}, 3000);
      if (openKickAuth) await fetch('/open_kick_auth', {{method:'POST', body:'{{}}'}});
    }}
    async function discKick() {{
      await fetch('/config', {{method:'POST', body:JSON.stringify({{kick_channel:''}})}});
      document.getElementById('inpKickCh').value = '';
    }}
    async function reconnectTwitch() {{
      await fetch('/reconnect_tw', {{method:'POST', body:'{{}}'}});
      const msg = document.getElementById('connSaveMsg');
      if (msg) {{ msg.textContent = 'Reconnecting Twitch...'; setTimeout(() => {{ msg.textContent = ''; }}, 3000); }}
    }}
    async function updateSinglePlat(p) {{
      let title = '', game = '', targets = {{tw:false, yt1:false, yt2:false, kick:false}}, msgId = '';
      if (p === 'tw') {{
        title = document.getElementById('siTwTitle').value.trim();
        game = document.getElementById('siTwGame').value.trim();
        targets.tw = true; msgId = 'siMsgTW';
      }} else if (p === 'yt') {{
        title = document.getElementById('siYtTitle').value.trim();
        targets.yt1 = document.getElementById('siYt1Chk').checked;
        targets.yt2 = document.getElementById('siYt2Chk').checked;
        msgId = 'siMsgYT';
      }} else if (p === 'kick') {{
        title = document.getElementById('siKickTitle').value.trim();
        game = document.getElementById('siKickGame').value.trim();
        targets.kick = true; msgId = 'siMsgKICK';
      }}
      if (!title && !game) return;
      const res = await (await fetch('/stream_info', {{method:'POST', body:JSON.stringify({{title, game, targets}})}})).json();
      const el = document.getElementById(msgId);
      if (el) {{ el.textContent = res.ok ? 'Updated!' : 'Not live / no target'; setTimeout(() => {{ el.textContent = ''; }}, 3000); }}
    }}
    async function submitStreamInfo(src) {{
      const isBar = src === 'bar';
      const tEl = document.getElementById(isBar ? 'barStreamTitle' : 'setStreamTitle');
      const gEl = document.getElementById(isBar ? 'barStreamGame' : 'setStreamGame');
      const title = tEl ? tEl.value.trim() : '';
      const game = gEl ? gEl.value.trim() : '';
      if (!title && !game) return;
      const pfx = isBar ? 'siBar' : 'siSet';
      const targets = {{
        tw: !!uiCfg.plats.TW && document.getElementById(pfx + 'TW').checked,
        yt1: !!uiCfg.plats.YT1 && document.getElementById(pfx + 'YT1').checked,
        yt2: !!uiCfg.plats.YT2 && document.getElementById(pfx + 'YT2').checked,
        kick: !!uiCfg.plats.KICK && document.getElementById(pfx + 'KICK').checked
      }};
      const res = await (await fetch('/stream_info', {{method:'POST', body:JSON.stringify({{title, game, targets}})}})).json();
      const msg = document.getElementById('siSaveMsg');
      if (msg && !isBar) {{ msg.textContent = res.ok ? ('Updated: ' + (res.updated||[]).join(', ')) : 'No active target updated'; setTimeout(() => {{ msg.textContent = ''; }}, 3500); }}
    }}
    function sendTestAlert(kind) {{
      fetch('/test_alert', {{method:'POST', body:JSON.stringify({{kind: kind || 'sub'}})}});
    }}
    async function loadMacroEditor() {{
      cachedMacros = await (await fetch('/macros')).json();
      renderMacroEditorList();
    }}
    function renderMacroEditorList() {{
      const box = document.getElementById('macEditList');
      if (!box) return;
      if (!cachedMacros.length) {{ box.innerHTML = '<div style="font-size:10px;color:#71717a;">No macros yet.</div>'; return; }}
      box.innerHTML = cachedMacros.map((m, i) => `<div class="mac-edit-row"><strong style="color:#e9d5ff;">${{escHtml(m.label)}}</strong><span style="color:#a1a1aa;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${{escHtml(m.text)}}</span><span style="cursor:pointer;color:#f87171;font-weight:bold;padding:0 3px;" title="Remove macro" onclick="deleteMacro(${{i}})">✕</span></div>`).join('');
    }}
    async function saveMacroList(list) {{
      cachedMacros = list;
      macLoaded = false;
      await fetch('/macros', {{method:'POST', body:JSON.stringify({{macros: list}})}});
      renderMacroEditorList();
    }}
    function addCustomMacro() {{
      const l = document.getElementById('newMacLbl').value.trim();
      const t = document.getElementById('newMacTxt').value.trim();
      if (!l || !t) return;
      document.getElementById('newMacLbl').value = '';
      document.getElementById('newMacTxt').value = '';
      saveMacroList([...cachedMacros, {{label: l, text: t}}]);
    }}
    function deleteMacro(idx) {{
      saveMacroList(cachedMacros.filter((_, i) => i !== idx));
    }}
    async function pullBotCommands() {{
      const box = document.getElementById('botCmdList');
      box.innerHTML = '<div style="font-size:10px;color:#adadb8;padding:6px;text-align:center;">Fetching commands from bot...</div>';
      try {{
        const res = await (await fetch('/bot_commands')).json();
        if (res.error) {{
          box.innerHTML = `<div style="font-size:10px;color:#f87171;padding:6px;">${{escHtml(res.error)}}</div>`;
          return;
        }}
        pulledBotCmds = res.commands || [];
        renderBotCmdList();
      }} catch (e) {{
        box.innerHTML = '<div style="font-size:10px;color:#f87171;padding:6px;">Could not connect to bot API.</div>';
      }}
    }}
    function renderBotCmdList() {{
      const box = document.getElementById('botCmdList');
      const q = (document.getElementById('botCmdSearch').value || '').trim().toLowerCase();
      const items = (q ? pulledBotCmds.filter(c => c.label.toLowerCase().includes(q) || c.text.toLowerCase().includes(q)) : pulledBotCmds).slice(0, 60);
      if (!items.length) {{
        box.innerHTML = '<div style="font-size:10px;color:#71717a;padding:6px;text-align:center;">No matching bot commands found.</div>';
        return;
      }}
      box.innerHTML = items.map(c => `<div class="bot-cmd-row"><div style="min-width:0;flex:1;"><strong style="color:#e4e4e7;">${{escHtml(c.label)}}</strong> <span style="color:#a1a1aa;font-size:9.5px;">(${{escHtml(c.text)}})</span></div><button type="button" style="font-size:9.5px;padding:2px 6px;" onclick="importBotMacro('${{escJs(c.label)}}','${{escJs(c.text)}}')">+ Add</button></div>`).join('');
    }}
    function importBotMacro(lbl, txt) {{
      if (cachedMacros.some(m => m.text.toLowerCase() === txt.toLowerCase())) return;
      saveMacroList([...cachedMacros, {{label: lbl, text: txt}}]);
    }}
    function toggleCustomize() {{
      closePopups('custMenu');
      const m = document.getElementById('custMenu');
      const open = m.style.display === 'block';
      if (!open) syncCfgInputs();
      m.style.display = open ? 'none' : 'block';
    }}
    function toggleHideStat(key) {{
      uiCfg.hiddenStats[key] = !uiCfg.hiddenStats[key];
      persistUiCfg();
      renderStatsUI();
    }}
    function fmtUptime(startEpoch) {{
      if (!startEpoch) return '--:--';
      const sec = Math.max(0, Math.floor(Date.now() / 1000) - Number(startEpoch));
      const h = Math.floor(sec / 3600);
      const m = Math.floor((sec % 3600) / 60);
      const s = sec % 60;
      const pad = n => String(n).padStart(2, '0');
      return h > 0 ? `${{h}}:${{pad(m)}}:${{pad(s)}}` : `${{pad(m)}}:${{pad(s)}}`;
    }}
    function renderStatsUI() {{
      const s = latestStats;
      const map = [
        {{p:'TW', vKey:'tw', sKey:'tw_start', hv:'tw_v', ht:'tw_t', dot:'dotTW', cnt:'cntTW', up:'upTW'}},
        {{p:'YT1', vKey:'yt1', sKey:'yt1_start', hv:'yt1_v', ht:'yt1_t', dot:'dotYT1', cnt:'cntYT1', up:'upYT1'}},
        {{p:'YT2', vKey:'yt2', sKey:'yt2_start', hv:'yt2_v', ht:'yt2_t', dot:'dotYT2', cnt:'cntYT2', up:'upYT2'}},
        {{p:'KICK', vKey:'kick', sKey:'kick_start', hv:'kick_v', ht:'kick_t', dot:'dotKICK', cnt:'cntKICK', up:'upKICK'}}
      ];
      let grandTotal = 0, anyLive = false;
      for (const item of map) {{
        const isLive = s[item.vKey] !== null && s[item.vKey] !== undefined;
        const dotEl = document.getElementById(item.dot);
        if (dotEl) dotEl.classList.toggle('on', isLive);
        const cntEl = document.getElementById(item.cnt);
        if (cntEl) cntEl.textContent = uiCfg.hiddenStats[item.hv] ? '---' : (isLive ? s[item.vKey] : '-');
        const upEl = document.getElementById(item.up);
        if (upEl) upEl.textContent = uiCfg.hiddenStats[item.ht] ? '---' : (isLive ? fmtUptime(s[item.sKey]) : '--:--');
        if (isLive && uiCfg.plats[item.p]) {{
          grandTotal += Number(s[item.vKey] || 0);
          anyLive = true;
        }}
      }}
      const ytAnyOk = !!(s.yt1_connected || s.yt2_connected);
      const autoB = document.getElementById('autoYtBtn'), mrgB = document.getElementById('mergeYtBtn');
      if (autoB) autoB.classList.toggle('ok', ytAnyOk);
      if (mrgB) mrgB.classList.toggle('ok', ytAnyOk);
      const totEl = document.getElementById('cntTOTAL');
      if (totEl) totEl.textContent = uiCfg.hiddenStats['total_v'] ? '---' : (anyLive ? grandTotal : '-');
      const ads = s.ads || {{}};
      window._adWasAct = window._adWasAct || {{}};
      window._adOverUntil = window._adOverUntil || {{}};
      [['adPillTW','adTxtTW',ads.tw,'tw'], ['adPillKICK','adTxtKICK',ads.kick,'kick']].forEach(([pid, tid, info, key]) => {{
        const p = document.getElementById(pid), t = document.getElementById(tid);
        if (!p || !t) return;
        const now = Math.floor(Date.now() / 1000);
        const act = Number((info && info.active_until) || 0);
        const nxt = Number((info && info.next_at) || 0);
        if (act > now) {{ window._adWasAct[key] = true; }}
        else if (window._adWasAct[key]) {{ window._adWasAct[key] = false; window._adOverUntil[key] = now + 6; }}
        const overUntil = Number(window._adOverUntil[key] || 0);
        p.classList.remove('warn', 'active', 'over', 'neutral');
        if (uiCfg.neutralAds) p.classList.add('neutral');
        if (act > now) {{ p.classList.add('active'); t.textContent = 'ADS ' + (act - now) + 's'; }}
        else if (overUntil > now) {{ p.classList.add('over'); t.textContent = 'ADS OVER'; }}
        else if (nxt > now && (nxt - now) <= 120) {{ p.classList.add('warn'); t.textContent = 'ADS in ' + (nxt - now) + 's'; }}
        else {{ t.textContent = 'ADS'; }}
      }});
      const snzB = document.getElementById('btnSnoozeTW');
      if (snzB) {{
        const twLive = (s.tw !== null && s.tw !== undefined);
        const nowSec = Math.floor(Date.now() / 1000);
        const nxtAd = Number((ads.tw && ads.tw.next_at) || 0);
        const hasUpcoming = nxtAd > nowSec;
        const sc = ads.tw && ads.tw.snooze_count;
        const hasSnoozes = (sc !== null && sc !== undefined && Number(sc) > 0);
        const eligible = !!(twLive && hasUpcoming && hasSnoozes);
        snzB.style.display = (uiCfg.plats.TW && uiCfg.showSnooze !== false) ? 'inline-flex' : 'none';
        snzB.textContent = (twLive && sc !== null && sc !== undefined) ? `Snooze +5m (${{sc}})` : 'Snooze +5m';
        snzB.disabled = !eligible;
        snzB.classList.toggle('ready', eligible);
      }}
    }}
    setInterval(renderStatsUI, 1000);

    function toggleViewerDrawer() {{
      uiCfg.vlistOpen = !uiCfg.vlistOpen;
      persistUiCfg();
      const anyV = ['TW','YT1','YT2','KICK'].some(p => uiCfg.plats[p] && uiCfg.vlistPlats[p]) || !!uiCfg.vlistPlats.BOTS;
      const vTab = document.getElementById('viewerTab'), vDraw = document.getElementById('viewerDrawer');
      if (vDraw) vDraw.classList.toggle('open', uiCfg.vlistOpen && uiCfg.showVList && anyV);
      if (vTab) vTab.classList.toggle('open', uiCfg.vlistOpen && uiCfg.showVList && anyV);
      if (uiCfg.vlistOpen) fetchViewers();
    }}
    function renderViewerDrawer() {{
      const body = document.getElementById('viewerListBody');
      if (!body) return;
      const secMeta = {{
        TW: {{key:'TW', label:'TWITCH', color:'#9147ff'}},
        YT1: {{key:'YT1', label:'YOUTUBE (HORIZ)', color:'#ff0033'}},
        YT2: {{key:'YT2', label:'YOUTUBE (VERT)', color:'#ff0033'}},
        KICK: {{key:'KICK', label:'KICK', color:'#53fc18'}}
      }};
      const order = (uiCfg.platOrder || ['TW', 'YT1', 'YT2', 'KICK']).map(k => secMeta[k]).filter(Boolean);
      let html = '';
      for (const sec of order) {{
        if (!uiCfg.plats[sec.key] || !uiCfg.vlistPlats[sec.key]) continue;
        const list = latestRoster[sec.key] || [];
        const rows = list.length
          ? list.map(u => `<div class="vd-user ${{u.lurker?'lurker':''}}" title="${{u.lurker?'Connected viewer — ':''}}Click for user card" onclick="openUserCard('${{sec.key}}','${{escJs(u.login)}}','${{escJs(u.user)}}','${{escJs(u.user_id)}}','')">${{escHtml(u.user)}}</div>`).join('')
          : '<div class="vd-empty">No viewers yet</div>';
        html += `<div><div class="vd-sec-hdr" style="border-left-color:${{sec.color}}">${{PLATFORMS[sec.key]||''}}<span>${{sec.label}}</span><span class="vd-cnt">${{list.length}}</span></div>${{rows}}</div>`;
      }}
      if (uiCfg.vlistPlats.BOTS !== false) {{
        const blist = latestRoster.BOTS || [];
        const brows = blist.length
          ? blist.map(u => `<div class="vd-user lurker" title="Connected Bot">${{PLATFORMS[u.platform]||""}}${{escHtml(u.user)}}</div>`).join('')
          : '<div class="vd-empty">No bots detected yet</div>';
        html += `<div><div class="vd-sec-hdr" style="border-left-color:#a1a1aa"><span>🤖 BOTS</span><span class="vd-cnt">${{blist.length}}</span></div>${{brows}}</div>`;
      }}
      body.innerHTML = html || '<div class="vd-empty">All viewer sections hidden.</div>';
    }}
    function renderPinBanner(pinObj) {{
      const ban = document.getElementById('pinBanner'); if (ban) ban.style.display = 'none';
    }}
    function pinMsg(id) {{ fetch('/pin', {{method:'POST', body:JSON.stringify({{id}})}}); }}
    function unpinMsg() {{ fetch('/pin', {{method:'POST', body:JSON.stringify({{id: 0}})}}); }}
    async function fetchViewers() {{
      if (!uiCfg.showVList) return;
      try {{
        latestRoster = await (await fetch('/viewers?lurkers=' + (uiCfg.showLurkers ? '1' : '0'))).json();
        renderViewerDrawer();
      }} catch (e) {{}}
    }}
    setInterval(() => {{ if (uiCfg.vlistOpen && uiCfg.showVList && !document.hidden) fetchViewers(); }}, 8000);

    function toggleAllTargets() {{
      const ids = ['TW', 'YT1', 'YT2', 'KICK'].filter(p => uiCfg.plats[p]).map(p => 'send' + p);
      const anyUnchecked = ids.some(id => !document.getElementById(id).checked);
      ids.forEach(id => {{ document.getElementById(id).checked = anyUnchecked; }});
      updateCharCount();
    }}
    function playMentionChime() {{
      if (!uiCfg.mentionChime) return;
      try {{
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator(), gain = ctx.createGain();
        osc.type = 'sine'; osc.frequency.setValueAtTime(660, ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.12);
        gain.gain.setValueAtTime(0.08, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.18);
        osc.connect(gain); gain.connect(ctx.destination);
        osc.start(); osc.stop(ctx.currentTime + 0.19);
      }} catch (e) {{}}
    }}
    syncCfgInputs();
    applyUiCfg();

    function openActSettings() {{
      closePopups('custMenu');
      syncCfgInputs();
      document.getElementById('custMenu').style.display = 'block';
      switchSettingsTab('act');
    }}
    function openConnSetup() {{
      closePopups('custMenu');
      syncCfgInputs();
      document.getElementById('custMenu').style.display = 'block';
      switchSettingsTab('conn');
    }}
    function dismissSetup() {{
      document.getElementById('setupBanner').style.display = 'none';
      try {{ sessionStorage.setItem('obsSetupDismissed', '1'); }} catch(e){{}}
    }}
    (async function checkFirstRun() {{
      try {{
        if (sessionStorage.getItem('obsSetupDismissed')) return;
        const c = await (await fetch('/config')).json();
        const elChk0 = document.getElementById('inpSaveErrLog'); if (elChk0) elChk0.checked = !!c.save_error_log;
        if (!c.has_tw_token && !c.has_kick_id) {{
          document.getElementById('setupBanner').style.display = 'flex';
        }}
      }} catch(e){{}}
    }})();
    (async function loadScopes() {{
      try {{
        const sc = await (await fetch('/scopes')).json();
        if (Array.isArray(sc) && sc.length) {{
          const scSet = new Set(sc);
          activeSlashCmds = ALL_SLASH_CMDS.filter(c => !c.scope || scSet.has(c.scope));
        }}
      }} catch (e) {{}}
    }})();

    setInterval(() => {{
      const now = Date.now();
      document.querySelectorAll('#feed .msg[data-expires]').forEach(el => {{
        const exp = Number(el.dataset.expires || 0);
        if (exp && now >= exp) {{
          el.removeAttribute('data-expires');
          el.style.opacity = '0';
          setTimeout(() => {{ if (el.isConnected) el.remove(); }}, 650);
        }}
      }});
    }}, 1000);

    function trackChatter(name, platform) {{
      const clean = String(name || '').replace(/^@/, '').trim();
      if (!clean) return;
      recentChatters = [{{name: clean, platform: platform || 'TW'}}, ...recentChatters.filter(u => u.name.toLowerCase() !== clean.toLowerCase())].slice(0, 100);
    }}
    function updateCharCount() {{
      const enabledIds = ['TW', 'YT1', 'YT2', 'KICK'].filter(p => uiCfg.plats[p]).map(p => 'send' + p);
      const allBtn = document.getElementById('allTargetsBtn');
      if (allBtn) allBtn.classList.toggle('on', enabledIds.length > 0 && enabledIds.every(id => document.getElementById(id).checked));
      const len = document.getElementById('replyText').value.length;
      const ytActive = uiCfg.showTargets
        ? (document.getElementById('sendYT1').checked || document.getElementById('sendYT2').checked)
        : (uiCfg.plats.YT1 || uiCfg.plats.YT2);
      const limit = ytActive ? 200 : 500;
      const el = document.getElementById('charCount');
      if (!len) {{ el.textContent = ''; return; }}
      el.textContent = `${{len}}/${{limit}}`;
      el.style.color = len > limit ? '#f87171' : (len > limit * 0.85 ? '#facc15' : '#71717a');
    }}
    function onChatInput() {{
      updateCharCount();
      const val = document.getElementById('replyText').value;
      const menu = document.getElementById('cmdMenu');
      if (val.startsWith('/') && !val.includes(' ')) {{
        const q = val.toLowerCase();
        acMode = 'cmd';
        acMatches = activeSlashCmds.filter(c => c.cmd.startsWith(q));
        acSelIdx = 0;
        if (acMatches.length) {{ closePopups('cmdMenu'); menu.style.display = 'block'; renderAcMenu(); return; }}
      }}
      const m = val.match(/(?:^|\s)@([a-zA-Z0-9_-]*)$/);
      if (m && recentChatters.length) {{
        const q = m[1].toLowerCase();
        acMode = 'user';
        acMatches = (q ? recentChatters.filter(u => u.name.toLowerCase().startsWith(q)) : recentChatters).slice(0, 12);
        acSelIdx = 0;
        if (acMatches.length) {{ closePopups('cmdMenu'); menu.style.display = 'block'; renderAcMenu(); return; }}
      }}
      menu.style.display = 'none';
      acMode = '';
      acMatches = [];
    }}
    function renderAcMenu() {{
      const menu = document.getElementById('cmdMenu');
      if (acMode === 'cmd') {{
        menu.innerHTML = '<div style="font-size:9.5px;font-weight:bold;color:#adadb8;padding:2px 6px;">CHAT COMMANDS (↑/↓ & Enter/Click)</div>' +
          acMatches.map((c, i) => `<div class="cmd-item ${{i === acSelIdx ? 'sel' : ''}}" onclick="pickAcItem(${{i}})"><span class="cmd-name">${{escHtml(c.usage)}}</span><span class="cmd-desc">${{escHtml(c.desc)}}</span></div>`).join('');
      }} else if (acMode === 'user') {{
        menu.innerHTML = '<div style="font-size:9.5px;font-weight:bold;color:#adadb8;padding:2px 6px;">MENTION CHATTER (↑/↓ & Enter/Click)</div>' +
          acMatches.map((u, i) => `<div class="cmd-item ${{i === acSelIdx ? 'sel' : ''}}" onclick="pickAcItem(${{i}})"><span class="cmd-name">${{PLATFORMS[u.platform]||''}}@${{escHtml(u.name)}}</span></div>`).join('');
      }}
    }}
    function pickAcItem(idx) {{
      const item = acMatches[idx];
      if (!item) return;
      const inp = document.getElementById('replyText');
      if (acMode === 'cmd') {{
        const needsArg = item.usage.includes('[');
        inp.value = item.cmd + (needsArg ? ' ' : '');
      }} else if (acMode === 'user') {{
        inp.value = inp.value.replace(/(?:^|\s)@([a-zA-Z0-9_-]*)$/, (full) => (full.startsWith(' ') ? ' ' : '') + '@' + item.name + ' ');
      }}
      document.getElementById('cmdMenu').style.display = 'none';
      acMode = '';
      acMatches = [];
      updateCharCount();
      inp.focus();
    }}
    function onChatKeyDown(e) {{
      const menuOpen = document.getElementById('cmdMenu').style.display === 'block' && acMatches.length > 0;
      if (menuOpen) {{
        if (e.key === 'ArrowDown') {{ e.preventDefault(); acSelIdx = (acSelIdx + 1) % acMatches.length; renderAcMenu(); return; }}
        if (e.key === 'ArrowUp') {{ e.preventDefault(); acSelIdx = (acSelIdx - 1 + acMatches.length) % acMatches.length; renderAcMenu(); return; }}
        if (e.key === 'Tab') {{ e.preventDefault(); pickAcItem(acSelIdx); return; }}
        if (e.key === 'Escape') {{ e.preventDefault(); document.getElementById('cmdMenu').style.display = 'none'; acMode = ''; return; }}
        if (e.key === 'Enter') {{
          if (acMode === 'user') {{ e.preventDefault(); pickAcItem(acSelIdx); return; }}
          const cur = document.getElementById('replyText').value.trim().toLowerCase();
          if (acMatches[acSelIdx].cmd !== cur) {{ e.preventDefault(); pickAcItem(acSelIdx); return; }}
        }}
      }}
      if (e.key === 'ArrowUp' && !e.target.value && sentHistory.length) {{
        e.preventDefault();
        histIdx = Math.min(histIdx + 1, sentHistory.length - 1);
        e.target.value = sentHistory[histIdx];
        updateCharCount();
        return;
      }}
      if (e.key === 'ArrowDown' && histIdx >= 0) {{
        e.preventDefault();
        histIdx--;
        e.target.value = histIdx >= 0 ? sentHistory[histIdx] : '';
        updateCharCount();
        return;
      }}
      if (e.key === 'Enter') sendMsg();
    }}
    async function openUserCard(platform, login, displayUser, userId, msgId) {{
      const card = document.getElementById('userCard');
      const clean = (login || displayUser).replace(/^@/, '');
      const logs = sessionMsgs.filter(x => (x.login || x.user).toLowerCase() === clean.toLowerCase()).slice(-6);
      const dateLbl = logs.length && logs[logs.length - 1].date ? logs[logs.length - 1].date : 'Today';
      const histHtml = logs.length
        ? `<div class="uc-date">${{escHtml(dateLbl)}}</div>` + logs.map(x => `<div class="uc-line"><span class="uc-ts">${{escHtml(x.ts || '')}}</span>${{escHtml(x.text)}}</div>`).join('')
        : '<div style="color:#71717a;">No recent messages cached.</div>';
      const safeUser = escJs(displayUser);
      const safeLogin = escJs(clean);
      card.innerHTML = `<div class="uc-hdr"><div style="flex:1;"><strong>${{escHtml(displayUser)}}</strong> <span class="uc-meta">(${{escHtml(platFullName(platform))}})</span><div class="uc-meta" id="ucSubMeta">Loading profile...</div></div><span style="cursor:pointer;font-weight:bold;" onclick="closeUserCard()">✕</span></div><div class="uc-hist">${{histHtml}}</div><div style="display:flex;gap:4px;margin:4px 0;"><input type="text" id="ucNoteInp" placeholder="Private viewer note..." style="font-size:10px;"><button type="button" style="font-size:9.5px;padding:2px 6px;" onclick="saveUserNote('${{safeLogin}}')">Save Note</button></div><div class="uc-acts"><button class="mbtn rep" onclick="replyToUser('${{safeUser}}','${{platform}}','${{escJs(msgId)}}');closeUserCard()">@ Reply</button>${{platform==='TW'?`<button class="mbtn app" onclick="quickSO('${{safeLogin}}','${{safeUser}}','${{escJs(userId)}}');closeUserCard()">Shoutout</button>`:''}}<button class="mbtn to" onclick="cardMod('timeout','${{platform}}','${{escJs(msgId)}}','${{escJs(userId)}}')">Timeout 5m</button><button class="mbtn ban" onclick="cardMod('ban','${{platform}}','${{escJs(msgId)}}','${{escJs(userId)}}')">${{platform==='TW'||platform==='KICK'?'Ban':'Hide'}}</button><button class="mbtn undo" onclick="cardMod('unban','${{platform}}','${{escJs(msgId)}}','${{escJs(userId)}}')">Unban</button></div>`;
      card.style.display = 'block';
      const nInp = document.getElementById('ucNoteInp');
      if (nInp) nInp.value = (window._userNotesCache && window._userNotesCache[clean.toLowerCase()]) || '';
      try {{
        const info = await (await fetch('/user_info?platform=' + encodeURIComponent(platform) + '&login=' + encodeURIComponent(clean) + '&user_id=' + encodeURIComponent(userId || ''))).json();
        const parts = [];
        if (info.created_at) parts.push('Joined: ' + info.created_at);
        if (info.followed_at) parts.push('Following since: ' + info.followed_at);
        else if (platform === 'TW') parts.push('Not following');
        const sub = document.getElementById('ucSubMeta');
        if (sub) sub.textContent = parts.join(' • ') || (platFullName(platform) + ' Viewer');
      }} catch (e) {{}}
    }}
    function closeUserCard() {{ document.getElementById('userCard').style.display = 'none'; }}
    async function cardMod(action, platform, msgId, userId) {{
      await fetch('/mod', {{method:'POST', body:JSON.stringify({{action, platform:platform.toLowerCase(), msg_id:msgId, user_id:userId, internal_id:0}})}});
      closeUserCard();
    }}
    let raidEndAt = 0, raidTargetName = '', raidTickInt = null, raidHideTo = null;
    function toggleRaidMenu() {{
      closePopups('raidMenu');
      const m = document.getElementById('raidMenu'); if (!m) return;
      const open = m.style.display === 'block';
      m.style.display = open ? 'none' : 'block';
      if (!open) {{
        const saved = JSON.parse(localStorage.getItem('obsRaidTargets') || 'null');
        const cTW = document.getElementById('raidChkTW'); if (cTW) cTW.checked = saved ? !!saved.tw : !!uiCfg.plats.TW;
        const cK = document.getElementById('raidChkKICK'); if (cK) cK.checked = saved ? !!saved.kick : false;
        const cY1 = document.getElementById('raidChkYT1'); if (cY1) cY1.checked = saved ? !!saved.yt1 : false;
        const cY2 = document.getElementById('raidChkYT2'); if (cY2) cY2.checked = saved ? !!saved.yt2 : false;
        const cSt = document.getElementById('raidOpenYtStudio'); if (cSt && saved && saved.studio !== undefined) cSt.checked = !!saved.studio;
        renderRecentRaidChips();
        const mp = JSON.parse(localStorage.getItem('obsRaidMsgPref') || 'null');
        const mInp = document.getElementById('raidCustomMsgInp'); if (mInp) mInp.value = (mp && mp.msg) ? mp.msg : '\ud83d\ude80 RAID! Show some love to @{{target}}!';
        const aChk = document.getElementById('raidAutoPostMsg'); if (aChk && mp) aChk.checked = !!mp.auto;
        const inp = document.getElementById('raidTargetInp'); if (inp) inp.focus();
      }}
    }}
    async function submitMultiRaid() {{
      const inp = document.getElementById('raidTargetInp');
      const target = (inp?.value || '').trim();
      if (!target) return;
      const targets = {{
        tw: !!document.getElementById('raidChkTW')?.checked,
        kick: !!document.getElementById('raidChkKICK')?.checked,
        yt1: !!document.getElementById('raidChkYT1')?.checked,
        yt2: !!document.getElementById('raidChkYT2')?.checked
      }};
      const open_yt_studio = !!document.getElementById('raidOpenYtStudio')?.checked;
      try {{ localStorage.setItem('obsRaidTargets', JSON.stringify(Object.assign({{studio: open_yt_studio}}, targets))); }} catch(e){{}}
      const res = await (await fetch('/multi_raid', {{method:'POST', body:JSON.stringify({{target, targets, open_yt_studio}})}})).json();
      const msg = document.getElementById('raidMenuMsg');
      if (msg) {{ msg.textContent = res.ok ? ('Sent: ' + (res.results || []).join(', ')) : 'No active target'; setTimeout(() => {{ msg.textContent = ''; }}, 3000); }}
      if (res.ok) {{
        const cleanT = (target.endsWith('/') ? target.slice(0, -1) : target).split('/').pop().replace(/^@/, '');
        if (targets.tw) {{
          startRaidCountdown('to ' + cleanT + '!');
          if (!window._recentRaidsCache.some(x => x.toLowerCase() === cleanT.toLowerCase())) window._recentRaidsCache = [cleanT, ...window._recentRaidsCache].slice(0, 6);
          if (document.getElementById('raidAutoPostMsg')?.checked) {{
            const tpl = document.getElementById('raidCustomMsgInp')?.value || '\ud83d\ude80 RAID! Show some love to @{{target}}!';
            fetch('/send', {{method:'POST', body:JSON.stringify({{text: tpl.split('{{' + 'target' + '}}').join(cleanT), tw:true}})}});
          }}
        }}
        if (inp) inp.value = '';
        toggleRaidMenu();
      }}
    }}
    async function endYtStreams(slots) {{
      const lbl = slots.length > 1 ? 'BOTH YouTube streams (Horizontal & Vertical)' : (slots[0] === 'yt1' ? 'YouTube Horizontal stream' : 'YouTube Vertical stream');
      if (!confirm('End ' + lbl + ' now? This stops the live broadcast on YouTube.')) return;
      const res = await (await fetch('/end_yt', {{method:'POST', body:JSON.stringify({{slots}})}})).json();
      const msg = document.getElementById('raidMenuMsg');
      if (msg) {{ msg.textContent = res.ok ? ('Ended: ' + (res.ended || []).join(', ')) : 'Stream not active'; setTimeout(() => {{ msg.textContent = ''; }}, 3500); }}
    }}
    function promptRaidBar() {{ toggleRaidMenu(); }}
    async function raidNow() {{
      if (!raidTargetName) return;
      await fetch('/open_tw_raid', {{method:'POST', body:JSON.stringify({{target: raidTargetName}})}});
    }}
    function resetRaidPillIdle() {{
      const pill = document.getElementById('raidBarPill'), txtEl = document.getElementById('raidBarTxt'), nBtn = document.getElementById('raidBarNow'), cBtn = document.getElementById('raidBarCancel');
      if (!pill) return;
      pill.classList.remove('active', 'sent');
      if (txtEl) txtEl.textContent = '\ud83d\ude80 RAID';
      if (nBtn) {{ nBtn.style.display = 'none'; nBtn.disabled = true; nBtn.classList.remove('ready'); }}
      if (cBtn) cBtn.style.display = 'none';
    }}
    function startRaidCountdown(txt) {{
      const m = String(txt || '').match(/to\s+([^!(]+)/i);
      const parsedName = m ? m[1].trim() : 'Channel';
      if (raidEndAt > Math.floor(Date.now() / 1000) + 75 && raidTargetName.toLowerCase() === parsedName.toLowerCase()) return;
      raidTargetName = parsedName;
      raidEndAt = Math.floor(Date.now() / 1000) + 90;
      const pill = document.getElementById('raidBarPill'), nBtn = document.getElementById('raidBarNow'), cBtn = document.getElementById('raidBarCancel');
      if (!pill) return;
      if (raidHideTo) clearTimeout(raidHideTo);
      pill.classList.remove('sent');
      pill.classList.add('active');
      if (nBtn) {{ nBtn.style.display = ''; nBtn.disabled = true; nBtn.classList.remove('ready'); }}
      if (cBtn) cBtn.style.display = '';
      updateRaidPill();
      if (raidTickInt) clearInterval(raidTickInt);
      raidTickInt = setInterval(updateRaidPill, 1000);
    }}
    function finishRaidPill() {{
      if (raidTickInt) {{ clearInterval(raidTickInt); raidTickInt = null; }}
      raidEndAt = 0;
      const pill = document.getElementById('raidBarPill'), txtEl = document.getElementById('raidBarTxt'), nBtn = document.getElementById('raidBarNow'), cBtn = document.getElementById('raidBarCancel');
      if (!pill) return;
      pill.classList.remove('active');
      pill.classList.add('sent');
      if (txtEl) txtEl.textContent = '\ud83d\ude80 Raid Sent!';
      if (nBtn) {{ nBtn.style.display = 'none'; nBtn.disabled = true; nBtn.classList.remove('ready'); }}
      if (cBtn) cBtn.style.display = 'none';
      if (raidHideTo) clearTimeout(raidHideTo);
      raidHideTo = setTimeout(resetRaidPillIdle, 5000);
    }}
    function updateRaidPill() {{
      const txtEl = document.getElementById('raidBarTxt'), nBtn = document.getElementById('raidBarNow');
      const rem = raidEndAt - Math.floor(Date.now() / 1000);
      if (rem > 0) {{
        if (txtEl) txtEl.textContent = `\ud83d\ude80 Raiding ${{raidTargetName}} (${{rem}}s)`;
        if (nBtn) {{
          const ready = rem <= 60;
          nBtn.disabled = !ready;
          nBtn.classList.toggle('ready', ready);
        }}
      }} else {{
        finishRaidPill();
      }}
    }}
    function showRaidPopup(txt) {{
      if (String(txt || '').includes('90s countdown')) startRaidCountdown(txt);
      else if (String(txt || '').startsWith('Raided ')) finishRaidPill();
      const el = document.getElementById('raidToast');
      document.getElementById('raidToastText').textContent = '\ud83d\ude80 ' + txt;
      el.style.display = 'flex';
      if (raidToastTimer) clearTimeout(raidToastTimer);
      raidToastTimer = setTimeout(() => {{ el.style.display = 'none'; }}, 15000);
    }}
    window._userNotesCache = {{}};
    window._recentRaidsCache = [];
    (async function loadExtrasCache() {{
      try {{
        const c = await (await fetch('/config')).json();
        window._userNotesCache = c.user_notes || {{}};
        window._recentRaidsCache = c.recent_raids || [];
      }} catch(e){{}}
    }})();
    async function saveUserNote(login) {{
      const clean = String(login || '').toLowerCase().replace(/^@/, '');
      const val = (document.getElementById('ucNoteInp')?.value || '').trim();
      window._userNotesCache[clean] = val;
      await fetch('/user_note', {{method:'POST', body:JSON.stringify({{login: clean, note: val}})}});
    }}
    let activeChatFilter = 'all';
    function msgMatchesChatFilter(el) {{
      if (activeChatFilter === 'all') return true;
      if (activeChatFilter === 'mentions') return el.classList.contains('mention-row');
      if (activeChatFilter === 'first') return el.classList.contains('first-row') || el.classList.contains('raider-row');
      if (activeChatFilter === 'staff') return el.dataset.staff === '1';
      return true;
    }}
    function setChatFilter(mode) {{
      activeChatFilter = mode;
      ['All','Mentions','First','Staff'].forEach(k => {{
        const b = document.getElementById('cf' + k);
        if (b) b.classList.toggle('active', k.toLowerCase() === mode);
      }});
      document.querySelectorAll('#feed .msg').forEach(el => {{
        el.style.display = msgMatchesChatFilter(el) ? '' : 'none';
      }});
      jumpBottom();
    }}
    function quickMarker() {{
      const note = prompt('Stream marker note (optional):', '');
      if (note === null) return;
      fetch('/send', {{method:'POST', body:JSON.stringify({{text: ('/marker ' + note).trim(), tw:true}})}});
    }}
    async function quickClip() {{
      const btn = document.getElementById('btnClip');
      if (btn) btn.style.opacity = '0.5';
      try {{
        const res = await (await fetch('/quick_clip', {{method:'POST', body:'{{}}'}})).json();
        if (res.ok && res.url) navigator.clipboard.writeText(res.url).catch(()=>{{}});
      }} catch(e){{}}
      if (btn) btn.style.opacity = '1';
    }}
    function switchPPTab(tab) {{
      document.getElementById('tabPPPoll')?.classList.toggle('active', tab === 'poll');
      document.getElementById('tabPPPred')?.classList.toggle('active', tab === 'pred');
      const p1 = document.getElementById('panePPPoll'), p2 = document.getElementById('panePPPred');
      if (p1) p1.style.display = tab === 'poll' ? 'flex' : 'none';
      if (p2) p2.style.display = tab === 'pred' ? 'flex' : 'none';
    }}
    async function togglePollMenu() {{
      closePopups('pollMenu');
      const m = document.getElementById('pollMenu'); if (!m) return;
      const open = m.style.display === 'block';
      m.style.display = open ? 'none' : 'block';
      if (!open) refreshActivePP();
    }}
    async function refreshActivePP() {{
      const box = document.getElementById('activePPBox'); if (!box) return;
      try {{
        const d = await (await fetch('/poll_pred')).json();
        let h = '';
        if (d.poll) {{
          h += `<div class="cust-sec"><span class="cust-sec-title">Active Poll: ${{escHtml(d.poll.title)}}</span><button type="button" class="disc-btn" style="width:100%;" onclick="endPollOrPred('poll','end','${{escJs(d.poll.id)}}')">End Poll Now</button></div>`;
        }}
        if (d.prediction) {{
          const outs = (d.prediction.outcomes || []).map(o => `<button type="button" style="flex:1;font-size:9.5px;padding:3px;" onclick="endPollOrPred('prediction','resolve','${{escJs(d.prediction.id)}}','${{escJs(o.id)}}')">Win: ${{escHtml(o.title)}}</button>`).join('');
          h += `<div class="cust-sec"><span class="cust-sec-title">Prediction (${{escHtml(d.prediction.status)}}): ${{escHtml(d.prediction.title)}}</span><div style="display:flex;gap:4px;">${{d.prediction.status==='ACTIVE'?`<button type="button" style="font-size:9.5px;padding:3px;" onclick="endPollOrPred('prediction','lock','${{escJs(d.prediction.id)}}')">Lock</button>`:''}}${{outs}}<button type="button" class="disc-btn" style="font-size:9.5px;padding:3px;" onclick="endPollOrPred('prediction','cancel','${{escJs(d.prediction.id)}}')">Refund</button></div></div>`;
        }}
        box.innerHTML = h;
      }} catch(e){{}}
    }}
    async function createPollOrPred(kind) {{
      const isP = kind === 'poll';
      const title = document.getElementById(isP ? 'pollTitleInp' : 'predTitleInp')?.value.trim();
      const choices = isP
        ? ['pollOpt1','pollOpt2','pollOpt3','pollOpt4'].map(id => document.getElementById(id)?.value.trim()).filter(Boolean)
        : ['predOpt1','predOpt2'].map(id => document.getElementById(id)?.value.trim()).filter(Boolean);
      const duration = Number(document.getElementById(isP ? 'pollDurSel' : 'predDurSel')?.value || 60);
      if (!title || choices.length < 2) return;
      const res = await (await fetch('/poll_pred', {{method:'POST', body:JSON.stringify({{kind, action:'create', title, choices, duration}})}})).json();
      if (res.ok) {{
        document.getElementById(isP ? 'pollTitleInp' : 'predTitleInp').value = '';
        refreshActivePP();
      }}
    }}
    async function endPollOrPred(kind, action, id, outcome_id='') {{
      await fetch('/poll_pred', {{method:'POST', body:JSON.stringify({{kind, action, id, outcome_id}})}});
      refreshActivePP();
    }}
    let raidCheckTimer = null;
    function renderRecentRaidChips() {{
      const box = document.getElementById('recentRaidsBox'); if (!box) return;
      const list = window._recentRaidsCache || [];
      box.innerHTML = list.map(ch => `<span class="rchip" onclick="pickRecentRaid('${{escJs(ch)}}')">${{escHtml(ch)}} <span style="color:#f87171;" onclick="event.stopPropagation();removeRecentRaid('${{escJs(ch)}}')">&times;</span></span>`).join('');
    }}
    function pickRecentRaid(ch) {{
      const inp = document.getElementById('raidTargetInp');
      if (inp) {{ inp.value = ch; onRaidTargetInput(); }}
    }}
    async function removeRecentRaid(ch) {{
      const res = await (await fetch('/recent_raids', {{method:'POST', body:JSON.stringify({{remove: ch}})}})).json();
      window._recentRaidsCache = res.recent_raids || [];
      renderRecentRaidChips();
    }}
    function saveRaidMsgPref() {{
      try {{
        localStorage.setItem('obsRaidMsgPref', JSON.stringify({{
          msg: document.getElementById('raidCustomMsgInp')?.value || '',
          auto: !!document.getElementById('raidAutoPostMsg')?.checked
        }}));
      }} catch(e){{}}
    }}
    function copyRaidMsg() {{
      const rawT = (document.getElementById('raidTargetInp')?.value || raidTargetName || 'Streamer').trim().replace(/^@/, '');
      const tpl = document.getElementById('raidCustomMsgInp')?.value || '\ud83d\ude80 RAID! Show some love to @{{target}}!';
      const out = tpl.split('{{' + 'target' + '}}').join(rawT);
      navigator.clipboard.writeText(out).catch(()=>{{}});
      const m = document.getElementById('raidMenuMsg');
      if (m) {{ m.textContent = 'Raid msg copied!'; setTimeout(() => {{ m.textContent = ''; }}, 2500); }}
    }}
    function onRaidTargetInput() {{
      if (raidCheckTimer) clearTimeout(raidCheckTimer);
      const raw = (document.getElementById('raidTargetInp')?.value || '').trim();
      const st = document.getElementById('raidTargetStatus');
      if (!raw) {{ if (st) {{ st.style.color = '#a1a1aa'; st.textContent = 'Type a Twitch username to check LIVE status...'; }} return; }}
      const clean = (raw.endsWith('/') ? raw.slice(0, -1) : raw).split('/').pop().replace(/^@/, '');
      if (st) {{ st.style.color = '#a1a1aa'; st.textContent = 'Checking ' + clean + '...'; }}
      raidCheckTimer = setTimeout(async () => {{
        try {{
          const info = await (await fetch('/check_raid_target?login=' + encodeURIComponent(clean))).json();
          if (!st) return;
          if (!info.found) {{ st.style.color = '#fca5a5'; st.textContent = '\u26a0\ufe0f Twitch user not found'; }}
          else if (info.live) {{ st.style.color = '#86efac'; st.textContent = `\ud83d\udfe2 LIVE \u2022 ${{info.game}} (${{info.viewers}} viewers) \u2014 ${{info.title}}`; }}
          else {{ st.style.color = '#fcd34d'; st.textContent = `\ud83d\udd34 ${{info.display_name || clean}} is currently Offline`; }}
        }} catch(e){{}}
      }}, 380);
    }}
    async function cancelRaid() {{
      await fetch('/send', {{method:'POST', body:JSON.stringify({{text:'/unraid', tw:true}})}});
      document.getElementById('raidToast').style.display = 'none';
      if (raidTickInt) {{ clearInterval(raidTickInt); raidTickInt = null; }}
      if (raidHideTo) {{ clearTimeout(raidHideTo); raidHideTo = null; }}
      raidEndAt = 0;
      resetRaidPillIdle();
    }}
    function toggleAct() {{ const b = document.getElementById('actFeed'), t = document.getElementById('actTog'); if(!b) return; const h = b.style.display === 'none'; b.style.display = h ? 'flex' : 'none'; t.textContent = h ? 'Hide' : 'Show'; }}
    function applyActFilter() {{
      const sel = document.getElementById('actFilter'); if (!sel) return;
      const val = sel.value;
      document.querySelectorAll('#actFeed .act-row').forEach(r => {{
        const pOk = uiCfg.plats[r.dataset.plat] !== false;
        const cOk = (val === 'all' || r.dataset.cat === val);
        const tOk = uiCfg.actTypes[r.dataset.atype] !== false;
        r.style.display = (pOk && cOk && tOk) ? 'flex' : 'none';
        const pl = r.querySelector('.act-plat'); if (pl) pl.style.display = uiCfg.actShowPlat ? '' : 'none';
        const tm = r.querySelector('.act-time'); if (tm) tm.style.display = uiCfg.actShowTime ? '' : 'none';
        const rp = r.querySelector('.rep-btn'); if (rp) rp.style.display = uiCfg.actShowReplay ? '' : 'none';
      }});
    }}
    function toggleScrollLock() {{
      scrollLocked = !scrollLocked;
      const b = document.getElementById('btnScrollLock');
      if (b) {{ b.innerHTML = scrollLocked ? '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>' : '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/></svg>'; b.classList.toggle('on', scrollLocked); }}
      if (!scrollLocked) jumpBottom(); else checkScroll();
    }}
    async function snoozeTwAd() {{
      const res = await (await fetch('/snooze_ad', {{method:'POST', body:'{{}}'}})).json();
      refreshStats();
    }}
    async function toggleSaveErrLog(val) {{
      await fetch('/config', {{method:'POST', body:JSON.stringify({{save_error_log: !!val}})}});
    }}
    function checkScroll() {{
      const feed = document.getElementById('feed'), pill = document.getElementById('pausePill');
      const atBottom = !scrollLocked && (feed.scrollHeight - feed.scrollTop <= feed.clientHeight + 45);
      if (atBottom) {{
        unreadCount = 0;
        pill.style.display = 'none';
      }} else {{
        pill.textContent = unreadCount > 0 ? `${{unreadCount}} new message${{unreadCount > 1 ? 's' : ''}} — Jump to latest ↓` : 'Paused — Jump to latest ↓';
        pill.style.display = 'block';
      }}
    }}
    function jumpBottom() {{
      const feed = document.getElementById('feed');
      feed.scrollTop = feed.scrollHeight;
      unreadCount = 0;
      document.getElementById('pausePill').style.display = 'none';
    }}
    function replyToUser(user, platform, msgId) {{
      const inp = document.getElementById('replyText');
      if (platform === 'TW' && msgId) {{
        replyParentId = msgId;
        replyParentUser = user;
        document.getElementById('replyLabel').textContent = `Replying to @${{user}}`;
        document.getElementById('replyBanner').style.display = 'flex';
      }} else {{
        clearReply();
        const tag = '@' + user.replace(/^@/, '') + ' ';
        if (!inp.value.startsWith(tag)) inp.value = tag + inp.value;
      }}
      updateCharCount();
      inp.focus();
    }}
    function clearReply() {{
      replyParentId = ''; replyParentUser = '';
      document.getElementById('replyBanner').style.display = 'none';
    }}
    function showTtsVol(hovering) {{
      const wrap = document.getElementById('ttsWrap');
      if (!wrap) return;
      if (hovering && ttsOn) {{
        if (ttsVolTimer) clearTimeout(ttsVolTimer);
        wrap.classList.add('show-vol');
      }} else if (!hovering) {{
        ttsVolTimer = setTimeout(() => wrap.classList.remove('show-vol'), 600);
      }}
    }}
    function onTtsVolChange(val) {{
      ttsVol = Number(val || 100);
      document.getElementById('ttsVolLbl').textContent = ttsVol + '%';
      fetch('/tts', {{method:'POST', body:JSON.stringify({{enabled: ttsOn, volume: ttsVol}})}});
    }}
    async function toggleTTS() {{
      ttsOn = !ttsOn;
      const b = document.getElementById('ttsBtn');
      const wrap = document.getElementById('ttsWrap');
      b.textContent = ttsOn ? '🔊' : '🔇';
      b.title = ttsOn ? 'Toggle Chat TTS (On)' : 'Toggle Chat TTS (Off)';
      b.classList.toggle('tts-on', ttsOn);
      if (ttsOn) {{
        wrap.classList.add('show-vol');
        if (ttsVolTimer) clearTimeout(ttsVolTimer);
        ttsVolTimer = setTimeout(() => wrap.classList.remove('show-vol'), 3500);
      }} else {{
        wrap.classList.remove('show-vol');
      }}
      await fetch('/tts', {{method:'POST', body:JSON.stringify({{enabled: ttsOn, volume: ttsVol}})}});
    }}
    async function toggleMode(mode) {{
      const res = await (await fetch('/chat_mode', {{method:'POST', body:JSON.stringify({{mode}})}})).json();
      if (res.modes) updateModeUI(res.modes);
    }}
    function updateModeUI(modes) {{
      document.getElementById('modeShield').classList.toggle('on', !!modes.shield);
      document.getElementById('modeSlow').classList.toggle('on', !!modes.slow);
      document.getElementById('modeEmote').classList.toggle('on', !!modes.emote);
      document.getElementById('modeSub').classList.toggle('on', !!modes.sub);
    }}
    async function clearTwChat() {{
      if (!confirm('Clear chat for all viewers (Twitch & Kick)?')) return;
      await fetch('/chat_mode', {{method:'POST', body:JSON.stringify({{mode:'clear'}})}});
    }}
    function replayAct(id) {{ fetch('/replay_activity', {{method:'POST', body:JSON.stringify({{id}})}}); }}
    async function clearAct() {{ if (!confirm('Clear saved activity history?')) return; await fetch('/clear_activity', {{method:'POST',body:'{{}}'}}); lastActId = 0; const b = document.getElementById('actFeed'); if(b) b.innerHTML = '<div class="act-empty" id="actEmpty">Waiting for events...</div>'; }}
    function toggleDragLock() {{
      uiCfg.dragUnlocked = !uiCfg.dragUnlocked;
      persistUiCfg(); syncCfgInputs(); applyUiCfg();
    }}
    function saveAllBarLayouts() {{
      uiCfg.customOrders = uiCfg.customOrders || {{}};
      BAR_ZONES.forEach(bid => {{
        const c = document.getElementById(bid);
        if (!c) return;
        uiCfg.customOrders['bar_' + bid] = Array.from(c.children).filter(el => el.dataset.dkey).map(el => el.dataset.dkey);
      }});
      persistUiCfg();
    }}
    function nudge4Way(el, dx, dy) {{
      const parent = el.parentElement;
      if (!parent) return;
      if (dx !== 0) {{
        const peers = Array.from(parent.children).filter(c => c.dataset.dkey);
        const i = peers.indexOf(el), j = i + dx;
        if (i >= 0 && j >= 0 && j < peers.length) {{
          if (dx < 0) parent.insertBefore(el, peers[j]);
          else parent.insertBefore(el, peers[j].nextSibling);
        }}
      }}
      if (dy !== 0) {{
        const curBarIdx = BAR_ZONES.indexOf(parent.id);
        const nxtBarIdx = curBarIdx + dy;
        if (curBarIdx >= 0 && nxtBarIdx >= 0 && nxtBarIdx < BAR_ZONES.length) {{
          const targetBar = document.getElementById(BAR_ZONES[nxtBarIdx]);
          if (targetBar) targetBar.appendChild(el);
        }}
      }}
      saveAllBarLayouts();
    }}
    function nudgePanel(el, dy) {{
      const panels = ['topBar', 'statusBar', 'actSection', 'pinBanner', 'mainArea', 'replyBox'].map(id => document.getElementById(id)).filter(Boolean);
      const i = panels.indexOf(el), j = i + dy;
      if (i < 0 || j < 0 || j >= panels.length) return;
      if (dy < 0) document.body.insertBefore(el, panels[j]);
      else document.body.insertBefore(el, panels[j].nextSibling);
      const ord = Array.from(document.body.children).filter(c => panels.includes(c)).map(c => c.id);
      uiCfg.customOrders = uiCfg.customOrders || {{}};
      uiCfg.customOrders.panelZone = ord;
      uiCfg.panelOrder = ord;
      uiCfg.actPos = ord.indexOf('actSection') > ord.indexOf('mainArea') ? 'bottom' : 'top';
      uiCfg.pinPos = ord.indexOf('pinBanner') > ord.indexOf('mainArea') ? 'bottom' : 'top';
      persistUiCfg();
      applyUiCfg();
    }}
    function makeNudgeBtn(txt, tip, fn) {{
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'nudge-btn'; b.textContent = txt; b.title = tip;
      b.onclick = e => {{ e.preventDefault(); e.stopPropagation(); fn(); }};
      return b;
    }}
    function attach4WayPill(el, dkey) {{
      if (!el) return;
      el.dataset.dkey = dkey;
      el.setAttribute('data-nudge-item', '4way');
      if (el.dataset.nudgeBound) return;
      el.dataset.nudgeBound = '1';
      const pill = document.createElement('span');
      pill.className = 'nudge-pill';
      pill.appendChild(makeNudgeBtn('\u25c0', 'Move Left', () => nudge4Way(el, -1, 0)));
      pill.appendChild(makeNudgeBtn('\u25b2', 'Move Up to Previous Bar', () => nudge4Way(el, 0, -1)));
      pill.appendChild(makeNudgeBtn('\u25bc', 'Move Down to Next Bar', () => nudge4Way(el, 0, 1)));
      pill.appendChild(makeNudgeBtn('\u25b6', 'Move Right', () => nudge4Way(el, 1, 0)));
      el.appendChild(pill);
    }}
    function attachPanelPill(el) {{
      if (!el) return;
      el.dataset.dkey = el.id;
      el.setAttribute('data-nudge-item', 'panel');
      if (el.dataset.panelBound) return;
      el.dataset.panelBound = '1';
      const pill = document.createElement('span');
      pill.className = 'panel-pill';
      const lbl = document.createElement('span');
      lbl.textContent = PANEL_NAMES[el.id] || el.id;
      pill.appendChild(lbl);
      pill.appendChild(makeNudgeBtn('\u25b2', 'Move Section Up', () => nudgePanel(el, -1)));
      pill.appendChild(makeNudgeBtn('\u25bc', 'Move Section Down', () => nudgePanel(el, 1)));
      el.appendChild(pill);
    }}
    function applyDragLayout() {{
      const unl = !!uiCfg.dragUnlocked;
      document.body.classList.toggle('drag-unlocked', unl);
      const lBtn = document.getElementById('lockLayoutBtn');
      if (lBtn) {{ lBtn.textContent = unl ? '\ud83d\udd13 Edit' : '\ud83d\udd12'; lBtn.style.background = unl ? '#9147ff' : ''; lBtn.style.color = unl ? '#fff' : ''; }}
      const allItems = [
        ['ADTW','adPillTW'],['SNZTW','btnSnoozeTW'],['ADKICK','adPillKICK'],['RAIDB','raidBarPill'],['LOCK','lockLayoutBtn'],['SET','btnSettings'],
        ['TOTAL','pillTOTAL'],['TW','pillTW'],['YT1','pillYT1'],['YT2','pillYT2'],['KICK','pillKICK'],
        ['SPTOP1','spTop1'],['SPTOP2','spTop2'],['SPST1','spSt1'],['SPST2','spSt2'],
        ['SPBOT1','spBot1'],['SPBOT2','spBot2'],['SPINP1','spInp1'],['SPINP2','spInp2'],
        ['AUTO','autoYtBtn'],['SWAP','swapYtBtn'],['MERGE','mergeYtBtn'],
        ['CP','btnCP'],['EM','btnEm'],['TLS','btnTools'],['MRK','btnMarker'],['CLP','btnClip'],['POL','btnPoll'],
        ['SHD','modeShield'],['SLW','modeSlow'],['EMO','modeEmote'],['SUB','modeSub'],['CLR','btnClearChat'],
        ['SENDGRP','sendGroup'],['INPBOX','replyText'],['CHATBTN','btnSendChat'],['SCRBTN','btnScrollLock']
      ];
      const byKey = {{}};
      allItems.forEach(([k, id]) => {{
        const el = document.getElementById(id);
        if (el) {{ attach4WayPill(el, k); byKey[k] = el; }}
      }});
      BAR_ZONES.forEach(bid => {{
        const bar = document.getElementById(bid);
        const saved = uiCfg.customOrders && uiCfg.customOrders['bar_' + bid];
        if (bar && Array.isArray(saved)) {{
          saved.forEach(k => {{ if (byKey[k]) bar.appendChild(byKey[k]); }});
        }}
      }});
      const panelIds = ['topBar', 'statusBar', 'actSection', 'pinBanner', 'mainArea', 'replyBox'];
      const savedPanels = uiCfg.customOrders && uiCfg.customOrders.panelZone;
      if (Array.isArray(savedPanels)) {{
        savedPanels.forEach(pid => {{
          const pEl = document.getElementById(pid);
          if (pEl) document.body.appendChild(pEl);
        }});
      }}
      panelIds.forEach(pid => attachPanelPill(document.getElementById(pid)));
    }}
    function applyHoverHints() {{
      const on = uiCfg.showHints !== false;
      document.querySelectorAll('[title]').forEach(el => {{
        if (!el.dataset.origTitle) el.dataset.origTitle = el.getAttribute('title') || '';
        if (on) el.setAttribute('title', el.dataset.origTitle);
        else el.removeAttribute('title');
      }});
    }}
    function toggleTestMenu() {{
      closePopups('testMenu');
      const m = document.getElementById('testMenu');
      if (m) m.style.display = m.style.display === 'block' ? 'none' : 'block';
    }}
    function switchToolTab(tab) {{
      ['mac', 'tts', 'tst'].forEach(k => {{
        const b = document.getElementById('tabTool' + k.charAt(0).toUpperCase() + k.slice(1));
        const p = document.getElementById('paneTool' + k.charAt(0).toUpperCase() + k.slice(1));
        if (b) b.classList.toggle('active', k === tab);
        if (p) p.style.display = k === tab ? (k === 'tst' ? 'flex' : 'block') : 'none';
      }});
    }}
    async function toggleToolsMenu() {{
      closePopups('toolsMenu');
      const m = document.getElementById('toolsMenu'); if (!m) return;
      const open = m.style.display === 'block';
      m.style.display = open ? 'none' : 'block';
      if (!open && !macLoaded) {{
        const macros = await (await fetch('/macros')).json(), list = document.getElementById('macList');
        if (!macros.length) list.innerHTML = '<div style="font-size:11px;color:#adadb8;grid-column:span 4;">No macros yet (add in Settings -> Bots).</div>';
        else {{ macLoaded = true; list.innerHTML = macros.map(x => `<button class="cp-item" style="border-left:3px solid #9147ff" onclick="runMacro('${{escJs(x.text)}}')"><span class="cp-title">${{escHtml(x.label)}}</span><span class="cp-cost">${{escHtml(x.text)}}</span></button>`).join(''); }}
      }}
    }}
    function closePopups(except) {{
      ['cpMenu', 'emMenu', 'macMenu', 'cmdMenu', 'custMenu', 'testMenu', 'toolsMenu', 'raidMenu', 'pollMenu'].forEach(id => {{ const el = document.getElementById(id); if (el && id !== except) el.style.display = 'none'; }});
    }}
    function renderCpTabs() {{
      const tabs = [];
      if (uiCfg.plats.TW) tabs.push({{id:'TW', label:'Twitch', cls:''}});
      if (uiCfg.plats.KICK) tabs.push({{id:'KICK', label:'Kick', cls:'kick'}});
      if (!tabs.length) {{
        document.getElementById('cpTabs').innerHTML = '';
        document.getElementById('cpList').innerHTML = '<div style="font-size:11px;color:#adadb8;grid-column:span 4;">Enable Twitch or Kick in Settings.</div>';
        return;
      }}
      if (!tabs.some(t => t.id === activeCpTab)) activeCpTab = tabs[0].id;
      document.getElementById('cpTabs').innerHTML = tabs.map(t => `<button type="button" class="ptab ${{t.cls}} ${{activeCpTab===t.id?'active':''}}" onclick="selectCpTab('${{t.id}}')">${{PLATFORMS[t.id]||''}}${{t.label}}</button>`).join('');
      renderCpList();
    }}
    function selectCpTab(plat) {{
      activeCpTab = plat;
      renderCpTabs();
    }}
    function renderCpList() {{
      const list = document.getElementById('cpList');
      const items = allRewards.filter(r => (r.platform || 'TW') === activeCpTab);
      if (!items.length) {{
        list.innerHTML = `<div style="font-size:11px;color:#adadb8;grid-column:span 4;">No ${{platFullName(activeCpTab)}} rewards found.</div>`;
        return;
      }}
      list.innerHTML = items.map(r => `<button class="cp-item" style="border-left:3px solid ${{safeColor(r.color)}}" onclick="triggerCP('${{escJs(r.title)}}','${{r.platform||'TW'}}')"><span class="cp-title">${{escHtml(r.title)}}</span><span class="cp-cost">${{r.cost}}</span></button>`).join('');
    }}
    async function toggleCP(forceReload=false) {{
      closePopups('cpMenu');
      const m = document.getElementById('cpMenu');
      const open = m.style.display === 'block';
      if (!forceReload) m.style.display = open ? 'none' : 'block';
      if (!open || forceReload) {{
        if (!cpLoaded || forceReload) {{
          document.getElementById('cpList').innerHTML = '<div style="font-size:11px;color:#adadb8;grid-column:span 4;">Loading...</div>';
          allRewards = await (await fetch('/rewards')).json();
          cpLoaded = true;
        }}
        renderCpTabs();
      }}
    }}
    function renderEmTabs() {{
      const sources = [];
      if (uiCfg.plats.TW) sources.push({{id:'Twitch', label:'Twitch', ico:PLATFORMS.TW, cls:''}});
      if (uiCfg.plats.KICK) sources.push({{id:'Kick', label:'Kick', ico:PLATFORMS.KICK, cls:'kick'}});
      if (uiCfg.plats.YT1 || uiCfg.plats.YT2) sources.push({{id:'YouTube', label:'YouTube', ico:PLATFORMS.YT_PLAIN, cls:'yt'}});
      sources.push({{id:'7TV', label:'7TV', ico:'', cls:''}});
      sources.push({{id:'BTTV', label:'BTTV', ico:'', cls:''}});
      sources.push({{id:'FFZ', label:'FFZ', ico:'', cls:''}});
      if (!sources.some(s => s.id === activeEmTab)) activeEmTab = sources[0].id;
      document.getElementById('emTabs').innerHTML = sources.map(s => `<button type="button" class="ptab ${{s.cls}} ${{activeEmTab===s.id?'active':''}}" onclick="selectEmTab('${{s.id}}')">${{s.ico}}${{s.label}}</button>`).join('');
      filterEmotes();
    }}
    function selectEmTab(src) {{
      activeEmTab = src;
      renderEmTabs();
    }}
    async function toggleEmotes() {{
      closePopups('emMenu');
      const m = document.getElementById('emMenu'), open = m.style.display === 'block'; m.style.display = open ? 'none' : 'block';
      if (!open) {{
        if (!emLoaded) {{
          allEmotes = await (await fetch('/emotes')).json();
          if (allEmotes.length) emLoaded = true;
        }}
        renderEmTabs();
        document.getElementById('emSearch').focus();
      }}
    }}
    async function toggleMacros() {{
      closePopups('macMenu');
      const m = document.getElementById('macMenu'), open = m.style.display === 'block'; m.style.display = open ? 'none' : 'block';
      if (!open && !macLoaded) {{
        const macros = await (await fetch('/macros')).json(), list = document.getElementById('macList');
        if (!macros.length) list.innerHTML = '<div style="font-size:11px;color:#adadb8;grid-column:span 4;">No macros configured (add in Settings -> Macros).</div>';
        else {{ macLoaded = true; list.innerHTML = macros.map(x => `<button class="cp-item" style="border-left:3px solid #9147ff" onclick="runMacro('${{escJs(x.text)}}')"><span class="cp-title">${{escHtml(x.label)}}</span><span class="cp-cost">${{escHtml(x.text)}}</span></button>`).join(''); }}
      }}
    }}
    function getActiveTargets() {{
      if (!uiCfg.showTargets) {{
        return {{tw: !!uiCfg.plats.TW, yt1: !!uiCfg.plats.YT1, yt2: !!uiCfg.plats.YT2, kick: !!uiCfg.plats.KICK}};
      }}
      return {{
        tw: !!uiCfg.plats.TW && document.getElementById('sendTW').checked,
        yt1: !!uiCfg.plats.YT1 && document.getElementById('sendYT1').checked,
        yt2: !!uiCfg.plats.YT2 && document.getElementById('sendYT2').checked,
        kick: !!uiCfg.plats.KICK && document.getElementById('sendKICK').checked
      }};
    }}
    function runMacro(txt) {{
      const tm = document.getElementById('toolsMenu'); if (tm) tm.style.display = 'none';
      const tgts = getActiveTargets();
      fetch('/send', {{method:'POST',body:JSON.stringify(Object.assign({{text:txt}}, tgts))}});
    }}
    function filterEmotes() {{
      const q = document.getElementById('emSearch').value.trim().toLowerCase();
      const body = document.getElementById('emBody');
      const byTab = allEmotes.filter(e => e.src === activeEmTab);
      const matches = (q ? byTab.filter(e => e.code.toLowerCase().includes(q) || (e.sub||'').toLowerCase().includes(q)) : byTab).slice(0, 160);
      if (!matches.length) {{ body.innerHTML = `<div style="font-size:11px;color:#adadb8;padding:6px 0;">No ${{activeEmTab}} emotes found.</div>`; return; }}
      const groups = new Map();
      for (const e of matches) {{
        const sub = e.sub || 'General';
        if (!groups.has(sub)) groups.set(sub, []);
        groups.get(sub).push(e);
      }}
      let html = '';
      for (const [sub, items] of groups.entries()) {{
        html += `<div class="em-sub-hdr">${{escHtml(sub)}} (${{items.length}})</div><div class="em-grid">` +
          items.map(e => `<button type="button" class="em-item" title="${{escHtml(e.code)}} (${{escHtml(sub)}})" onclick="insertEmote('${{escJs(e.ins||e.code)}}','${{e.src}}')">${{e.glyph ? `<span style="font-size:19px;line-height:24px;">${{e.glyph}}</span>` : `<img src="${{safeUrl(e.url)}}" loading="lazy">`}}<span class="em-code">${{escHtml(e.code)}}</span></button>`).join('') +
          `</div>`;
      }}
      body.innerHTML = html;
    }}
    function insertEmote(insCode, src) {{
      const inp = document.getElementById('replyText');
      const needsSpace = inp.value.length > 0 && !inp.value.endsWith(' ');
      inp.value += (needsSpace ? ' ' : '') + insCode + ' ';
      if (uiCfg.showTargets) {{
        if (src === 'Twitch' && uiCfg.plats.TW) {{
          ['TW','YT1','YT2','KICK'].forEach(p => {{ document.getElementById('send'+p).checked = (p === 'TW'); }});
        }} else if (src === 'Kick' && uiCfg.plats.KICK) {{
          ['TW','YT1','YT2','KICK'].forEach(p => {{ document.getElementById('send'+p).checked = (p === 'KICK'); }});
        }} else if (src === 'YouTube' && (uiCfg.plats.YT1 || uiCfg.plats.YT2)) {{
          ['TW','YT1','YT2','KICK'].forEach(p => {{ document.getElementById('send'+p).checked = ((p === 'YT1' && uiCfg.plats.YT1) || (p === 'YT2' && uiCfg.plats.YT2)); }});
        }}
      }}
      updateCharCount();
      inp.focus();
    }}
    function triggerCP(title, plat) {{ fetch('/trigger_cp', {{method:'POST',body:JSON.stringify({{title, platform: plat||'TW'}})}}); document.getElementById('cpMenu').style.display='none'; }}
    function connectYT() {{ fetch('/connect', {{method:'POST',body:JSON.stringify({{yt1:document.getElementById('inpYt1').value,yt2:document.getElementById('inpYt2').value}})}}); }}
    function disconnectYT(slot) {{
      const el = document.getElementById(slot === 'yt1' ? 'inpYt1' : 'inpYt2'); if (el) el.value = '';
      fetch('/disconnect', {{method:'POST',body:JSON.stringify({{slot}})}});
    }}
    async function swapYT() {{
      const i1 = document.getElementById('inpYt1'), i2 = document.getElementById('inpYt2');
      const tmp = i1.value; i1.value = i2.value; i2.value = tmp;
      const res = await (await fetch('/swap_yt', {{method:'POST',body:'{{}}'}})).json();
      if (res.yt1 !== undefined) i1.value = res.yt1 || i1.value;
      if (res.yt2 !== undefined) i2.value = res.yt2 || i2.value;
    }}
    async function autoFindYT() {{
      const res = await (await fetch('/autofind_yt', {{method:'POST',body:'{{}}'}})).json();
      document.getElementById('inpYt1').value = res.yt1 || '';
      document.getElementById('inpYt2').value = res.yt2 || '';
    }}
    function quickSO(login, displayUser, userId) {{
      const clean = (login || displayUser).replace(/^@/, '');
      if (!confirm(`Shoutout @${{displayUser}} on Twitch?`)) return;
      fetch('/shoutout', {{method:'POST',body:JSON.stringify({{login:clean, user:displayUser, user_id:userId}})}});
    }}
    async function modAction(btn, action, platform, msgId, userId, internalId) {{
      const data = await (await fetch('/mod', {{method:'POST',body:JSON.stringify({{action,platform:platform.toLowerCase(),msg_id:msgId,user_id:userId,internal_id:internalId}})}})).json();
      if (data.ok && ['delete','timeout','ban','automod_allow','automod_deny'].includes(action)) btn.closest('.msg').classList.add('deleted-row');
      if (data.ok && action === 'unban') btn.closest('.msg').classList.remove('deleted-row');
    }}
    function sendMsg() {{
      const inp = document.getElementById('replyText'), txt = inp.value.trim();
      if (!txt) return;
      sentHistory.unshift(txt);
      if (sentHistory.length > 30) sentHistory.pop();
      histIdx = -1;
      if (/^\/raid\s+\S+/i.test(txt)) {{ startRaidCountdown('to ' + txt.split(/\s+/)[1].replace(/^@/, '') + '!'); }}
      const tgts = getActiveTargets();
      fetch('/send', {{method:'POST',body:JSON.stringify(Object.assign({{text:txt, reply_id:replyParentId, reply_user:replyParentUser}}, tgts))}});
      inp.value = '';
      updateCharCount();
      clearReply();
      closePopups('');
    }}
    async function refreshStats() {{
      if (!document.hidden) {{
        try {{
          const s = await (await fetch('/stats')).json();
          latestStats = Object.assign({{}}, latestStats, s);
          document.getElementById('pillYT1').title = s.yt1_title ? ('YouTube (Horiz): ' + s.yt1_title) : 'YouTube (Horizontal) Status';
          document.getElementById('pillYT2').title = s.yt2_title ? ('YouTube (Vert): ' + s.yt2_title) : 'YouTube (Vertical) Status';
          document.getElementById('pillKICK').title = s.kick_title ? ('Kick: ' + s.kick_title) : 'Kick Status';
          renderStatsUI();
        }} catch (e) {{}}
      }}
      setTimeout(refreshStats, 5000);
    }}
    refreshStats();
    async function pollState() {{
      try {{
        const payload = await (await fetch(`/state?since=${{lastMsgId}}&act_since=${{lastActId}}&rev=${{lastStateRev}}`)).json();
        window._pollFails = 0;
        if (payload.boot_id) {{
          if (window._srvBoot && window._srvBoot !== payload.boot_id) {{ location.reload(); return; }}
          window._srvBoot = payload.boot_id;
        }}
        if (payload.noop) {{ setTimeout(pollState, 850); return; }}
        if (payload.rev) lastStateRev = payload.rev;
        const actFeed = document.getElementById('actFeed');
        if (payload.modes) updateModeUI(payload.modes);
        renderPinBanner(payload.pinned);
        if (actFeed) {{
          if (lastResetId !== -1 && payload.act_reset_id !== lastResetId) {{
            lastActId = 0;
            actFeed.innerHTML = '<div class="act-empty" id="actEmpty">Waiting for events...</div>';
          }}
          lastResetId = payload.act_reset_id;
          const initialActLoad = (lastActId === 0);
          const emp0 = document.getElementById('actEmpty');
          if (emp0 && payload.activities) emp0.textContent = `Loaded ${{payload.activities.length}} event(s)...`;
          for (const a of payload.activities) if (a.id > lastActId) {{
            lastActId = a.id; const e = document.getElementById('actEmpty'); if (e) e.remove();
            if (!initialActLoad && a.badge === 'OUTGOING RAID') showRaidPopup(a.detail);
            if (!initialActLoad && (a.badge === 'RAID BLOCKED' || a.badge === 'RAID OFFLINE' || a.badge === 'RAID ERROR')) {{ if (raidTickInt) {{ clearInterval(raidTickInt); raidTickInt = null; }} raidEndAt = 0; resetRaidPillIdle(); }}
            const r = document.createElement('div'); r.className = 'act-row'; r.dataset.cat = actCategory(a.badge); r.dataset.atype = actTypeKey(a.badge); r.dataset.plat = a.platform || 'TW'; r.title = `${{a.user}}: ${{a.detail}}`;
            r.innerHTML = `${{PLATFORMS[a.platform]||''}}<span class="act-badge" style="background:${{safeColor(a.color)}}">${{a.badge}}</span><strong>${{escHtml(a.user)}}</strong><span style="color:#d4d4d8;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${{escHtml(a.detail)}}</span><span class="act-time">${{a.time}}</span><button class="rep-btn" title="Replay alert & bot trigger" onclick="replayAct(${{a.id}})">↻</button>`;
            actFeed.prepend(r);
            while (actFeed.children.length > 200) actFeed.removeChild(actFeed.lastChild);
          }}
          applyActFilter();
        }}
        const delSet = new Set(payload.deleted || []);
        document.querySelectorAll('.msg[data-mid]').forEach(el => {{
          el.classList.toggle('deleted-row', delSet.has(Number(el.dataset.mid)));
        }});
        const feed = document.getElementById('feed'), atBottom = !scrollLocked && (feed.scrollHeight - feed.scrollTop <= feed.clientHeight + 50);
        let addedAny = false;
        for (const m of payload.messages) if (m.id > lastMsgId) {{
          lastMsgId = m.id;
          if (!m.is_system && uiCfg.plats[m.platform] === false) continue;
          if (m.is_alert && !m.is_automod && uiCfg.actEchoChat === false) continue;
          addedAny = true;
          if (!atBottom) unreadCount++;
          if (m.is_mention) playMentionChime();
          const div = document.createElement('div'), isHost = (m.roles||[]).includes('host');
          div.dataset.mid = m.id;
          if ((m.roles||[]).some(r => ['host','mod','vip'].includes(r))) div.dataset.staff = '1';
          if (!msgMatchesChatFilter(div)) div.style.display = 'none';
          div.title = 'Double-click to copy message';
          div.ondblclick = () => {{ navigator.clipboard.writeText(m.text || '').catch(() => {{}}); }};
          if (!m.is_alert && !m.is_system) {{
            trackChatter(m.login || m.user, m.platform);
            sessionMsgs.push({{login: m.login || m.user, user: m.user, text: m.text, ts: m.ts || '', date: m.date || ''}});
            if (sessionMsgs.length > 200) sessionMsgs.shift();
          }}
          const rowHighlight = m.is_raider ? ' raider-row' : (m.is_first ? ' first-row' : (m.is_mention ? ' mention-row' : (m.is_bot ? ' bot-row' : '')));
          div.className = (m.is_automod ? 'msg alert-card automod-row' : (m.is_alert ? 'msg alert-card' : 'msg')) + rowHighlight + (delSet.has(m.id) ? ' deleted-row' : '');
          if (m.is_alert && m.alert_bg) {{ div.style.background = m.alert_bg + '33'; div.style.borderLeftColor = m.alert_bg; }}
          if (m.is_alert && !m.is_automod) div.dataset.expires = String(Date.now() + 30000);
          else if (m.is_bot) div.dataset.expires = String(Date.now() + BOT_FADE_MS);
          const safeUser = escJs(m.user);
          const safeMid = escJs(m.msg_id);
          const safeUid = escJs(m.user_id);
          const pinBtn = (!m.is_alert && !m.is_system && uiCfg.showPin) ? `<button class="mbtn pin" title="Pin message" onclick="event.stopPropagation();pinMsg(${{m.id}})">📌</button>` : '';
          const repBtn = (!m.is_alert && !m.is_system) ? `<button class="mbtn rep" title="Reply to @${{escHtml(m.user)}}" onclick="event.stopPropagation();replyToUser('${{safeUser}}','${{m.platform}}','${{safeMid}}')">@</button>` : '';
          let mod = '';
          if (m.is_automod) mod = `<span class="mod-btns"><button class="mbtn app" onclick="event.stopPropagation();modAction(this,'automod_allow','TW','${{safeMid}}','${{safeUid}}',${{m.id}})">Approve</button><button class="mbtn ban" onclick="event.stopPropagation();modAction(this,'automod_deny','TW','${{safeMid}}','${{safeUid}}',${{m.id}})">Deny</button></span>`;
          else if (m.user_id && !isHost) mod = `<span class="mod-btns">${{pinBtn}}${{repBtn}}<button class="mbtn del" onclick="event.stopPropagation();modAction(this,'delete','${{m.platform}}','${{safeMid}}','${{safeUid}}',${{m.id}})">Del</button><button class="mbtn to" onclick="event.stopPropagation();modAction(this,'timeout','${{m.platform}}','${{safeMid}}','${{safeUid}}',${{m.id}})">TO</button><button class="mbtn ban" onclick="event.stopPropagation();modAction(this,'ban','${{m.platform}}','${{safeMid}}','${{safeUid}}',${{m.id}})">${{m.platform==='TW'||m.platform==='KICK'?'Ban':'Hide'}}</button><button class="mbtn undo" title="Unban / Untimeout" onclick="event.stopPropagation();modAction(this,'unban','${{m.platform}}','${{safeMid}}','${{safeUid}}',${{m.id}})">Undo</button></span>`;
          else if (!m.is_alert && !m.is_system) mod = `<span class="mod-btns">${{pinBtn}}${{repBtn}}<button class="mbtn del" onclick="event.stopPropagation();modAction(this,'delete','${{m.platform}}','${{safeMid}}','${{safeUid}}',${{m.id}})">Del</button></span>`;
          const qolPill = (m.is_raider ? '<span class="qol-pill qol-raid">RAIDER</span>' : '') + (m.is_first ? '<span class="qol-pill qol-new">NEW</span>' : '');
          const repCtx = m.reply_user ? `<div class="reply-ctx">↪ Replying to @${{escHtml(m.reply_user)}}: ${{escHtml(m.reply_text)}}</div>` : '';
          const canCard = !m.is_alert && !m.is_system && !isHost;
          const safeLogin = escJs(m.login || m.user);
          const userSpan = canCard
            ? `<span class="user clickable" title="Click for user card & mod actions" style="color:${{safeColor(m.name_color)}}" onclick="event.stopPropagation();openUserCard('${{m.platform}}','${{safeLogin}}','${{safeUser}}','${{safeUid}}','${{safeMid}}')">${{escHtml(m.user)}}:</span>`
            : `<span class="user" style="color:${{safeColor(m.name_color)}}">${{escHtml(m.user)}}:</span>`;
          const tsSpan = (!m.is_alert && !m.is_system && m.ts) ? `<span class="msg-ts">${{escHtml(m.ts)}}</span>` : '';
          div.innerHTML = `${{repCtx}}${{tsSpan}}${{badgePrefix(m)}}${{qolPill}}${{userSpan}}<span class="msg-body">${{renderRich(m)}}</span>${{mod}}`;
          feed.appendChild(div);
          while (feed.children.length > 150) feed.removeChild(feed.firstChild);
        }}
        if (atBottom && addedAny) jumpBottom(); else checkScroll();
      }} catch (e) {{
        const empE = document.getElementById('actEmpty'); if (empE) empE.textContent = 'Poll Error: ' + e;
        fetch('/log_error', {{method:'POST', body:JSON.stringify({{src:'UI_POLL', msg:String(e)}})}}).catch(()=>{{}});
        window._pollFails = (window._pollFails || 0) + 1;
        if (window._pollFails >= 4) {{ try {{ window.close(); }} catch (err) {{}} }}
      }}
      setTimeout(pollState, 850);
    }}
    function setActFeedHeight(px, saveRemote=true) {{
      const feed = document.getElementById('actFeed'); if (!feed) return;
      const nh = Math.round(Math.max(42, Math.min(window.innerHeight * 0.85, px)));
      feed.style.height = nh + 'px';
      feed.style.flexBasis = nh + 'px';
      uiCfg.actFeedH = nh;
      try {{ localStorage.setItem('obsActFeedH', String(nh)); }} catch(e){{}}
      if (saveRemote) persistUiCfg();
    }}
    function stepActH(delta) {{
      const feed = document.getElementById('actFeed'); if (!feed) return;
      setActFeedHeight(feed.offsetHeight + delta, true);
    }}
    (function initActResize() {{
      const bar = document.getElementById('actResizeBar'), feed = document.getElementById('actFeed'), sec = document.getElementById('actSection');
      if (!bar || !feed || !sec) return;
      const savedH = Number(uiCfg.actFeedH || localStorage.getItem('obsActFeedH') || 0);
      if (savedH >= 42 && savedH <= window.innerHeight * 0.85) setActFeedHeight(savedH, false);
      let dragging = false, startY = 0, startH = 0, isBottom = false;
      bar.addEventListener('mousedown', e => {{
        dragging = true; startY = e.clientY; startH = feed.offsetHeight;
        const mainEl = document.getElementById('mainArea');
        isBottom = !!(mainEl && (sec.compareDocumentPosition(mainEl) & Node.DOCUMENT_POSITION_FOLLOWING));
        document.body.style.cursor = 'ns-resize';
        e.preventDefault(); e.stopPropagation();
      }});
      document.addEventListener('mousemove', e => {{
        if (!dragging) return;
        const dy = isBottom ? (startY - e.clientY) : (e.clientY - startY);
        setActFeedHeight(startH + dy, false);
      }});
      document.addEventListener('mouseup', () => {{
        if (!dragging) return;
        dragging = false;
        document.body.style.cursor = '';
        setActFeedHeight(feed.offsetHeight, true);
      }});
    }})();
    pollState();
  </script>
<script>
(function setupCleanSectionMoverAndResize() {{
  const SEC_META = [
    ['topBar', 'Top Bar'],
    ['statusBar', 'Status Bar'],
    ['actSection', 'Activity Feed'],
    ['pinBanner', 'Pinned Banner'],
    ['mainArea', 'Chat & Viewers'],
    ['replyBox', 'Input Box']
  ];

  function moveWholeSection(secId, dir) {{
    const validIds = new Set(SEC_META.map(x => x[0]));
    const order = Array.from(document.body.children).filter(el => validIds.has(el.id) && getComputedStyle(el).display !== 'none');
    const el = document.getElementById(secId);
    const i = order.indexOf(el);
    const j = i + dir;
    if (i < 0 || j < 0 || j >= order.length) return;
    if (dir < 0) document.body.insertBefore(el, order[j]);
    else document.body.insertBefore(el, order[j].nextSibling);

    const newOrd = Array.from(document.body.children).filter(c => validIds.has(c.id)).map(c => c.id);
    if (typeof uiCfg === 'object') {{
      uiCfg.customOrders = uiCfg.customOrders || {{}};
      uiCfg.customOrders.panelZone = newOrd;
      uiCfg.panelOrder = newOrd;
      uiCfg.actPos = newOrd.indexOf('actSection') > newOrd.indexOf('mainArea') ? 'bottom' : 'top';
      uiCfg.pinPos = newOrd.indexOf('pinBanner') > newOrd.indexOf('mainArea') ? 'bottom' : 'top';
      if (typeof persistUiCfg === 'function') persistUiCfg();
    }}
    placeActResizeBar();
  }}

  function ensureSectionMoveBars() {{
    SEC_META.forEach(([id, label]) => {{
      const el = document.getElementById(id);
      if (!el || el.querySelector('.sec-move-bar')) return;
      const bar = document.createElement('div');
      bar.className = 'sec-move-bar';
      const txt = document.createElement('span');
      txt.textContent = label;
      const up = document.createElement('button');
      up.type = 'button'; up.className = 'sec-move-btn'; up.textContent = '\u25b2'; up.title = 'Move Section Up';
      up.onclick = e => {{ e.preventDefault(); e.stopPropagation(); moveWholeSection(id, -1); }};
      const dn = document.createElement('button');
      dn.type = 'button'; dn.className = 'sec-move-btn'; dn.textContent = '\u25bc'; dn.title = 'Move Section Down';
      dn.onclick = e => {{ e.preventDefault(); e.stopPropagation(); moveWholeSection(id, 1); }};
      bar.appendChild(txt);
      bar.appendChild(up);
      bar.appendChild(dn);
      el.appendChild(bar);
    }});
  }}

  function placeActResizeBar() {{
    const bar = document.getElementById('actResizeBar');
    const sec = document.getElementById('actSection');
    const main = document.getElementById('mainArea');
    if (!bar || !sec || !main) return;
    const isBelow = !!(main.compareDocumentPosition(sec) & Node.DOCUMENT_POSITION_FOLLOWING);
    if (isBelow) sec.insertBefore(bar, sec.firstChild);
    else sec.appendChild(bar);
  }}

  function bindCleanActResize() {{
    const bar = document.getElementById('actResizeBar');
    const feed = document.getElementById('actFeed');
    const sec = document.getElementById('actSection');
    const main = document.getElementById('mainArea');
    if (!bar || !feed || !sec || bar.dataset.cleanResize) return;
    bar.dataset.cleanResize = '1';
    placeActResizeBar();

    let active = false, startY = 0, startH = 0, isBelow = false;
    bar.onmousedown = function(e) {{
      active = true;
      startY = e.clientY;
      startH = feed.getBoundingClientRect().height;
      isBelow = !!(main && (main.compareDocumentPosition(sec) & Node.DOCUMENT_POSITION_FOLLOWING));
      document.body.style.cursor = 'ns-resize';
      e.preventDefault();
      e.stopPropagation();
    }};
    window.addEventListener('mousemove', function(e) {{
      if (!active) return;
      const dy = isBelow ? (startY - e.clientY) : (e.clientY - startY);
      const nh = Math.round(Math.max(42, Math.min(window.innerHeight * 0.85, startH + dy)));
      feed.style.setProperty('height', nh + 'px', 'important');
      feed.style.setProperty('flex', 'none', 'important');
    }});
    window.addEventListener('mouseup', function() {{
      if (!active) return;
      active = false;
      document.body.style.cursor = '';
      const finalH = Math.round(feed.getBoundingClientRect().height);
      if (typeof uiCfg === 'object') {{
        uiCfg.actFeedH = finalH;
        try {{ localStorage.setItem('obsActFeedH', String(finalH)); }} catch(err){{}}
        if (typeof persistUiCfg === 'function') persistUiCfg();
      }}
    }});
  }}

  ensureSectionMoveBars();
  bindCleanActResize();
  setInterval(() => {{ ensureSectionMoveBars(); bindCleanActResize(); }}, 1000);
}})();
</script>

</body></html>"""
OVERLAY_VERT_PAGE = rf"""<!DOCTYPE html><html><head>{SHARED_ASSETS}<style>
  html, body {{ margin:0; padding:0; background:transparent!important; overflow:hidden; font-family:sans-serif; font-size:15px; width:100%; height:100vh; }}
  #feed {{ position:fixed; bottom:0; left:0; right:0; display:flex; flex-direction:column; gap:4px; padding:6px 8px; width:100%; box-sizing:border-box; }}
  .msg {{ background:rgba(18,18,22,0.78); padding:4px 8px; border-radius:5px; line-height:1.35; word-wrap:break-word; color:#fff; text-shadow:1px 1px 2px rgba(0,0,0,0.9); text-align:left; transition:opacity 0.6s ease; }}
  .msg.first-msg {{ border-left:3px solid #14b8a6; }}
  .msg.raider-msg {{ border-left:3px solid #10b981; }}
</style></head><body><div id="feed"></div><canvas id="keepAlive" width="1" height="1" style="position:fixed;top:0;left:0;opacity:0.01;pointer-events:none;"></canvas><script>
  const QS = new URLSearchParams(location.search);
  const CUSTOM_FONT = Number(QS.get('font') || 0);
  const FADE_SEC = Number(QS.get('fade') || 0);
  const HIDE_PLATS = new Set((QS.get('hide') || '').toUpperCase().split(',').filter(Boolean));
  if (CUSTOM_FONT > 0) document.body.style.fontSize = CUSTOM_FONT + 'px';
  let lastMsgId = 0, lastRev = 0, lastBoot = 0, busy = false, lastPoll = 0;
  const ctx = document.getElementById('keepAlive').getContext('2d');
  let frameTick = 0;
  function keepAwake() {{
    frameTick = (frameTick + 1) & 1;
    ctx.clearRect(0, 0, 1, 1);
    if (frameTick) ctx.fillRect(0, 0, 1, 1);
    if (!busy && (Date.now() - lastPoll >= 400)) pollVert();
    requestAnimationFrame(keepAwake);
  }}
  if (FADE_SEC > 0) {{
    setInterval(() => {{
      const now = Date.now();
      document.querySelectorAll('#feed .msg[data-exp]').forEach(el => {{
        if (now >= Number(el.dataset.exp)) {{
          el.removeAttribute('data-exp');
          el.style.opacity = '0';
          setTimeout(() => {{ if (el.isConnected) el.remove(); }}, 650);
        }}
      }});
    }}, 1000);
  }}
  async function pollVert() {{
    if (busy) return;
    busy = true;
    lastPoll = Date.now();
    try {{
      const payload = await (await fetch(`/state?since=${{lastMsgId}}&act_since=900000000000000&rev=${{lastRev}}&_=${{Date.now()}}`)).json();
      if (payload.boot_id) {{
        if (lastBoot && lastBoot !== payload.boot_id) {{ lastMsgId = 0; lastRev = 0; }}
        lastBoot = payload.boot_id;
      }}
      if (!payload.noop) {{
        if (payload.rev) lastRev = payload.rev;
        const feed = document.getElementById('feed'), delSet = new Set(payload.deleted || []);
        document.querySelectorAll('.msg[data-mid]').forEach(el => {{ if (delSet.has(Number(el.dataset.mid))) el.remove(); }});
        for (const m of payload.messages) if (m.id > lastMsgId) {{
          lastMsgId = m.id;
          if (m.is_alert || m.is_automod || m.is_system || m.is_bot || delSet.has(m.id) || HIDE_PLATS.has(m.platform)) continue;
          const div = document.createElement('div');
          div.className = 'msg' + (m.is_raider ? ' raider-msg' : (m.is_first ? ' first-msg' : ''));
          div.dataset.mid = m.id;
          if (FADE_SEC > 0) div.dataset.exp = String(Date.now() + FADE_SEC * 1000);
          div.innerHTML = `${{badgePrefix(m)}}<span class="user" style="color:${{safeColor(m.name_color)}}">${{escHtml(m.user)}}:</span><span>${{renderRich(m)}}</span>`;
          feed.appendChild(div);
          while (feed.children.length > 30) feed.removeChild(feed.firstChild);
        }}
      }}
    }} catch (e) {{}}
    busy = false;
  }}
  pollVert();
  requestAnimationFrame(keepAwake);
</script></body></html>"""

OVERLAY_HORIZ_PAGE = rf"""<!DOCTYPE html><html><head>{SHARED_ASSETS}<style>
  html, body {{ margin:0; padding:0; background:transparent!important; overflow:hidden; font-family:sans-serif; font-size:18px; width:100%; height:100vh; }}
  #bar {{ position:fixed; top:0; left:0; width:100%; height:26px; padding:1px 0; box-sizing:border-box; background:rgba(0,0,0,0.92); overflow:hidden; opacity:0; transition:opacity 0.6s ease; }}
  #track {{ position:absolute; top:1px; left:0; display:flex; flex-direction:row; align-items:center; height:24px; line-height:24px; width:max-content; white-space:nowrap; will-change:transform; }}
  .hmsg {{ display:inline-flex; align-items:center; color:#fff; margin-right:20px; text-shadow:1px 1px 2px rgba(0,0,0,0.95); }} .sep {{ color:#52525b; margin-right:20px; font-weight:bold; }}
</style></head><body><div id="bar"><div id="track"></div></div><script>
  const QS = new URLSearchParams(location.search);
  const CUSTOM_FONT = Number(QS.get('font') || 0);
  const SPEED = Number(QS.get('speed') || 55);
  const IDLE_HIDE_MS = Number(QS.get('idle') || 150) * 1000;
  const HIDE_PLATS = new Set((QS.get('hide') || '').toUpperCase().split(',').filter(Boolean));
  if (CUSTOM_FONT > 0) document.body.style.fontSize = CUSTOM_FONT + 'px';
  let lastMsgId = 0, lastRev = 0, lastBoot = 0, recentMsgs = [], posX = null, lastTime = null, lastChatActivity = 0;
  function renderItem(m) {{ return `<span class="hmsg">${{badgePrefix(m)}}<span class="user" style="color:${{safeColor(m.name_color)}}">${{escHtml(m.user)}}:</span><span>${{renderRich(m)}}</span></span><span class="sep">&bull;</span>`; }}
  function rebuild(resetToStart) {{
    const bar = document.getElementById('bar'), track = document.getElementById('track');
    if (!recentMsgs.length) {{ track.innerHTML = ''; posX = null; bar.style.opacity = '0'; return; }}
    track.innerHTML = recentMsgs.map(renderItem).join('');
    if (resetToStart || posX === null) {{
      posX = bar.offsetWidth;
      track.style.transform = `translate3d(${{posX}}px, 0, 0)`;
    }}
  }}
  function animate(ts) {{
    const bar = document.getElementById('bar');
    if (recentMsgs.length && (Date.now() - lastChatActivity < IDLE_HIDE_MS)) {{
      bar.style.opacity = '1';
      if (lastTime !== null) {{
        const dt = Math.min((ts - lastTime) / 1000, 0.05);
        const track = document.getElementById('track'), totalW = track.offsetWidth, barW = bar.offsetWidth;
        if (totalW > 0 && barW > 0) {{
          posX -= SPEED * dt;
          if (posX <= -totalW) posX = barW;
          track.style.transform = `translate3d(${{posX}}px, 0, 0)`;
        }}
      }}
    }} else {{
      bar.style.opacity = '0';
    }}
    lastTime = ts;
    requestAnimationFrame(animate);
  }}
  requestAnimationFrame(animate);
  async function pollHoriz() {{
    try {{
      const payload = await (await fetch(`/state?since=${{lastMsgId}}&act_since=900000000000000&rev=${{lastRev}}`, {{cache:'no-store'}})).json();
      if (payload.boot_id) {{
        if (lastBoot && lastBoot !== payload.boot_id) {{ lastMsgId = 0; lastRev = 0; }}
        lastBoot = payload.boot_id;
      }}
      if (payload.noop) {{ setTimeout(pollHoriz, 450); return; }}
      if (payload.rev) lastRev = payload.rev;
      const delSet = new Set(payload.deleted || []);
      const beforeLen = recentMsgs.length;
      recentMsgs = recentMsgs.filter(m => !delSet.has(m.id));
      let changed = recentMsgs.length !== beforeLen;
      const wasEmpty = recentMsgs.length === 0;
      for (const m of payload.messages) if (m.id > lastMsgId) {{
        lastMsgId = m.id;
        if (m.is_alert || m.is_automod || m.is_system || m.is_bot || delSet.has(m.id) || HIDE_PLATS.has(m.platform)) continue;
        recentMsgs.push(m);
        if (recentMsgs.length > 10) recentMsgs.shift();
        lastChatActivity = Date.now();
        changed = true;
      }}
      if (changed) rebuild(wasEmpty);
    }} catch (e) {{}}
    setTimeout(pollHoriz, 450);
  }}
  pollHoriz();
</script></body></html>"""

ACT_ONLY_PAGE = rf"""<!DOCTYPE html><html><head>{SHARED_ASSETS}<style>
  body {{ margin:0; background:#131317; color:#efeff1; font-family:sans-serif; font-size:13px; display:flex; flex-direction:column; height:100vh; }}
  .act-hdr {{ background:#0e0e10; border-bottom:1px solid #2c2c34; padding:6px 10px; font-size:11px; font-weight:bold; color:#adadb8; display:flex; justify-content:space-between; align-items:center; }}
  .act-hdr select {{ background:#1f1f23; color:#efeff1; border:1px solid #3f3f46; font-size:10px; padding:1px 4px; border-radius:2px; }}
  .act-clr {{ cursor:pointer; color:#71717a; }} .act-clr:hover {{ color:#f87171; }}
  .act-gear {{ cursor:pointer; color:#e4e4e7; background:#27272a; border:1px solid #3f3f46; border-radius:3px; padding:1px 5px; font-size:10px; }} .act-gear:hover {{ background:#9147ff; color:#fff; }}
  #actCfgPop {{ display:none; position:fixed; top:28px; right:8px; width:min(290px, calc(100vw - 16px)); background:#18181b; border:1px solid #9147ff; border-radius:5px; padding:8px; z-index:30; box-shadow:0 6px 16px rgba(0,0,0,0.85); font-size:11px; }}
  .acfg-title {{ font-size:9.5px; font-weight:bold; color:#bf94ff; text-transform:uppercase; letter-spacing:0.4px; margin:5px 0 3px; display:block; }}
  .acfg-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:3px 6px; }}
  .acfg-chk {{ display:flex; align-items:center; gap:4px; cursor:pointer; color:#e4e4e7; font-size:10.5px; }}
  .acfg-chk input {{ margin:0; accent-color:#9147ff; }}
  #actFeed {{ flex:1; overflow-y:auto; display:flex; flex-direction:column; }}
  .act-empty {{ padding:16px; text-align:center; font-size:11px; color:#71717a; }}
  .act-row {{ padding:6px 10px; font-size:12px; border-bottom:1px solid #1f1f25; display:flex; align-items:center; gap:6px; }}
  .act-badge {{ font-size:9px; font-weight:bold; padding:2px 5px; border-radius:2px; color:#fff; white-space:nowrap; }}
  .act-time {{ font-size:10px; color:#71717a; margin-left:auto; white-space:nowrap; }}
  .rep-btn {{ font-size:10px; padding:1px 5px; background:#27272a; color:#a1a1aa; border:none; border-radius:2px; cursor:pointer; }}
  .rep-btn:hover {{ background:#9147ff; color:#fff; }}
</style></head><body>
  <div class="act-hdr"><span>ACTIVITY FEED</span><div style="display:flex;align-items:center;gap:8px;"><select id="actFilter" onchange="applyActFilter()"><option value="all">All</option><option value="gifts">Super Chats/Gifts/Kicks</option><option value="cp">Channel Points</option><option value="subs">Subs/Members</option><option value="social">Follows/Raids/SO</option><option value="other">Bot / System</option></select><span class="act-clr" onclick="clearAct()">Clear</span><span class="act-gear" title="Customize Activity Feed" onclick="toggleActCfg()">⚙</span></div></div>
  <div id="actCfgPop">
    <div style="display:flex;justify-content:space-between;align-items:center;font-weight:bold;color:#fff;margin-bottom:4px;"><span>Activity Settings</span><span style="cursor:pointer;" onclick="toggleActCfg()">✕</span></div>
    <span class="acfg-title">Platforms</span>
    <div class="acfg-grid">
      <label class="acfg-chk"><input type="checkbox" id="apTW" checked onchange="saveActCfg()"> Twitch</label>
      <label class="acfg-chk"><input type="checkbox" id="apYT1" checked onchange="saveActCfg()"> YT (Horiz)</label>
      <label class="acfg-chk"><input type="checkbox" id="apYT2" checked onchange="saveActCfg()"> YT (Vert)</label>
      <label class="acfg-chk"><input type="checkbox" id="apKICK" checked onchange="saveActCfg()"> Kick</label>
    </div>
    <span class="acfg-title">Event Types</span>
    <div class="acfg-grid">
      <label class="acfg-chk"><input type="checkbox" id="aeFollow" checked onchange="saveActCfg()"> Follows</label>
      <label class="acfg-chk"><input type="checkbox" id="aeSub" checked onchange="saveActCfg()"> Subs / Members</label>
      <label class="acfg-chk"><input type="checkbox" id="aeGiftSub" checked onchange="saveActCfg()"> Gift Subs</label>
      <label class="acfg-chk"><input type="checkbox" id="aeMoney" checked onchange="saveActCfg()"> Bits / SC / Kicks</label>
      <label class="acfg-chk"><input type="checkbox" id="aeCP" checked onchange="saveActCfg()"> Channel Points</label>
      <label class="acfg-chk"><input type="checkbox" id="aeRaid" checked onchange="saveActCfg()"> Raids</label>
      <label class="acfg-chk"><input type="checkbox" id="aeSO" checked onchange="saveActCfg()"> Shoutouts (!so)</label>
      <label class="acfg-chk"><input type="checkbox" id="aeHype" checked onchange="saveActCfg()"> Hype / Streaks</label>
      <label class="acfg-chk" style="grid-column:span 2;"><input type="checkbox" id="aeSys" checked onchange="saveActCfg()"> Bot / System</label>
    </div>
    <span class="acfg-title">Display Options</span>
    <div class="acfg-grid">
      <label class="acfg-chk"><input type="checkbox" id="adPlat" checked onchange="saveActCfg()"> Platform Icons</label>
      <label class="acfg-chk"><input type="checkbox" id="adTime" checked onchange="saveActCfg()"> Timestamps</label>
      <label class="acfg-chk"><input type="checkbox" id="adRep" checked onchange="saveActCfg()"> Replay (↻)</label>
      <label class="acfg-chk"><input type="checkbox" id="adCompact" onchange="saveActCfg()"> Compact Rows</label>
    </div>
  </div>
  <div id="actFeed"><div class="act-empty" id="actEmpty">Waiting for events...</div></div>
  <script>
    let lastActId = 0, lastRev = 0, lastResetId = -1;
    const DEF_ACT = {{plats:{{TW:true,YT1:true,YT2:true,KICK:true}}, types:{{follow:true,sub:true,giftsub:true,money:true,cp:true,raid:true,so:true,hype:true,sys:true}}, showPlat:true, showTime:true, showRep:true, compact:false}};
    let aCfg = JSON.parse(JSON.stringify(DEF_ACT));
    try {{ const s = JSON.parse(localStorage.getItem('obsActOnlyCfg')||'null'); if(s){{ aCfg=Object.assign({{}},DEF_ACT,s); aCfg.plats=Object.assign({{}},DEF_ACT.plats,s.plats||{{}}); aCfg.types=Object.assign({{}},DEF_ACT.types,s.types||{{}}); }} }} catch(e){{}}
    function toggleActCfg() {{
      const p = document.getElementById('actCfgPop'), open = p.style.display === 'block';
      if (!open) {{
        ['TW','YT1','YT2','KICK'].forEach(k => document.getElementById('ap'+k).checked = aCfg.plats[k] !== false);
        ['follow','sub','giftsub','money','cp','raid','so','hype','sys'].forEach(k => {{ const el = document.getElementById('ae'+k.charAt(0).toUpperCase()+k.slice(1)); if(el) el.checked = aCfg.types[k] !== false; }});
        document.getElementById('adPlat').checked = aCfg.showPlat !== false;
        document.getElementById('adTime').checked = aCfg.showTime !== false;
        document.getElementById('adRep').checked = aCfg.showRep !== false;
        document.getElementById('adCompact').checked = !!aCfg.compact;
      }}
      p.style.display = open ? 'none' : 'block';
    }}
    function saveActCfg() {{
      ['TW','YT1','YT2','KICK'].forEach(k => aCfg.plats[k] = document.getElementById('ap'+k).checked);
      ['follow','sub','giftsub','money','cp','raid','so','hype','sys'].forEach(k => {{ const el = document.getElementById('ae'+k.charAt(0).toUpperCase()+k.slice(1)); if(el) aCfg.types[k] = el.checked; }});
      aCfg.showPlat = document.getElementById('adPlat').checked;
      aCfg.showTime = document.getElementById('adTime').checked;
      aCfg.showRep = document.getElementById('adRep').checked;
      aCfg.compact = document.getElementById('adCompact').checked;
      try {{ localStorage.setItem('obsActOnlyCfg', JSON.stringify(aCfg)); }} catch(e){{}}
      applyActFilter();
    }}
    function applyActFilter() {{
      const sel = document.getElementById('actFilter'); if (!sel) return;
      const val = sel.value;
      document.querySelectorAll('#actFeed .act-row').forEach(r => {{
        const pOk = aCfg.plats[r.dataset.plat] !== false;
        const cOk = (val === 'all' || r.dataset.cat === val);
        const tOk = aCfg.types[r.dataset.atype] !== false;
        r.style.display = (pOk && cOk && tOk) ? 'flex' : 'none';
        r.style.padding = aCfg.compact ? '3px 8px' : '6px 10px';
        const pl = r.querySelector('.act-plat'); if (pl) pl.style.display = aCfg.showPlat ? '' : 'none';
        const tm = r.querySelector('.act-time'); if (tm) tm.style.display = aCfg.showTime ? '' : 'none';
        const rp = r.querySelector('.rep-btn'); if (rp) rp.style.display = aCfg.showRep ? '' : 'none';
      }});
    }}
    function replayAct(id) {{ fetch('/replay_activity', {{method:'POST', body:JSON.stringify({{id}})}}); }}
    async function clearAct() {{ if (!confirm('Clear saved activity history?')) return; await fetch('/clear_activity', {{method:'POST',body:'{{}}'}}); lastActId = 0; document.getElementById('actFeed').innerHTML = '<div class="act-empty" id="actEmpty">Waiting for events...</div>'; }}
    async function pollAct() {{
      try {{
        const payload = await (await fetch(`/state?since=900000000000000&act_since=${{lastActId}}&rev=${{lastRev}}`)).json();
        if (payload.noop) {{ setTimeout(pollAct, 850); return; }}
        if (payload.rev) lastRev = payload.rev;
        const actFeed = document.getElementById('actFeed');
        if (lastResetId !== -1 && payload.act_reset_id !== lastResetId) {{
          lastActId = 0;
          actFeed.innerHTML = '<div class="act-empty" id="actEmpty">Waiting for events...</div>';
        }}
        lastResetId = payload.act_reset_id;
        for (const a of payload.activities) if (a.id > lastActId) {{
          lastActId = a.id; const e = document.getElementById('actEmpty'); if (e) e.remove();
          const r = document.createElement('div'); r.className = 'act-row'; r.dataset.cat = actCategory(a.badge); r.dataset.atype = actTypeKey(a.badge); r.dataset.plat = a.platform || 'TW'; r.title = `${{a.user}}: ${{a.detail}}`;
          r.innerHTML = `<span class="act-plat">${{PLATFORMS[a.platform]||''}}</span><span class="act-badge" style="background:${{safeColor(a.color)}}">${{a.badge}}</span><strong>${{escHtml(a.user)}}</strong><span style="color:#d4d4d8;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${{escHtml(a.detail)}}</span><span class="act-time">${{a.time}}</span><button class="rep-btn" title="Replay alert & bot trigger" onclick="replayAct(${{a.id}})">↻</button>`;
          actFeed.prepend(r);
          while (actFeed.children.length > 200) actFeed.removeChild(actFeed.lastChild);
        }}
        applyActFilter();
      }} catch (e) {{}}
      setTimeout(pollAct, 850);
    }}
    pollAct();
  </script></body></html>"""

COMBO_DOCK_PAGE = build_dock_page(True)
CHAT_ONLY_DOCK_PAGE = build_dock_page(False)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()
    def _valid_local_host(self):
        h = self.headers.get("Host", "")
        return not h or bool(re.match(r"^(localhost|127\.0\.0\.1)(:\d+)?$", h, re.I))
    def do_GET(self):
        if not self._valid_local_host():
            self.send_response(403); self.end_headers(); return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        routes = {"/": COMBO_DOCK_PAGE, "/chat": CHAT_ONLY_DOCK_PAGE, "/activity": ACT_ONLY_PAGE, "/overlay": OVERLAY_VERT_PAGE, "/overlay_h": OVERLAY_HORIZ_PAGE}
        if path in routes:
            self.send_response(200); self.send_header("Content-type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(routes[path].encode("utf-8"))
        elif path == "/favicon.ico":
            svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="30" fill="#18181b" stroke="#f4f4f5" stroke-width="3.5"/><circle cx="32" cy="32" r="24" fill="none" stroke="#f4f4f5" stroke-width="2.5"/><path fill="#ffffff" d="M32 10a11 11 0 0 0-8.6 17.8 11 11 0 0 1 11.4-4.6A11 11 0 0 0 32 10zm-18.8 25.5a11 11 0 0 0 19.7 5.2 11 11 0 0 1-9.7-7.6 11 11 0 0 0-10 2.4zm37.6 0a11 11 0 0 0-10-2.4 11 11 0 0 1-9.7 7.6 11 11 0 0 0 19.7-5.2z"/><circle cx="32" cy="32" r="4.5" fill="#ffffff"/></svg>'
            self.send_response(200); self.send_header("Content-type", "image/svg+xml"); self.end_headers()
            self.wfile.write(svg.encode("utf-8"))
        elif path == "/kick_auth":
            auth_url = build_kick_auth_url()
            if not auth_url:
                self.send_response(400); self.send_header("Content-type", "text/html; charset=utf-8"); self.end_headers()
                self.wfile.write(b"<h3>Set Kick Client ID and Client Secret in Settings -> Connections first.</h3>")
            else:
                self.send_response(302); self.send_header("Location", auth_url); self.end_headers()
        elif path == "/kick_callback":
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("error"):
                ok_auth, status_msg = False, f"Kick OAuth Error ({qs.get('error', [''])[0]}): {qs.get('error_description', [''])[0]}"
            else:
                ok_auth, status_msg = exchange_kick_code(qs.get("code", [""])[0], qs.get("state", [""])[0])
            self.send_response(200 if ok_auth else 400); self.send_header("Content-type", "text/html; charset=utf-8"); self.end_headers()
            html_out = f"<html><body style='background:#18181b;color:#efeff1;font-family:sans-serif;padding:24px;'><h2>{'✅ ' if ok_auth else '❌ '}{status_msg}</h2><p>You can close this tab and return to OBS.</p></body></html>"
            self.wfile.write(html_out.encode("utf-8"))
        elif path == "/ui_cfg":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(runtime_cfg.get("ui_cfg") or {}).encode("utf-8"))
        elif path == "/error_log":
            txt = ""
            if os.path.exists(ERROR_LOG_FILE):
                try:
                    with open(ERROR_LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
                        txt = f.read()[-16000:]
                except Exception:
                    txt = ""
            self.send_response(200); self.send_header("Content-type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write((txt or "No errors logged yet.").encode("utf-8"))
        elif path == "/updates":
            qs = urllib.parse.parse_qs(parsed.query)
            force = qs.get("force", ["0"])[0] == "1"
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(check_for_updates(force=force)).encode("utf-8"))
        elif path == "/check_raid_target":
            qs = urllib.parse.parse_qs(parsed.query)
            raw_q = re.sub(r"[^a-zA-Z0-9_]", "", qs.get("login", [""])[0]).lower()
            out_info = {"found": False, "live": False, "login": raw_q}
            if raw_q and tw_auth.get("user_id"):
                u = lookup_twitch_user(raw_q)
                if u:
                    out_info["found"] = True
                    out_info["display_name"] = u.get("display_name", raw_q)
                    st_res = twitch_helix("GET", "streams", {"user_id": u["id"]}, return_json=True, silent=True)
                    st_list = (st_res or {}).get("data") or []
                    if st_list:
                        st = st_list[0]
                        out_info["live"] = True
                        out_info["game"] = st.get("game_name") or "Just Chatting"
                        out_info["viewers"] = int(st.get("viewer_count") or 0)
                        out_info["title"] = str(st.get("title") or "")[:90]
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(out_info).encode("utf-8"))
        elif path == "/poll_pred":
            bid = tw_auth.get("user_id")
            poll_obj, pred_obj = None, None
            if bid:
                p_res = twitch_helix("GET", "polls", {"broadcaster_id": bid, "first": 1}, return_json=True, silent=True)
                p_list = (p_res or {}).get("data") or []
                if p_list and p_list[0].get("status") == "ACTIVE":
                    poll_obj = p_list[0]
                pr_res = twitch_helix("GET", "predictions", {"broadcaster_id": bid, "first": 1}, return_json=True, silent=True)
                pr_list = (pr_res or {}).get("data") or []
                if pr_list and pr_list[0].get("status") in ("ACTIVE", "LOCKED"):
                    pred_obj = pr_list[0]
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"poll": poll_obj, "prediction": pred_obj}).encode("utf-8"))
        elif path == "/config":
            safe_cfg = {
                "twitch_channel": runtime_cfg["twitch_channel"],
                "kick_channel": runtime_cfg["kick_channel"],
                "kick_client_id": runtime_cfg["kick_client_id"],
                "kick_redirect_uri": runtime_cfg.get("kick_redirect_uri") or DEFAULT_KICK_REDIRECT_URI,
                "bot_platform": runtime_cfg["bot_platform"],
                "bot_users": runtime_cfg["bot_users"],
                "has_tw_token": bool(runtime_cfg["twitch_token"]),
                "has_kick_id": bool(runtime_cfg["kick_client_id"]),
                "ignored_users": runtime_cfg["ignored_users"],
                "raid_crosspost": runtime_cfg["raid_crosspost"],
                "save_error_log": bool(runtime_cfg.get("save_error_log")),
                "raid_cross_msg": runtime_cfg["raid_cross_msg"],
                "yt1": active_yt["yt1"]["vid"] or runtime_cfg.get("yt1_vid", ""),
                "yt2": active_yt["yt2"]["vid"] or runtime_cfg.get("yt2_vid", ""),
                "user_notes": runtime_cfg.get("user_notes") or {},
                "recent_raids": runtime_cfg.get("recent_raids") or []
            }
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(safe_cfg).encode("utf-8"))
        elif path == "/state":
            qs = urllib.parse.parse_qs(parsed.query)
            try: since_msg = int(qs.get("since", ["0"])[0])
            except Exception: since_msg = 0
            try: since_act = int(qs.get("act_since", ["0"])[0])
            except Exception: since_act = 0
            try: req_rev = int(qs.get("rev", ["0"])[0])
            except Exception: req_rev = 0
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            with lock:
                if req_rev and req_rev == state_rev:
                    raw_out = b'{"noop":1}'
                else:
                    new_msgs = [m for m in messages if m["id"] > since_msg] if since_msg else list(messages)
                    new_acts = [a for a in activities if a["id"] > since_act] if since_act else list(activities)
                    payload = {"boot_id": SERVER_BOOT_ID, "rev": state_rev, "messages": new_msgs, "activities": new_acts, "deleted": list(deleted_ids), "act_reset_id": act_reset_id, "modes": dict(chat_modes), "pinned": dict(pinned_msg) if pinned_msg else None}
                    raw_out = json.dumps(payload).encode("utf-8")
            self.wfile.write(raw_out)
        elif path == "/stats":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(get_live_counts()).encode("utf-8"))
        elif path == "/viewers":
            qs = urllib.parse.parse_qs(parsed.query)
            inc_lurkers = qs.get("lurkers", ["1"])[0] != "0"
            if inc_lurkers:
                sync_silent_viewers()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(get_viewer_roster(include_lurkers=inc_lurkers)).encode("utf-8"))
        elif path == "/scopes":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(tw_auth.get("scopes", [])).encode("utf-8"))
        elif path == "/user_info":
            qs = urllib.parse.parse_qs(parsed.query)
            plat = qs.get("platform", [""])[0]
            login = qs.get("login", [""])[0]
            uid = qs.get("user_id", [""])[0]
            info = get_user_profile_card(plat, login, uid)
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(info).encode("utf-8"))
        elif path == "/emotes":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            with lock: self.wfile.write(json.dumps(picker_emotes).encode("utf-8"))
        elif path == "/macros":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(runtime_cfg["macros"]).encode("utf-8"))
        elif path == "/bot_commands":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            try:
                cmds = fetch_bot_commands()
                self.wfile.write(json.dumps({"commands": cmds}).encode("utf-8"))
            except Exception as e:
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
        elif path == "/rewards":
            rewards = []
            res = twitch_helix("GET", "channel_points/custom_rewards", {"broadcaster_id": tw_auth["user_id"]}, return_json=True)
            if res and "data" in res:
                rewards = sorted([{"platform": "TW", "title": r["title"], "cost": r["cost"], "color": r.get("background_color", "#9147ff")} for r in res["data"] if r.get("is_enabled")], key=lambda x: x["cost"])
            rewards.extend(fetch_kick_rewards())
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(rewards).encode("utf-8"))
    def do_POST(self):
        global act_reset_id, tts_enabled, tts_volume, pinned_msg
        if not self._valid_local_host():
            self.send_response(403); self.end_headers(); return
        origin = self.headers.get("Origin", "")
        if origin and not re.match(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$", origin, re.I):
            self.send_response(403); self.end_headers()
            return
        raw_bytes = b""
        try:
            raw_len = int(self.headers.get("Content-Length", 0))
            raw_bytes = self.rfile.read(raw_len) if raw_len > 0 else b""
            body = json.loads(raw_bytes) if raw_bytes else {}
        except Exception:
            body = {}
        ok = True
        if self.path == "/config":
            if "twitch_channel" in body:
                runtime_cfg["twitch_channel"] = str(body["twitch_channel"]).strip().lower()
            if body.get("twitch_token"):
                runtime_cfg["twitch_token"] = str(body["twitch_token"]).replace("oauth:", "").strip()
            if "kick_channel" in body:
                runtime_cfg["kick_channel"] = str(body["kick_channel"]).strip().lower()
            if "kick_client_id" in body:
                runtime_cfg["kick_client_id"] = str(body["kick_client_id"]).strip()
            if body.get("kick_client_secret"):
                runtime_cfg["kick_client_secret"] = str(body["kick_client_secret"]).strip()
            if body.get("kick_redirect_uri"):
                runtime_cfg["kick_redirect_uri"] = str(body["kick_redirect_uri"]).strip()
            if body.get("bot_platform"):
                runtime_cfg["bot_platform"] = str(body["bot_platform"]).strip().lower()
            if "bot_users" in body:
                runtime_cfg["bot_users"] = [x.strip().lower().lstrip("@") for x in str(body["bot_users"]).split(",") if x.strip()]
            if "ignored_users" in body:
                runtime_cfg["ignored_users"] = [x.strip().lower().lstrip("@") for x in str(body["ignored_users"]).split(",") if x.strip()]
            if "raid_crosspost" in body:
                runtime_cfg["raid_crosspost"] = bool(body["raid_crosspost"])
            if "save_error_log" in body:
                runtime_cfg["save_error_log"] = bool(body["save_error_log"])
            if "raid_cross_msg" in body and str(body["raid_cross_msg"]).strip():
                runtime_cfg["raid_cross_msg"] = str(body["raid_cross_msg"]).strip()
            save_runtime_config()
            kick_state["slug"] = runtime_cfg["kick_channel"]
            kick_state["client_id"] = runtime_cfg["kick_client_id"]
            kick_state["client_secret"] = runtime_cfg["kick_client_secret"]
            with irc_lock:
                if twitch_sock:
                    try: twitch_sock.close()
                    except Exception: pass
            threading.Thread(target=init_twitch_api, daemon=True).start()
            threading.Thread(target=refresh_kick_channel_info, daemon=True).start()
            threading.Thread(target=load_third_party_emotes, daemon=True).start()
        elif self.path == "/stream_info":
            updated = update_stream_info(body.get("title", ""), body.get("game", ""), body.get("targets") or {})
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": bool(updated), "updated": updated}).encode("utf-8"))
            return
        elif self.path == "/pin":
            try: pid = int(body.get("id", 0))
            except Exception: pid = 0
            found = None
            prev_p = None
            with lock:
                prev_p = dict(pinned_msg) if pinned_msg else None
                if pid <= 0:
                    pinned_msg = None
                else:
                    found = next((dict(m) for m in messages if m.get("id") == pid), None)
                    if found:
                        pinned_msg = found
                bump_state()
            bid = tw_auth.get("user_id")
            if pid <= 0:
                if bid and prev_p and prev_p.get("platform") == "TW":
                    twitch_helix("DELETE", "chat/pinned_messages", {"broadcaster_id": bid, "moderator_id": bid}, silent=True)
                add_activity("TW", runtime_cfg["twitch_channel"] or "Stream", "UNPINNED", "Unpinned message.", "#71717a", persist=False, show_in_chat=False)
            elif found:
                p_user = found.get("user", "Viewer")
                p_txt = found.get("text", "")
                p_plat = found.get("platform") or "TW"
                p_mid = str(found.get("msg_id") or "").strip()
                if p_plat == "TW":
                    if bid and p_mid:
                        ok_pin = twitch_helix("POST", "chat/pinned_messages", {"broadcaster_id": bid, "moderator_id": bid}, {"message_id": p_mid}, silent=True)
                        add_activity("TW", p_user, "PINNED" if ok_pin else "PIN ERROR", f"Pinned: {p_txt}" if ok_pin else "Could not pin on Twitch (missing scope or message too old).", "#9147ff" if ok_pin else "#dc2626", persist=False, show_in_chat=False)
                    else:
                        add_activity("TW", p_user, "PIN ERROR", "Cannot pin message without a Twitch message ID.", "#dc2626", persist=False, show_in_chat=False)
                elif p_plat in ("YT1", "YT2"):
                    add_activity(p_plat, p_user, "PIN (STUDIO)", f"YouTube API does not support remote pin ? pin in YT Studio: {p_txt}", "#d97706", persist=False, show_in_chat=False)
                elif p_plat == "KICK":
                    add_activity("KICK", p_user, "PINNED", f"Pinned: {p_txt}", "#16a34a", persist=False, show_in_chat=False)
        elif self.path == "/multi_raid":
            raw_target = re.sub(r"[\r\n]+", " ", str(body.get("target") or "")).strip()
            tgts = body.get("targets") or {}
            open_yt_studio = bool(body.get("open_yt_studio"))
            results = []
            if raw_target:
                clean_handle = raw_target.rstrip("/").split("/")[-1].lstrip("@").strip()
                if tgts.get("tw") and clean_handle:
                    threading.Thread(target=execute_twitch_slash, args=(f"/raid {clean_handle}",), daemon=True).start()
                    results.append("Twitch")
                yt = get_yt_client()
                yt_link = raw_target if raw_target.startswith("https://") else urllib.parse.urlunparse(("https", "youtube.com", f"/@{clean_handle}", "", "", ""))
                yt_msg = f"\U0001f680 Go show love to {clean_handle}: {yt_link}"[:200]
                for slot, lbl in [("yt1", "YT Horiz"), ("yt2", "YT Vert")]:
                    if tgts.get(slot):
                        vid = active_yt[slot]["vid"]
                        cid = active_yt[slot]["chat_id"]
                        if yt and vid and cid:
                            try:
                                with yt_lock:
                                    yt.liveChatMessages().insert(part="snippet", body={"snippet": {"liveChatId": cid, "type": "textMessageEvent", "textMessageDetails": {"messageText": yt_msg}}}).execute()
                                results.append(lbl)
                            except Exception as e:
                                add_msg(slot.upper(), "#ff0033", "YouTube Send Error", f"Raid shoutout failed: {e}", is_system=True)
                        if open_yt_studio and vid and re.fullmatch(r"[a-zA-Z0-9_-]{11}", vid):
                            studio_u = urllib.parse.urlunparse(("https", "youtube.com", f"/video/{vid}/livestreaming", "", "", ""))
                            threading.Thread(target=lambda u=studio_u: webbrowser.open(u), daemon=True).start()
                            if lbl + " Studio" not in results:
                                results.append(lbl + " Studio")
                if tgts.get("kick") and kick_state.get("token") and clean_handle:
                    k_body = {"content": f"/raid {clean_handle}"[:500], "type": "user"}
                    if kick_state.get("broadcaster_id"):
                        k_body["broadcaster_user_id"] = int(kick_state["broadcaster_id"])
                    if kick_api("POST", "chat", body=k_body, silent=True):
                        add_activity("KICK", clean_handle, "OUTGOING RAID", f"Sent Kick raid command to @{clean_handle}!", "#16a34a", persist=False, show_in_chat=False)
                        results.append("Kick")
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": bool(results), "results": results}).encode("utf-8"))
            return
        elif self.path == "/end_yt":
            slots = body.get("slots") or []
            yt = get_yt_client()
            ended = []
            for slot in ["yt1", "yt2"]:
                if slot not in slots:
                    continue
                vid = active_yt[slot]["vid"]
                lbl = "YT Horiz" if slot == "yt1" else "YT Vert"
                if yt and vid:
                    try:
                        with yt_lock:
                            yt.liveBroadcasts().transition(broadcastStatus="complete", id=vid, part="id,status").execute()
                        active_yt[slot]["vid"] = None
                        active_yt[slot]["chat_id"] = None
                        active_yt[slot]["title"] = ""
                        active_yt[slot]["connected"] = False
                        active_yt[slot]["started_at"] = None
                        active_yt[slot]["seen"].clear()
                        runtime_cfg[f"{slot}_vid"] = ""
                        ended.append(lbl)
                        add_activity(slot.upper(), lbl, "STREAM ENDED", f"Ended {lbl} YouTube broadcast.", "#dc2626", persist=False, show_in_chat=True)
                    except Exception as e:
                        add_msg(slot.upper(), "#ff0033", "YouTube Error", f"Could not end {lbl} stream: {e}", is_system=True)
            if ended:
                save_runtime_config()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": bool(ended), "ended": ended}).encode("utf-8"))
            return
        elif self.path == "/open_tw_raid":
            ch = runtime_cfg.get("twitch_channel") or ""
            tgt = re.sub(r"[^a-zA-Z0-9_]", "", str(body.get("target") or "")).strip()
            urls = []
            if ch and re.fullmatch(r"[a-zA-Z0-9_]{2,30}", ch):
                urls.append(urllib.parse.urlunparse(("https", "dashboard.twitch.tv", f"/u/{ch}/stream-manager", "", "", "")))
            if tgt and re.fullmatch(r"[a-zA-Z0-9_]{2,30}", tgt):
                urls.append(urllib.parse.urlunparse(("https", "www.twitch.tv", f"/{tgt}", "", "", "")))
            def _open_compact_popups(u_list):
                browser_exe = shutil.which("chrome") or shutil.which("msedge")
                for idx, u in enumerate(u_list):
                    if browser_exe:
                        try:
                            subprocess.Popen([browser_exe, f"--app={u}", f"--window-size=470,700", f"--window-position={120 + idx * 490},90"])
                            continue
                        except Exception:
                            pass
                    webbrowser.open(u)
            if urls:
                threading.Thread(target=_open_compact_popups, args=(urls,), daemon=True).start()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        elif self.path == "/quick_clip":
            bid = tw_auth.get("user_id")
            clip_url = ""
            if bid:
                c_res = twitch_helix("POST", "clips", {"broadcaster_id": bid}, return_json=True, silent=True)
                c_list = (c_res or {}).get("data") or []
                if c_list and c_list[0].get("id"):
                    clip_url = urllib.parse.urlunparse(("https", "clips.twitch.tv", f"/{c_list[0]['id']}", "", "", ""))
                    add_activity("TW", runtime_cfg["twitch_channel"] or "Stream", "CLIP CREATED", f"Created clip: {clip_url}", "#9147ff", persist=False, show_in_chat=True)
                else:
                    add_msg("TW", "#9147ff", "Clip Error", "Could not create clip (stream must be live with clips:edit scope).", is_system=True)
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": bool(clip_url), "url": clip_url}).encode("utf-8"))
            return
        elif self.path == "/poll_pred":
            bid = tw_auth.get("user_id")
            kind = str(body.get("kind") or "poll")
            act = str(body.get("action") or "create")
            ok_pp = False
            if bid:
                if kind == "poll":
                    if act == "create":
                        title = str(body.get("title") or "").strip()[:60]
                        choices = [{"title": str(c).strip()[:25]} for c in (body.get("choices") or []) if str(c).strip()][:5]
                        dur = max(15, min(1800, int(body.get("duration") or 60)))
                        if title and len(choices) >= 2:
                            ok_pp = twitch_helix("POST", "polls", body={"broadcaster_id": bid, "title": title, "choices": choices, "duration": dur})
                    elif act == "end" and body.get("id"):
                        ok_pp = twitch_helix("PATCH", "polls", body={"broadcaster_id": bid, "id": str(body["id"]), "status": "TERMINATED"})
                elif kind == "prediction":
                    if act == "create":
                        title = str(body.get("title") or "").strip()[:45]
                        outcomes = [{"title": str(c).strip()[:25]} for c in (body.get("choices") or []) if str(c).strip()][:2]
                        dur = max(30, min(1800, int(body.get("duration") or 120)))
                        if title and len(outcomes) == 2:
                            ok_pp = twitch_helix("POST", "predictions", body={"broadcaster_id": bid, "title": title, "outcomes": outcomes, "prediction_window": dur})
                    elif act == "lock" and body.get("id"):
                        ok_pp = twitch_helix("PATCH", "predictions", body={"broadcaster_id": bid, "id": str(body["id"]), "status": "LOCKED"})
                    elif act == "resolve" and body.get("id") and body.get("outcome_id"):
                        ok_pp = twitch_helix("PATCH", "predictions", body={"broadcaster_id": bid, "id": str(body["id"]), "status": "RESOLVED", "winning_outcome_id": str(body["outcome_id"])})
                    elif act == "cancel" and body.get("id"):
                        ok_pp = twitch_helix("PATCH", "predictions", body={"broadcaster_id": bid, "id": str(body["id"]), "status": "CANCELED"})
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": bool(ok_pp)}).encode("utf-8"))
            return
        elif self.path == "/user_note":
            ukey = str(body.get("login") or "").strip().lower().lstrip("@")
            note = str(body.get("note") or "").strip()[:300]
            if ukey:
                notes = runtime_cfg.setdefault("user_notes", {})
                if note:
                    notes[ukey] = note
                else:
                    notes.pop(ukey, None)
                save_runtime_config()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        elif self.path == "/recent_raids":
            rem_ch = str(body.get("remove") or "").strip().lower()
            if rem_ch:
                runtime_cfg["recent_raids"] = [x for x in runtime_cfg.get("recent_raids", []) if x.lower() != rem_ch]
                save_runtime_config()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"recent_raids": runtime_cfg.get("recent_raids") or []}).encode("utf-8"))
            return
        elif self.path == "/snooze_ad":
            ok_snz, snz_msg = snooze_twitch_ad()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": ok_snz, "msg": snz_msg}).encode("utf-8"))
            return
        elif self.path == "/flush":
            with lock:
                save_activities(activities)
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        elif self.path == "/ui_cfg":
            if isinstance(body, dict):
                clean_u = dict(body)
                clean_u["dragUnlocked"] = False
                runtime_cfg["ui_cfg"] = clean_u
                save_runtime_config()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        elif self.path == "/log_error":
            log_error(str(body.get("src") or "UI"), str(body.get("msg") or ""))
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        elif self.path == "/reconnect_tw":
            with irc_lock:
                if twitch_sock:
                    try: twitch_sock.close()
                    except Exception: pass
            threading.Thread(target=init_twitch_api, daemon=True).start()
        elif self.path == "/open_kick_auth":
            threading.Thread(target=lambda: webbrowser.open("http://localhost:8000/kick_auth"), daemon=True).start()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        elif self.path == "/test_alert":
            kind = str(body.get("kind") or "tw_sub").lower()
            tw_u = runtime_cfg["twitch_channel"] or "TwitchViewer"
            k_u = kick_state["slug"] or tw_u
            if kind in ("tw_follow", "follow"):
                add_activity("TW", tw_u, "FOLLOW", "followed on Twitch! (Test)", "#7c3aed", persist=False, show_in_chat=True)
            elif kind in ("tw_bits", "bits"):
                add_activity("TW", tw_u, "100 BITS", "cheered 100 bits! (Test)", "#d97706", persist=False, show_in_chat=True)
            elif kind in ("tw_raid", "raid"):
                add_activity("TW", tw_u, "RAID", "raided with 42 viewers! (Test)", "#059669", persist=False, show_in_chat=True)
            elif kind in ("tw_chat", "chat"):
                add_msg("TW", "#9147ff", tw_u, "Hello Twitch! Testing chat, TTS & overlays!", roles=["sub"], name_color="#a970ff", is_first=True)
            elif kind == "yt_sc":
                add_activity("YT1", "YouTubeViewer", "SUPER CHAT $5.00", "Testing YouTube Super Chat!", "#dc2626", persist=False, show_in_chat=True)
            elif kind == "yt_mem":
                add_activity("YT1", "YouTubeViewer", "MEMBER", "became a channel member! (Test)", "#0d9488", persist=False, show_in_chat=True)
            elif kind == "yt_gift":
                add_activity("YT1", "YouTubeViewer", "GIFT", "sent a YouTube gift! (Test)", "#ec4899", persist=False, show_in_chat=True)
            elif kind == "yt_chat":
                add_msg("YT1", "#ff0033", "YouTubeViewer", "Hello YouTube! Testing chat, TTS & overlays!", roles=["sub"], name_color="#ff6b81", is_first=True)
            elif kind == "kick_follow":
                add_activity("KICK", k_u, "FOLLOW", "followed on Kick! (Test)", "#16a34a", persist=False, show_in_chat=True)
            elif kind == "kick_sub":
                add_activity("KICK", k_u, "SUB", "subscribed on Kick! (Test)", "#15803d", persist=False, show_in_chat=True)
            elif kind in ("kick_kicks", "kick"):
                add_activity("KICK", k_u, "50 KICKS", "sent Kicks on Kick! (Test)", "#65a30d", persist=False, show_in_chat=True)
            elif kind == "kick_chat":
                add_msg("KICK", "#53fc18", k_u, "Hello Kick! Testing chat, TTS & overlays!", roles=["sub"], name_color="#53fc18", is_first=True)
            else:
                add_activity("TW", tw_u, "TIER 1 SUB", "subscribed! (Test)", "#2563eb", persist=False, show_in_chat=True)
        elif self.path == "/macros":
            if isinstance(body.get("macros"), list):
                runtime_cfg["macros"] = [{"label": str(m.get("label", "")).strip(), "text": str(m.get("text", "")).strip()} for m in body["macros"] if str(m.get("label", "")).strip() and str(m.get("text", "")).strip()]
                save_runtime_config()
        elif self.path == "/kick_webhook":
            if not verify_kick_webhook_sig(self.headers, raw_bytes):
                self.send_response(401); self.end_headers()
                return
            ev_type = self.headers.get("Kick-Event-Type") or body.get("event") or body.get("type") or ""
            process_kick_event(ev_type, body)
        elif self.path == "/connect":
            for slot in ["yt1", "yt2"]:
                vid = extract_id(body.get(slot, ""))
                other = "yt2" if slot == "yt1" else "yt1"
                if vid and vid == active_yt[other]["vid"]:
                    add_msg(slot.upper(), "#f59e0b", "Duplicate Stream", "That stream is already merged in the other YouTube slot!", is_alert=True, alert_bg="#b45309")
                    continue
                if vid and vid != active_yt[slot]["vid"]:
                    active_yt[slot]["vid"] = vid
                    active_yt[slot]["chat_id"] = None
                    active_yt[slot]["title"] = ""
                    active_yt[slot]["connected"] = False
                    active_yt[slot]["started_at"] = None
                    active_yt[slot]["seen"].clear()
                    runtime_cfg[f"{slot}_vid"] = vid
                    threading.Thread(target=yt_worker, args=(slot, vid), daemon=True).start()
            save_runtime_config()
        elif self.path == "/swap_yt":
            v1, v2 = active_yt["yt1"]["vid"], active_yt["yt2"]["vid"]
            active_yt["yt1"]["vid"] = None
            active_yt["yt2"]["vid"] = None
            time.sleep(0.25)
            active_yt["yt1"] = {"vid": v2, "chat_id": None, "title": "", "connected": False, "started_at": None, "seen": deque(maxlen=2500)}
            active_yt["yt2"] = {"vid": v1, "chat_id": None, "title": "", "connected": False, "started_at": None, "seen": deque(maxlen=2500)}
            runtime_cfg["yt1_vid"] = v2 or ""
            runtime_cfg["yt2_vid"] = v1 or ""
            save_runtime_config()
            if v2:
                threading.Thread(target=yt_worker, args=("yt1", v2), daemon=True).start()
            if v1:
                threading.Thread(target=yt_worker, args=("yt2", v1), daemon=True).start()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"yt1": v2 or "", "yt2": v1 or ""}).encode("utf-8"))
            return
        elif self.path == "/disconnect":
            slot = body.get("slot", "")
            if slot in active_yt:
                active_yt[slot]["vid"] = None
                active_yt[slot]["chat_id"] = None
                active_yt[slot]["title"] = ""
                active_yt[slot]["connected"] = False
                active_yt[slot]["started_at"] = None
                active_yt[slot]["seen"].clear()
                runtime_cfg[f"{slot}_vid"] = ""
                save_runtime_config()
                lbl = "YT H" if slot == "yt1" else "YT V"
                add_activity(slot.upper(), lbl, "DISCONNECTED", "Disconnected YouTube stream.", "#71717a", persist=False, show_in_chat=False)
        elif self.path == "/autofind_yt":
            found = find_my_yt_broadcasts()
            res_ids = {"yt1": "", "yt2": ""}
            if not found:
                add_msg("YT1", "#f59e0b", "YouTube Auto-Find", "No active or recent scheduled streams found on your channel.", is_alert=True, alert_bg="#b45309")
            else:
                for idx, item in enumerate(found):
                    slot = f"yt{idx + 1}"
                    vid = item["vid"]
                    res_ids[slot] = vid
                    if vid != active_yt[slot]["vid"]:
                        active_yt[slot]["vid"] = vid
                        active_yt[slot]["chat_id"] = None
                        active_yt[slot]["title"] = item.get("title", "")
                        active_yt[slot]["connected"] = False
                        active_yt[slot]["started_at"] = None
                        active_yt[slot]["seen"].clear()
                        runtime_cfg[f"{slot}_vid"] = vid
                        threading.Thread(target=yt_worker, args=(slot, vid), daemon=True).start()
                save_runtime_config()
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(res_ids).encode("utf-8"))
            return
        elif self.path == "/tts":
            was_on = tts_enabled
            if "enabled" in body:
                tts_enabled = bool(body["enabled"])
            if "volume" in body:
                tts_volume = max(0, min(100, int(body["volume"])))
                tts_queue.put(("VOL", tts_volume))
            if tts_enabled and not was_on:
                enqueue_tts("TTS enabled")
        elif self.path == "/chat_mode":
            mode = body.get("mode", "")
            bid = tw_auth["user_id"]
            if mode == "clear":
                with lock:
                    pinned_msg = None
                    bump_state()
                if bid:
                    ok = twitch_helix("DELETE", "moderation/chat", {"broadcaster_id": bid, "moderator_id": bid})
                if kick_state.get("token"):
                    kick_api("POST", "chat", body={"content": "/clear", "type": "bot"}, silent=True)
            elif mode == "shield" and bid:
                new_val = not chat_modes["shield"]
                if twitch_helix("PUT", "moderation/shield_mode", {"broadcaster_id": bid, "moderator_id": bid}, {"is_active": new_val}):
                    chat_modes["shield"] = new_val
                    bump_state()
            elif mode in chat_modes:
                new_val = not chat_modes[mode]
                if bid:
                    payload = {"slow_mode": new_val, "slow_mode_wait_time": 10} if mode == "slow" else ({"emote_mode": new_val} if mode == "emote" else {"subscriber_mode": new_val})
                    if twitch_helix("PATCH", "chat/settings", {"broadcaster_id": bid, "moderator_id": bid}, payload):
                        chat_modes[mode] = new_val
                        bump_state()
                if kick_state.get("token"):
                    kcmd = ("/slow 10" if new_val else "/slowoff") if mode == "slow" else (("/emoteonly" if new_val else "/emoteonlyoff") if mode == "emote" else ("/subscribers" if new_val else "/subscribersoff"))
                    kick_api("POST", "chat", body={"content": kcmd, "type": "bot"}, silent=True)
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": ok, "modes": chat_modes}).encode("utf-8"))
            return
        elif self.path == "/replay_activity":
            try: aid = int(body.get("id", 0))
            except Exception: aid = 0
            target = None
            with lock:
                for a in activities:
                    if int(a.get("id", 0)) == aid:
                        target = dict(a)
                        break
            if target:
                plat = target.get("platform") or "TW"
                badge = target.get("badge", "")
                if badge == "CHANNEL POINT":
                    r_title = target.get("reward_title", "").strip()
                    r_args = target.get("raw_msg", "").strip()
                    if not r_title:
                        det = target.get("detail", "")
                        for prefix in ("used ", "triggered "):
                            if det.startswith(prefix):
                                r_title, _, r_args = det[len(prefix):].partition(": ")
                                r_title = r_title.strip()
                                break
                    if r_title:
                        s_ids = {"rewardname": r_title, "userinput": r_args}
                        try:
                            trigger_bot_command(r_title, prefer_type="channelpoint", username=runtime_cfg["twitch_channel"], special_ids=s_ids, plat=plat)
                            add_msg(plat, target["color"], target["user"], f"[{badge}] {target['detail']}".strip(), roles=[], name_color="#ffffff", is_alert=True, alert_bg=target["color"])
                        except Exception as e:
                            add_activity(plat, "Bot", "BOT ERROR", f"Replay failed ({r_title}): {e}", "#dc2626", persist=False, show_in_chat=False, reward_title=r_title, raw_msg=r_args)
                elif badge != "BOT ERROR":
                    add_msg(plat, target["color"], target["user"], f"[{badge}] {target['detail']}".strip(), roles=[], name_color="#ffffff", is_alert=True, alert_bg=target["color"])
                    miu_cmd = ""
                    matched_key = ""
                    for k, v in ALERT_TO_MIU_COMMAND.items():
                        if k and k in badge:
                            matched_key = k
                            if v.strip(): miu_cmd = v.strip()
                            break
                    if not miu_cmd:
                        miu_cmd = matched_key.title() if matched_key else badge.title()
                    if miu_cmd and miu_cmd.upper() != "NONE":
                        replay_args = f"{target['user']} {target['detail']}".strip()
                        try: trigger_bot_command(miu_cmd, replay_args, prefer_type="event", username=runtime_cfg["twitch_channel"], plat=plat)
                        except Exception as e: add_activity(plat, "Bot", "BOT ERROR", f"Replay failed ({miu_cmd}): {e}", "#dc2626", persist=False, show_in_chat=False)
        elif self.path == "/clear_activity":
            with lock:
                activities.clear()
                act_reset_id += 1
                save_activities(activities)
                bump_state()
        elif self.path == "/trigger_cp":
            title = body.get("title", "")
            plat = str(body.get("platform") or "TW").upper()
            p_color = "#53fc18" if plat == "KICK" else "#9333ea"
            p_user = (kick_state["slug"] or runtime_cfg["twitch_channel"]) if plat == "KICK" else runtime_cfg["twitch_channel"]
            s_ids = {"rewardname": title, "userinput": ""}
            try:
                trigger_bot_command(title, prefer_type="channelpoint", username=p_user, special_ids=s_ids, plat=plat)
                add_activity(plat, p_user, "CHANNEL POINT", f"triggered {title}", p_color, reward_title=title)
            except Exception as e:
                add_activity(plat, "Bot", "BOT ERROR", f"Failed ({title}): {e}", "#dc2626", persist=False, show_in_chat=False, reward_title=title)
        elif self.path == "/shoutout":
            login = body.get("login", "").lstrip("@").strip()
            target_uid = body.get("user_id", "").strip()
            if login and send_twitch_irc(f"PRIVMSG #{runtime_cfg['twitch_channel']} :!so @{login}\r\n"):
                add_activity("TW", login, "SHOUTOUT", f"shouted out @{login}!", "#9147ff", persist=False, show_in_chat=False)
            bid = tw_auth["user_id"]
            if bid and target_uid:
                twitch_helix("POST", "chat/shoutouts", {"from_broadcaster_id": bid, "to_broadcaster_id": target_uid, "moderator_id": bid}, silent=True)
        elif self.path == "/send":
            txt = re.sub(r"[\r\n]+", " ", body.get("text", "")).strip()
            if txt.startswith("!sb:"):
                act_name = txt[4:].strip()
                if act_name:
                    try: trigger_streamerbot_action(act_name, username=runtime_cfg["twitch_channel"])
                    except Exception as e: add_activity("TW", "Bot", "BOT ERROR", f"Action failed ({act_name}): {e}", "#dc2626", persist=False, show_in_chat=False)
            elif txt.startswith("/"):
                threading.Thread(target=execute_twitch_slash, args=(txt,), daemon=True).start()
            elif txt:
                rep_id = body.get("reply_id", "").strip()
                rep_user = body.get("reply_user", "").strip()
                non_kick_txt = re.sub(r"\[emote:\d+:([^\]]+)\]", r"\1", txt).strip()
                tw_ch = runtime_cfg["twitch_channel"]
                if body.get("tw") and non_kick_txt:
                    irc_prefix = f"@reply-parent-msg-id={rep_id} " if rep_id else ""
                    if send_twitch_irc(f"{irc_prefix}PRIVMSG #{tw_ch} :{non_kick_txt[:500]}\r\n"):
                        add_msg("TW", "#9147ff", tw_ch, non_kick_txt[:500], "", "", ["host"], "#eab308", reply_user=rep_user if rep_id else "", badge_imgs=parse_twitch_badge_list("broadcaster/1"))
                        _detect_so_command("TW", tw_ch, non_kick_txt)
                    else:
                        add_msg("TW", "#9147ff", "Error", "Twitch IRC reconnecting—try sending again in 2s.", is_system=True)
                yt = get_yt_client()
                yt_txt = (f"@{rep_user} {non_kick_txt}" if (rep_id and rep_user and not non_kick_txt.startswith("@")) else non_kick_txt)[:200]
                for slot in ["yt1", "yt2"]:
                    cid = active_yt[slot]["chat_id"]
                    if body.get(slot) and yt and cid and yt_txt:
                        try:
                            with yt_lock:
                                yt.liveChatMessages().insert(part="snippet", body={"snippet": {"liveChatId": cid, "type": "textMessageEvent", "textMessageDetails": {"messageText": yt_txt}}}).execute()
                        except Exception as e: add_msg(slot.upper(), "#ff0033", "YouTube Send Error", str(e), is_system=True)
                if body.get("kick") and kick_state.get("token"):
                    k_txt = (f"@{rep_user} {txt}" if (rep_user and not txt.startswith("@")) else txt)[:500]
                    k_body = {"content": k_txt, "type": "user"}
                    if kick_state.get("broadcaster_id"):
                        k_body["broadcaster_user_id"] = int(kick_state["broadcaster_id"])
                    if kick_api("POST", "chat", body=k_body, silent=True):
                        add_msg("KICK", "#53fc18", kick_state["slug"] or tw_ch, k_txt, "", "", ["host"], "#53fc18")
                        _detect_so_command("KICK", kick_state["slug"] or tw_ch, k_txt)
        elif self.path == "/mod":
            act, plat, mid, uid, iid = body.get("action", ""), body.get("platform", ""), body.get("msg_id", ""), body.get("user_id", ""), int(body.get("internal_id", 0) or 0)
            if plat == "tw":
                bid = tw_auth["user_id"]
                if act == "delete" and mid: ok = twitch_helix("DELETE", "moderation/chat", {"broadcaster_id": bid, "moderator_id": bid, "message_id": mid})
                elif act == "timeout" and uid: ok = twitch_helix("POST", "moderation/bans", {"broadcaster_id": bid, "moderator_id": bid}, {"data": {"user_id": uid, "duration": 300}})
                elif act == "ban" and uid: ok = twitch_helix("POST", "moderation/bans", {"broadcaster_id": bid, "moderator_id": bid}, {"data": {"user_id": uid}})
                elif act == "unban" and uid: ok = twitch_helix("DELETE", "moderation/bans", {"broadcaster_id": bid, "moderator_id": bid, "user_id": uid})
                elif act == "automod_allow" and mid: ok = twitch_helix("POST", "moderation/automod/message", body={"user_id": bid, "msg_id": mid, "action": "ALLOW"})
                elif act == "automod_deny" and mid: ok = twitch_helix("POST", "moderation/automod/message", body={"user_id": bid, "msg_id": mid, "action": "DENY"})
            elif plat == "kick":
                kbid = kick_state.get("broadcaster_id")
                if act == "delete" and mid:
                    ok = kick_api("DELETE", f"chat/{urllib.parse.quote(mid)}", silent=True)
                elif act == "timeout" and kbid and uid:
                    ok = kick_api("POST", "moderation/bans", body={"broadcaster_user_id": int(kbid), "user_id": int(uid), "duration": 5}, silent=True)
                elif act == "ban" and kbid and uid:
                    ok = kick_api("POST", "moderation/bans", body={"broadcaster_user_id": int(kbid), "user_id": int(uid)}, silent=True)
                elif act == "unban" and kbid and uid:
                    ok = kick_api("DELETE", "moderation/bans", body={"broadcaster_user_id": int(kbid), "user_id": int(uid)}, silent=True)
            elif plat in ["yt1", "yt2"]:
                yt = get_yt_client()
                cid = active_yt[plat]["chat_id"]
                if yt:
                    try:
                        with yt_lock:
                            if act == "delete" and mid: yt.liveChatMessages().delete(id=mid).execute()
                            elif act == "timeout" and cid:
                                res = yt.liveChatBans().insert(part="snippet", body={"snippet": {"liveChatId": cid, "type": "temporary", "banDurationSeconds": 300, "bannedUserDetails": {"channelId": uid}}}).execute()
                                if res and res.get("id"): yt_ban_ids[(plat, uid)] = res["id"]
                            elif act == "ban" and cid:
                                res = yt.liveChatBans().insert(part="snippet", body={"snippet": {"liveChatId": cid, "type": "permanent", "bannedUserDetails": {"channelId": uid}}}).execute()
                                if res and res.get("id"): yt_ban_ids[(plat, uid)] = res["id"]
                            elif act == "unban" and (plat, uid) in yt_ban_ids:
                                yt.liveChatBans().delete(id=yt_ban_ids.pop((plat, uid))).execute()
                            elif act in ("automod_allow", "automod_deny") and mid:
                                status_str = "accepted" if act == "automod_allow" else "rejected"
                                yt.liveChatMessages().transition(id=mid, status=status_str).execute()
                        if len(yt_ban_ids) > 500:
                            yt_ban_ids.popitem(last=False)
                    except Exception as e:
                        if act == "delete" and "liveChatMessageNotFound" in str(e):
                            ok = True
                        else:
                            add_msg(plat.upper(), "#ff0033", "YouTube Mod Error", str(e), is_system=True)
                            ok = False
            if ok and act in ["delete", "timeout", "ban"]:
                mark_deleted(msg_id=mid if act == "delete" else "", user_id=uid if act in ["timeout", "ban"] else "", internal_id=iid if act == "delete" else 0)
                if act == "ban":
                    remove_viewer(plat.upper(), user_id=uid)
            elif ok and act == "unban":
                unmark_deleted(user_id=uid)
        self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps({"ok": ok}).encode("utf-8"))

def run_setup_wizard():
    if os.path.exists(CONFIG_FILE) or runtime_cfg["twitch_token"]:
        return
    print("\n================ OBS MULTI-CHAT FIRST-TIME SETUP ================")
    print("Press Enter to skip any optional platform (you can edit later in Settings -> Connections).\n")
    try:
        tw_c = input("1. Twitch Channel Name: ").strip().lower()
        tw_t = input("2. Twitch OAuth Token: ").replace("oauth:", "").strip()
        k_c = input("3. Kick Username (optional): ").strip().lower()
        k_id = input("4. Kick Client ID (optional): ").strip()
        k_sec = input("5. Kick Client Secret (optional): ").strip()
        bot_p = input("6. Bot Engine [mixitup / streamerbot / streamelements] (default: mixitup): ").strip().lower() or "mixitup"
        if tw_c: runtime_cfg["twitch_channel"] = tw_c
        if tw_t: runtime_cfg["twitch_token"] = tw_t
        if k_c: runtime_cfg["kick_channel"] = k_c
        if k_id: runtime_cfg["kick_client_id"] = k_id
        if k_sec: runtime_cfg["kick_client_secret"] = k_sec
        if bot_p in ("mixitup", "streamerbot", "streamelements", "none"): runtime_cfg["bot_platform"] = bot_p
        save_runtime_config()
        kick_state["slug"] = runtime_cfg["kick_channel"]
        kick_state["client_id"] = runtime_cfg["kick_client_id"]
        kick_state["client_secret"] = runtime_cfg["kick_client_secret"]
        print(f"\nSaved settings to {CONFIG_FILE}!\n==================================================================\n")
    except Exception:
        pass

class QuietThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

class QuietThreadingHTTPServerV6(QuietThreadingHTTPServer):
    address_family = socket.AF_INET6

if __name__ == "__main__":
    run_setup_wizard()
    try:
        init_twitch_api()
    except Exception as e:
        add_msg("TW", "#9147ff", "Token Error", f"Twitch startup error: {e}", is_system=True)
    try:
        load_kick_creds()
    except Exception as e:
        add_msg("KICK", "#53fc18", "Kick Error", f"Kick startup error: {e}", is_system=True)
    if os.path.exists(SECRET_FILE):
        try:
            yt_creds = init_youtube_creds()
        except Exception as e:
            add_msg("YT1", "#ff0033", "YouTube Auth Error", f"Google sign-in failed: {e}", is_system=True)
    for slot in ["yt1", "yt2"]:
        saved_v = runtime_cfg.get(f"{slot}_vid", "")
        if saved_v:
            active_yt[slot]["vid"] = saved_v
            threading.Thread(target=yt_worker, args=(slot, saved_v), daemon=True).start()
    threading.Thread(target=tts_worker, daemon=True).start()
    threading.Thread(target=twitch_worker, daemon=True).start()
    threading.Thread(target=kick_worker, daemon=True).start()
    threading.Thread(target=start_eventsub_thread, daemon=True).start()
    print("OBS Multi-Chat running at http://localhost:8000")
    try:
        srv6 = QuietThreadingHTTPServerV6(("::1", 8000), Handler)
        threading.Thread(target=srv6.serve_forever, daemon=True).start()
    except Exception:
        pass
    QuietThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
