#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
restore=$repo/profile/airootfs/usr/local/bin/sunshine-restore-visuals
assets=$repo/tools/publish-assets.sh
setup=$repo/profile/airootfs/usr/local/bin/sunshine-plasma-setup

if grep -q 'plasma-apply-desktoptheme Sunshine' "$restore"; then exit 1; fi
if grep -q '__aurorae__svg__Sunshine' "$restore"; then exit 1; fi
if grep -q 'desktoptheme/Sunshine' "$restore"; then exit 1; fi
if grep -q 'aurorae/themes/Sunshine' "$restore"; then exit 1; fi
grep -q 'plasma-apply-colorscheme SunshineDark' "$restore"
grep -q 'plasma/look-and-feel' "$assets"
if grep -Fq 'cp -R "$THEME/plasma/desktoptheme"' "$assets"; then exit 1; fi
if grep -Fq 'cp -R "$THEME/aurorae/themes"' "$assets"; then exit 1; fi
if grep -q 'Kvantum/Sunshine' "$assets"; then exit 1; fi
grep -q 'Breeze' "$repo/BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme/PKGBUILD"
for defaults in "$repo/overlay/skel/.config/plasmarc" "$repo/profile/airootfs/etc/skel/.config/plasmarc"; do grep -qx 'name=default' "$defaults"; done
for kwinrc in "$repo/overlay/skel/.config/kwinrc" "$repo/profile/airootfs/etc/skel/.config/kwinrc"; do if grep -q '__aurorae__svg__Sunshine' "$kwinrc"; then exit 1; fi; done
for cfg in "$repo/overlay/skel/.config/Kvantum/kvantum.kvconfig" "$repo/profile/airootfs/etc/skel/.config/Kvantum/kvantum.kvconfig"; do if [ -f "$cfg" ] && grep -q '^theme=Sunshine$' "$cfg"; then exit 1; fi; done
grep -q 'desktoptheme/Sunshine' "$repo/BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme/PKGBUILD"

grep -q 'widgetStyle Breeze' "$restore"
grep -q 'org.kde.kwin.breeze' "$restore"
echo 'Plasma restore preserves native Breeze controls and publishes Sunshine layout/colors without Windows-derived controls'
