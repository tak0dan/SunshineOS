-- Sunshine OS low-spec mode. sunshine-hyprland-session sets SUNSHINE_LOWSPEC=1 on a computer with little memory
-- (or with software drawing): the autostart list then skips the heavy extras. Everything stays installed and works when
-- started by hand. Delete this file, or touch ~/.config/sunshine/full-effects, to get the full start-up list.
if os.getenv("SUNSHINE_LOWSPEC") == "1" then
    local heavy = { "Telegram", "foot %-e btop", "easyeffects", "kdeconnect%-indicator", "sunshine%-pods", "librepods", "sunshine%-pet" }
    local plain = hl.exec_cmd
    hl.exec_cmd = function(cmd, opts, ...)
        if type(cmd) == "string" then
            for _, pattern in ipairs(heavy) do
                if cmd:find(pattern) then return end
            end
            -- the browser that opens on workspace 2 at login costs 400-600 MB
            if type(opts) == "table" and opts.workspace == "2 silent" then return end
        end
        return plain(cmd, opts, ...)
    end
end
