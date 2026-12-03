#!/bin/sh
cd "$(dirname "$0")/.." && python3 -m unittest -q tests/test_unison.py && python3 -m unittest -q tests/test_design.py && python3 -m unittest -q tests/test_gui.py
