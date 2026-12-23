# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""A fake root and a directory of command stubs: checks see only what a test puts there. No real command of the host is reachable."""
import os
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
os.environ["SUNSHINE_LANG"] = "en"      # golden reports are English whatever the host locale is
from sunshine_health import engine  # noqa: E402
from sunshine_health.core import Ctx, _execute  # noqa: E402


class Fake:
    def __init__(self, deep=False):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "root"
        self.bin = Path(self.tmp.name) / "bin"
        self.root.mkdir()
        self.bin.mkdir()
        self.deep = deep
        self.put("/proc/sys/kernel/osrelease", "6.10.1-arch1\n")     # an installed system, not a container or the live medium
        self.put("/proc/cpuinfo", "vendor_id : GenuineIntel\nflags : fpu vme\n")

    def put(self, path, text="", mode=None):
        p = self.root / path.lstrip("/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        if mode:
            p.chmod(mode)
        return p

    def tool(self, name, body="exit 0"):
        p = self.bin / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(p.stat().st_mode | stat.S_IEXEC)

    def says(self, name, text, rc=0):
        """a stub that prints text (whatever the arguments) and exits rc"""
        data = self.bin / (name + ".out")
        data.write_text(text + "\n")
        # shell builtins only: the stub directory is the whole PATH
        self.tool(name, f'while IFS= read -r l; do echo "$l"; done < "{data}"\nexit {rc}')

    def ctx(self):
        return Ctx(self.root, path=str(self.bin), deep=self.deep)

    def run(self, check_id, deep=None):
        c = self.ctx()
        if deep is not None:
            c.deep = deep
        chk = engine.select(only=[check_id])[0]
        return _execute(c, chk)

    def mounts(self, *lines):
        self.put("/proc/self/mounts", "\n".join(lines) + "\n")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.tmp.cleanup()
