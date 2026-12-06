#!/usr/bin/env python3
"""Use Plasma's classic Kicker menu for the Sunshine application-menu button."""
from __future__ import annotations

import pathlib
import sys


def patch(path: pathlib.Path) -> None:
    text = path.read_text()
    original = '''var launcher = knownWidgetTypes.includes("com.sunshineos.startmenu")
    ? bottom.addWidget("com.sunshineos.startmenu")
    : bottom.addWidget("org.kde.plasma.kickoff");'''
    upstream = 'var launcher = bottom.addWidget("org.kde.plasma.kickoff");'
    fixed = '''// Use Plasma's maintained launcher so mouse, keyboard, search and accessibility
// activation stay reliable across Plasma releases without a Windows-like launcher layout.
// Sunshine supplies its own application-menu icon.
var launcher = bottom.addWidget("org.kde.plasma.kicker");'''
    if original in text:
        text = text.replace(original, fixed, 1)
    elif upstream in text:
        text = text.replace(upstream, fixed, 1)
    elif fixed not in text:
        raise SystemExit(f"unsupported Sunshine Plasma launcher layout: {path}")
    # The upstream leading spacer centers the launcher and pinned apps in a
    # Windows 11 style taskbar. Keep the remaining spacer after the task list
    # so the application menu and apps start at the left edge.
    text = text.replace(
        'bottom.lengthMode = "fill";\nbottom.addWidget("org.kde.plasma.panelspacer");',
        'bottom.lengthMode = "fill";',
        1,
    )
    if 'launcher.writeConfig("icon", "sunshine-menu")' not in text:
        raise SystemExit(f"Sunshine menu icon configuration is missing: {path}")
    bottom = text.split("var bottom = new Panel;", 1)[-1]
    launcher = bottom.find('var launcher = bottom.addWidget("org.kde.plasma.kicker");')
    if launcher < 0 or 'bottom.addWidget("org.kde.plasma.panelspacer");' in bottom[:launcher]:
        raise SystemExit(f"Sunshine application menu is not left-aligned: {path}")
    path.write_text(text)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-menu-launcher.py LAYOUT_JS")
    patch(pathlib.Path(sys.argv[1]))
