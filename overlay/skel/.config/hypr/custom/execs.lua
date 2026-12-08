-- Your own startup programs go here (this file is never overwritten by updates of the Sunshine dots).
hl.on("hyprland.start", function ()
    -- rotates the screen, touch and pen on convertibles and tablets; does nothing on a PC without an accelerometer
    hl.exec_cmd("/usr/local/bin/sunshine-autorotate")
end)
