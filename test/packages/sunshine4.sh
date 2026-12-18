# sunshine4 v2 against a real end-4 shell: unit tests, apply/remove byte-exactness, then the shell under nested Hyprland (needs /dev/dri/renderD128)
pacman-key --init >/dev/null 2>&1; pacman-key --populate >/dev/null 2>&1
pacman -Sy --noconfirm >/dev/null 2>&1
pacman -S --noconfirm --needed hyprland quickshell weston grim nodejs ttf-roboto noto-fonts papirus-icon-theme qt6-5compat qt6-multimedia qt6-positioning qt6-sensors qt6-virtualkeyboard qt6-tools qt6-wayland jq >/tmp/pac.log 2>&1 || tail -5 /tmp/pac.log
useradd -m u; cp -r /s4 /home/u/s4; cp -r /end4/dots/.config/quickshell /tmp/qs-orig; chown -R u /home/u
cat > /tmp/u.sh <<'U'
cd ~/s4; export HOME=/home/u
sh tests/run.sh 2>&1 | tail -5
mkdir -p ~/.config/quickshell; cp -r /end4/dots/.config/quickshell/ii ~/.config/quickshell/ii
cp -r ~/.config/quickshell/ii /tmp/ii-before
sh install.sh; export PATH=$HOME/.local/bin:$PATH
sunshine4 check; sunshine4 apply desktop; sunshine4 apply taskbar; sunshine4 list
qmllint --version 2>/dev/null | head -1
export XDG_RUNTIME_DIR=/tmp/xdg; mkdir -p -m700 $XDG_RUNTIME_DIR; export LIBGL_ALWAYS_SOFTWARE=1
mkdir -p ~/.config/hypr
echo 'hl.monitor({ output = "", mode = "1280x800@60", position = "0x0", scale = 1 })' > ~/.config/hypr/hyprland.lua
# Hyprland's own headless backend on the host's render node (the nested-in-weston route fails: no dmabuf in a pixman weston)
AQ_BACKENDS=headless AQ_DRM_DEVICES=/dev/dri/renderD128 Hyprland >/tmp/hypr.out 2>&1 &
for i in $(seq 40); do ls $XDG_RUNTIME_DIR/wayland-[0-9] >/dev/null 2>&1 && break; sleep .5; done
ls $XDG_RUNTIME_DIR; tail -5 /tmp/hypr.out
export WAYLAND_DISPLAY=$(basename $(ls $XDG_RUNTIME_DIR/wayland-[0-9] | head -1)); export HYPRLAND_INSTANCE_SIGNATURE=$(ls $XDG_RUNTIME_DIR/hypr | head -1)
quickshell -c ii >/tmp/qs.log 2>&1 &
sleep 25; grim /shots/s4.png; echo grim=$?
grep -i 'error\|warn' /tmp/qs.log | grep -v qt.qpa | sort | uniq -c | sort -rn | head -12 | cut -c1-220
cp /tmp/qs.log /tmp/hypr.out /shots/; chmod a+r /shots/*
sunshine4 remove --all; diff -r /tmp/ii-before ~/.config/quickshell/ii && echo "REMOVE BYTE-EXACT"
U
chmod 755 /tmp/u.sh; runuser -u u -- bash /tmp/u.sh
