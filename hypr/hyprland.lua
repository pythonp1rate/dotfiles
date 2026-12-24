-- ======================================================================
-- Hyprland Main Config
-- ======================================================================

-- ========================
-- Config Modules
-- ========================
require("configs.env")
require("machine.monitors")
require("configs.workspaces")
require("configs.binds")
require("configs.lid")
require("configs.input")
require("configs.misc")
require("configs.plugins")
require("theme.theme")

-- ========================
-- Autostart
-- ========================
hl.on("hyprland.start", function()
    local home = os.getenv("HOME")

    hl.exec_cmd("swaync")
    hl.exec_cmd("wifi-manager")
    hl.exec_cmd("eww daemon")
    hl.exec_cmd("pypr")  -- scratchpads and magnifier (Super+V, Super+Shift+B, Super+Z)
    hl.exec_cmd("waybar -c " .. home .. "/.config/waybar/config.jsonc -s " .. home .. "/.config/waybar/style.css")
    hl.exec_cmd("awww-daemon")
    hl.exec_cmd("sh -c 'sleep 2 && awww img -o eDP-1 " .. home .. "/Pictures/wallpapers/forrest.jpg && awww img -o HDMI-A-1 " .. home .. "/Pictures/wallpapers/forrest.jpg'")

    -- Connect the Kitchen speaker over Bluetooth (retries for ~1 min, then gives up).
    hl.exec_cmd(home .. "/dotfiles/scripts/kitchen-speaker-autoconnect.sh")

    -- Reopen last session's apps on their workspaces, then keep saving every 30 s.
    -- The wait before watching stops a half-restored desktop overwriting the save.
    local session = home .. "/.config/hypr/scripts/session.py"
    hl.exec_cmd("sh -c 'sleep 3; " .. session .. " restore; sleep 30; exec " .. session .. " watch'")
end)
