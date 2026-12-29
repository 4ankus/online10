import json
import os
import re
import time
import ssl
import hashlib
import threading
import binascii
import urllib3
import requests
import websocket
from functools import wraps
from flask import Flask, request, jsonify, Response, session, redirect, url_for

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==========================================
# ⚙️ CONFIGURATION
# ==========================================
PANEL_PASSWORD = os.environ.get("PANEL_PASSWORD", "lucky123")
SECURITY_PASSWORD = os.environ.get("SECURITY_PASSWORD", "lucky786")
API_SECRET_KEY = os.environ.get("API_SECRET_KEY", "lucky123")

AUTH_FILE = "panel_auth.json"
SERVERS_CONFIG_FILE = "servers_config.json"
SUBTABS_FILE = "subtabs_config.json"

SERVER_LIST = [
    {"id": 1, "name": "Server 1", "url": "https://online-a69c.onrender.com"},
    {"id": 2, "name": "Server 2", "url": "https://online-ssp1.onrender.com"},
    {"id": 3, "name": "Server 3", "url": "https://online-l3an.onrender.com"},
    {"id": 4, "name": "Server 4", "url": "https://online-8kly.onrender.com"},
    {"id": 5, "name": "Server 5", "url": "https://online-8e0v.onrender.com"},
    {"id": 6, "name": "Server 6", "url": "https://online-f7s9.onrender.com"},
    {"id": 7, "name": "Server 7", "url": "https://online-3w2b.onrender.com"},
    {"id": 8, "name": "Server 8", "url": "https://online-u048.onrender.com"},
    {"id": 9, "name": "Server 9", "url": "https://online-1d2z.onrender.com"},
    {"id": 10, "name": "Server 10", "url": "https://online-npqt.onrender.com"},
    {"id": 11, "name": "Server 11", "url": "https://online-u3lg.onrender.com"},
    {"id": 12, "name": "Server 12", "url": "https://online-89s2.onrender.com"},
    {"id": 13, "name": "Server 13", "url": "https://online-e1lk.onrender.com"},
    {"id": 14, "name": "Server 14", "url": "https://online-fyv9.onrender.com"},
    {"id": 15, "name": "Server 15", "url": "https://online-tdux.onrender.com"},
    {"id": 16, "name": "Server 16", "url": "https://online-msba.onrender.com"},
    {"id": 17, "name": "Server 17", "url": "https://online-iz94.onrender.com"},
    {"id": 18, "name": "Server 18", "url": "https://online-isw1.onrender.com"},
    {"id": 19, "name": "Server 19", "url": "https://online-t6p3.onrender.com"},
    {"id": 20, "name": "Server 20", "url": "https://online-rqsg.onrender.com"},
    {"id": 21, "name": "Sonia 🌷", "url": "https://ola-bot-wrji.onrender.com"}
]

SUBTABS = {}

def load_auth():
    global PANEL_PASSWORD
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                if d.get("panel_password"):
                    PANEL_PASSWORD = str(d["panel_password"]).strip()
        except Exception:
            pass

