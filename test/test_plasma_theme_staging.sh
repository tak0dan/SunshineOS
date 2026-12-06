#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dest="$tmp/pkgs/sunshine-plasma-theme"
mkdir -p "$dest/overrides"
touch "$dest/overrides/stale"
printf 'stale recipe\n' > "$dest/PKGBUILD"

"$ROOT/tools/stage-sunshine-plasma-theme.sh" "$ROOT" "$dest"
cmp -s "$ROOT/BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme/PKGBUILD" "$dest/PKGBUILD"
test -x "$dest/overrides/patch-menu-launcher.py"
test -x "$dest/overrides/tests/menu-patch.sh"
test ! -e "$dest/overrides/stale"

cat > "$tmp/layout.js" <<'EOF'
var image = "file:///usr/share/wallpapers/SunshineOS-Gate-Dawn/";
var bottom = new Panel;
bottom.lengthMode = "fill";
bottom.addWidget("org.kde.plasma.panelspacer");
var launcher = knownWidgetTypes.includes("com.sunshineos.startmenu")
    ? bottom.addWidget("com.sunshineos.startmenu")
    : bottom.addWidget("org.kde.plasma.kickoff");
launcher.globalShortcut = "Meta";
launcher.writeConfig("icon", "sunshine-menu");
bottom.addWidget("org.kde.plasma.panelspacer");
EOF
"$dest/overrides/tests/menu-patch.sh" "$dest/overrides/patch-menu-launcher.py" "$tmp/layout.js"

# The pinned upstream recipe already contains a standalone Kickoff widget;
# staging must replace that form too, while keeping the transformation idempotent.
cat > "$tmp/upstream-layout.js" <<'EOF'
var image = "file:///usr/share/wallpapers/Sunshine/";
var bottom = new Panel;
bottom.lengthMode = "fill";
var launcher = bottom.addWidget("org.kde.plasma.kickoff");
launcher.globalShortcut = "Meta";
launcher.writeConfig("icon", "sunshine-menu");
bottom.addWidget("org.kde.plasma.panelspacer");
EOF
"$dest/overrides/patch-menu-launcher.py" "$tmp/upstream-layout.js"
grep -q 'bottom.addWidget("org.kde.plasma.kicker")' "$tmp/upstream-layout.js"
! grep -q 'bottom.addWidget("org.kde.plasma.kickoff")' "$tmp/upstream-layout.js"
grep -q 'launcher.globalShortcut = "Meta"' "$tmp/upstream-layout.js"
grep -q 'launcher.writeConfig("icon", "sunshine-menu")' "$tmp/upstream-layout.js"
before=$(sha256sum "$tmp/upstream-layout.js" | cut -d' ' -f1)
"$dest/overrides/patch-menu-launcher.py" "$tmp/upstream-layout.js"
after=$(sha256sum "$tmp/upstream-layout.js" | cut -d' ' -f1)
test "$before" = "$after"
