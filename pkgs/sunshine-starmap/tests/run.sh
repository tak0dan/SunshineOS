#!/bin/sh
cd "$(dirname "$0")/.." && python3 -m unittest -q tests/test_flavor.py tests/test_edition_art.py tests/test_fastfetch_aliases.py
