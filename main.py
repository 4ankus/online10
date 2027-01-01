import base64
import datetime
import hashlib
import json
import os
import random
import re
import ssl
import threading
import time
from urllib.parse import quote, unquote
import requests
import websocket
from flask import Flask, Response, jsonify, redirect, render_template_string, request, session, url_for

try:
    from Crypto.Cipher import DES3
    from Crypto.Util.Padding import pad, unpad
except ImportError:
    DES3 = None

# ==========================================
# 🌟 CONFIG
# ==========================================
GLOBAL_DEVICE_ID = os.environ.get("DEFAULT_DEVICE_ID", "1854f084dc42d8e96aecd37a669c29c3")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "lucky123")
TOKEN_ACTION_PASSWORD = os.environ.get("TOKEN_ACTION_PASSWORD", "lucky786")

# ==========================================
# 🌟 GITHUB 24H AUTO-BACKUP CONFIG
# ==========================================
GH_TOKEN = os.environ.get("GH_TOKEN", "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")
GH_REPO = os.environ.get("GH_REPO", "4ankus/online10")
GH_FILE_PATH = os.environ.get("GH_FILE_PATH", "accounts.json")
GH_SYNC_INTERVAL = 86400             # 24 hours (seconds me)

HEARTBEAT_INTERVAL = 30          # Har 30 second me new BaseOnline.HeartBeat
STAGGER_REFRESH_CHECK = 600      # Har 10 min me check
TOKEN_REFRESH_LIFETIME = 43200   # 12 hours staggered refresh cycle

STATE_FILE = "tabs_state.json"
AUTH_FILE = "auth_config.json"
BACKUPS_DIR = "backups"
MAX_BACKUPS = 10

TABS = {}          # { "1": {"name": "Tab 1", "app_type": "olaparty", "room": "", "device_id": "", "tokens": [...]}, ... }
BOT_REGISTRY = {}  # { bot_id: {...} }
DB_LOCK = threading.RLock()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "ola_tabbed_single_server_2026")

# ==========================================
# 🔐 AUTH CONFIG (FOR PASSWORD RESET)
# ==========================================
def load_admin_key():
    global ADMIN_KEY
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if saved.get("admin_key"):
                    ADMIN_KEY = str(saved["admin_key"]).strip()
        except Exception:
            pass

