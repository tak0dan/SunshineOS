#!/bin/bash
# inside the container as user u: weston (headless) hosts a nested Hyprland, which runs quickshell "ii" with the addons; then a screenshot
export XDG_RUNTIME_DIR=/tmp/xdg; mkdir -p $XDG_RUNTIME_DIR; chmod 700 $XDG_RUNTIME_DIR
export LIBGL_ALWAYS_SOFTWARE=1
weston --backend=headless --renderer=pixman --width=1280 --height=800 --socket=wl-outer >/tmp/weston.log 2>&1 &
for i in $(seq 40); do [ -S $XDG_RUNTIME_DIR/wl-outer ] && break; sleep .25; done
mkdir -p ~/.config/hypr
cat > ~/.config/hypr/hyprland.lua <<'LUA'
hl.monitor({ output = "", mode = "1280x800@60", position = "0x0", scale = 1 })
LUA
WAYLAND_DISPLAY=wl-outer Hyprland >/tmp/hypr.out 2>&1 &
for i in $(seq 60); do ls $XDG_RUNTIME_DIR/wayland-[0-9] >/dev/null 2>&1 && break; sleep .5; done
export WAYLAND_DISPLAY=$(basename $(ls $XDG_RUNTIME_DIR/wayland-[0-9] | head -1))
export HYPRLAND_INSTANCE_SIGNATURE=$(ls $XDG_RUNTIME_DIR/hypr | head -1)
echo "wl=$WAYLAND_DISPLAY sig=$HYPRLAND_INSTANCE_SIGNATURE"
quickshell -c ii >/tmp/qs.log 2>&1 &
sleep ${WAIT:-15}
[ -n "$HOOK" ] && bash -c "$HOOK"
grim /out/shot-$SHOT.png; echo grim=$?
grep -v "^$" /tmp/qs.log | grep -i "error\|warn\|fail" | grep -v "qt.qpa" | sort | uniq -c | sort -rn | head -${NLOG:-15} | cut -c1-230
cp /tmp/qs.log /out/qs-$SHOT.log; chmod a+r /out/*
kill $(jobs -p) 2>/dev/null; exit 0
