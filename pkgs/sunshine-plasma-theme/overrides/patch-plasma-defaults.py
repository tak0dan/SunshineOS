#!/usr/bin/env python3
"""Keep the Sunshine layout and palette while using Plasma's native Breeze controls."""
from __future__ import annotations

import pathlib
import sys


DECORATION = "[kwinrc][org.kde.kdecoration2]"
PLASMA_THEME = "[plasmarc][Theme]"


def patch(path: pathlib.Path) -> None:
    lines = path.read_text().splitlines()
    output: list[str] = []
    section = ""
    saw_theme = False
    for line in lines:
        if line.startswith("[") and line.endswith("]"):
            section = line
            if section == DECORATION:
                continue
            if section == PLASMA_THEME:
                saw_theme = True
            output.append(line)
            continue
        if section == DECORATION:
            continue
        if section == PLASMA_THEME and line.startswith("name="):
            output.append("name=default")
            continue
        output.append(line)

    if not saw_theme:
        raise SystemExit(f"unsupported Sunshine Plasma defaults: missing {PLASMA_THEME}: {path}")
    if not any(line == "name=default" for line in output):
        raise SystemExit(f"unsupported Sunshine Plasma defaults: missing theme name in {path}")
    if any(line.startswith("theme=__aurorae__svg__Sunshine") for line in output):
        raise SystemExit(f"Windows-derived Aurorae decoration remains enabled: {path}")
    path.write_text("\n".join(output) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-plasma-defaults.py LOOK_AND_FEEL_DEFAULTS")
    patch(pathlib.Path(sys.argv[1]))