def save_admin_key(new_key):
    global ADMIN_KEY
    ADMIN_KEY = str(new_key).strip()
    try:
        with open(AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump({"admin_key": ADMIN_KEY}, f)
    except Exception:
        pass

load_admin_key()

# ==========================================
# 🗂️ BACKUP & GITHUB 24H SYNC HELPERS
# ==========================================
def normalize_app_type(val):
    s = str(val or "").strip().lower()
    if "tilive" in s or "tilike" in s:
        return "tilive"
    return "olaparty"

def _ensure_backups_dir():
    os.makedirs(BACKUPS_DIR, exist_ok=True)

def build_combined_accounts_json():
    """Sabhi tabs ke accounts ko standard accounts.json format mein export karta hai."""
    combined = []
    with DB_LOCK:
        for tid, tab in TABS.items():
            tab_app = normalize_app_type(tab.get("app_type", "olaparty"))
            for t in tab.get("tokens", []):
                combined.append({
                    "uuid": int(t["uid"]) if str(t.get("uid", "")).isdigit() else t.get("uid", ""),
                    "vid": int(t["vid"]) if str(t.get("vid", "")).isdigit() else t.get("vid", ""),
                    "userName": t.get("userName", ""),
                    "token": t.get("token", ""),
                    "sessionKey": t.get("sessionKey", ""),
                    "deviceId": t.get("device_id") or tab.get("device_id") or GLOBAL_DEVICE_ID,
                    "app": normalize_app_type(t.get("app_type") or tab_app),
                    "tab": tab.get("name", f"Tab {tid}")
                })
    return {"accountInfos": combined}

def create_state_backup(reason="auto"):
    if not os.path.exists(STATE_FILE):
        return None
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if not raw:
            return None
        _ensure_backups_dir()
        ts = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
        safe_reason = re.sub(r'[^a-zA-Z0-9_-]', '', str(reason)) or "auto"
        fname = f"tabs_{ts.strftime('%Y%m%d_%H%M%S')}_{safe_reason}.json"
        with open(os.path.join(BACKUPS_DIR, fname), "w", encoding="utf-8") as f:
            f.write(raw)
        all_baks = sorted([fn for fn in os.listdir(BACKUPS_DIR) if fn.endswith(".json")], reverse=True)
        for old_fn in all_baks[MAX_BACKUPS:]:
            try:
                os.remove(os.path.join(BACKUPS_DIR, old_fn))
            except Exception:
                pass
        return fname
    except Exception:
        return None

def list_backups():
    _ensure_backups_dir()
    items = []
    for fn in sorted(os.listdir(BACKUPS_DIR), reverse=True):
        if not fn.endswith(".json"):
            continue
        fpath = os.path.join(BACKUPS_DIR, fn)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            count = sum(len(v.get("tokens", [])) for v in data.get("tabs", {}).values())
            items.append({"filename": fn, "count": count, "size_kb": round(os.path.getsize(fpath) / 1024.0, 1)})
        except Exception:
            continue
    return items

def upload_accounts_to_github():
    if not GH_TOKEN or not GH_REPO:
        return False, "GH_TOKEN ya GH_REPO set nahi hai"
    payload_data = build_combined_accounts_json()
    if not payload_data["accountInfos"]:
        return False, "Koi account nahi mila upload ke liye"

    url = f"https://api.github.com/repos/{GH_REPO}/contents/{GH_FILE_PATH}"
    headers = {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    try:
        res = requests.get(url, headers=headers, timeout=15)
        sha = res.json().get("sha") if res.status_code == 200 else None
        content_encoded = base64.b64encode(
            json.dumps(payload_data, separators=(',', ':'), ensure_ascii=False).encode("utf-8")
        ).decode("utf-8")
        body = {
            "message": "Auto-backup refreshed accounts.json (24h) [skip ci]",
            "content": content_encoded
        }
        if sha:
            body["sha"] = sha
        up = requests.put(url, headers=headers, json=body, timeout=20)
        if up.status_code in (200, 201):
            print("☁️ ✅ 24h GitHub accounts.json backup uploaded!")
            return True, "GitHub upload successful"
        print(f"☁️ ❌ GitHub upload failed: HTTP {up.status_code}")
        return False, f"HTTP {up.status_code}"
    except Exception as e:
        print(f"☁️ ❌ GitHub upload error: {e}")
        return False, str(e)

def github_24h_sync_worker():
    while True:
        time.sleep(GH_SYNC_INTERVAL)
        upload_accounts_to_github()

# ==========================================
# 🔑 1. APP-WISE TOKEN REFRESH (OLA PARTY & TILIVE)
# ==========================================
IV = b'01234567'

def decrypt_des_ede(ciphertext_b64, key):
    if not DES3:
        return None
    try:
        key_bytes = key.encode('utf-8').ljust(24, b'\0')[:24]
        cipher = DES3.new(key_bytes, DES3.MODE_CBC, IV)
        return unpad(cipher.decrypt(base64.b64decode(ciphertext_b64)), DES3.block_size).decode('utf-8')
    except Exception:
        return None

def encrypt_des_ede(plaintext, key):
    if not DES3:
        return None
    try:
        key_bytes = key.encode('utf-8').ljust(24, b'\0')[:24]
        cipher = DES3.new(key_bytes, DES3.MODE_CBC, IV)
        return base64.b64encode(cipher.encrypt(pad(plaintext.encode('utf-8'), DES3.block_size))).decode('utf-8')
    except Exception:
        return None

def refresh_token_by_app(current_token, decryption_key, device_id, app_type="olaparty"):
    if not current_token or not decryption_key:
        return None
    app_type = normalize_app_type(app_type)
    parts = unquote(current_token).split(',')
    if len(parts) < 2:
        return None
    c_auth, s_t_old = parts[0], parts[1]
    dec_payload = decrypt_des_ede(c_auth, decryption_key)
    if not dec_payload:
        return None
    try:
        uid = json.loads(dec_payload).get("uuid")
    except Exception:
        return None

    seq_ms = str(int(time.time() * 1000))

    if app_type == "tilive":
        url = "https://i.tilike.net/uaas/login/refreshAuth"
        headers = {
            'host': 'i.tilike.net',
            'x-deviceid': device_id,
            'x-ostype': 'android',
            'x-buildcode': '827',
            'x-reg-country': 'in',
            'x-app-name': 'tilive',
            'x-app-channel': 'official',
            'x-simciso': 'in',
            'x-apk-abi': 'abi64',
            'x-auth-token': current_token,
            'x-devicetype': 'Google Pixel 5',
            'x-app-ver': '56000',
            'x-lang': 'en_in',
            'x-app-real-ver': '56000',
            'x-olaparty-ver': '56000',
            'content-type': 'application/x-www-form-urlencoded',
            'x-cpuarch': 'aarch64',
            'x-os-ver': '14',
            'x-app-lastver': '',
            'x-client-net': '1',
            'x-pcid': '1152921504632239295',
            'seqid': seq_ms,
            'x-region': 'IN',
            'x-sdk-ver': '25',
            'user-agent': 'com.party.tilive/827 (Linux; U; Android 14; en_IN; Pixel 4; Build/RQ3A.211001.001; Cronet/93.0.4533.0)',
            'accept-encoding': 'gzip, deflate'
        }
        data = {
            'uid': uid,
            'appId': 'ikxd',
            'c_auth': c_auth,
            's_t': s_t_old,
            'manual': 'false',
            'app': 'tilive'
        }
    else:
        url = "https://i.olaparty.com/uaas/login/refreshAuth"
        headers = {
            'host': 'i.olaparty.com',
            'x-deviceid': device_id,
            'x-ostype': 'android',
            'x-buildcode': '3661',
            'x-reg-country': 'in',
            'x-app-name': 'olaparty',
            'x-app-channel': 'official',
            'x-simciso': 'in',
            'x-apk-abi': 'abi64',
            'x-auth-token': current_token,
            'x-devicetype': 'Google Pixel 5',
            'x-app-ver': '56000',
            'x-lang': 'en_in',
            'x-app-real-ver': '56000',
            'x-olaparty-ver': '56000',
            'content-type': 'application/x-www-form-urlencoded',
            'x-cpuarch': 'aarch64',
            'x-os-ver': '14',
            'x-app-lastver': '',
            'x-client-net': '1',
            'x-pcid': '1152921504632239295',
            'seqid': seq_ms,
            'x-region': 'IN',
            'x-sdk-ver': '25',
            'user-agent': 'com.live.party/3661 (Linux; U; Android 14; en_IN; Pixel 5; Build/RQ3A.211001.001; Cronet/93.0.4533.0)',
            'accept-encoding': 'gzip, deflate'
        }
        data = {
            'uid': uid,
            'appId': 'ikxd',
            'c_auth': c_auth,
            's_t': s_t_old,
            'manual': 'false',
            'app': 'olaparty'
        }

    try:
        resp = requests.post(url, data=data, headers=headers, timeout=12)
        res_json = resp.json()
        node = res_json.get("data", {})
        s_session = res_json.get("s_session") or node.get("s_session")
        s_t_new = res_json.get("s_t") or node.get("s_t")
        if not s_session or not s_t_new:
            return None
    except Exception:
        return None

    dec_sess = decrypt_des_ede(s_session, decryption_key)
    if not dec_sess:
        return None
    try:
        sess = json.loads(dec_sess)
        new_uuid = sess.get("uuid")
        new_key = sess.get("sSessionKey")
    except Exception:
        return None

    new_payload = json.dumps({"uuid": new_uuid, "timestamp": int(time.time() * 1000)}, separators=(',', ':'))
    enc_p1 = encrypt_des_ede(new_payload, new_key)
    if not enc_p1:
        return None
    return {
        "token": quote(f"{enc_p1},{s_t_new}", safe=''),
        "session_key": new_key,
        "uid": str(new_uuid)
    }

# ==========================================
# 🔗 2. ROOM LINK / CID RESOLVER
# ==========================================
CID_STRICT_RE = re.compile(r'C_\d+_V[12]_[A-Za-z0-9_]+')
CID_LOOSE_RE = re.compile(r'C_\d+_[A-Za-z0-9_]+')
URL_RE = re.compile(r'https?://[^\s,"\'\<\>]+')

def extract_cid_from_text(text):
    if not text:
        return None
    decoded = unquote(text)
    m = CID_STRICT_RE.search(decoded)
    if m:
        return m.group(0).upper()
    m2 = CID_LOOSE_RE.search(decoded)
    return m2.group(0).upper() if m2 else None

def resolve_room_cid(raw_text):
    cid = extract_cid_from_text(raw_text)
    if cid:
        return cid
    url_match = URL_RE.search(raw_text or "")
    if not url_match:
        return None
    try:
        res = requests.get(
            url_match.group(0),
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 16; Mobile) AppleWebKit/537.36"},
            allow_redirects=True,
            timeout=12,
            verify=False
        )
        cid = extract_cid_from_text(res.url)
        if cid:
            return cid
        for h in res.history:
            cid = extract_cid_from_text(h.headers.get("Location", ""))
            if cid:
                return cid
        return extract_cid_from_text(res.text)
    except Exception:
        return None

# ==========================================
# 🔧 3. STATE, PARSER & HELPERS
# ==========================================
def make_bot_id(uid, token):
    base = str(uid).strip() if str(uid).strip() else token
    return hashlib.md5(base.encode("utf-8")).hexdigest()[:10]

def get_effective_device_id(entry, tab_id):
    if (entry.get("device_id") or "").strip():
        return entry["device_id"].strip()
    tab_did = (TABS.get(str(tab_id), {}).get("device_id") or "").strip()
    return tab_did if tab_did else GLOBAL_DEVICE_ID

def save_state():
    with DB_LOCK:
        try:
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"global_device_id": GLOBAL_DEVICE_ID, "tabs": TABS}, f, ensure_ascii=False, indent=2)
            os.replace(tmp, STATE_FILE)
        except Exception as e:
            print(f"State Save Error: {e}")

def ensure_default_tabs():
    if "1" not in TABS:
        TABS["1"] = {"name": "Tab 1", "app_type": "olaparty", "room": "", "device_id": "", "tokens": []}
    if "2" not in TABS:
        TABS["2"] = {"name": "Tab 2", "app_type": "tilive", "room": "", "device_id": "", "tokens": []}
    # Purani saved state me agar app_type missing ho to set kar dein
    TABS["1"]["app_type"] = normalize_app_type(TABS["1"].get("app_type") or "olaparty")
    TABS["2"]["app_type"] = normalize_app_type(TABS["2"].get("app_type") or "tilive")
    for tid, tab in TABS.items():
        if "app_type" not in tab:
            tab["app_type"] = "tilive" if tid == "2" else "olaparty"

def load_state():
    global GLOBAL_DEVICE_ID, TABS
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                GLOBAL_DEVICE_ID = data.get("global_device_id") or GLOBAL_DEVICE_ID
                if isinstance(data.get("tabs"), dict):
                    TABS = data["tabs"]
        except Exception:
            pass
    ensure_default_tabs()