def save_auth(new_pw):
    global PANEL_PASSWORD
    PANEL_PASSWORD = str(new_pw).strip()
    try:
        with open(AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump({"panel_password": PANEL_PASSWORD}, f, indent=2)
    except Exception:
        pass

def load_servers_config():
    global SERVER_LIST
    if os.path.exists(SERVERS_CONFIG_FILE):
        try:
            with open(SERVERS_CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, list) and len(saved) > 0:
                SERVER_LIST = saved
        except Exception:
            pass

def save_servers_config():
    try:
        with open(SERVERS_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(SERVER_LIST, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def load_subtabs():
    global SUBTABS
    if os.path.exists(SUBTABS_FILE):
        try:
            with open(SUBTABS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    SUBTABS = data
        except Exception:
            pass

def save_subtabs():
    try:
        with open(SUBTABS_FILE, "w", encoding="utf-8") as f:
            json.dump(SUBTABS, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def get_subtabs_for_server(server_id):
    key = str(server_id)
    if key not in SUBTABS or not isinstance(SUBTABS[key], list) or not SUBTABS[key]:
        SUBTABS[key] = [
            {"id": 1, "name": "Tab 1", "app": "olaparty"},
            {"id": 2, "name": "Tab 2", "app": "tilive"}
        ]
        save_subtabs()
    return SUBTABS[key]

load_auth()
load_servers_config()
load_subtabs()

TRACKER_UID = "4470446192"
TRACKER_TOKEN = "0pfrj1t4b4qgERT3reGOvN1e%2BqKaqxZ0WXuqp1IYS77zEpkjn9MrBbDBZ5RcWI8D%2CnNM9ovMxw6%2F4ejcrUXF1doRlMuucsCOZSiXo%2BgCi3bu5nSaW6mwcHPiL%2B4hyqVx90BKypSDoY7CvLQBu4%2BqbWygl9V8oXzzY%2Bn2f5p9%2BkcGY6oaHO%2FL25k5Nza2F9f%2Fhi3VqYt20HLar6Q%2BptR%2FXYXn3PoCUZebZU7L%2FW8V3C1MbFfQwx7egdcUMjyjGvQUNMKcyftTXtVVsqZ2CKGfcheWJvcH6uQKrUZZiey4Iy7%2Fol%2Fh2i%2FQKiYqaZxKQaN%2FaIrrxxo0st%2FcVFW4orAnA1zmN7JcwKdUt5S0hxRG2eiJXxYDdhaz1mAISmL4NpDgOlxDBTl21Mkkla5iCzGnv7Ssw3juYHYwpnvFw%2Feg8ztTyXT9QxpW5pQHQkDwbg9pZm%2BvOAaTC%2F4vSTsz0tW8ww0XUKvIclnm43jNajCfcBGAHfWgoLTOluJGhbrHCgogtnx8zItmQeG1vxFiX65pgLA%3D%3D"
TRACKER_WS_URL = f"wss://i-875.olaparty.com/ikxd_cproxy?token={TRACKER_UID}"
TRACKER_HEADERS = {
    "X-App-Name": "olaparty",
    "X-Auth-Token": TRACKER_TOKEN,
    "Origin": "https://i-875.olaparty.com",
    "User-Agent": "com.live.partytill/2952 (Linux; U; Android 15; en_IN)",
    "X-DeviceId": "bb18d11bf20abe03bb248125eaac4e75"
}

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or hashlib.sha256(f"master-panel-{PANEL_PASSWORD}-v2".encode()).hexdigest()

def get_server_by_id(server_id):
    for s in SERVER_LIST:
        if s["id"] == server_id:
            return s
    return None

def is_authenticated():
    return session.get("auth") is True or request.headers.get("X-Panel-Password") == PANEL_PASSWORD

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if is_authenticated():
            return f(*args, **kwargs)
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Unauthorized"}), 401
        return redirect(url_for("login_page"))
    return wrapper

# ==========================================
# 🧩 SMART BROKEN-JSON / TEXT PARSER
# ==========================================
def normalize_app_type(val):
    s = str(val or "").strip().lower()
    if "tilive" in s or "tilike" in s:
        return "tilive"
    return "olaparty"

def smart_parse_accounts(raw_text, default_app="olaparty", default_tab="Tab 1"):
    text = str(raw_text or "").strip()
    if not text:
        return []
    forced_app = normalize_app_type(default_app)

    try:
        parsed = json.loads(text)
        items = parsed.get("accountInfos", []) if isinstance(parsed, dict) else parsed
        if isinstance(items, dict):
            items = [items]
        out = []
        for it in items:
            if isinstance(it, dict) and it.get("token"):
                acc = dict(it)
                acc["app"] = normalize_app_type(acc.get("app") or acc.get("app_type") or forced_app)
                acc["tab"] = acc.get("tab") or default_tab
                out.append(acc)
        if out:
            return out
    except Exception:
        pass

    out = []
    seen_tokens = set()
    for block in re.findall(r'\{[^{}]*"token"\s*:\s*"[^"]+"[^{}]*\}', text, re.DOTALL):
        try:
            fixed = re.sub(r',\s*\}', '}', block)
            obj = json.loads(fixed)
            tok = str(obj.get("token", "")).strip()
            if tok and tok not in seen_tokens:
                seen_tokens.add(tok)
                obj["app"] = normalize_app_type(obj.get("app") or obj.get("app_type") or forced_app)
                obj["tab"] = obj.get("tab") or default_tab
                out.append(obj)
        except Exception:
            tok_m = re.search(r'"token"\s*:\s*"([^"]+)"', block)
            if not tok_m:
                continue
            tok = tok_m.group(1).strip()
            if tok in seen_tokens:
                continue
            seen_tokens.add(tok)
            uid_m = re.search(r'"(?:uuid|uid)"\s*:\s*"?(\d+)"?', block)
            vid_m = re.search(r'"vid"\s*:\s*"?(\d+)"?', block)
            name_m = re.search(r'"userName"\s*:\s*"([^"]*)"', block)
            skey_m = re.search(r'"sessionKey"\s*:\s*"([^"]*)"', block)
            did_m = re.search(r'"(?:deviceId|device_id)"\s*:\s*"([^"]*)"', block)
            app_m = re.search(r'"(?:app|app_type)"\s*:\s*"([^"]*)"', block)
            out.append({
                "uuid": int(uid_m.group(1)) if uid_m else "",
                "vid": int(vid_m.group(1)) if vid_m else "",
                "userName": name_m.group(1) if name_m else "",
                "token": tok,
                "sessionKey": skey_m.group(1) if skey_m else "",
                "deviceId": did_m.group(1) if did_m else "",
                "app": normalize_app_type(app_m.group(1) if app_m else forced_app),
                "tab": default_tab
            })
    if out:
        return out

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        uid, did, tok = "", "", ""
        if "uaasCookie=" in line:
            tok = line.split("uaasCookie=", 1)[1].split(";", 1)[0].strip()
            m_u = re.search(r'hagouid=(\d+)', line)
            if m_u:
                uid = m_u.group(1)
            m_d = re.search(r'ho-did=([^;\s]+)', line)
            if m_d:
                did = m_d.group(1)
        elif "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3:
                uid, tok, did = parts[0], parts[1], parts[2]
            elif len(parts) == 2:
                if parts[0].isdigit():
                    uid, tok = parts[0], parts[1]
                else:
                    tok, did = parts[0], parts[1]
        elif len(line) > 30:
            tok = line
        if tok and tok not in seen_tokens:
            seen_tokens.add(tok)
            out.append({
                "uuid": int(uid) if str(uid).isdigit() else uid,
                "vid": "",
                "userName": "",
                "token": tok,
                "sessionKey": "",
                "deviceId": did,
                "app": forced_app,
                "tab": default_tab
            })
    return out

# ==========================================
# 🔍 SMART ROOM RESOLVER
# ==========================================
def string_to_hex(s):
    return binascii.hexlify(s.encode()).decode()

def uid_to_varint_hex(uid_str, target_length=6):
    try:
        number = int(uid_str)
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
        return ' '.join([f'{b:02X}' for b in encoded_bytes])
    except Exception:
        return None

def extract_uids_from_hex(raw_hex_packet):
    hex_list = raw_hex_packet.split()
    uids = []
    i = 0
    while i < len(hex_list):
        try:
            result = 0
            shift = 0
            consumed = 0
            for j in range(i, len(hex_list)):
                byte = int(hex_list[j], 16)
                result |= (byte & 0x7F) << shift
                consumed += 1
                if (byte & 0x80) == 0:
                    break
                shift += 7
            val_str = str(result)
            if val_str.startswith('4') and 9 <= len(val_str) <= 11:
                if val_str not in uids:
                    uids.append(val_str)
            i += consumed
        except Exception:
            i += 1
    return uids

def extract_link_from_text(text):
    for pat in (r'(https?://api\.olaparty\.com/d/[\w-]+)', r'(https?://[\w\.]+/d/[\w-]+)', r'(https?://[^\s]+)'):
        m = re.search(pat, text)
        if m:
            return m.group(1)
    return None

def resolve_link_to_cid(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        response = requests.get(url, headers=headers, timeout=10, allow_redirects=True, verify=False)
        combined = response.url + " " + response.text
        m = re.search(r'(C_\d+_V[12]_[A-Z]+_\d+_[A-Z]+|C_\d{10,})', combined, re.IGNORECASE)
        if m:
            return m.group(1).upper()
    except Exception:
        pass
    return None

def get_search_packet(target_vid):
    base_hex = "0A 6D 50 00 18 00 62 1D 0A 06 58 2D 50 63 69 64 12 13 31 31 35 32 39 32 31 35 30 34 36 31 32 38 30 32 37 34 39 22 05 65 6E 5F 69 6E 3A 13 45 6C 61 73 74 69 63 2E 53 65 61 72 63 68 55 73 65 72 73 48 01 32 00 10 BE EF 9A 9A C2 33 0A 1A 6E 65 74 2E 69 68 61 67 6F 2E 62 61 73 65 2E 73 72 76 2E 65 6C 61 73 74 69 63 42 05 30 2E 30 2E 30 1A 16 12 0A 32 30 36 38 32 36 33 32 35 35 0A 08 18 0F 10 00 08 00 20 00 10 00"
    new_vid_hex = string_to_hex(str(target_vid)).upper()
    new_vid_spaced = " ".join([new_vid_hex[i:i+2] for i in range(0, len(new_vid_hex), 2)])
    packet_hex = base_hex.replace("32 30 36 38 32 36 33 32 35 35", new_vid_spaced)
    new_time_varint = uid_to_varint_hex(str(int(time.time() * 1000)), target_length=6)
    if new_time_varint:
        packet_hex = packet_hex.replace("BE EF 9A 9A C2 33", new_time_varint)
    return bytes.fromhex(packet_hex.replace(" ", ""))

def get_location_packet(target_uid):
    base_hex = "0A 4E 0A 19 6E 65 74 2E 69 68 61 67 6F 2E 63 68 61 6E 6E 65 6C 2E 73 72 76 2E 6D 67 72 10 C6 A7 A1 D5 C9 33 22 05 65 6E 5F 69 6E 3A 1A 43 68 61 6E 6E 65 6C 2E 47 65 74 43 75 72 72 65 6E 74 43 68 61 6E 6E 65 6C 73 42 05 30 2E 30 2E 30 48 01 1A 08 08 FA 9F D6 D3 10 10 01"
    new_uid_varint = uid_to_varint_hex(target_uid, target_length=5)
    new_time_varint = uid_to_varint_hex(str(int(time.time() * 1000)), target_length=6)
    if not new_uid_varint or not new_time_varint:
        return None
    packet_hex = base_hex.replace("FA 9F D6 D3 10", new_uid_varint).replace("C6 A7 A1 D5 C9 33", new_time_varint)
    return bytes.fromhex(packet_hex.replace(" ", ""))

class RoomTracker:
    def __init__(self, target_input):
        self.target_input = target_input
        self.found_uid = target_input if (target_input.startswith("4") and len(target_input) >= 9) else None
        self.step = "LOCATION" if self.found_uid else "SEARCH"
        self.final_cid = None
        self.is_done = False

    def start(self):
        def on_open(ws):
            def timeout():
                time.sleep(6)
                if not self.is_done:
                    self.is_done = True
                    ws.close()
            threading.Thread(target=timeout, daemon=True).start()
            if self.step == "LOCATION":
                pkt = get_location_packet(self.found_uid)
                if pkt:
                    ws.send(pkt, opcode=websocket.ABNF.OPCODE_BINARY)
            else:
                ws.send(get_search_packet(self.target_input), opcode=websocket.ABNF.OPCODE_BINARY)

        def on_message(ws, message):
            if not isinstance(message, bytes):
                return
            hex_msg = message.hex(" ").upper()
            text = message.decode('utf-8', errors='ignore')
            if self.step == "SEARCH":
                uids = extract_uids_from_hex(hex_msg) + re.findall(r'(4\d{9})', text)
                for u in uids:
                    if u != TRACKER_UID:
                        self.found_uid = u
                        break
                if self.found_uid:
                    self.step = "LOCATION"
                    pkt = get_location_packet(self.found_uid)
                    if pkt:
                        time.sleep(0.4)
                        ws.send(pkt, opcode=websocket.ABNF.OPCODE_BINARY)
            elif self.step == "LOCATION":
                m = re.search(r'(C_\d+_V[12]_[A-Z]+_\d+_[A-Z]+|C_\d{10,})', text, re.IGNORECASE)
                if m:
                    self.final_cid = m.group(1).upper()
                    self.is_done = True
                    ws.close()
                elif "Channel.GetCurrentChannels" in text or "Channel.GetCurrentRoomInfo" in text:
                    self.is_done = True
                    ws.close()

        def on_done(ws, *args):
            self.is_done = True

        ws = websocket.WebSocketApp(TRACKER_WS_URL, header=TRACKER_HEADERS, on_open=on_open, on_message=on_message, on_error=on_done, on_close=on_done)
        ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})
        return self.final_cid

def smart_resolve_input(input_str):
    raw = str(input_str or "").strip()
    if not raw:
        return None
    m = re.search(r'(C_\d+_V[12]_[A-Za-z0-9_]+)', raw, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    if "http" in raw.lower():
        link = extract_link_from_text(raw)
        if link:
            return resolve_link_to_cid(link)
    if raw.isdigit():
        return RoomTracker(raw).start()
    return None

def proxy_request(server, method, path, json_body=None, params=None, timeout=15):
    url = server["url"].rstrip("/") + path
    headers = {"X-API-Key": API_SECRET_KEY}
    if method == "GET":
        return requests.get(url, headers=headers, params=params, timeout=timeout, verify=False)
    return requests.post(url, headers=headers, params=params, json=json_body, timeout=timeout, verify=False)

# ==========================================
# 🔒 LOGIN HTML (WITH PASSWORD RESET BUTTON)
# ==========================================
LOGIN_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Login - 𝐋𝐔𝐂𝐊𝐘🌎𝙂𝙤𝙙𝙛𝙖𝙩𝙝𝙚𝙧🖥️</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
  body { background: radial-gradient(circle at top right, #18203c, #0b0f19 60%); color: #eef2ff; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 16px; }
  .box { width: 100%; max-width: 390px; background: #131a2b; border: 1px solid #253252; border-radius: 16px; padding: 26px 22px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); }
  h1 { font-size: 1.25rem; margin-bottom: 6px; text-align: center; }
  p { font-size: 0.82rem; color: #94a3b8; text-align: center; margin-bottom: 16px; }
  input[type="password"] { width: 100%; background: #0d1322; border: 1px solid #253252; color: #eef2ff; border-radius: 10px; padding: 11px 13px; font-size: 0.92rem; outline: none; margin-bottom: 10px; }
  input[type="password"]:focus { border-color: #6366f1; }
  .btn-row { display: flex; gap: 8px; }
  button { flex: 1; border: none; border-radius: 10px; padding: 11px; font-size: 0.88rem; font-weight: 700; color: #fff; background: #6366f1; cursor: pointer; }
  button:hover { opacity: 0.92; }
  .btn-reset { background: #26334d; color: #fde68a; border: 1px solid #334568; }
  .err { background: rgba(239,68,68,0.16); border: 1px solid rgba(239,68,68,0.5); color: #fecaca; font-size: 0.8rem; padding: 8px 11px; border-radius: 8px; margin-bottom: 12px; text-align: center; }
  .ok { background: rgba(16,185,129,0.16); border: 1px solid rgba(16,185,129,0.5); color: #a7f3d0; font-size: 0.8rem; padding: 8px 11px; border-radius: 8px; margin-bottom: 12px; text-align: center; }
  #resetForm { display: none; margin-top: 14px; padding-top: 14px; border-top: 1px solid #253252; }
</style>
</head>
<body>
  <div class="box">
    <h1>⚡ Master 20-Server Panel</h1>
    <p>Unlock karne ke liye password enter karein</p>
    __MSG_HTML__
    <form method="POST" action="/login">
      <input type="password" name="password" placeholder="Enter Admin Password" required autofocus>
      <div class="btn-row">
        <button type="submit">Unlock 🚀</button>
        <button type="button" class="btn-reset" onclick="toggleReset()">🔄 Reset</button>
      </div>
    </form>
    <form id="resetForm" method="POST" action="/reset_password">
      <input type="password" name="security_password" placeholder="🔒 Security Password (lucky786)" required>
      <input type="password" name="new_password" placeholder="New Admin Password (min 4 char)" required>
      <button type="submit" style="width:100%; background:#d97706;">Save New Password</button>
    </form>
  </div>
  <script>
    function toggleReset() {
      const f = document.getElementById('resetForm');
      f.style.display = (f.style.display === 'block') ? 'none' : 'block';
    }
  </script>
</body>
</html>
"""

# ==========================================
# 🌐 MASTER DASHBOARD HTML
# ==========================================
DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>𝐋ᷛ𝐔ͦ𝐂ͩ𝐊𝐘🌎𝙂𝙤𝙙𝙛𝙖𝙩𝙝𝙚𝙧🖥️20 Sarvar</title>
<style>
  :root {
    --bg: #090d16; --panel: #121a2b; --card: #162035; --border: #253354;
    --text: #eef2ff; --muted: #94a3b8; --accent: #6366f1; --green: #10b981;
    --red: #ef4444; --amber: #f59e0b; --cyan: #06b6d4; --orange: #ea580c;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
  body { background: radial-gradient(circle at top right, #18213e, var(--bg) 55%); color: var(--text); min-height: 100vh; padding: 12px; }
  .container { max-width: 1480px; margin: 0 auto; }

  header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 16px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; margin-bottom: 10px; }
  header h1 { font-size: 1.15rem; font-weight: 700; }
  header p { font-size: 0.76rem; color: var(--muted); }

  .tabs-wrap { display: flex; flex-wrap: wrap; gap: 6px; padding: 9px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; margin-bottom: 12px; }
  .tab-btn {
    border: 1px solid var(--border); background: #0d1424; color: #cbd5e1;
    padding: 6px 10px; border-radius: 8px; font-size: 0.74rem; font-weight: 600;
    cursor: pointer; transition: 0.15s; white-space: nowrap;
  }
  .tab-btn:hover { border-color: var(--accent); color: #fff; }
  .tab-btn.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  .tab-btn.master-tab { border-color: rgba(16,185,129,0.55); color: #6ee7b7; }
  .tab-btn.master-tab.active { background: #059669; border-color: #059669; color: #fff; }

  .subtabs-wrap { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; padding: 8px 10px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; }
  .subtab-btn {
    border: 1px solid var(--border); background: #0c1220; color: #cbd5e1;
    padding: 7px 14px; border-radius: 8px; font-size: 0.8rem; font-weight: 700; cursor: pointer;
  }
  .subtab-btn.active.olaparty { background: #4f46e5; border-color: #818cf8; color: #fff; }
  .subtab-btn.active.tilive { background: #ea580c; border-color: #fb923c; color: #fff; }
  .subtab-add { background: #059669; border: none; color: #fff; padding: 7px 13px; border-radius: 8px; font-size: 0.8rem; font-weight: 700; cursor: pointer; }

  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 12px; margin-bottom: 12px; }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px; margin-bottom: 12px; }
  .panel h2 { font-size: 0.92rem; color: #c7d2fe; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; }
  .hint { font-size: 0.74rem; color: var(--muted); margin-bottom: 8px; }

  input[type="text"], input[type="number"], textarea, input[type="file"] {
    width: 100%; background: #0c1220; border: 1px solid var(--border); color: var(--text);
    border-radius: 8px; padding: 8px 10px; font-size: 0.82rem; outline: none;
  }
  input[type="text"]:focus, input[type="number"]:focus, textarea:focus { border-color: var(--accent); }
  textarea { min-height: 92px; font-family: monospace; font-size: 0.74rem; margin-top: 8px; resize: vertical; }
  .row { display: flex; gap: 8px; margin-top: 8px; flex-wrap: wrap; align-items: center; }
  .row input[type="text"] { flex: 1; min-width: 160px; }
  .count-box { width: 100px !important; flex: 0 0 100px !important; text-align: center; }

  button, .btn {
    border: none; border-radius: 8px; padding: 8px 13px; font-size: 0.8rem; font-weight: 700;
    cursor: pointer; color: #fff; background: var(--accent); text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
  }
  button:hover, .btn:hover { opacity: 0.92; }
  button.secondary, .btn.secondary { background: #26334d; color: #e2e8f0; }
  button.success { background: #059669; }
  button.warning { background: #b45309; }
  button.danger { background: #b91c1c; }
  button.sm { padding: 5px 9px; font-size: 0.74rem; }

  .stats-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 8px 0; align-items: center; }
  .pill { background: var(--card); border: 1px solid var(--border); border-radius: 999px; padding: 5px 12px; font-size: 0.76rem; font-weight: 700; }
  .pill.green { color: #34d399; border-color: rgba(16,185,129,0.45); }
  .pill.red { color: #fca5a5; border-color: rgba(239,68,68,0.45); }
  .pill.amber { color: #fde68a; border-color: rgba(245,158,11,0.55); background: rgba(245,158,11,0.12); }
  .pill.cyan { color: #67e8f9; border-color: rgba(6,182,212,0.45); }

  table { width: 100%; border-collapse: collapse; font-size: 0.76rem; }
  th, td { padding: 8px 9px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: middle; }
  th { color: var(--muted); font-weight: 600; background: #0d1424; }
  .table-wrap { overflow-x: auto; max-height: 500px; overflow-y: auto; border: 1px solid var(--border); border-radius: 10px; }
  .badge { font-size: 0.68rem; font-weight: 700; padding: 3px 8px; border-radius: 999px; }
  .badge.ONLINE { background: rgba(16,185,129,0.2); color: #34d399; }
  .badge.EXPIRED { background: rgba(239,68,68,0.2); color: #fca5a5; }
  .badge.CONNECTING { background: rgba(245,158,11,0.2); color: #fcd34d; }
  .badge.OFFLINE { background: rgba(148,163,184,0.2); color: #cbd5e1; }
  .app-tag { font-size: 0.65rem; padding: 2px 6px; border-radius: 4px; font-weight: 700; text-transform: uppercase; }
  .app-tag.olaparty { background: rgba(99,102,241,0.22); color: #a5b4fc; border: 1px solid #6366f1; }
  .app-tag.tilive { background: rgba(249,115,22,0.22); color: #fdba74; border: 1px solid #f97316; }

  .dev-cell { display: flex; gap: 4px; align-items: center; min-width: 220px; }
  .dev-cell input { padding: 5px 7px; font-size: 0.72rem; font-family: monospace; color: #c4b5fd; }

  .modal-backdrop { position: fixed; inset: 0; background: rgba(5,8,16,0.82); display: none; align-items: center; justify-content: center; z-index: 1000; padding: 16px; }
  .modal-box { width: 100%; max-width: 430px; background: var(--panel); border: 1px solid rgba(239,68,68,0.65); border-radius: 14px; padding: 20px; }
  .modal-box h3 { color: #fca5a5; margin-bottom: 8px; }
  .modal-box p { font-size: 0.82rem; color: #cbd5e1; margin-bottom: 10px; line-height: 1.4; }

  #toast { position: fixed; bottom: 16px; right: 16px; background: #1e293b; border: 1px solid var(--border); padding: 10px 15px; border-radius: 10px; font-size: 0.82rem; display: none; z-index: 999; max-width: 360px; }
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>⚡𝐋𝐔𝐂𝐊𝐘🌎𝙂𝙤𝙙𝙛𝙖𝙩𝙝𝙚𝙧🖥️S20⚡</h1>
      <p>Smart Broken-JSON &bull; Sub-Tabs &bull; Hardcode + Per-ID Device ID Control &bull; Protected Server Link</p>
    </div>
    <div class="row" style="margin:0;">
      <a class="btn danger sm" href="/logout">🚪 Logout</a>
    </div>
  </header>

  <div class="tabs-wrap" id="tabsBar"></div>

  <!-- MASTER VIEW -->
  <div id="masterView" style="display:none;">
    <div class="grid">
      <div class="panel">
        <h2>🚀 Server 1 – 8</h2>
        <div class="row">
          <input type="text" id="m-in-1-8" placeholder="Room Link / CID / VID">
          <input type="number" class="count-box" id="m-cnt-1-8" min="1" placeholder="Kitni ID?">
          <button onclick="masterShift(1,8,'m-in-1-8','m-cnt-1-8')">🔥 Send</button>
        </div>
      </div>
      <div class="panel">
        <h2>🚀 Server 9 – 16</h2>
        <div class="row">
          <input type="text" id="m-in-9-16" placeholder="Room Link / CID / VID">
          <input type="number" class="count-box" id="m-cnt-9-16" min="1" placeholder="Kitni ID?">
          <button onclick="masterShift(9,16,'m-in-9-16','m-cnt-9-16')">🔥 Send</button>
        </div>
      </div>
      <div class="panel">
        <h2>🚀 Server 17 – 20</h2>
        <div class="row">
          <input type="text" id="m-in-17-20" placeholder="Room Link / CID / VID">
          <input type="number" class="count-box" id="m-cnt-17-20" min="1" placeholder="Kitni ID?">
          <button onclick="masterShift(17,20,'m-in-17-20','m-cnt-17-20')">🔥 Send</button>
        </div>
      </div>
      <div class="panel" style="border-color:rgba(16,185,129,0.5);">
        <h2>🌍 ALL Servers (1–20 + Sonia)</h2>
        <div class="row">
          <input type="text" id="m-in-all" placeholder="Room Link / CID / VID">
          <input type="number" class="count-box" id="m-cnt-all" min="1" placeholder="Kitni ID?">
          <button class="success" onclick="masterShift(1,21,'m-in-all','m-cnt-all')">🚀 Send ALL</button>
        </div>
      </div>
    </div>
    <div class="panel">
      <h2>📡 Servers Directory <button class="secondary sm" onclick="loadMasterSummary()">🔄 Check All</button></h2>
      <div class="table-wrap" style="margin-top:8px;">
        <table>
          <thead><tr><th>Server</th><th>URL</th><th>Status</th><th>Current Room</th><th>Total / Online / Expired</th><th>Open</th></tr></thead>
          <tbody id="masterTableBody"><tr><td colspan="6" style="color:var(--muted);">Click "Check All" to ping all servers...</td></tr></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- SINGLE SERVER VIEW (S1, S2, ...) -->
  <div id="serverView" style="display:none;">
    <div class="panel">
      <h2>
        <span id="srvTitle">Server</span>
        <span style="display:flex; gap:6px; flex-wrap:wrap;">
          <button class="secondary sm" onclick="refreshCurrentServer()">🔄 Refresh</button>
          <button class="secondary sm" onclick="reenterServer()">♻️ Re-enter</button>
          <a class="btn secondary sm" id="srvDumpLink" href="#" target="_blank">⬇️ Download JSON</a>
        </span>
      </h2>
      <div class="hint" id="srvUrlText">...</div>
      <div class="stats-row" id="srvStats">
        <span class="pill">Loading...</span>
      </div>
      <div class="row">
        <input type="text" id="srvRoomInput" placeholder="Room Share Link, CID (C_...), ya VID daalein">
        <input type="number" class="count-box" id="srvRoomCount" min="1" placeholder="Kitni ID?" title="Kitni ID bhejna hai (blank = sabhi)">
        <button onclick="shiftSingleServer()">🚀 Shift Room</button>
        <span class="pill amber" id="remainingBadge">Bachi hui ID: 0</span>
      </div>
    </div>

    <div class="subtabs-wrap" id="subTabsBar"></div>

    <div class="panel" style="border-color:rgba(99,102,241,0.55);">
      <h2>
        <span id="uploadTitle">📤 Smart JSON Upload (Tab 1)</span>
        <span class="hint" style="margin:0;">Toota-futa / adhoora JSON ya raw token dump bhi accept karega</span>
      </h2>
      <input type="file" id="smartFile" accept=".json,.txt">
      <textarea id="smartPaste" placeholder='Kaisa bhi JSON paste karein (toota-futa bhi chalega), e.g. {"accountInfos":[...]} ya raw tokens...'></textarea>
      <div class="row">
        <button class="success" onclick="uploadSmart('merge')">➕ Add ID (Merge)</button>
        <button class="warning" onclick="prepareOverride()">⚠️ OVERRIDE (Security Lock)</button>
      </div>
    </div>

    <div class="grid">
      <div class="panel" style="border-color:rgba(6,182,212,0.5); margin-bottom:0;">
        <h2>🔗 Change Render Server Link (Protected)</h2>
        <div class="hint">Naya Render URL update karne ke liye (<b>OVERRIDE</b> security lock ke saath).</div>
        <div class="row">
          <input type="text" id="srvNewUrlInput" placeholder="https://new-server-link.onrender.com">
          <button class="warning" onclick="prepareUrlOverride()">🔒 Update Link</button>
        </div>
      </div>

      <div class="panel" style="border-color:rgba(167,139,250,0.55); margin-bottom:0;">
        <h2>📱 Default / Hardcode Device ID</h2>
        <div class="hint">Active Default: <span id="srvCurrentDev" style="font-family:monospace; color:#c4b5fd;">-</span></div>
        <div class="row">
          <input type="text" id="srvDevInput" placeholder="New 32-char Device ID">
          <button onclick="saveServerDeviceId()">💾 Save</button>
          <button class="secondary" onclick="randomServerDeviceId()" title="Random 32-char Device ID">🎲</button>
        </div>
      </div>
    </div>

    <div class="panel" style="margin-top:12px;">
      <h2>🧩 Accounts List on This Server (<span id="srvBotCount">0</span>)</h2>
      <div class="table-wrap" style="margin-top:8px;">
        <table>
          <thead><tr><th>#</th><th>Name</th><th>VID</th><th>UID</th><th>App</th><th>Status</th><th>Current Room</th><th>Device ID (Per-ID Change)</th><th>HB</th></tr></thead>
          <tbody id="srvBotsTable"><tr><td colspan="9" style="color:var(--muted);">Loading accounts...</td></tr></tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<!-- Add Sub-Tab Modal -->
<div class="modal-backdrop" id="addSubTabModal">
  <div class="modal-box" style="border-color:rgba(16,185,129,0.7);">
    <h3 style="color:#6ee7b7;">➕ Naya Tab Add Karein</h3>
    <p>Is server par naya tab kis app ke liye banana hai?</p>
    <div class="row">
      <button style="flex:1; background:#4f46e5;" onclick="createSubTab('olaparty')">🟣 Ola Party Tab</button>
      <button style="flex:1; background:#ea580c;" onclick="createSubTab('tilive')">🟠 TiLive Tab</button>
    </div>
    <div class="row" style="justify-content:flex-end;">
      <button class="secondary sm" onclick="document.getElementById('addSubTabModal').style.display='none'">Cancel</button>
    </div>
  </div>
</div>

<!-- Override Security Modal -->
<div class="modal-backdrop" id="overrideModal">
  <div class="modal-box">
    <h3>⚠️ OVERRIDE Security Check</h3>
    <p id="overrideModalText">Purane accounts replace ho jayenge (auto-backup banega).</p>
    <input type="text" id="overrideConfirmText" placeholder="Confirm karne ke liye OVERRIDE type karein" oninput="checkOverrideBtn()">
    <div class="row" style="justify-content:flex-end;">
      <button class="secondary" onclick="closeOverrideModal()">Cancel</button>
      <button class="danger" id="overrideConfirmBtn" disabled style="opacity:0.45;" onclick="executeOverride()">🔥 Confirm OVERRIDE</button>
    </div>
  </div>
</div>

<!-- Server URL Override Confirmation Modal -->
<div class="modal-backdrop" id="urlModal">
  <div class="modal-box" style="border-color:rgba(6,182,212,0.7);">
    <h3 style="color:#67e8f9;">🔒 Server Link Security Check</h3>
    <p id="urlModalText">Server link change karne ja rahe hain.</p>
    <input type="text" id="urlConfirmText" placeholder="Confirm karne ke liye OVERRIDE type karein" oninput="checkUrlConfirmBtn()">
    <div class="row" style="justify-content:flex-end;">
      <button class="secondary" onclick="closeUrlModal()">Cancel</button>
      <button class="warning" id="urlConfirmBtn" disabled style="opacity:0.45;" onclick="executeUrlOverride()">🔒 Confirm Link Change</button>
    </div>
  </div>
</div>

<div id="toast"></div>

<script>
let SERVERS = __SERVERS_JSON__;
let activeServerId = 0;
let currentSubTabs = [];
let activeSubTabId = 1;
let pendingNewUrl = '';
let toastTimer = null;

function showToast(msg, isErr=false) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.borderColor = isErr ? '#ef4444' : '#10b981';
  t.style.display = 'block';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.style.display = 'none', 4200);
}

function escapeHtml(s) {
  return String(s || '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}

function genHex32() {
  const chars = '0123456789abcdef';
  let id = '';
  for (let i = 0; i < 32; i++) id += chars[Math.floor(Math.random() * 16)];
  return id;
}

function renderTabs() {
  const bar = document.getElementById('tabsBar');
  let html = `<button class="tab-btn master-tab ${activeServerId===0?'active':''}" onclick="selectTab(0)">⚡ Master</button>`;
  SERVERS.forEach(s => {
    const shortName = s.name.replace('Server ', 'S');
    html += `<button class="tab-btn ${activeServerId===s.id?'active':''}" onclick="selectTab(${s.id})" title="${escapeHtml(s.url)}">${escapeHtml(shortName)}</button>`;
  });
  bar.innerHTML = html;
}

function renderSubTabs() {
  const bar = document.getElementById('subTabsBar');
  let html = currentSubTabs.map(t => {
    const cls = (t.id === activeSubTabId ? 'active ' : '') + (t.app === 'tilive' ? 'tilive' : 'olaparty');
    const icon = t.app === 'tilive' ? '🟠' : '🟣';
    return `<button class="subtab-btn ${cls}" onclick="selectSubTab(${t.id})">${icon} ${escapeHtml(t.name)} (${t.app === 'tilive' ? 'TiLive' : 'Ola Party'})</button>`;
  }).join('');
  html += `<button class="subtab-add" onclick="document.getElementById('addSubTabModal').style.display='flex'">➕ Add Tab</button>`;
  bar.innerHTML = html;

  const active = currentSubTabs.find(t => t.id === activeSubTabId) || currentSubTabs[0];
  if (active) {
    document.getElementById('uploadTitle').textContent = `📤 Smart JSON Upload (${active.name} - ${active.app === 'tilive' ? 'TiLive' : 'Ola Party'})`;
  }
}

function selectSubTab(id) {
  activeSubTabId = id;
  renderSubTabs();
}

async function loadSubTabs(srvId) {
  try {
    const r = await fetch(`/api/server/${srvId}/subtabs`);
    const d = await r.json();
    currentSubTabs = d.subtabs || [
      { id: 1, name: 'Tab 1', app: 'olaparty' },
      { id: 2, name: 'Tab 2', app: 'tilive' }
    ];
    if (!currentSubTabs.some(t => t.id === activeSubTabId)) {
      activeSubTabId = currentSubTabs[0].id;
    }
    renderSubTabs();
  } catch (e) {}
}

async function createSubTab(appType) {
  document.getElementById('addSubTabModal').style.display = 'none';
  const r = await fetch(`/api/server/${activeServerId}/subtabs/add`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ app: appType })
  });
  const d = await r.json();
  if (d.ok) {
    currentSubTabs = d.subtabs;
    activeSubTabId = d.added.id;
    renderSubTabs();
    showToast(`✅ ${d.added.name} (${appType.toUpperCase()}) add ho gaya!`);
  } else {
    showToast(`❌ ${d.error || 'Failed'}`, true);
  }
}

function selectTab(id) {
  activeServerId = id;
  renderTabs();
  if (id === 0) {
    document.getElementById('masterView').style.display = 'block';
    document.getElementById('serverView').style.display = 'none';
  } else {
    document.getElementById('masterView').style.display = 'none';
    document.getElementById('serverView').style.display = 'block';
    const srv = SERVERS.find(s => s.id === id);
    document.getElementById('srvTitle').textContent = srv ? srv.name : `Server ${id}`;
    document.getElementById('srvUrlText').textContent = srv ? srv.url : '';
    const urlInp = document.getElementById('srvNewUrlInput');
    if (urlInp) urlInp.value = '';
    const devInp = document.getElementById('srvDevInput');
    if (devInp) devInp.value = '';
    document.getElementById('srvDumpLink').href = `/api/server/${id}/dump`;
    activeSubTabId = 1;
    loadSubTabs(id);
    refreshCurrentServer();
  }
}

async function refreshCurrentServer() {
  const id = activeServerId;
  if (!id) return;
  document.getElementById('srvStats').innerHTML = '<span class="pill">⏳ Connecting to Render node...</span>';
  try {
    const r = await fetch(`/api/server/${id}/status`);
    if (r.status === 401) { window.location = '/login'; return; }
    const d = await r.json();
    if (!d.ok) {
      document.getElementById('srvStats').innerHTML = `<span class="pill red">❌ Offline: ${escapeHtml(d.error)}</span>`;
      document.getElementById('remainingBadge').textContent = `Bachi hui ID: 0`;
      document.getElementById('srvCurrentDev').textContent = '-';
      document.getElementById('srvBotsTable').innerHTML = `<tr><td colspan="9" style="color:#fca5a5;">${escapeHtml(d.error)}</td></tr>`;
      return;
    }
    const bots = d.bots || [];
    const curRoom = d.current_room || '';
    const notInCurRoom = bots.filter(b => b.current_room && b.current_room !== curRoom).length;

    document.getElementById('srvStats').innerHTML = `
      <span class="pill green">ONLINE</span>
      <span class="pill cyan">Room: ${escapeHtml(curRoom)}</span>
      <span class="pill">Total: ${d.total}</span>
      <span class="pill green">Live: ${d.online}</span>
      <span class="pill red">Expired: ${d.expired}</span>
    `;
    document.getElementById('remainingBadge').textContent = notInCurRoom > 0
      ? `Bachi hui ID (Other Room): ${notInCurRoom}`
      : `Available ID: ${d.online || 0} / ${d.total || 0}`;

    document.getElementById('srvCurrentDev').textContent = d.device_id || '-';
    document.getElementById('srvBotCount').textContent = bots.length;

    const rows = bots.map(b => {
      const appCls = (b.app || 'olaparty').toLowerCase().includes('tilive') ? 'tilive' : 'olaparty';
      const safeUid = escapeHtml(b.uid || '');
      const safeDid = escapeHtml(b.device_id || d.device_id || '');
      return `
      <tr>
        <td>${b.bot_num}</td>
        <td><b>${escapeHtml(b.username || '-')}</b></td>
        <td style="font-family:monospace; color:#fde68a;">${escapeHtml(b.vid || '-')}</td>
        <td style="font-family:monospace;">${safeUid || '-'}</td>
        <td><span class="app-tag ${appCls}">${appCls === 'tilive' ? 'TiLive' : 'Ola'}</span></td>
        <td><span class="badge ${escapeHtml(b.status)}">${escapeHtml(b.status)}</span></td>
        <td style="font-family:monospace; color:#38bdf8;">${escapeHtml(b.current_room || '-')}</td>
        <td>
          <div class="dev-cell">
            <input type="text" id="bot-dev-${safeUid}" value="${safeDid}" placeholder="Device ID">
            <button class="sm secondary" onclick="saveBotDeviceId('${safeUid}')">Set</button>
            <button class="sm secondary" onclick="randomBotDeviceId('${safeUid}')" title="Random Device ID">🎲</button>
          </div>
        </td>
        <td>${b.last_hb_ago_sec >= 0 ? b.last_hb_ago_sec + 's' : '-'}</td>
      </tr>`;
    }).join('');
    document.getElementById('srvBotsTable').innerHTML = rows || '<tr><td colspan="9" style="color:var(--muted);">No accounts loaded on this server.</td></tr>';
  } catch (e) {
    document.getElementById('srvStats').innerHTML = '<span class="pill red">❌ Network Error</span>';
  }
}

async function saveServerDeviceId(customVal=null) {
  const id = activeServerId;
  const val = (customVal !== null ? customVal : document.getElementById('srvDevInput').value).trim();
  if (!val) return showToast('Device ID daalein!', true);
  const r = await fetch(`/api/server/${id}/device_id`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ device_id: val })
  });
  const d = await r.json();
  if (d.ok) {
    showToast(`✅ Default Device ID saved: ${d.device_id}`);
    document.getElementById('srvDevInput').value = '';
    refreshCurrentServer();
  } else {
    showToast(`❌ ${d.error}`, true);
  }
}

function randomServerDeviceId() {
  saveServerDeviceId(genHex32());
}

async function saveBotDeviceId(uid, customVal=null) {
  if (!uid) return showToast('UID nahi mila!', true);
  const el = document.getElementById(`bot-dev-${uid}`);
  const val = (customVal !== null ? customVal : (el ? el.value : '')).trim();
  if (!val || val.length < 8) return showToast('Valid Device ID daalein!', true);
  showToast(`⏳ UID ${uid} ki Device ID update ho rahi hai...`);
  const r = await fetch(`/api/server/${activeServerId}/bot_device_id`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ uid: uid, device_id: val })
  });
  const d = await r.json();
  if (d.ok) {
    showToast(`✅ UID ${uid} Device ID updated & reconnecting!`);
    if (el) el.value = d.device_id;
    setTimeout(refreshCurrentServer, 900);
  } else {
    showToast(`❌ ${d.error}`, true);
  }
}

function randomBotDeviceId(uid) {
  saveBotDeviceId(uid, genHex32());
}

async function shiftSingleServer() {
  const id = activeServerId;
  const val = document.getElementById('srvRoomInput').value.trim();
  const cnt = document.getElementById('srvRoomCount').value.trim();
  if (!val) return showToast('Room Link / CID / VID daalein!', true);
  showToast(`⏳ Shifting (${cnt ? cnt + ' IDs' : 'ALL IDs'})...`);
  const r = await fetch(`/api/server/${id}/change_room`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ link: val, count: cnt })
  });
  const d = await r.json();
  if (d.ok) {
    showToast(`✅ ${cnt ? cnt + ' IDs' : 'ALL IDs'} shifted to ${d.cid}`);
    document.getElementById('srvRoomInput').value = '';
    setTimeout(refreshCurrentServer, 900);
  } else {
    showToast(`❌ ${d.error}`, true);
  }
}

async function reenterServer() {
  const r = await fetch(`/api/server/${activeServerId}/reenter`, { method: 'POST' });
  const d = await r.json();
  showToast(d.ok ? `♻️ ${d.msg}` : `❌ ${d.error}`, !d.ok);
}

async function getRawUploadText() {
  const fEl = document.getElementById('smartFile');
  const pVal = document.getElementById('smartPaste').value.trim();
  if (fEl.files && fEl.files.length > 0) return await fEl.files[0].text();
  return pVal;
}

async function uploadSmart(mode, confirmText='') {
  const id = activeServerId;
  const rawText = await getRawUploadText();
  if (!rawText) return showToast('❌ File select karein ya JSON paste karein!', true);
  const active = currentSubTabs.find(t => t.id === activeSubTabId) || { name: 'Tab 1', app: 'olaparty' };

  showToast(`⏳ Smart parsing & uploading (${mode.toUpperCase()})...`);
  const r = await fetch(`/api/server/${id}/upload_smart`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      raw_text: rawText,
      mode: mode,
      app: active.app,
      tab_name: active.name,
      _confirm_override: confirmText
    })
  });
  const d = await r.json();
  if (d.ok) {
    showToast(`✅ ${mode.toUpperCase()} Done! Parsed: ${d.parsed} | Total: ${d.total || d.parsed}`);
    document.getElementById('smartFile').value = '';
    document.getElementById('smartPaste').value = '';
    setTimeout(refreshCurrentServer, 900);
  } else {
    showToast(`❌ ${d.error}`, true);
  }
}

async function prepareOverride() {
  const rawText = await getRawUploadText();
  if (!rawText) return showToast('❌ Override karne ke liye file/JSON daalein!', true);
  document.getElementById('overrideModalText').innerHTML =
    `Server #${activeServerId} ke purane accounts replace ho jayenge (auto-backup banega).`;
  document.getElementById('overrideConfirmText').value = '';
  checkOverrideBtn();
  document.getElementById('overrideModal').style.display = 'flex';
  setTimeout(() => document.getElementById('overrideConfirmText').focus(), 50);
}

function checkOverrideBtn() {
  const ok = (document.getElementById('overrideConfirmText').value || '').trim() === 'OVERRIDE';
  const btn = document.getElementById('overrideConfirmBtn');
  btn.disabled = !ok;
  btn.style.opacity = ok ? '1' : '0.45';
}

function closeOverrideModal() {
  document.getElementById('overrideModal').style.display = 'none';
}

async function executeOverride() {
  const val = (document.getElementById('overrideConfirmText').value || '').trim();
  if (val !== 'OVERRIDE') return;
  closeOverrideModal();
  await uploadSmart('override', 'OVERRIDE');
}

function prepareUrlOverride() {
  const id = activeServerId;
  const val = (document.getElementById('srvNewUrlInput').value || '').trim().replace(/\/+$/, '');
  if (!val || !val.startsWith('http')) {
    return showToast('❌ Valid https:// Render URL daalein!', true);
  }
  const srv = SERVERS.find(s => s.id === id);
  const oldUrl = srv ? srv.url : '-';
  pendingNewUrl = val;
  document.getElementById('urlModalText').innerHTML =
    `<b>${escapeHtml(srv ? srv.name : 'Server ' + id)}</b> ka link badal jayega:<br>Purana: <span style="color:#fca5a5;">${escapeHtml(oldUrl)}</span><br>Naya: <span style="color:#6ee7b7;">${escapeHtml(val)}</span>`;
  document.getElementById('urlConfirmText').value = '';
  checkUrlConfirmBtn();
  document.getElementById('urlModal').style.display = 'flex';
  setTimeout(() => document.getElementById('urlConfirmText').focus(), 50);
}

function checkUrlConfirmBtn() {
  const ok = (document.getElementById('urlConfirmText').value || '').trim() === 'OVERRIDE';
  const btn = document.getElementById('urlConfirmBtn');
  btn.disabled = !ok;
  btn.style.opacity = ok ? '1' : '0.45';
}

function closeUrlModal() {
  document.getElementById('urlModal').style.display = 'none';
  pendingNewUrl = '';
}

async function executeUrlOverride() {
  const id = activeServerId;
  const newUrl = pendingNewUrl;
  const confirmVal = (document.getElementById('urlConfirmText').value || '').trim();
  if (confirmVal !== 'OVERRIDE' || !newUrl) return;
  closeUrlModal();
  const r = await fetch(`/api/server/${id}/update_url`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ url: newUrl, _confirm_override: 'OVERRIDE' })
  });
  const d = await r.json();
  if (d.ok) {
    const srv = SERVERS.find(s => s.id === id);
    if (srv) srv.url = d.url;
    document.getElementById('srvUrlText').textContent = d.url;
    document.getElementById('srvNewUrlInput').value = '';
    renderTabs();
    showToast(`✅ ${srv ? srv.name : 'Server ' + id} link updated!`);
    refreshCurrentServer();
  } else {
    showToast(`❌ ${d.error}`, true);
  }
}

async function masterShift(startId, endId, inputId, countId) {
  const val = document.getElementById(inputId).value.trim();
  const cnt = document.getElementById(countId).value.trim();
  if (!val) return showToast('Room Link / CID / VID daalein!', true);
  showToast(`⏳ Sending to Server ${startId}–${endId} (${cnt ? cnt + ' IDs/server' : 'ALL'})...`);
  const r = await fetch('/api/master/change_room', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ start: startId, end: endId, link: val, count: cnt })
  });
  const d = await r.json();
  if (d.ok) {
    showToast(`✅ ${d.success}/${d.total} servers shifted to ${d.cid}`);
    document.getElementById(inputId).value = '';
  } else {
    showToast(`❌ ${d.error}`, true);
  }
}

async function loadMasterSummary() {
  const tbody = document.getElementById('masterTableBody');
  tbody.innerHTML = '<tr><td colspan="6" style="color:var(--muted);">⏳ Checking all servers...</td></tr>';
  const r = await fetch('/api/master/summary');
  const d = await r.json();
  tbody.innerHTML = (d.servers || []).map(s => `
    <tr>
      <td><b>${escapeHtml(s.name)}</b></td>
      <td style="font-size:0.72rem; color:var(--muted);">${escapeHtml(s.url)}</td>
      <td><span class="badge ${s.ok ? 'ONLINE' : 'OFFLINE'}">${s.ok ? 'ONLINE' : 'OFFLINE'}</span></td>
      <td style="font-family:monospace; color:#38bdf8;">${escapeHtml(s.current_room || '-')}</td>
      <td>${s.ok ? `${s.total} / <span style="color:#34d399;">${s.online}</span> / <span style="color:#fca5a5;">${s.expired}</span>` : escapeHtml(s.error || 'Unreachable')}</td>
      <td><button class="sm" onclick="selectTab(${s.id})">Open</button></td>
    </tr>
  `).join('');
}

selectTab(0);
</script>
</body>
</html>
"""

# ==========================================
# 🌐 FLASK ROUTES
# ==========================================
@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        if request.form.get('password', '') == PANEL_PASSWORD:
            session['auth'] = True
            return redirect(url_for('home'))
        return Response(LOGIN_HTML.replace('__MSG_HTML__', '<div class="err">❌ Galat password!</div>'), mimetype='text/html'), 401
    if is_authenticated():
        return redirect(url_for('home'))
    return Response(LOGIN_HTML.replace('__MSG_HTML__', ''), mimetype='text/html')

@app.route('/reset_password', methods=['POST'])
def reset_password():
    sec = request.form.get('security_password', '').strip()
    new_pw = request.form.get('new_password', '').strip()
    if sec != SECURITY_PASSWORD:
        return Response(LOGIN_HTML.replace('__MSG_HTML__', '<div class="err">❌ Galat Security Password!</div>'), mimetype='text/html'), 403
    if len(new_pw) < 4:
        return Response(LOGIN_HTML.replace('__MSG_HTML__', '<div class="err">❌ Password min 4 characters ka rakhein.</div>'), mimetype='text/html'), 400
    save_auth(new_pw)
    session.clear()
    return Response(LOGIN_HTML.replace('__MSG_HTML__', '<div class="ok">✅ Password reset ho gaya! Ab naye password se login karein.</div>'), mimetype='text/html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

@app.route('/')
@login_required
def home():
    html = DASHBOARD_HTML.replace('__SERVERS_JSON__', json.dumps(SERVER_LIST))
    return Response(html, mimetype='text/html')

@app.route('/api/server/<int:server_id>/subtabs', methods=['GET'])
@login_required
def api_get_subtabs(server_id):
    return jsonify({"ok": True, "subtabs": get_subtabs_for_server(server_id)})

@app.route('/api/server/<int:server_id>/subtabs/add', methods=['POST'])
@login_required
def api_add_subtab(server_id):
    payload = request.get_json(silent=True) or {}
    app_type = normalize_app_type(payload.get("app", "olaparty"))
    tabs = get_subtabs_for_server(server_id)
    next_id = max([t["id"] for t in tabs] or [0]) + 1
    new_tab = {"id": next_id, "name": f"Tab {next_id}", "app": app_type}
    tabs.append(new_tab)
    save_subtabs()
    return jsonify({"ok": True, "added": new_tab, "subtabs": tabs})

@app.route('/api/master/summary', methods=['GET'])
@login_required
def api_master_summary():
    import concurrent.futures
    def check_one(srv):
        try:
            r = proxy_request(srv, "GET", "/api/status", timeout=8)
            if r.status_code == 200:
                d = r.json()
                return {"id": srv["id"], "name": srv["name"], "url": srv["url"], "ok": True,
                        "current_room": d.get("current_room", "-"), "total": d.get("total", 0),
                        "online": d.get("online", 0), "expired": d.get("expired", 0)}
            return {"id": srv["id"], "name": srv["name"], "url": srv["url"], "ok": False, "error": f"HTTP {r.status_code}"}
        except Exception:
            return {"id": srv["id"], "name": srv["name"], "url": srv["url"], "ok": False, "error": "Unreachable"}

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(check_one, SERVER_LIST))
    return jsonify({"ok": True, "servers": results})

@app.route('/api/master/change_room', methods=['POST'])
@login_required
def api_master_change_room():
    payload = request.get_json(silent=True) or {}
    link = str(payload.get("link", "")).strip()
    count = str(payload.get("count", "")).strip()
    start_id = int(payload.get("start", 1))
    end_id = int(payload.get("end", 21))
    cid = smart_resolve_input(link)
    if not cid:
        return jsonify({"ok": False, "error": "Link/VID se valid Room CID nahi mila"}), 400

    targets = [s for s in SERVER_LIST if start_id <= s["id"] <= end_id]
    success = 0
    params = {"cid": cid}
    if count.isdigit() and int(count) > 0:
        params["count"] = count
    for s in targets:
        try:
            r = requests.get(f"{s['url'].rstrip('/')}/change_room", params=params, timeout=10, verify=False)
            if r.status_code == 200:
                success += 1
        except Exception:
            pass
    return jsonify({"ok": True, "cid": cid, "success": success, "total": len(targets)})

@app.route('/api/server/<int:server_id>/status', methods=['GET'])
@login_required
def api_srv_status(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    try:
        r = proxy_request(srv, "GET", "/api/status", timeout=12)
        if r.status_code == 200:
            return jsonify(r.json())
        return jsonify({"ok": False, "error": f"Server returned HTTP {r.status_code}"}), 502
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

@app.route('/api/server/<int:server_id>/device_id', methods=['POST'])
@login_required
def api_srv_device_id(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    try:
        r = proxy_request(srv, "POST", "/api/device_id", json_body=request.get_json(silent=True) or {}, timeout=12)
        return Response(r.text, status=r.status_code, mimetype='application/json')
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

@app.route('/api/server/<int:server_id>/bot_device_id', methods=['POST'])
@login_required
def api_srv_bot_device_id(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    try:
        r = proxy_request(srv, "POST", "/api/bot_device_id", json_body=request.get_json(silent=True) or {}, timeout=12)
        return Response(r.text, status=r.status_code, mimetype='application/json')
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

@app.route('/api/server/<int:server_id>/change_room', methods=['POST'])
@login_required
def api_srv_change_room(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    payload = request.get_json(silent=True) or {}
    cid = smart_resolve_input(payload.get("link", ""))
    count = str(payload.get("count", "")).strip()
    if not cid:
        return jsonify({"ok": False, "error": "Link/VID se valid Room CID nahi mila"}), 400
    params = {"cid": cid}
    if count.isdigit() and int(count) > 0:
        params["count"] = count
    try:
        r = requests.get(f"{srv['url'].rstrip('/')}/change_room", params=params, timeout=12, verify=False)
        if r.status_code == 200:
            return jsonify({"ok": True, "cid": cid})
        return jsonify({"ok": False, "error": f"HTTP {r.status_code}"}), 502
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

@app.route('/api/server/<int:server_id>/reenter', methods=['POST'])
@login_required
def api_srv_reenter(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    try:
        r = proxy_request(srv, "POST", "/api/reenter", timeout=12)
        return Response(r.text, status=r.status_code, mimetype='application/json')
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

@app.route('/api/server/<int:server_id>/upload_smart', methods=['POST'])
@login_required
def api_srv_upload_smart(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    payload = request.get_json(silent=True) or {}
    mode = str(payload.get("mode", "merge")).lower().strip()
    raw_text = str(payload.get("raw_text", ""))
    app_type = normalize_app_type(payload.get("app", "olaparty"))
    tab_name = str(payload.get("tab_name", "Tab 1")).strip()

    accounts = smart_parse_accounts(raw_text, default_app=app_type, default_tab=tab_name)
    if not accounts:
        return jsonify({"ok": False, "error": "Is text/JSON me koi valid token nahi mila!"}), 400

    body = {"accountInfos": accounts}
    if mode == "override":
        if str(payload.get("_confirm_override", "")).strip() != "OVERRIDE":
            return jsonify({"ok": False, "error": "Security check failed: confirmation 'OVERRIDE' required"}), 400
        body["_confirm_override"] = "OVERRIDE"

    try:
        r = proxy_request(srv, "POST", "/api/upload_accounts", json_body=body, params={"mode": mode}, timeout=25)
        try:
            res_json = r.json()
            res_json["parsed"] = len(accounts)
            return jsonify(res_json), r.status_code
        except Exception:
            return Response(r.text, status=r.status_code, mimetype='application/json')
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

@app.route('/api/server/<int:server_id>/update_url', methods=['POST'])
@login_required
def api_srv_update_url(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    payload = request.get_json(silent=True) or {}
    if str(payload.get("_confirm_override", "")).strip() != "OVERRIDE":
        return jsonify({"ok": False, "error": "Security check failed: confirmation 'OVERRIDE' required"}), 400
    new_url = str(payload.get("url", "")).strip().rstrip("/")
    if not re.match(r'^https?://[^\s]+$', new_url):
        return jsonify({"ok": False, "error": "Valid http/https Render URL required"}), 400
    srv["url"] = new_url
    save_servers_config()
    return jsonify({"ok": True, "id": server_id, "url": new_url})

@app.route('/api/server/<int:server_id>/dump', methods=['GET'])
@login_required
def api_srv_dump(server_id):
    srv = get_server_by_id(server_id)
    if not srv:
        return jsonify({"ok": False, "error": "Server not found"}), 404
    try:
        r = requests.get(f"{srv['url'].rstrip('/')}/dump_json", params={"key": API_SECRET_KEY}, timeout=15, verify=False)
        return Response(r.text, status=r.status_code, mimetype='application/json',
                        headers={"Content-Disposition": f"attachment; filename=server_{server_id}_accounts.json"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:100]}), 502

def keep_alive():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port, use_reloader=False)

if __name__ == "__main__":
    print("==================================================")
    print("⚡ MASTER 20-SERVER SMART REMOTE PANEL ⚡")
    print("==================================================")
    keep_alive()
