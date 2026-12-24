#!/usr/bin/env bash
# Install the login screen theme and the Swedish X11 keyboard layout.
# Run again after changing the wallpaper in hyprlock.conf or ~/.face.
# Usage: ./sddm/install.sh            (asks for your sudo password)
#        ./sddm/install.sh --build DIR  (only build the theme into DIR)

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST=/usr/share/sddm/themes/glass

if [ "${1:-}" = "--build" ]; then
    OUT="${2:?--build needs a folder}"
    mkdir -p "$OUT"
else
    [ "$EUID" -ne 0 ] || { echo "Run this as yourself, not with sudo."; exit 1; }
    OUT="$(mktemp -d)"
    trap 'rm -rf "$OUT"' EXIT
fi

# Same wallpaper as the lock screen, with the same frosting baked in
WALLPAPER="$(awk '/^background/ {b=1} b && $1=="path" {sub(/^[^=]*= */, ""); print; exit}' "$HERE/../hypr/hyprlock.conf")"

cp "$HERE"/glass/* "$OUT/"
mkdir -p "$OUT/faces"
magick "$WALLPAPER" -resize '2560x1600^' -blur 0x25 \
    -evaluate multiply 0.75 -modulate 100,108 -quality 95 "$OUT/background.jpg"
if [ -f "$HOME/.face" ]; then
    magick "$HOME/.face" -resize '260x260^' -gravity center -extent 260x260 \
        \( -size 260x260 xc:black -fill white -draw 'circle 129.5,129.5 129.5,0' \) \
        -alpha off -compose CopyOpacity -composite "PNG32:$OUT/faces/$USER.png"
fi

[ "${1:-}" = "--build" ] && { echo "Built in $OUT"; exit 0; }

sudo install -d -m 755 "$DEST" "$DEST/faces" /etc/X11/xorg.conf.d /etc/sddm.conf.d
sudo install -m 644 "$OUT"/*.* "$DEST/"
for f in "$OUT"/faces/*.png; do
    [ -e "$f" ] && sudo install -m 644 "$f" "$DEST/faces/"
done
sudo install -m 644 "$HERE/00-keyboard.conf" /etc/X11/xorg.conf.d/00-keyboard.conf
printf '[Theme]\nCurrent=glass\n' | sudo tee /etc/sddm.conf.d/theme.conf >/dev/null

echo "Installed. You'll see it the next time you boot or log out."
