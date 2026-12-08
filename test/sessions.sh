#!/usr/bin/env bash
# sunshine-sessions with a fake root: the Hyprland bug (session file deleted after a failed install, then Hyprland installed again later)
cd "$(dirname "$0")/.."; S=$PWD/overlay/system/usr/local/bin/sunshine-sessions; pass=0; fail=0
check() { local n=$1; shift; if "$@" >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; fi; }
W=$(mktemp -d); R=$W/r; mkdir -p $R/usr/share/sunshine/{wayland-sessions,sessions} $R/usr/share/{wayland-sessions,xsessions} $R/usr/bin $R/usr/local/bin $W/bin
cp overlay/system/usr/share/sunshine/sessions/sunshine-hyprland.desktop $R/usr/share/sunshine/sessions/
mk() { printf '#!/bin/sh\n' > "$R$1"; chmod +x "$R$1"; }
printf '[Desktop Entry]\nName=Plasma (Sunshine)\nExec=/usr/bin/startplasma\n' > $R/usr/share/sunshine/wayland-sessions/plasma.desktop
printf '[Desktop Entry]\nName=Plasma\nExec=/usr/bin/startplasma\n' > $R/usr/share/wayland-sessions/plasma.desktop; mk /usr/bin/startplasma; mk /usr/local/bin/sunshine-hyprland-session
printf '#!/bin/sh\ncase "$*" in *-Qoq*) echo hypr-owner;; *-Qmq*) [ -f %s/foreign ];; esac\n' $W > $W/bin/pacman; chmod +x $W/bin/pacman
run() { SUNSHINE_ROOT=$R PATH=$W/bin:$PATH "$S" sync; }
L=$R/usr/share/sunshine/wayland-sessions
run; check "no hyprland: no hyprland session" bash -c "[ ! -e $L/sunshine-hyprland.desktop ]"; check "plasma kept as the Sunshine file" grep -q '(Sunshine)' $L/plasma.desktop
# Hyprland installed again later (repository): the Sunshine session comes back, stock entry stays hidden
mk /usr/bin/start-hyprland; printf '[Desktop Entry]\nName=Hyprland\nExec=start-hyprland\n' > $R/usr/share/wayland-sessions/hyprland.desktop; run
check "sunshine hyprland session is back" [ -f $L/sunshine-hyprland.desktop ]; check "stock entry hidden for repo hyprland" bash -c "[ ! -e $L/hyprland.desktop ] && [ ! -L $L/hyprland.desktop ]"
touch $W/foreign; run; check "AUR hyprland is listed too" [ -L $L/hyprland.desktop ]; check "sunshine session still there" [ -f $L/sunshine-hyprland.desktop ]
# any other desktop installed directly with pacman/AUR shows up; broken entries do not
printf '[Desktop Entry]\nName=niri\nExec=niri-session\n' > $R/usr/share/wayland-sessions/niri.desktop; mk /usr/bin/niri-session
printf '[Desktop Entry]\nName=ghost\nTryExec=ghostwm\nExec=ghostwm\n' > $R/usr/share/xsessions/ghost.desktop; run
check "new desktop listed" [ -L $L/niri.desktop ]; check "session without its program hidden" bash -c "[ ! -L $R/usr/share/sunshine/xsessions/ghost.desktop ]"
rm $R/usr/share/wayland-sessions/niri.desktop $R/usr/bin/start-hyprland $R/usr/share/wayland-sessions/hyprland.desktop; run
check "removed desktop disappears" bash -c "[ ! -L $L/niri.desktop ] && [ ! -e $L/sunshine-hyprland.desktop ] && [ ! -L $L/hyprland.desktop ]"
# Steam Console: listed only while both steam and gamescope are installed
cp overlay/system/usr/share/sunshine/sessions/sunshine-steam-console.desktop $R/usr/share/sunshine/sessions/; mk /usr/local/bin/sunshine-steam-session; mk /usr/bin/steam; run
check "no gamescope: no steam console" bash -c "[ ! -e $L/sunshine-steam-console.desktop ]"
mk /usr/bin/gamescope; run; check "steam + gamescope: steam console listed" [ -f $L/sunshine-steam-console.desktop ]
rm $R/usr/bin/steam; run; check "steam removed: steam console gone" bash -c "[ ! -e $L/sunshine-steam-console.desktop ]"
echo "passed $pass, failed $fail"; [ $fail = 0 ]
