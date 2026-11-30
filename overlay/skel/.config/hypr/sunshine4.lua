-- Sunshine4: desktop grid, widgets menu and taskbar. Turn it off with: sunshine4 autostart off
hl.on("hyprland.start", function()
    -- after end-4's shell, so the desktop grid sits above its wallpaper
    hl.exec_cmd("command -v sunshine4 >/dev/null && sleep 3 && sunshine4 start")
end)
-- SUPER + ALT + D: edit the desktop (widgets and taskbar)
hl.bind("SUPER + ALT + D", hl.dsp.exec_cmd("sunshine4 ipc desktop edit"))
