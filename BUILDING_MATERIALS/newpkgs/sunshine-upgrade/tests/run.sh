#!/bin/sh
cd "$(dirname "$0")/.." && python3 -m unittest -q tests/test_upgrade.py tests/test_carry.py
