#!/bin/bash
# Connect the Kitchen speaker over Bluetooth at login.
# Bluetooth may not be powered yet right after login, and the speaker may be
# off, so try for about a minute and then give up quietly.

DEVICE="80:C5:F2:65:5A:D8"

for _ in $(seq 1 12); do
    if bluetoothctl info "$DEVICE" 2>/dev/null | grep -q "Connected: yes"; then
        exit 0
    fi
    if bluetoothctl show 2>/dev/null | grep -q "Powered: yes"; then
        timeout 15 bluetoothctl connect "$DEVICE" >/dev/null 2>&1 && exit 0
    fi
    sleep 5
done
exit 1
