#!/bin/sh
cd "$(dirname "$0")/.." && python3 -m unittest -q tests/test_flavor.py
