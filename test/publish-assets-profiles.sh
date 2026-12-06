#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
theme=$tmp/theme/usr/share
mkdir -p "$theme/plasma/desktoptheme" \
  "$theme/plasma/look-and-feel/com.sunshineos.sunshine/contents/splash" \
  "$theme/plasma/plasmoids" "$theme/aurorae/themes" "$theme/color-schemes"
touch "$theme/plasma/look-and-feel/com.sunshineos.sunshine/contents/splash/Splash.qml"
DRY=1 SUNSHINE_THEME_SRC="$tmp/theme" "$repo/tools/publish-assets.sh" > "$tmp/list"
grep -q '^profiles/gnome/dconf.ini$' "$tmp/list"
grep -q '^profiles/xfce/config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml$' "$tmp/list"
grep -q '^profiles/cosmic/config/cosmic/com.system76.CosmicTheme.Mode/v1/is_dark$' "$tmp/list"
grep -q '^profiles/sway/config/sway/config$' "$tmp/list"
echo "publish-assets staging includes all four desktop and window-manager profiles"