def parse_raw_tokens(raw_text, batch_device_id="", app_type="olaparty"):
    entries = []
    text = (raw_text or "").strip()
    batch_device_id = (batch_device_id or "").strip()
    forced_app = normalize_app_type(app_type)
    if not text:
        return entries

    now = time.time()
    if text.startswith("{") or text.startswith("["):
        try:
            parsed = json.loads(text)
            items = parsed.get("accountInfos", []) if isinstance(parsed, dict) else parsed
            if isinstance(items, dict):
                items = [items]
            for it in items:
                if isinstance(it, dict) and it.get("token"):
                    tok = str(it["token"]).strip()
                    uid = str(it.get("uuid") or it.get("uid") or "").strip()
                    vid = str(it.get("vid") or "").strip()
                    name = str(it.get("userName") or "").strip()
                    skey = str(it.get("sessionKey") or "").strip()
                    did = str(it.get("deviceId") or it.get("device_id") or batch_device_id).strip()
                    entries.append({
                        "id": make_bot_id(uid, tok),
                        "token": tok,
                        "sessionKey": skey,
                        "uid": uid,
                        "vid": vid,
                        "userName": name,
                        "device_id": did,
                        "app_type": forced_app,
                        "last_refresh": now
                    })
            if entries:
                return entries
        except Exception:
            pass

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        uid, did, tok = "", batch_device_id, ""
        if "uaasCookie=" in line:
            tok = line.split("uaasCookie=", 1)[1].split(";", 1)[0].strip()
            if "hagouid=" in line:
                uid = line.split("hagouid=", 1)[1].split(";", 1)[0].strip()
            if "ho-did=" in line:
                did = line.split("ho-did=", 1)[1].split(";", 1)[0].strip()
        elif "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3:
                uid, tok, did = parts[0], parts[1], (parts[2] or batch_device_id)
            elif len(parts) == 2:
                if parts[0].isdigit():
                    uid, tok = parts[0], parts[1]
                else:
                    tok, did = parts[0], (parts[1] or batch_device_id)
        else:
            tok = line
        if tok:
            entries.append({
                "id": make_bot_id(uid, tok),
                "token": tok,
                "sessionKey": "",
                "uid": uid,
                "vid": "",
                "userName": "",
                "device_id": did,
                "app_type": forced_app,
                "last_refresh": now
            })
    return entries

# ==========================================
# 📡 4. UPDATED HEX PACKETS (DEC 2026 HEARTBEAT)
# ==========================================
def encode_varint(value):
    out = []
    while value > 127:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)

def string_to_hex_spaced(text_str):
    raw_hex = str(text_str).encode('utf-8').hex().upper()
    return " ".join([raw_hex[i:i+2] for i in range(0, len(raw_hex), 2)])

def cid_to_varint_hex(num_str, target_length=6):
    try:
        number = int(num_str)
        encoded_bytes = []
        while True:
            byte = number & 0x7F
            number >>= 7
            if number > 0:
                byte |= 0x80
                encoded_bytes.append(byte)
            else:
                encoded_bytes.append(byte)
                break
        while len(encoded_bytes) < target_length:
            last = encoded_bytes.pop()
            encoded_bytes.append(last | 0x80)
            encoded_bytes.append(0x00)
        return ' '.join([f'{b:02X}' for b in encoded_bytes]).upper()
    except Exception:
        return None

def determine_version(room_id):
    return "V1" if "_V1_" in room_id else "V2"

def get_v1_enter_packet(room_id):
    id_bytes = room_id.encode('utf-8')
    id_len = encode_varint(len(id_bytes))
    p1 = bytes.fromhex("0A880150001800621D0A06582D506369641213313135323932313530343631323830323734392205656E5F696E3A0D4368616E6E656C2E456E746572480132")
    p2 = bytes.fromhex("10B0F3C798C6330A196E65742E696861676F2E6368616E6E656C2E7372762E6D67724205302E302E301A")
    inner_payload = bytes.fromhex("9802000A") + id_len + id_bytes + bytes.fromhex("721C120231351A07616172636836340A0A3233313144524B34384928CD585A00AA02360A1D1A0761617263683634100828F0BBCC0120C0A386010A064D543638393722065869616F6D691A0A3233313144524B34384910CD58FA01280A002200520231315A01326201311216313737313138383634383336343432393038323532311A008A0206080018001000A002005200F001001A8602DA0201319A070131320131E807005A030A0131B8060160009002010A0131FA030131900500F2030131C00700C80700D0070050011801C80200900301F80101C00601980281A004F00601A80600EA0601318A05061201310A0131AA080131E00301A00101B80801A80501C80800C00801800201A0050182040131EA030131B004019805012A0131A80700980300D80801A801012001B80401980800B2010131900800120131A00401900400880401B00601DA060131D00601B00800C80601F8060082050131F00101D20233980200900300A80100800200800500A80500900200D80300980300F80100B00100E80100A001000A0131880200E00100D801006800E00201880201102D82019A01180040001235F09D9983F09D998AF09D9989F09D9980F09D9994C2B0F09F87B2E2808CF09D998AF09D998AF09D9989F09FA9B553544152F09F97BD3000200128000A5768747470733A2F2F6F2D696E2E6F6C6170617274792E636F6D2F626C6F622F76322F616C692F696E2F302F312F6E732F323176353870792F7575726C2F343436363334333532365F313736353232343230362E6A706567900200")
    return p1 + id_len + id_bytes + p2 + encode_varint(len(inner_payload)) + inner_payload + bytes.fromhex("1000")

def get_v2_enter_packet(room_id):
    new_id_hex = room_id.encode('utf-8').hex()
    new_len_hex = format(len(room_id), '02x')
    prefix = "0A860150001800621D0A06582D506369641213313135323932313530343631343034313330332205656E5F696E3A0D4368616E6E656C2E456E746572480132"
    middle = "1087F0A7DDBC330A196E65742E696861676F2E6368616E6E656C2E7372762E6D67724205302E302E301AC0049802000A"
    suffix = "721C120231351A07616172636836340A0A3233313144524B34384928CD585A00AA02360A1D1A0761617263683634100828F0BBCC0120C0A386010A064D543638393722065869616F6D691A0A3233313144524B34384910CD58FA012D0A002200520231335A022D3162022D311219313736383634383437323536343138373932393039373133331A008A0206080018001000A002005200F001001A8302DA0201319A070131320131E807005A030A0131B8060160009002010A0131FA030131900500F2030131C00700C80700D0070050011801C80200900301F80101C00601980281A004F00601A80600EA0601318A05061201310A0131AA080131E00301A00101B80801A80501C80800C00801800201A0050182040131EA030131B004019805012A0131A80700980300A801012001B80401980800B2010131900800120131A00401900400880401B00601DA060131D00601B00800C80601F8060082050131F00101D20233980200900300A80100800200800500A80500900200D80300980300F80100B00100E80100A001000A0131880200E00100D801006800E00201880201100B82017318004000120E4D6163204F53202841646D696E293000200128000A5768747470733A2F2F6F2D696E2E6F6C6170617274792E636F6D2F626C6F622F76322F616C692F696E2F302F312F6E732F323176353870792F7575726C2F343436363334333532365F313736353232343230362E6A7065679002001000"
    return bytes.fromhex(f"{prefix}{new_len_hex}{new_id_hex}{middle}{new_len_hex}{new_id_hex}{suffix}")

def get_v1_sit_packet(room_id):
    room_bytes = room_id.encode('utf-8')
    room_len = encode_varint(len(room_bytes))
    route_inner = bytes.fromhex("50001800621D0A06582D506369641213313135323932313530343632363133383138322205656E5F696E3A0F4368616E6E656C2E536974646F776E480132") + room_len + room_bytes + bytes.fromhex("10") + encode_varint(int(time.time() * 1000)) + bytes.fromhex("0A196E65742E696861676F2E6368616E6E656C2E7372762E6D67724205302E302E30")
    pay_inner = bytes.fromhex("0A") + room_len + room_bytes + bytes.fromhex("10FFFFFFFFFFFFFFFFFF01")
    return bytes.fromhex("0A") + encode_varint(len(route_inner)) + route_inner + bytes.fromhex("1A") + encode_varint(len(pay_inner)) + pay_inner + bytes.fromhex("1000")

def get_v2_sit_packet(room_id):
    id_hex = room_id.encode('utf-8').hex()
    len_hex = format(len(room_id), '02x')
    prefix = "0A880150001800621D0A06582D506369641213313135323932313530343631323830323734392205656E5F696E3A0F4368616E6E656C2E536974646F776E480132"
    middle = "109DCBFD96C3330A196E65742E696861676F2E6368616E6E656C2E7372762E6D67724205302E302E301A2D0A"
    return bytes.fromhex(f"{prefix}{len_hex}{id_hex}{middle}{len_hex}{id_hex}10FFFFFFFFFFFFFFFFFF011000")

