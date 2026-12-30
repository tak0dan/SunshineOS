#!/bin/sh
cd "$(dirname "$0")/.." && python3 -m unittest -q tests/test_flavor.py tests/test_edition_art.py tests/test_estimate.py tests/test_install.py tests/test_i18n.py tests/test_repo_family.py tests/test_ferruginea.py tests/test_sangvinius.py
