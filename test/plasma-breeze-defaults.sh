#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dest="$tmp/pkgs/sunshine-plasma-theme"
"$ROOT/tools/stage-sunshine-plasma-theme.sh" "$ROOT" "$dest"

defaults="$tmp/defaults"
cat > "$defaults" <<'EOF'
[kdeglobals][General]
ColorScheme=SunshineDark

[kdeglobals][KDE]
widgetStyle=Breeze

[kwinrc][org.kde.kdecoration2]
ButtonsOnLeft=
ButtonsOnRight=IAX
library=org.kde.kwin.aurorae
theme=__aurorae__svg__Sunshine

[plasmarc][Theme]
name=Sunshine

[ksplashrc][KSplash]
Theme=com.sunshineos.sunshine
Engine=KSplashQML

[Wallpaper]
Image=Sunshine
EOF
python3 "$dest/overrides/patch-plasma-defaults.py" "$defaults"
grep -q '^ColorScheme=SunshineDark$' "$defaults"
grep -q '^widgetStyle=Breeze$' "$defaults"
grep -q '^name=default$' "$defaults"
grep -q '^Theme=com.sunshineos.sunshine$' "$defaults"
! grep -q '^theme=__aurorae__svg__Sunshine$' "$defaults"
! grep -q '^library=org.kde.kwin.aurorae$' "$defaults"
grep -q 'patch-plasma-defaults.py' "$dest/PKGBUILD"
grep -q 'rm -rf .*desktoptheme/Sunshine' "$dest/PKGBUILD"
grep -q 'aurorae/themes/Sunshine' "$dest/PKGBUILD"
grep -q 'Kvantum/Sunshine' "$dest/PKGBUILD"
echo 'Plasma defaults retain Sunshine colors/layout while using Breeze UI and excluding Windows-derived controls'
