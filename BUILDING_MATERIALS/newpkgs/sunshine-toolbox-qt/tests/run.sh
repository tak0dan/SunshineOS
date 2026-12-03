#!/bin/sh
cd "$(dirname "$0")/.." && QT_QPA_PLATFORM=offscreen exec python3 -m unittest -q tests/test_toolbox.py
