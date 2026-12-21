#!/bin/bash
# Actions for the eww sound panel. State comes from audio-state.py.

case "$1" in
  set-sink)
    # Make it the default and move everything that's playing onto it.
    pactl set-default-sink "$2" || exit 1
    pactl list sink-inputs short | awk '{print $1}' | xargs -r -I{} pactl move-sink-input {} "$2"
    ;;
  set-stream-volume)
    # $2 = sink-input index, $3 = app name, $4 = percent.
    # Spotify puts its own volume back on every new song, so change that
    # instead of the stream, or the panel's change gets undone.
    if [ "${3,,}" = "spotify" ] && playerctl -p spotify volume >/dev/null 2>&1; then
      playerctl -p spotify volume "$(awk -v p="$4" 'BEGIN { printf "%.2f", p / 100 }')"
    else
      pactl set-sink-input-volume "$2" "$4%"
    fi
    ;;
  *)
    echo "usage: $0 set-sink <sink-name> | set-stream-volume <index> <app> <percent>" >&2
    exit 1
    ;;
esac
