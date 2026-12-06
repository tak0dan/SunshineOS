#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
home=$tmp/home; bin=$tmp/bin; skel=$tmp/skel; profiles=$home/.local/share/sunshine/visuals/20261204/src/profiles
mkdir -p "$home/.local/share/sunshine/visuals/20261204/src" "$bin" "$skel/.config/gtk-3.0"
cp -R "$repo/overlay/system/usr/share/sunshine/visuals/profiles" "$home/.local/share/sunshine/visuals/20261204/src/"
printf '[Settings]\ngtk-theme-name=Breeze-Dark\n' > "$skel/.config/gtk-3.0/settings.ini"
cat > "$bin/pacman" <<'SH'
#!/usr/bin/env bash
case "${2:-}" in
  gnome-shell|xfce4-session|cosmic-session|sway)
    for installed in ${SUNSHINE_TEST_PACMAN_INSTALLED:-}; do
      [ "$installed" = "$2" ] && exit 0
    done
    exit 1
    ;;
esac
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
SUNSHINE_TEST_PACMAN_INSTALLED='gnome-shell xfce4-session cosmic-session sway' \
HOME="$home" PATH="$bin:$PATH" BASH_ENV="$tmp/bash-env" SUNSHINE_SKEL="$skel" \
  bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --offline
test -f "$home/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml"
grep -q 'Breeze-Dark' "$home/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml"
test -f "$home/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml"
grep -q '/usr/share/sunshine/wallpaper.png' "$home/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml"
grep -q '<property name="style" type="int" value="0"/>' "$home/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml"
test -f "$home/.config/cosmic/com.system76.CosmicTheme.Mode/v1/is_dark"
grep -qx true "$home/.config/cosmic/com.system76.CosmicTheme.Mode/v1/is_dark"
test -f "$home/.config/sway/config"
grep -qx 'include /etc/sway/config' "$home/.config/sway/config"
grep -q 'prefer-dark' "$profiles/gnome/dconf.ini"

# With only Xfce installed, restore-visuals must not seed configs for desktop
# packages the user does not have.
home_xfce=$tmp/home-xfce
mkdir -p "$home_xfce/.local/share/sunshine/visuals/20261204/src"
cp -R "$repo/overlay/system/usr/share/sunshine/visuals/profiles" "$home_xfce/.local/share/sunshine/visuals/20261204/src/"
SUNSHINE_TEST_PACMAN_INSTALLED=xfce4-session \
HOME="$home_xfce" PATH="$bin:$PATH" BASH_ENV="$tmp/bash-env" SUNSHINE_SKEL="$skel" \
  bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --offline
test -f "$home_xfce/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml"
test ! -e "$home_xfce/.config/gnome-shell"
test ! -e "$home_xfce/.config/cosmic"
test ! -e "$home_xfce/.config/sway"
echo "GNOME, Xfce, COSMIC and Sway profiles restored without Plasma"
