#!/usr/bin/env python3
"""Spotify Connect devices for the eww sound panel, via Spotify's Web API.

  spotify-connect.py login <client-id>   one-time browser login (PKCE, no secret)
  spotify-connect.py listen              deflisten: one JSON line per change
  spotify-connect.py transfer <id>       move playback to a device
  spotify-connect.py volume <id> <pct>   set a device's volume

The refresh token lives in ~/.local/state/spotify-connect/, outside the
dotfiles repo. Switching devices and setting volume need Spotify Premium.
"""
import base64
import hashlib
import http.server
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

STATE_DIR = os.path.expanduser("~/.local/state/spotify-connect")
TOKEN_FILE = os.path.join(STATE_DIR, "token.json")
REDIRECT = "http://127.0.0.1:8888/callback"
SCOPES = "user-read-playback-state user-modify-playback-state"
API = "https://api.spotify.com/v1"

ICONS = {
    "computer": "computer-symbolic",
    "smartphone": "phone-symbolic",
    "tablet": "tablet-symbolic",
    "speaker": "audio-speakers-symbolic",
    "tv": "video-display-symbolic",
    "avr": "audio-speakers-symbolic",
    "stb": "video-display-symbolic",
    "audiodongle": "audio-speakers-symbolic",
    "gameconsole": "input-gaming-symbolic",
    "castvideo": "video-display-symbolic",
    "castaudio": "audio-speakers-symbolic",
    "automobile": "audio-speakers-symbolic",
}


# ── Token handling ──────────────────────────────────────────────────────────
def load_token():
    try:
        with open(TOKEN_FILE) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def save_token(tok):
    os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
    tmp = TOKEN_FILE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(tok, f)
    os.replace(tmp, TOKEN_FILE)


def token_request(data):
    req = urllib.request.Request(
        "https://accounts.spotify.com/api/token",
        data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def access_token():
    tok = load_token()
    if not tok:
        return None
    if tok.get("expires_at", 0) - 60 > time.time():
        return tok["access_token"]
    new = token_request({
        "grant_type": "refresh_token",
        "refresh_token": tok["refresh_token"],
        "client_id": tok["client_id"],
    })
    tok["access_token"] = new["access_token"]
    tok["expires_at"] = time.time() + new.get("expires_in", 3600)
    if new.get("refresh_token"):  # Spotify rotates refresh tokens for PKCE
        tok["refresh_token"] = new["refresh_token"]
    save_token(tok)
    return tok["access_token"]


def api(method, path, body=None):
    token = access_token()
    if not token:
        raise RuntimeError("not logged in")
    req = urllib.request.Request(
        API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


# ── Login (Authorization Code with PKCE) ────────────────────────────────────
def login(client_id):
    verifier = secrets.token_urlsafe(64)[:128]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT,
        "scope": SCOPES, "state": state,
        "code_challenge_method": "S256", "code_challenge": challenge,
    })
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                result.update({k: v[0] for k, v in q.items()})
            ok = "code" in result
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(("Logged in. You can close this tab." if ok
                              else "Login failed: " + result.get("error", "unknown")).encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 8888), Handler)
    print("Opening Spotify login in your browser. If it doesn't open, visit:\n" + url, flush=True)
    webbrowser.open(url)
    while not result:
        server.handle_request()
    server.server_close()
    if "code" not in result:
        sys.exit("Login failed: " + result.get("error", "unknown"))

    tok = token_request({
        "grant_type": "authorization_code", "code": result["code"],
        "redirect_uri": REDIRECT, "client_id": client_id, "code_verifier": verifier,
    })
    save_token({
        "client_id": client_id,
        "access_token": tok["access_token"],
        "refresh_token": tok["refresh_token"],
        "expires_at": time.time() + tok.get("expires_in", 3600),
    })
    print("Saved. The sound panel will show your Spotify Connect devices.")


# ── State for the panel ─────────────────────────────────────────────────────
def spotify_running():
    if not shutil.which("playerctl"):
        return True
    out = subprocess.run(["playerctl", "-l"], capture_output=True, text=True).stdout
    return "spotify" in out


def build_state():
    if not load_token():
        return {"enabled": False, "devices": [], "active": ""}
    data = api("GET", "/me/player/devices") or {}
    devices = []
    for d in data.get("devices", []):
        if d.get("is_restricted"):
            continue
        devices.append({
            "id": d.get("id") or "",
            "name": d.get("name", "Unknown"),
            "sub": (d.get("type") or "Device").capitalize(),
            "icon": ICONS.get((d.get("type") or "").lower(), "audio-speakers-symbolic"),
            "active": bool(d.get("is_active")),
            "volume": d.get("volume_percent") if d.get("volume_percent") is not None else 0,
            "has_volume": bool(d.get("supports_volume")),
        })
    devices.sort(key=lambda d: not d["active"])
    active = next((d["name"] for d in devices if d["active"]), "")
    return {"enabled": True, "devices": devices, "active": active}


POKE_FILE = os.path.join(STATE_DIR, "poke")


def poke_mtime():
    try:
        return os.stat(POKE_FILE).st_mtime_ns
    except OSError:
        return 0


def poke():
    os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
    with open(POKE_FILE, "w"):
        pass
    os.utime(POKE_FILE)


def listen():
    last = None
    while True:
        try:
            state = build_state() if spotify_running() else {
                "enabled": bool(load_token()), "devices": [], "active": ""}
        except (urllib.error.URLError, RuntimeError, OSError, ValueError, KeyError):
            state = last or {"enabled": bool(load_token()), "devices": [], "active": ""}
        line = json.dumps(state)
        if line != last:
            print(line, flush=True)
            last = line
        # Poll faster while something is playing on a Connect device; a click
        # in the panel touches POKE_FILE to refresh right away.
        wait_until = time.time() + (4 if state.get("active") else 15)
        seen = poke_mtime()
        while time.time() < wait_until and poke_mtime() == seen:
            time.sleep(0.25)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "login" and len(sys.argv) == 3:
        login(sys.argv[2])
    elif cmd == "listen":
        listen()
    elif cmd == "once":
        print(json.dumps(build_state()))
    elif cmd == "transfer" and len(sys.argv) == 3:
        api("PUT", "/me/player", {"device_ids": [sys.argv[2]], "play": True})
        time.sleep(1)  # give Spotify a moment before the panel re-reads
        poke()
    elif cmd == "volume" and len(sys.argv) == 4:
        pct = max(0, min(100, int(float(sys.argv[3]))))
        api("PUT", f"/me/player/volume?volume_percent={pct}&device_id={urllib.parse.quote(sys.argv[2])}")
        poke()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
