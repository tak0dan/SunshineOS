#!/bin/sh
# unit tests; add END4=<clone of end-4/dots-hyprland> to check real versions too
set -e
cd "$(dirname "$0")/.."
python3 -m unittest -q tests/test_manager.py
if command -v node >/dev/null; then node tests/test_logic.js; else echo "node not found: logic tests skipped"; fi