def get_v1_mute_packet(room_id, bot_uid, seat_index):
    room_bytes = room_id.encode('utf-8')
    room_len = encode_varint(len(room_bytes))
    route_inner = bytes.fromhex("50001800621D0A06582D506369641213313135323932313530343632363133383138322205656E5F696E3A0E4368616E6E656C2E5365744D6963480132") + room_len + room_bytes + bytes.fromhex("10") + encode_varint(int(time.time() * 1000)) + bytes.fromhex("0A196E65742E696861676F2E6368616E6E656C2E7372762E6D67724205302E302E30")
    inner_suffix = bytes.fromhex("1000180128") + encode_varint(seat_index) + bytes.fromhex("20") + encode_varint(int(bot_uid))
    pay_inner = bytes.fromhex("0A") + room_len + room_bytes + inner_suffix
    return bytes.fromhex("0A") + encode_varint(len(route_inner)) + route_inner + bytes.fromhex("1A") + encode_varint(len(pay_inner)) + pay_inner + bytes.fromhex("1000")

def generate_heartbeat_packet(target_cid):
    target_cid_clean = target_cid.strip()
    new_cid_hex = string_to_hex_spaced(target_cid_clean)
    new_time_varint = cid_to_varint_hex(str(int(time.time() * 1000)), 6)
    base_hex = (
        "0A 50 50 00 18 00 22 05 65 6E 5F 69 6E 3A 14 42 61 73 65 4F 6E 6C 69 6E 65 2E 48 65 61 72 74 42 65 61 74 48 01 32 00 "
        "10 C5 8F AE 94 AA 34 "
        "0A 1B 6E 65 74 2E 69 68 61 67 6F 2E 6F 6E 6C 69 6E 65 2E 73 72 76 2E 6F 6E 6C 69 6E 65 42 05 30 2E 30 2E 30 "
        "1A 84 01 18 00 22 7E 0A 06 72 6F 6F 6D 69 64 12 74 "
        "43 5F 31 39 34 36 37 39 33 37 33 33 39 38 33 35 39 35 39 30 34 5F 56 32 5F 49 4E 5F 30 5F 49 4E "
        "7C 63 68 61 74 7C 31 37 39 38 30 32 33 33 32 32 31 33 32 32 31 39 31 39 36 36 39 32 7C 30 7C 31 30 7C 7C 32 7C 7C 7C 7C "
        "30 7C 30 7C 30 7C 30 7C 31 7C 33 7C 30 7C 31 35 30 30 38 7C 30 7C 30 7C 7C 7C 30 7C 7C 7C 31 7C 30 7C 7C 31 7C 7C 7C 7C 7C 7C 7C 7C 10 00 10 00"
    )
    old_cid_hex = string_to_hex_spaced("C_1946793733983595904_V2_IN_0_IN")
    base_hex = base_hex.replace(old_cid_hex, new_cid_hex)
    if new_time_varint:
        base_hex = base_hex.replace("C5 8F AE 94 AA 34", new_time_varint)
    return bytes.fromhex(base_hex.replace(" ", ""))

# ==========================================
# 🤖 5. 24-HOUR BOT ENGINE (NO 15-MIN RE-ENTER)
# ==========================================
def enter_sit_mute(ws, room_id, bot_uid):
    r_version = determine_version(room_id)
    ws.send(get_v1_enter_packet(room_id) if r_version == "V1" else get_v2_enter_packet(room_id), opcode=websocket.ABNF.OPCODE_BINARY)
    time.sleep(1)
    ws.send(get_v1_sit_packet(room_id) if r_version == "V1" else get_v2_sit_packet(room_id), opcode=websocket.ABNF.OPCODE_BINARY)
    time.sleep(2.2)
    if bot_uid and str(bot_uid).isdigit():
        for s in range(0, 16):
            ws.send(get_v1_mute_packet(room_id, bot_uid, s), opcode=websocket.ABNF.OPCODE_BINARY)
            time.sleep(0.02)
    ws.send(generate_heartbeat_packet(room_id), opcode=websocket.ABNF.OPCODE_BINARY)

def enter_room_only(ws, room_id):
    r_version = determine_version(room_id)
    ws.send(get_v1_enter_packet(room_id) if r_version == "V1" else get_v2_enter_packet(room_id), opcode=websocket.ABNF.OPCODE_BINARY)
    time.sleep(0.5)
    ws.send(generate_heartbeat_packet(room_id), opcode=websocket.ABNF.OPCODE_BINARY)

def stop_bot(bot_id):
    with DB_LOCK:
        info = BOT_REGISTRY.pop(bot_id, None)
        if info:
            info["stop_event"].set()
            if info.get("ws"):
                try:
                    info["ws"].close()
                except Exception:
                    pass

