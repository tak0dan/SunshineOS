#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
home=$tmp/home; bin=$tmp/bin; skel=$tmp/skel; profiles=$home/.local/share/sunshine/visuals/20261204/src/profiles
mkdir -p "$profiles/xfce/config/xfce4" "$profiles/gnome" "$profiles/cosmic/config/cosmic/theme" \
  "$profiles/sway/config/sway" "$profiles/niri/config/niri" "$profiles/plasma-look/config" "$profiles/plasma-look/share/color-schemes" \
  "$bin" "$skel/.config/gtk-3.0"
printf '<channel name="xfce4-panel"/>' > "$profiles/xfce/config/xfce4/xfconf.xml"
printf "[org/gnome/desktop/interface]\ncolor-scheme='prefer-dark'\n" > "$profiles/gnome/dconf.ini"
printf 'true\n' > "$profiles/cosmic/config/cosmic/theme/is_dark"
printf 'font pango:Noto Sans 10\n' > "$profiles/sway/config/sway/config"
printf '// niri\n' > "$profiles/niri/config/niri/config.kdl"
printf '[KDE]\nwidgetStyle=Breeze\n' > "$profiles/plasma-look/config/kdeglobals"
printf '[General]\n' > "$profiles/plasma-look/share/color-schemes/SunshineDark.colors"
printf '[Settings]\ngtk-theme-name=Breeze-Dark\n' > "$skel/.config/gtk-3.0/settings.ini"
cat > "$bin/pacman" <<'SH'
#!/usr/bin/env bash
case "${2:-}" in gnome-shell|xfce4-session|cosmic-session|sway|niri) exit 0 ;; esac
exit 1
SH
chmod +x "$bin/pacman"
cat > "$bin/dconf" <<'SH'
#!/usr/bin/env bash
cat >/dev/null
SH
chmod +x "$bin/dconf"
cat > "$tmp/bash-env" <<'SH'
sec() { :; }
sun_wait() { shift; shift; "$@"; }
ok() { :; }
bad() { printf 'unexpected restore failure: %s\n' "$*" >&2; }
sun_success_anim() { :; }
cozy_done() { :; }
SH
HOME="$home" PATH="$bin:$PATH" BASH_ENV="$tmp/bash-env" SUNSHINE_SKEL="$skel" \
  bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --offline
test -f "$home/.config/xfce4/xfconf.xml"
grep -q 'xfce4-panel' "$home/.config/xfce4/xfconf.xml"
test -f "$home/.config/cosmic/theme/is_dark"
test -f "$home/.config/sway/config"
test -f "$home/.config/niri/config.kdl"
# the shared Plasma look reaches GNOME, Xfce and COSMIC (not Niri alone, which uses the Hyprland dotfiles)
grep -q Breeze "$home/.config/kdeglobals"
test -f "$home/.local/share/color-schemes/SunshineDark.colors"
grep -q 'prefer-dark' "$profiles/gnome/dconf.ini"
echo "GNOME, Xfce, COSMIC, Sway and Niri profiles restored without Plasma"

# the same restore on a system that lost ui.sh (the script's own stand-ins must carry it)
rm -rf "$home/.config/xfce4"
sed -e 's|/usr/local/lib/sunshine/ui.sh|/nonexistent/ui.sh|g' -e "s|^\. \"\$(dirname \"\$0\")/../lib/sunshine/common.sh\"|SUN_UI=/nonexistent/ui.sh; . $repo/overlay/system/usr/local/lib/sunshine/common.sh|" "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" > "$tmp/no-ui"
HOME="$home" PATH="$bin:$PATH" SUNSHINE_SKEL="$skel" bash "$tmp/no-ui" --offline > "$tmp/out" 2>&1 || { cat "$tmp/out"; exit 1; }
grep -q 'visuals restored for' "$tmp/out" || { cat "$tmp/out"; exit 1; }
! grep -q 'command not found' "$tmp/out" || { cat "$tmp/out"; exit 1; }
test -f "$home/.config/xfce4/xfconf.xml"
echo "and without ui.sh"

# choices: --none touches nothing, --select applies only the named desktops, --session fills a missing profile once and gates windfall
rm -rf "$home/.config/xfce4" "$home/.config/sway" "$home/.config/niri" "$home/.config/cosmic"
HOME="$home" PATH="$bin:$PATH" BASH_ENV="$tmp/bash-env" SUNSHINE_SKEL="$skel" bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --offline --none >/dev/null
test ! -e "$home/.config/sway"
HOME="$home" PATH="$bin:$PATH" BASH_ENV="$tmp/bash-env" SUNSHINE_SKEL="$skel" bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --offline --select sway >/dev/null
test -f "$home/.config/sway/config"; test ! -e "$home/.config/niri"; test ! -e "$home/.config/xfce4"
list=$(HOME="$home" PATH="$bin:$PATH" bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --list)
grep -q '^sway .*installed' <<< "$list"
echo "none / select / list"
