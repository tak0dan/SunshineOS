#!/usr/bin/env bash
# sunshine-sessions with a fake root: the Hyprland bug (session file deleted after a failed install, then Hyprland installed again later)
cd "$(dirname "$0")/.."; S=$PWD/overlay/system/usr/local/bin/sunshine-sessions; pass=0; fail=0
check() { local n=$1; shift; if "$@" >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; fi; }
W=$(mktemp -d); R=$W/r; mkdir -p $R/usr/share/sunshine/{wayland-sessions,sessions} $R/usr/share/{wayland-sessions,xsessions} $R/usr/bin $R/usr/local/bin $W/bin
cp overlay/system/usr/share/sunshine/sessions/sunshine-hyprland.desktop $R/usr/share/sunshine/sessions/
cp overlay/system/usr/share/sunshine/wayland-sessions/sunshine-steam.desktop $R/usr/share/sunshine/wayland-sessions/
printf '[Desktop Entry]\nName=Sunshine (Steam Big Picture)\nExec=/usr/bin/gamescope -e -f -- /usr/bin/steam -tenfoot\nTryExec=/usr/bin/gamescope\nType=Application\nDesktopNames=Steam\n' > $R/usr/share/sunshine/sessions/sunshine-steam.desktop
mk() { printf '#!/bin/sh\n' > "$R$1"; chmod +x "$R$1"; }
printf '[Desktop Entry]\nName=Plasma (Sunshine)\nExec=/usr/bin/startplasma\n' > $R/usr/share/sunshine/wayland-sessions/plasma.desktop
printf '[Desktop Entry]\nName=Plasma\nExec=/usr/bin/startplasma\n' > $R/usr/share/wayland-sessions/plasma.desktop; mk /usr/bin/startplasma; mk /usr/local/bin/sunshine-hyprland-session
printf '#!/bin/sh\ncase "$*" in *-Qoq*) echo hypr-owner;; *-Qmq*) [ -f %s/foreign ];; esac\n' $W > $W/bin/pacman; chmod +x $W/bin/pacman
run() { SUNSHINE_ROOT=$R PATH=$W/bin:$PATH "$S" sync; }
L=$R/usr/share/sunshine/wayland-sessions
check "canonical Steam session template exists" test -f overlay/system/usr/share/sunshine/sessions/sunshine-steam.desktop
check "live Sunshine session entry exists" test -f overlay/system/usr/share/sunshine/wayland-sessions/sunshine-steam.desktop
check "live and managed Steam session entries match" cmp -s overlay/system/usr/share/sunshine/sessions/sunshine-steam.desktop overlay/system/usr/share/sunshine/wayland-sessions/sunshine-steam.desktop
check "SDDM reads the Sunshine Wayland session directory" grep -qx 'SessionDir=/usr/share/sunshine/wayland-sessions' overlay/system/etc/sddm.conf.d/20-sunshine-sessions.conf
run; check "no hyprland: no hyprland session" bash -c "[ ! -e $L/sunshine-hyprland.desktop ]"; check "plasma kept as the Sunshine file" grep -q '(Sunshine)' $L/plasma.desktop
check "steam session hidden when packages are absent" bash -c "[ ! -e $L/sunshine-steam.desktop ]"
mk /usr/bin/steam; run; check "steam session hidden without gamescope" bash -c "[ ! -e $L/sunshine-steam.desktop ]"
mk /usr/bin/gamescope; run; check "Steam session appears when both programs exist" [ -f "$L/sunshine-steam.desktop" ]
check "Steam session launches fullscreen Gamescope and Big Picture" grep -q '^Exec=/usr/bin/gamescope -e -f -- /usr/bin/steam -tenfoot$' "$L/sunshine-steam.desktop"
rm "$R/usr/bin/steam"; run; check "Steam session disappears when Steam is removed" bash -c "[ ! -e $L/sunshine-steam.desktop ]"
mk /usr/bin/steam; rm "$R/usr/bin/gamescope"; run; check "Steam session disappears when Gamescope is removed" bash -c "[ ! -e $L/sunshine-steam.desktop ]"
check "Steam and Gamescope are packages in the ISO profile" bash -c "grep -qx steam profile/packages.x86_64 && grep -qx gamescope profile/packages.x86_64"
check "build pacman config enables multilib" grep -Eq '^\[multilib\]$' profile/pacman.conf
check "session hook refreshes for Steam and Gamescope package changes" bash -c "grep -qx 'Target = usr/bin/steam' overlay/system/usr/share/libalpm/hooks/95-sunshine-sessions.hook && grep -qx 'Target = usr/bin/gamescope' overlay/system/usr/share/libalpm/hooks/95-sunshine-sessions.hook"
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
echo "passed $pass, failed $fail"; [ $fail = 0 ]