def start_bot(entry, tab_id, assigned_room):
    bot_id = entry["id"]
    stop_event = threading.Event()
    stop_bot(bot_id)

    with DB_LOCK:
        BOT_REGISTRY[bot_id] = {
            "entry": entry,
            "tab_id": str(tab_id),
            "status": "CONNECTING",
            "room": assigned_room,
            "room_ver": 0,
            "last_seated_room": None,
            "stop_event": stop_event,
            "ws": None,
            "fails": 0,
            "last_hb": 0.0
        }

    def connect_ws():
        while not stop_event.is_set():
            conn_closed = threading.Event()
            with DB_LOCK:
                bot_token = entry["token"].strip()
                bot_device_id = get_effective_device_id(entry, tab_id)
                app_type = normalize_app_type(entry.get("app_type") or TABS.get(str(tab_id), {}).get("app_type", "olaparty"))

            def on_open(ws):
                def run():
                    with DB_LOCK:
                        if bot_id not in BOT_REGISTRY:
                            return
                        BOT_REGISTRY[bot_id]["status"] = "ONLINE"
                        BOT_REGISTRY[bot_id]["fails"] = 0
                        current_room = BOT_REGISTRY[bot_id]["room"]
                        applied_ver = BOT_REGISTRY[bot_id]["room_ver"]
                        last_seated = BOT_REGISTRY[bot_id].get("last_seated_room")

                    try:
                        if current_room:
                            if last_seated != current_room:
                                enter_sit_mute(ws, current_room, entry.get("uid", ""))
                                last_seated = current_room
                                with DB_LOCK:
                                    if bot_id in BOT_REGISTRY:
                                        BOT_REGISTRY[bot_id]["last_seated_room"] = current_room
                                        BOT_REGISTRY[bot_id]["last_hb"] = time.time()
                            else:
                                enter_room_only(ws, current_room)
                                with DB_LOCK:
                                    if bot_id in BOT_REGISTRY:
                                        BOT_REGISTRY[bot_id]["last_hb"] = time.time()

                        hb_timer = 0
                        while not stop_event.is_set() and not conn_closed.is_set():
                            time.sleep(5)
                            if stop_event.is_set() or conn_closed.is_set():
                                break
                            hb_timer += 5
                            with DB_LOCK:
                                info = BOT_REGISTRY.get(bot_id, {})
                                target_room = info.get("room", current_room)
                                target_ver = info.get("room_ver", applied_ver)

                            if target_room and (target_room != current_room or target_ver != applied_ver):
                                is_new = (target_room != last_seated)
                                current_room, applied_ver = target_room, target_ver
                                if is_new:
                                    enter_sit_mute(ws, current_room, entry.get("uid", ""))
                                    last_seated = current_room
                                    with DB_LOCK:
                                        if bot_id in BOT_REGISTRY:
                                            BOT_REGISTRY[bot_id]["last_seated_room"] = current_room
                                else:
                                    enter_room_only(ws, current_room)
                                with DB_LOCK:
                                    if bot_id in BOT_REGISTRY:
                                        BOT_REGISTRY[bot_id]["last_hb"] = time.time()
                                hb_timer = 0
                            elif hb_timer >= HEARTBEAT_INTERVAL and current_room:
                                ws.send(generate_heartbeat_packet(current_room), opcode=websocket.ABNF.OPCODE_BINARY)
                                with DB_LOCK:
                                    if bot_id in BOT_REGISTRY:
                                        BOT_REGISTRY[bot_id]["last_hb"] = time.time()
                                hb_timer = 0
                    except Exception:
                        pass
                    finally:
                        conn_closed.set()
                        try:
                            ws.close()
                        except Exception:
                            pass
                threading.Thread(target=run, daemon=True).start()

            def on_close(ws, *_):
                conn_closed.set()

            start_ts = time.time()
            ws_id = int(time.time() * 1000)

            if app_type == "tilive":
                ws_url = f"wss://api.tilike.net/ikxd_cproxy?token={bot_token}"
                headers = [
                    "Pragma: no-cache",
                    "Cache-Control: no-cache",
                    f"X-Request-WsId: {ws_id}",
                    "X-OsType: android",
                    f"X-DeviceId: {bot_device_id}",
                    "X-Reg-Country: in",
                    "X-BuildCode: 827",
                    "X-App-Name: tilive",
                    "X-App-Channel: official",
                    "X-SimCIso: in",
                    "X-Apk-Abi: abi64",
                    "X-DeviceType: Google Pixel 4",
                    f"X-Auth-Token: {bot_token}",
                    "X-App-Ver: 56000",
                    "X-Lang: en_in",
                    "X-App-Real-Ver: 56000",
                    "X-OlaParty-Ver: 56000",
                    "X-Last-Seqid: 0",
                    "X-CpuArch: aarch64",
                    "X-Os-Ver: 14",
                    "X-App-LastVer: ",
                    "X-Client-Net: 1",
                    "X-Region: IN",
                    "X-Sdk-Ver: 25",
                    "Content-Encoding: gzip",
                    "Origin: wss://api.tilike.net",
                    "User-Agent: com.party.tilive/827 (Linux; U; Android 14; en_IN; Pixel 4; Build/RQ3A.211001.001; Cronet/93.0.4533.0)",
                    "Accept-Encoding: gzip, deflate"
                ]
            else:
                ws_url = f"wss://api.olaparty.com/ikxd_cproxy?token={bot_token}"
                headers = [
                    "Pragma: no-cache",
                    "Cache-Control: no-cache",
                    f"X-Request-WsId: {ws_id}",
                    "X-OsType: android",
                    f"X-DeviceId: {bot_device_id}",
                    "X-Reg-Country: in",
                    "X-BuildCode: 3661",
                    "X-App-Name: olaparty",
                    "X-App-Channel: official",
                    "X-SimCIso: in",
                    "X-Apk-Abi: abi64",
                    "X-DeviceType: Google Pixel 5",
                    f"X-Auth-Token: {bot_token}",
                    "X-App-Ver: 56000",
                    "X-Lang: en_in",
                    "X-App-Real-Ver: 56000",
                    "X-OlaParty-Ver: 56000",
                    "X-Last-Seqid: 0",
                    "X-CpuArch: aarch64",
                    "X-Os-Ver: 14",
                    "X-App-LastVer: ",
                    "X-Client-Net: 1",
                    "X-Region: IN",
                    "X-Sdk-Ver: 25",
                    "Content-Encoding: gzip",
                    "Origin: wss://api.olaparty.com",
                    "User-Agent: com.live.party/3661 (Linux; U; Android 14; en_IN; Pixel 4; Build/RQ3A.211001.001; Cronet/93.0.4533.0)",
                    "Accept-Encoding: gzip, deflate"
                ]

            ws = websocket.WebSocketApp(ws_url, header=headers, on_open=on_open, on_close=on_close)
            with DB_LOCK:
                if bot_id in BOT_REGISTRY:
                    BOT_REGISTRY[bot_id]["ws"] = ws
            ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})
            conn_closed.set()

            if stop_event.is_set():
                break
            with DB_LOCK:
                if bot_id in BOT_REGISTRY:
                    BOT_REGISTRY[bot_id]["fails"] = BOT_REGISTRY[bot_id]["fails"] + 1 if (time.time() - start_ts) < 10 else 0
                    if BOT_REGISTRY[bot_id]["fails"] >= 4:
                        BOT_REGISTRY[bot_id]["status"] = "EXPIRED"
                        break
                    BOT_REGISTRY[bot_id]["status"] = "CONNECTING"
            time.sleep(5)

    threading.Thread(target=connect_ws, daemon=True).start()

def staggered_refresh_worker():
    while True:
        time.sleep(STAGGER_REFRESH_CHECK)
        now = time.time()
        target = None
        target_tab = None
        with DB_LOCK:
            for tid, tab in TABS.items():
                for t in tab.get("tokens", []):
                    if t.get("sessionKey") and (now - float(t.get("last_refresh", 0))) >= TOKEN_REFRESH_LIFETIME:
                        target = t
                        target_tab = tid
                        break
                if target:
                    break
        if target and target_tab:
            did = get_effective_device_id(target, target_tab)
            app_type = normalize_app_type(target.get("app_type") or TABS.get(target_tab, {}).get("app_type", "olaparty"))
            res = refresh_token_by_app(target["token"], target["sessionKey"], did, app_type=app_type)
            if res:
                with DB_LOCK:
                    target["token"] = res["token"]
                    target["sessionKey"] = res["session_key"]
                    target["last_refresh"] = time.time()
                save_state()
                rm = TABS.get(target_tab, {}).get("room", "")
                start_bot(target, target_tab, rm)
            else:
                with DB_LOCK:
                    target["last_refresh"] = time.time()

