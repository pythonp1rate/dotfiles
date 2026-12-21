-- ======================================================================
-- Lid Switch
-- ======================================================================
-- Lid closed with the external monitor connected: run on the external only.
-- Lid opened: bring the laptop screen back next to it.
-- Must load after machine.monitors, or the switch binds never fire.

local monitors = require("machine.monitors")

local function lid_closed()
    local f = io.open("/proc/acpi/button/lid/LID/state")
    if not f then return false end
    local state = f:read("*a")
    f:close()
    return state:find("closed") ~= nil
end

local function external_connected()
    for _, m in ipairs(hl.get_monitors()) do
        if m.name == monitors.external.output then return true end
    end
    return false
end

local function laptop_off()
    if external_connected() then
        hl.monitor({ output = monitors.laptop.output, disabled = true })
    end
end

local function laptop_on()
    -- Re-enabling needs the full mode, or the panel stays black.
    local laptop = {}
    for k, v in pairs(monitors.laptop) do laptop[k] = v end
    laptop.disabled = false
    hl.monitor(laptop)
end

hl.bind("switch:on:Lid Switch",  laptop_off, { locked = true })
hl.bind("switch:off:Lid Switch", laptop_on,  { locked = true })

-- Booting or logging in with the lid already shut sends no switch event.
hl.on("hyprland.start", function()
    if lid_closed() then laptop_off() end
end)
