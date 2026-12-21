#!/usr/bin/env python3
"""Remember open apps and their workspaces, and reopen them after login.

  session.py save      save what's open now
  session.py watch     save every 30 s (started at login)
  session.py restore   reopen the saved apps on their workspaces (at login)
  session.py show      print what would be restored

It reopens apps, not what was inside them: browsers and editors bring back
their own tabs/files if their "restore previous session" setting is on.
"""
import json
import os
import shlex
import subprocess
import sys
import time

STATE = os.path.expanduser("~/.local/state/hypr/session.json")
INTERVAL = 30

# Windows that shouldn't be reopened by hand.
SKIP_CLASSES = {"", "crashreporter", "polkit-gnome-authentication-agent-1", "xdg-desktop-portal-gtk"}
TERMINALS = {"kitty", "foot", "alacritty", "ghostty", "wezterm"}


def hyprctl_json(*args):
    out = subprocess.run(["hyprctl", "-j", *args], capture_output=True, text=True).stdout
    return json.loads(out or "null")


def read(path, mode="r"):
    try:
        with open(path, mode) as f:
            return f.read()
    except OSError:
        return None


def flatpak_app(pid):
    info = read(f"/proc/{pid}/root/.flatpak-info")
    if not info:
        return None
    for line in info.splitlines():
        if line.startswith("name="):
            return line.split("=", 1)[1].strip()
    return None


def shell_cwd(pid):
    """Working directory of a terminal's shell (its first child)."""
    for task in os.listdir(f"/proc/{pid}/task"):
        kids = (read(f"/proc/{pid}/task/{task}/children") or "").split()
        if kids:
            try:
                return os.readlink(f"/proc/{kids[0]}/cwd")
            except OSError:
                pass
    return None


def command_for(client):
    pid = client["pid"]
    app = flatpak_app(pid)
    if app:
        return ["flatpak", "run", app]
    raw = read(f"/proc/{pid}/cmdline", "rb")
    if not raw:
        return None
    cmd = [a.decode(errors="replace") for a in raw.split(b"\0") if a]
    if not cmd:
        return None
    # Electron apps rewrite their cmdline into one space-separated string.
    if len(cmd) == 1 and " " in cmd[0] and not os.path.exists(cmd[0]):
        cmd = cmd[0].split()
    exe = os.path.basename(cmd[0])
    if exe in TERMINALS or client["class"] in TERMINALS:
        cwd = shell_cwd(pid)
        if exe == "kitty" and cwd:
            return [cmd[0], "--directory", cwd]
        return [cmd[0]]
    return cmd


def snapshot():
    clients = [c for c in (hyprctl_json("clients") or []) if c.get("mapped") and c.get("pid", 0) > 0]
    # One entry per process: multi-window apps (browsers) restore their own windows.
    # Prefer the process's main (non-floating, biggest) window for its workspace.
    by_pid = {}
    for c in clients:
        if c["class"] in SKIP_CLASSES or c["workspace"]["id"] < 0:
            continue
        key = c["pid"]
        if c["class"] in TERMINALS:
            key = (c["pid"], c["address"])  # each terminal window is its own thing
        area = c["size"][0] * c["size"][1]
        rank = (not c["floating"], area)
        if key not in by_pid or rank > by_pid[key][0]:
            by_pid[key] = (rank, c)
    entries = []
    for _, c in by_pid.values():
        cmd = command_for(c)
        if cmd:
            entries.append({"class": c["class"], "workspace": c["workspace"]["name"], "cmd": cmd})
    entries.sort(key=lambda e: (e["workspace"], e["class"]))
    return entries


def save():
    entries = snapshot()
    if not entries:
        return  # never wipe the last session with an empty one (e.g. while logging out)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"saved": int(time.time()), "apps": entries}, f, indent=2)
    os.replace(tmp, STATE)


def load():
    try:
        with open(STATE) as f:
            return json.load(f).get("apps", [])
    except (OSError, ValueError):
        return []


def lua_str(s):
    level = "=" * 4
    while f"]{level}]" in s:
        level += "="
    return f"[{level}[{s}]{level}]"


def restore():
    running = {c["class"] for c in (hyprctl_json("clients") or [])}
    for e in load():
        if e["class"] in running and e["class"] not in TERMINALS:
            continue  # already open (e.g. autostarted)
        cmd = shlex.join(e["cmd"])
        ws = f'{e["workspace"]} silent'
        lua = f"hl.exec_cmd({lua_str(cmd)}, {{ workspace = {lua_str(ws)} }})"
        subprocess.run(["hyprctl", "eval", lua], capture_output=True)
        time.sleep(0.4)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "show"
    if action == "save":
        save()
    elif action == "watch":
        while True:
            try:
                save()
            except Exception as err:  # keep watching even if one save fails
                print(f"session save failed: {err}", file=sys.stderr)
            time.sleep(INTERVAL)
    elif action == "restore":
        restore()
    elif action == "show":
        for e in load():
            print(f'{e["workspace"]:>4}  {e["class"]:<24} {shlex.join(e["cmd"])}')
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