# ==========================================
# 🌐 6. HTML TEMPLATES
# ==========================================
LOGIN_HTML = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Login - Ola Party Tab Panel</title>
<style>
body{font-family:system-ui,sans-serif;background:#0b1120;color:#fff;display:flex;justify-content:center;align-items:center;min-height:100vh;margin:0;padding:14px}
.card{background:#131c2e;padding:24px;border-radius:12px;width:100%;max-width:330px;border:1px solid #334155}
input,button{width:100%;padding:10px;margin:7px 0;border-radius:6px;border:none;box-sizing:border-box;font-size:13px}
input{background:#0f172a;color:#fff;border:1px solid #334155}
button{background:#10b981;color:#fff;font-weight:bold;cursor:pointer}
.btn-reset{background:#334155;color:#cbd5e1;margin-top:4px}
.msg{background:#065f46;padding:8px;border-radius:6px;font-size:12px;margin-bottom:8px;text-align:center}
.err{background:#7f1d1d;padding:8px;border-radius:6px;font-size:12px;margin-bottom:8px;text-align:center}
</style></head>
<body><div class="card">
  <h3 style="margin-top:0;text-align:center">🔐 Ola Party Tabbed Panel</h3>
  {% if msg %}<div class="msg">{{ msg }}</div>{% endif %}
  {% if err %}<div class="err">{{ err }}</div>{% endif %}
  <form method="post" action="/">
    <input type="password" name="key" placeholder="Admin Password" required>
    <button type="submit">Unlock Panel</button>
  </form>
  <button type="button" class="btn-reset" onclick="document.getElementById('resetBox').style.display='block'">🔄 Reset Password</button>
  <form id="resetBox" method="post" action="/reset_password" style="display:none;margin-top:12px;border-top:1px solid #334155;padding-top:10px">
    <input type="password" name="security_password" placeholder="🔒 Security Password (lucky786)" required>
    <input type="password" name="new_password" placeholder="New Admin Password" required>
    <button type="submit" style="background:#f59e0b;color:#000">Save New Password</button>
  </form>
</div></body></html>"""

DASHBOARD_HTML = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ola Party Single-Server Tab Panel</title>
<style>
body{font-family:system-ui,sans-serif;background:#0b1120;color:#e2e8f0;margin:0;padding:12px}
.topbar{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;background:#131c2e;padding:12px 16px;border-radius:12px;border:1px solid #334155;margin-bottom:12px}
.tab-bar{display:flex;flex-wrap:nowrap;overflow-x:auto;gap:8px;align-items:center;padding-bottom:6px;margin-bottom:12px}
.tab-btn{white-space:nowrap;background:#1e293b;color:#cbd5e1;border:1px solid #334155;padding:9px 15px;border-radius:9px;text-decoration:none;font-size:13px;font-weight:600;display:inline-flex;align-items:center;gap:6px}
.tab-btn.active{background:#3b82f6;color:#fff;border-color:#60a5fa}
.tab-btn.tab-olaparty.active{background:#4f46e5;border-color:#818cf8}
.tab-btn.tab-tilive.active{background:#ea580c;border-color:#fb923c}
.tab-add{white-space:nowrap;background:#10b981;color:#fff;border:none;padding:9px 14px;border-radius:9px;font-size:13px;font-weight:700;cursor:pointer}
.panel{background:#131c2e;border:1px solid #334155;border-radius:12px;padding:16px;max-width:1040px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:12px}
.box{background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:12px}
.box-ola{border-color:#6366f1}
.box-tilive{border-color:#f97316}
.box h4{margin:0 0 8px 0;font-size:13px;color:#93c5fd}
input,textarea{width:100%;padding:8px;background:#131c2e;color:#fff;border:1px solid #334155;border-radius:6px;box-sizing:border-box;font-size:12px;margin-top:4px}
button,.btn{background:#3b82f6;color:#fff;border:none;padding:8px 12px;border-radius:6px;cursor:pointer;font-size:12px;font-weight:600;text-decoration:none;display:inline-block}
.btn-green{background:#10b981}.btn-amber{background:#f59e0b;color:#000}.btn-red{background:#ef4444}.btn-ola{background:#4f46e5}.btn-tilive{background:#ea580c}.btn-sm{padding:5px 8px;font-size:11px}
.row{display:flex;gap:6px;align-items:center;margin-top:6px;flex-wrap:wrap}
.msg{background:#065f46;padding:10px;border-radius:8px;margin-bottom:12px;font-size:13px}
table{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}
th,td{padding:8px;border-bottom:1px solid #1e293b;text-align:left;vertical-align:middle}
.ONLINE{color:#4ade80;font-weight:bold}.EXPIRED{color:#f87171;font-weight:bold}.CONNECTING{color:#facc15;font-weight:bold}
.pill{background:#0f172a;border:1px solid #334155;padding:4px 9px;border-radius:999px;font-size:11px}
.badge-app{font-size:10px;padding:2px 6px;border-radius:4px;font-weight:700;margin-left:4px;text-transform:uppercase}
.badge-olaparty{background:rgba(99,102,241,0.25);color:#a5b4fc;border:1px solid #6366f1}
.badge-tilive{background:rgba(249,115,22,0.25);color:#fdba74;border:1px solid #f97316}
.sub{font-size:11px;color:#94a3b8}
.modal{display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);align-items:center;justify-content:center;z-index:99;padding:14px}
.modal-box{background:#131c2e;border:1px solid #334155;border-radius:12px;padding:18px;width:100%;max-width:460px}
</style></head><body>
<div class="topbar">
  <div>
    <b>⚡ Ola Party + TiLive Single-Server Panel</b>
    <div class="sub">Tab 1: Ola Party &bull; Tab 2: TiLive &bull; HB: 30s &bull; GitHub Backup: 24h</div>
  </div>
  <div class="row" style="margin:0">
    <span class="pill">Total: <b>{{ stats.total }}</b></span>
    <span class="pill" style="color:#4ade80">Online: <b>{{ stats.online }}</b></span>
    <span class="pill" style="color:#f87171">Exp: <b>{{ stats.expired }}</b></span>
    <button type="button" class="btn-amber btn-sm" onclick="document.getElementById('dlModal').style.display='flex'">⬇️ Download JSON</button>
    <button type="button" class="btn btn-sm" onclick="document.getElementById('bkModal').style.display='flex'">💾 Backups ({{ backups|length }})</button>
    <a class="btn btn-red btn-sm" href="/logout">Logout</a>
  </div>
</div>

{% if msg %}<div class="msg">{{ msg }}</div>{% endif %}

<!-- Horizontal Tab Bar -->
<div class="tab-bar">
  {% for tid, t in tabs.items() %}
    {% set t_app = t.app_type if t.app_type else 'olaparty' %}
    <a class="tab-btn tab-{{ t_app }} {% if tid == active_tab %}active{% endif %}" href="/?tab={{ tid }}">
      {% if t_app == 'tilive' %}🟠{% else %}🟣{% endif %} {{ t.name }} ({{ t.tokens|length }})
    </a>
  {% endfor %}
  <button type="button" class="tab-add" onclick="document.getElementById('addTabModal').style.display='flex'">➕ Add Tab</button>
</div>

{% set cur = tabs.get(active_tab) %}
{% if cur %}
{% set cur_app = cur.app_type if cur.app_type else 'olaparty' %}
<div class="panel">
  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px">
    <h3 style="margin:0">
      {% if cur_app == 'tilive' %}🟠{% else %}🟣{% endif %} {{ cur.name }}
      <span class="badge-app badge-{{ cur_app }}">{{ 'TiLive' if cur_app == 'tilive' else 'Ola Party' }}</span>
      &nbsp;<span class="sub">Room: <code>{{ cur.room or 'Not Set' }}</code></span>
    </h3>
    <div class="row" style="margin:0">
      <a class="btn btn-amber btn-sm" href="/tab_reenter/{{ active_tab }}">🔄 Force Re-enter</a>
      {% if tabs|length > 1 %}
      <form method="post" action="/delete_tab/{{ active_tab }}" onsubmit="return confirm('{{ cur.name }} aur uski IDs delete karein?');" style="margin:0">
        <button type="submit" class="btn-red btn-sm">🗑️ Delete Tab</button>
      </form>
      {% endif %}
    </div>
  </div>

  <div class="grid2">
    <div class="box">
      <h4>🌍 Room Link / CID / VID (Same Link = Re-enter)</h4>
      <form method="post" action="/tab_set_room/{{ active_tab }}">
        <input type="text" name="room_input" value="{{ cur.room }}" placeholder="https://api.olaparty.com/d/... ya C_..." required>
        <div class="row"><button type="submit" class="btn-green">🚀 Set / Enter Room</button></div>
      </form>
    </div>

    <div class="box">
      <h4>📱 Tab Default Device ID</h4>
      <form method="post" action="/tab_set_device/{{ active_tab }}">
        <input type="text" name="device_id" value="{{ cur.device_id }}" placeholder="Blank = Global ({{ global_did[:12] }}...)">
        <div class="row"><button type="submit" class="btn-amber">💾 Save Tab Device ID</button></div>
      </form>
    </div>
  </div>

  <!-- Dedicated Upload Box based on Tab's App Type -->
  <div class="box {% if cur_app == 'tilive' %}box-tilive{% else %}box-ola{% endif %}" style="margin-bottom:12px">
    {% if cur_app == 'tilive' %}
      <h4 style="color:#fdba74">🟠 TiLive Accounts Upload (Refresh: i.tilike.net | WSS: api.tilike.net)</h4>
    {% else %}
      <h4 style="color:#a5b4fc">🟣 Ola Party Accounts Upload (Refresh: i.olaparty.com | WSS: api.olaparty.com)</h4>
    {% endif %}
    <form method="post" action="/tab_upload/{{ active_tab }}" enctype="multipart/form-data">
      <input type="hidden" name="app_type" value="{{ cur_app }}">
      <input type="file" name="token_file" accept=".json,.txt">
      <textarea name="tokens_text" rows="3" placeholder='Paste accounts.json: {"accountInfos":[...]}'></textarea>
      <div class="row">
        <input type="password" name="security_password" placeholder="🔒 Security Password (lucky786)" required style="flex:1">
        <button type="submit" name="mode" value="merge" class="btn-green">➕ Add (Merge)</button>
        <button type="submit" name="mode" value="override" class="btn-amber" onclick="return confirm('Is tab ke purane tokens Override ho jayenge. Continue?');">⚠️ Override All</button>
      </div>
    </form>
  </div>

  <div class="box" style="overflow-x:auto">
    <h4>📋 {{ cur.name }} IDs List ({{ cur.tokens|length }})</h4>
    <table>
      <tr><th>#</th><th>Name / App / UID / VID</th><th>Device ID</th><th>Status</th><th>Action</th></tr>
      {% for tok in cur.tokens %}
      {% set b = registry.get(tok.id, {}) %}
      {% set atype = tok.app_type if tok.app_type else cur_app %}
      <tr>
        <td>{{ loop.index }}</td>
        <td>
          <b>{{ tok.userName if tok.userName else (tok.uid or tok.id) }}</b>
          <span class="badge-app badge-{{ atype }}">{{ 'TiLive' if atype == 'tilive' else 'Ola Party' }}</span><br>
          <span class="sub">UID: <code>{{ tok.uid or 'N/A' }}</code> | VID: <code>{{ tok.vid or 'N/A' }}</code></span>
        </td>
        <td>
          <form method="post" action="/bot_set_device/{{ active_tab }}/{{ tok.id }}" class="row" style="margin:0">
            <input type="text" name="device_id" value="{{ tok.device_id }}" placeholder="Default: {{ (cur.device_id or global_did)[:12] }}..." style="width:170px;margin:0;padding:5px">
            <button type="submit" class="btn-amber btn-sm">Set</button>
          </form>
        </td>
        <td class="{{ b.get('status','STOPPED') }}">{{ b.get('status','STOPPED') }}</td>
        <td><a class="btn btn-red btn-sm" href="/bot_delete/{{ active_tab }}/{{ tok.id }}">✕</a></td>
      </tr>
      {% else %}
      <tr><td colspan="5" style="text-align:center;color:#64748b">Is tab me abhi koi account nahi hai.</td></tr>
      {% endfor %}
    </table>
  </div>
</div>
{% endif %}

<!-- Add Tab Modal (Asks Ola Party or TiLive) -->
<div id="addTabModal" class="modal">
  <div class="modal-box">
    <h4 style="margin-top:0">➕ Naya Tab Add Karein</h4>
    <p class="sub">Ye naya tab kis app ke liye banana hai? Choose karein:</p>
    <form method="post" action="/add_tab">
      <div class="row" style="gap:10px;margin-top:12px">
        <button type="submit" name="app_type" value="olaparty" class="btn-ola" style="flex:1;padding:12px">🟣 Ola Party Tab</button>
        <button type="submit" name="app_type" value="tilive" class="btn-tilive" style="flex:1;padding:12px">🟠 TiLive Tab</button>
      </div>
      <div class="row" style="margin-top:12px;justify-content:flex-end">
        <button type="button" class="btn-red btn-sm" onclick="document.getElementById('addTabModal').style.display='none'">Cancel</button>
      </div>
    </form>
  </div>
</div>

<!-- Download Security Modal -->
<div id="dlModal" class="modal">
  <div class="modal-box">
    <h4 style="margin-top:0">⬇️ Download accounts.json</h4>
    <p class="sub">Download karne ke liye security password enter karein.</p>
    <form method="post" action="/download_accounts">
      <input type="password" name="security_password" placeholder="🔒 Security Password (lucky786)" required>
      <div class="row">
        <button type="submit" class="btn-green">Download Now</button>
        <button type="button" class="btn-red" onclick="document.getElementById('dlModal').style.display='none'">Cancel</button>
      </div>
    </form>
  </div>
</div>

<!-- Backups & GitHub Modal -->
<div id="bkModal" class="modal">
  <div class="modal-box">
    <h4 style="margin-top:0">💾 Token Backups & GitHub Sync</h4>
    <div class="row" style="margin-bottom:10px">
      <form method="post" action="/backup_now" style="margin:0"><button type="submit" class="btn-green btn-sm">💾 Backup Now</button></form>
      <form method="post" action="/sync_github_now" style="margin:0"><button type="submit" class="btn-amber btn-sm">☁️ Upload GitHub Now</button></form>
      <button type="button" class="btn-red btn-sm" onclick="document.getElementById('bkModal').style.display='none'">Close</button>
    </div>
    <div style="max-height:220px;overflow-y:auto">
      {% for b in backups %}
      <div class="row" style="justify-content:space-between;border-bottom:1px solid #1e293b;padding:6px 0;font-size:11px">
        <span>{{ b.filename }} ({{ b.count }} IDs)</span>
        <form method="post" action="/restore_backup" style="margin:0" class="row">
          <input type="hidden" name="filename" value="{{ b.filename }}">
          <input type="password" name="security_password" placeholder="Pass" required style="width:75px;margin:0;padding:4px">
          <button type="submit" class="btn-amber btn-sm">Restore</button>
        </form>
      </div>
      {% else %}
      <div class="sub" style="text-align:center">Abhi koi backup nahi hai.</div>
      {% endfor %}
    </div>
  </div>
</div>
</body></html>"""

# ==========================================
# 🌐 7. FLASK ROUTES
# ==========================================
def is_authed():
    return session.get("authed") is True or request.args.get("key") == ADMIN_KEY

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        if request.form.get('key') == ADMIN_KEY:
            session['authed'] = True
            return redirect(url_for('home'))
        return render_template_string(LOGIN_HTML, err="❌ Galat Admin Password!", msg="")
    if not is_authed():
        return render_template_string(LOGIN_HTML, msg=request.args.get("msg", ""), err=request.args.get("err", ""))

    with DB_LOCK:
        ensure_default_tabs()
        active_tab = request.args.get("tab", next(iter(TABS.keys())))
        if active_tab not in TABS:
            active_tab = next(iter(TABS.keys()))
        stats = {"total": 0, "online": 0, "expired": 0}
        for t in TABS.values():
            for tok in t.get("tokens", []):
                stats["total"] += 1
                st = BOT_REGISTRY.get(tok["id"], {}).get("status", "STOPPED")
                if st == "ONLINE":
                    stats["online"] += 1
                elif st == "EXPIRED":
                    stats["expired"] += 1
        return render_template_string(
            DASHBOARD_HTML,
            tabs=TABS,
            active_tab=active_tab,
            registry=BOT_REGISTRY,
            global_did=GLOBAL_DEVICE_ID,
            stats=stats,
            backups=list_backups(),
            msg=request.args.get("msg", "")
        )

@app.route('/reset_password', methods=['POST'])
def reset_password():
    sec = request.form.get("security_password", "").strip()
    new_pw = request.form.get("new_password", "").strip()
    if sec != TOKEN_ACTION_PASSWORD:
        return render_template_string(LOGIN_HTML, err="❌ Galat Security Password!", msg="")
    if len(new_pw) < 4:
        return render_template_string(LOGIN_HTML, err="❌ Password kam se kam 4 characters ka rakhein.", msg="")
    save_admin_key(new_pw)
    session.clear()
    return render_template_string(LOGIN_HTML, msg="✅ Password reset ho gaya! Ab naye password se login karein.", err="")

@app.route('/download_accounts', methods=['POST'])
def download_accounts():
    if not is_authed():
        return "Unauthorized", 403
    if request.form.get("security_password", "").strip() != TOKEN_ACTION_PASSWORD:
        return redirect(url_for('home', msg="❌ Galat Security Password! Download cancel."))
    data = json.dumps(build_combined_accounts_json(), ensure_ascii=False, indent=2)
    return Response(
        data,
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=accounts.json"}
    )

@app.route('/backup_now', methods=['POST'])
def backup_now():
    if not is_authed():
        return "Unauthorized", 403
    fname = create_state_backup("manual")
    return redirect(url_for('home', msg=f"💾 Backup saved: {fname}" if fname else "⚠️ Backup save karne ke liye data nahi hai."))

@app.route('/sync_github_now', methods=['POST'])
def sync_github_now():
    if not is_authed():
        return "Unauthorized", 403
    ok, info = upload_accounts_to_github()
    return redirect(url_for('home', msg=f"☁️ {'Done: ' if ok else 'Failed: '}{info}"))

@app.route('/restore_backup', methods=['POST'])
def restore_backup():
    if not is_authed():
        return "Unauthorized", 403
    if request.form.get("security_password", "").strip() != TOKEN_ACTION_PASSWORD:
        return redirect(url_for('home', msg="❌ Galat Security Password! Restore cancel."))
    fname = os.path.basename(request.form.get("filename", "").strip())
    fpath = os.path.join(BACKUPS_DIR, fname)
    if not os.path.isfile(fpath):
        return redirect(url_for('home', msg="❌ Backup file nahi mili."))
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        global GLOBAL_DEVICE_ID, TABS
        create_state_backup("before_restore")
        with DB_LOCK:
            for bid in list(BOT_REGISTRY.keys()):
                stop_bot(bid)
            GLOBAL_DEVICE_ID = data.get("global_device_id") or GLOBAL_DEVICE_ID
            TABS = data.get("tabs", {})
            ensure_default_tabs()
        save_state()
        threading.Thread(target=boot, daemon=True).start()
        return redirect(url_for('home', msg=f"✅ Restored from {fname}!"))
    except Exception as e:
        return redirect(url_for('home', msg=f"❌ Restore error: {e}"))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/add_tab', methods=['POST'])
def add_tab():
    if not is_authed():
        return "Unauthorized", 403
    app_type = normalize_app_type(request.form.get("app_type", "olaparty"))
    label = "TiLive" if app_type == "tilive" else "Ola Party"
    with DB_LOCK:
        next_num = max([int(k) for k in TABS.keys() if k.isdigit()] or [0]) + 1
        tid = str(next_num)
        TABS[tid] = {"name": f"Tab {next_num}", "app_type": app_type, "room": "", "device_id": "", "tokens": []}
    save_state()
    return redirect(url_for('home', tab=tid, msg=f"✅ Tab {next_num} ({label}) add ho gaya!"))

@app.route('/delete_tab/<tab_id>', methods=['POST'])
def delete_tab(tab_id):
    if not is_authed():
        return "Unauthorized", 403
    with DB_LOCK:
        if len(TABS) <= 1:
            return redirect(url_for('home', tab=tab_id, msg="❌ Last tab delete nahi kar sakte."))
        tab = TABS.pop(tab_id, None)
        if tab:
            for t in tab.get("tokens", []):
                stop_bot(t["id"])
        next_tab = next(iter(TABS.keys()))
    save_state()
    return redirect(url_for('home', tab=next_tab, msg=f"🗑️ Tab {tab_id} delete ho gaya."))

@app.route('/tab_reenter/<tab_id>')
def tab_reenter(tab_id):
    if not is_authed():
        return "Unauthorized", 403
    with DB_LOCK:
        for t in TABS.get(tab_id, {}).get("tokens", []):
            if t["id"] in BOT_REGISTRY:
                BOT_REGISTRY[t["id"]]["room_ver"] += 1
    return redirect(url_for('home', tab=tab_id, msg=f"🔄 Tab {tab_id} ke bots usi room me re-enter ho rahe hain!"))

@app.route('/tab_set_room/<tab_id>', methods=['POST'])
def tab_set_room(tab_id):
    if not is_authed():
        return "Unauthorized", 403
    raw = request.form.get("room_input", "").strip()
    cid = resolve_room_cid(raw)
    if not cid:
        return redirect(url_for('home', tab=tab_id, msg="❌ Valid Room Link ya CID nahi mila!"))
    with DB_LOCK:
        if tab_id in TABS:
            TABS[tab_id]["room"] = cid
            for t in TABS[tab_id].get("tokens", []):
                if t["id"] in BOT_REGISTRY:
                    BOT_REGISTRY[t["id"]]["room"] = cid
                    BOT_REGISTRY[t["id"]]["room_ver"] += 1
    save_state()
    return redirect(url_for('home', tab=tab_id, msg=f"✅ Tab {tab_id} room set/re-enter: {cid}"))

@app.route('/tab_set_device/<tab_id>', methods=['POST'])
def tab_set_device(tab_id):
    if not is_authed():
        return "Unauthorized", 403
    new_did = request.form.get("device_id", "").strip()
    to_restart = []
    with DB_LOCK:
        if tab_id in TABS:
            TABS[tab_id]["device_id"] = new_did
            rm = TABS[tab_id].get("room", "")
            for t in TABS[tab_id].get("tokens", []):
                if not t.get("device_id"):
                    to_restart.append((t, rm))
    save_state()
    for t, rm in to_restart:
        start_bot(t, tab_id, rm)
    return redirect(url_for('home', tab=tab_id, msg=f"✅ Tab {tab_id} default Device ID updated!"))

@app.route('/bot_set_device/<tab_id>/<bot_id>', methods=['POST'])
def bot_set_device(tab_id, bot_id):
    if not is_authed():
        return "Unauthorized", 403
    new_did = request.form.get("device_id", "").strip()
    target = None
    rm = ""
    with DB_LOCK:
        tab = TABS.get(tab_id)
        if tab:
            rm = tab.get("room", "")
            for t in tab.get("tokens", []):
                if t["id"] == bot_id:
                    t["device_id"] = new_did
                    target = t
                    break
    if target:
        save_state()
        start_bot(target, tab_id, rm)
    return redirect(url_for('home', tab=tab_id, msg=f"✅ Bot {bot_id} Device ID updated!"))

@app.route('/bot_delete/<tab_id>/<bot_id>')
def bot_delete(tab_id, bot_id):
    if not is_authed():
        return "Unauthorized", 403
    with DB_LOCK:
        stop_bot(bot_id)
        if tab_id in TABS:
            TABS[tab_id]["tokens"] = [t for t in TABS[tab_id]["tokens"] if t["id"] != bot_id]
    save_state()
    return redirect(url_for('home', tab=tab_id, msg=f"🗑️ Bot {bot_id} deleted."))

@app.route('/tab_upload/<tab_id>', methods=['POST'])
def tab_upload(tab_id):
    if not is_authed():
        return "Unauthorized", 403
    if request.form.get("security_password", "").strip() != TOKEN_ACTION_PASSWORD:
        return redirect(url_for('home', tab=tab_id, msg="❌ Galat Security Password! Upload cancel."))
    mode = request.form.get("mode", "merge")
    with DB_LOCK:
        if tab_id not in TABS:
            return redirect(url_for('home', msg="❌ Tab nahi mila."))
        tab_app = normalize_app_type(TABS[tab_id].get("app_type", "olaparty"))
    raw = ""
    if 'token_file' in request.files and request.files['token_file'].filename:
        raw = request.files['token_file'].read().decode('utf-8', errors='ignore')
    elif request.form.get('tokens_text', '').strip():
        raw = request.form.get('tokens_text').strip()
    parsed = parse_raw_tokens(raw, app_type=tab_app)
    if not parsed:
        return redirect(url_for('home', tab=tab_id, msg="❌ Koi valid token/JSON nahi mila!"))

    create_state_backup(f"before_{mode}_{tab_app}_tab{tab_id}")
    to_start = []
    added, updated = 0, 0
    with DB_LOCK:
        rm = TABS[tab_id].get("room", "")
        if mode == "override":
            for old_t in TABS[tab_id].get("tokens", []):
                stop_bot(old_t["id"])
            TABS[tab_id]["tokens"] = parsed
            to_start = parsed
            msg = f"✅ Tab {tab_id} Override Done ({len(parsed)} {tab_app.upper()} IDs)."
        else:
            existing = {t["id"]: t for t in TABS[tab_id].get("tokens", [])}
            for p in parsed:
                if p["id"] in existing:
                    old_did = existing[p["id"]].get("device_id", "")
                    token_changed = existing[p["id"]].get("token") != p.get("token")
                    app_changed = existing[p["id"]].get("app_type") != p.get("app_type")
                    existing[p["id"]].update({k: v for k, v in p.items() if v})
                    if not p.get("device_id") and old_did:
                        existing[p["id"]]["device_id"] = old_did
                    if token_changed or app_changed:
                        to_start.append(existing[p["id"]])
                    updated += 1
                else:
                    TABS[tab_id]["tokens"].append(p)
                    existing[p["id"]] = p
                    to_start.append(p)
                    added += 1
            msg = f"✅ Merge Done ({tab_app.upper()})! Added: {added} | Updated: {updated} (Purani running IDs safe hain!)"
    save_state()
    for t in to_start:
        start_bot(t, tab_id, rm)
    return redirect(url_for('home', tab=tab_id, msg=msg))

def boot():
    load_state()
    for tab_id, tab in TABS.items():
        rm = tab.get("room", "")
        for t in tab.get("tokens", []):
            start_bot(t, tab_id, rm)
            time.sleep(0.2)

if __name__ == "__main__":
    threading.Thread(target=boot, daemon=True).start()
    threading.Thread(target=staggered_refresh_worker, daemon=True).start()
    threading.Thread(target=github_24h_sync_worker, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), use_reloader=False)
