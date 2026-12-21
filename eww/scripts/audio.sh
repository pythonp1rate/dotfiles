#!/bin/bash
# Actions for the eww sound panel. State comes from audio-state.py.

case "$1" in
  set-sink)
    # Make it the default and move everything that's playing onto it.
    pactl set-default-sink "$2" || exit 1
    pactl list sink-inputs short | awk '{print $1}' | xargs -r -I{} pactl move-sink-input {} "$2"
    ;;
  *)
    echo "usage: $0 set-sink <sink-name>" >&2
    exit 1
    ;;
esac
