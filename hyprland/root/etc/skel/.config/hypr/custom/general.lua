-- Sunshine OS low-spec mode (see custom/env.lua): no blur, shadows, animations or dimming, which cost the most on a
-- small computer and on software drawing. Your own lines below this block (or a full-effects file) win.
if os.getenv("SUNSHINE_LOWSPEC") == "1" then
    hl.config({
        decoration = { blur = { enabled = false }, shadow = { enabled = false }, dim_inactive = false },
        animations = { enabled = false },
    })
end
