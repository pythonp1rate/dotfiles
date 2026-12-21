#!/usr/bin/env bash
# Battery for waybar (custom/battery).
#   Normal:            battery icon for the current level.
#   Clicked, plugged:  plug icon.
#   Clicked, battery:  percentage.
# `battery.sh toggle` flips the clicked state and refreshes the bar (signal 9).

STATE="${XDG_RUNTIME_DIR:-/tmp}/waybar-battery-alt"

if [ "$1" = "toggle" ]; then
    if [ -e "$STATE" ]; then rm -f "$STATE"; else touch "$STATE"; fi
    pkill -RTMIN+9 -x waybar
    exit 0
fi

bat=""; ac=0
for ps in /sys/class/power_supply/*; do
    case "$(cat "$ps/type" 2>/dev/null)" in
        Battery) [ -z "$bat" ] && bat="$ps" ;;
        Mains)   [ "$(cat "$ps/online" 2>/dev/null)" = 1 ] && ac=1 ;;
    esac
done
[ -z "$bat" ] && exit 0

cap=$(cat "$bat/capacity")
status=$(cat "$bat/status")

icons=(󰁺 󰁻 󰁼 󰁽 󰁾 󰁿 󰂀 󰂁 󰂂 󰁹)
i=$(( cap / 10 )); [ "$i" -gt 9 ] && i=9
icon="${icons[$i]}"

if [ -e "$STATE" ]; then
    if [ "$ac" = 1 ]; then text="󰚥"; else text="${cap}%"; fi
else
    text="$icon"
fi

class=""
if [ "$ac" = 1 ]; then
    class="plugged"
    [ "$status" = "Charging" ] && class="charging"
elif [ "$cap" -le 20 ]; then
    class="critical"
elif [ "$cap" -le 30 ]; then
    class="warning"
fi

case "$status" in
    Charging)     what="Charging" ;;
    Discharging)  what="On battery" ;;
    *)            [ "$ac" = 1 ] && what="Plugged in" || what="$status" ;;
esac

printf '{"text":"%s","tooltip":"%s%% · %s","class":"%s"}\n' "$text" "$cap" "$what" "$class"
