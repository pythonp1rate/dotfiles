#!/usr/bin/env python3
"""Emit the audio panel's state as one JSON line, and again on every change.

Used by eww as a deflisten: it reacts to `pactl subscribe` events instead of
polling, so nothing runs while audio is idle.
"""
import json
import re
import selectors
import subprocess
import sys


def pactl_json(*args):
    out = subprocess.run(["pactl", "-f", "json", *args], capture_output=True, text=True).stdout
    try:
        return json.loads(out or "null")
    except json.JSONDecodeError:
        return None


def pactl_text(*args):
    return subprocess.run(["pactl", *args], capture_output=True, text=True).stdout.strip()


def volume_pct(obj):
    vols = (obj.get("volume") or {}).values()
    pcts = [int(v["value_percent"].rstrip("%")) for v in vols if "value_percent" in v]
    return round(sum(pcts) / len(pcts)) if pcts else 0


def short_device(desc):
    desc = re.sub(r"(High Definition|HD) Audio Controller", "HD Audio", desc)
    desc = re.sub(r"\s+(Pro(\s*\d+)?|Analog Stereo|Digital Stereo.*|Analog|Mono)$", "", desc)
    return desc.strip()


def describe_sink(sink):
    """Friendly label, subtitle and symbolic icon for an output device."""
    desc = sink.get("description", sink["name"])
    port = (sink.get("active_port") or "").lower()
    props = sink.get("properties", {})
    device = short_device(desc)
    form = (props.get("device.form_factor") or "").lower()

    if sink["name"].startswith("bluez_output"):
        icon = "audio-headphones-symbolic" if form in ("headphone", "headset") else "audio-speakers-symbolic"
        return desc, "Bluetooth", icon
    if "pro-output" in sink["name"] or "hdmi" in port or "hdmi" in desc.lower():
        vendor = device.split()[0] if device else "GPU"
        if re.match(r"^(AD|GA|TU|GP|GM|GK)\d{3}|nvidia", vendor, re.I):
            vendor = "NVIDIA"
        return f"{vendor} HDMI / DP", device, "video-display-symbolic"
    if "headphone" in port or form in ("headphone", "headset") or re.search(r"headset|hyperx|airpods|buds", desc, re.I):
        return device, "Headphones", "audio-headphones-symbolic"
    if "speaker" in port or form == "internal":
        return "Speakers", device, "audio-speakers-symbolic"
    return device, "Output", "audio-speakers-symbolic"


def build_state():
    sinks = pactl_json("list", "sinks") or []
    sources = pactl_json("list", "sources") or []
    inputs = pactl_json("list", "sink-inputs") or []
    default_sink = pactl_text("get-default-sink")
    default_source = pactl_text("get-default-source")

    # GPUs expose several identical HDMI "pro-output" sinks; keep one per card.
    seen_cards, out_sinks, by_index = set(), [], {}
    for s in sinks:
        label, sub, icon = describe_sink(s)
        entry = {
            "name": s["name"], "index": s["index"], "label": label, "sub": sub,
            "icon": icon, "default": s["name"] == default_sink,
            "volume": volume_pct(s), "muted": bool(s.get("mute")),
        }
        by_index[s["index"]] = entry
        card = s.get("properties", {}).get("device.bus_path") or s["name"].split(".pro-output")[0]
        if "pro-output" in s["name"]:
            if card in seen_cards and not entry["default"]:
                continue
            seen_cards.add(card)
        out_sinks.append(entry)
    out_sinks.sort(key=lambda e: not e["default"])

    out_sources, src_default = [], {}
    for s in sources:
        if s["name"].endswith(".monitor") or s.get("monitor_source"):
            continue
        entry = {
            "name": s["name"], "label": short_device(s.get("description", s["name"])),
            "sub": "Microphone", "default": s["name"] == default_source,
        }
        if entry["default"]:
            src_default = s
        out_sources.append(entry)
    out_sources.sort(key=lambda e: not e["default"])

    streams = []
    for i in inputs:
        p = i.get("properties", {})
        name = p.get("application.name") or p.get("media.name") or "Unknown"
        sink = by_index.get(i.get("sink"), {})
        streams.append({
            "index": i["index"],
            "name": name[:1].upper() + name[1:],
            "icon": p.get("application.icon_name") or p.get("application.process.binary") or "audio-x-generic",
            "volume": volume_pct(i),
            "muted": bool(i.get("mute")),
            "sink": sink.get("name", ""),
            "sink_label": sink.get("label", "Unknown"),
        })

    dsink = next((s for s in sinks if s["name"] == default_sink), {})
    dlabel = by_index.get(dsink.get("index"), {}).get("label", "No output")
    return {
        "volume": volume_pct(dsink) if dsink else 0,
        "muted": bool(dsink.get("mute")),
        "sink_label": dlabel,
        "mic_volume": volume_pct(src_default) if src_default else 0,
        "mic_muted": bool(src_default.get("mute")),
        "sinks": out_sinks,
        "sources": out_sources,
        "streams": streams,
    }


def emit():
    print(json.dumps(build_state()), flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "once":
        emit()
        return
    proc = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, text=True, bufsize=1)
    emit()
    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ)
    dirty = False
    while True:
        # Debounce bursts of events (dragging a slider sends many).
        ready = sel.select(timeout=0.08 if dirty else None)
        if ready:
            line = proc.stdout.readline()
            if not line:
                break
            if re.search(r"on (sink|source|sink-input|server|card)", line):
                dirty = True
        elif dirty:
            dirty = False
            emit()


if __name__ == "__main__":
    main()
