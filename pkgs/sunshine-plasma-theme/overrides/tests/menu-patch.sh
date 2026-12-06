#!/usr/bin/env bash
set -euo pipefail
script=${1:?usage: menu-patch.sh PATCH_SCRIPT LAYOUT_JS}
layout=${2:?usage: menu-patch.sh PATCH_SCRIPT LAYOUT_JS}

python3 "$script" "$layout"
grep -q 'bottom.addWidget("org.kde.plasma.kicker")' "$layout"
if grep -q 'bottom.addWidget("org.kde.plasma.kickoff")' "$layout"; then
  echo "the Windows-like Kickoff launcher remains in the layout" >&2
  exit 1
fi
grep -q 'launcher.globalShortcut = "Meta"' "$layout"
grep -q 'launcher.writeConfig("icon", "sunshine-menu")' "$layout"
grep -q 'SunshineOS-Gate-Dawn' "$layout"
python3 - "$layout" <<'PY'
import pathlib
import sys

text = pathlib.Path(sys.argv[1]).read_text()
bottom = text.split("var bottom = new Panel;", 1)[1]
launcher = bottom.index('bottom.addWidget("org.kde.plasma.kicker")')
assert 'bottom.addWidget("org.kde.plasma.panelspacer")' not in bottom[:launcher], "the application menu must start at the left edge, before the flexible spacer"
PY
if grep -q 'com.sunshineos.startmenu' "$layout"; then
  echo "the removed custom launcher remains in the layout" >&2
  exit 1
fi
before=$(sha256sum "$layout" | cut -d' ' -f1)
python3 "$script" "$layout"
after=$(sha256sum "$layout" | cut -d' ' -f1)
test "$before" = "$after"
