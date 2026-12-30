# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
# the repo pytest.ini uses --import-mode=importlib, which does not put this directory on sys.path
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
