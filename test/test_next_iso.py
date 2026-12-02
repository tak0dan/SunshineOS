"""Installer source handovers, the greeting's install date, and rebuilding of outdated local packages. No network, no root, no Docker."""
import importlib.machinery
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = Path(os.environ.get("SUNSHINE_HANDOFF_SRC", ROOT.parent / "newpkgs/sunshine-handoff"))
PIN = "2f2a376fdb2ad738bf55f693dd0b474b64bb0ab8"


def script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + text + "\n")
    path.chmod(0o755)


class Tmp(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        self.bin = self.tmp / "bin"

    def env(self, **more):
        return dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", **more)


class SourcesInstall(Tmp):
    def test_installer_never_asks_for_a_build(self):
        target = self.tmp / "target"
        script(target / "usr/bin/sunshine-sources", "exit 0")
        (target / "var/log").mkdir(parents=True)
        script(self.bin / "curl", "exit 0")
        script(self.bin / "arch-chroot", f'echo "$@" > {self.tmp}/args; exit 1')
        r = subprocess.run(["bash", str(ROOT / "profile/airootfs/usr/local/bin/sunshine-sources-install"), str(target)], env=self.env(), capture_output=True)
        self.assertEqual(r.returncode, 0)                 # never fails the installation
        self.assertEqual((self.tmp / "args").read_text().split(), [str(target), "/usr/bin/sunshine-sources", "apply", "--user", "root"])

    @unittest.skipUnless((HANDOFF / "bin/sunshine-sources").exists(), "no sunshine-handoff checkout")
    def test_as_root_sunshine_sources_builds_nothing_but_takes_repository_packages(self):
        loader = importlib.machinery.SourceFileLoader("sunshine_sources", str(HANDOFF / "bin/sunshine-sources"))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        with mock.patch.object(sys, "dont_write_bytecode", True):
            loader.exec_module(mod)
        calls = []
        mod.run = lambda cmd, *a, **k: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")
        mod.aur_info = lambda *a, **k: {"PackageBase": "x"}
        entry = {"name": "x", "git": "https://example.invalid/x.git"}
        for source in ("git", "aur"):
            ok, why = mod.take_from(entry, source, None, "root", "1-1")
            self.assertFalse(ok)
            self.assertIn("never built as root", why)
        self.assertEqual(calls, [])
        ok, _ = mod.take_from(entry, "chaotic-aur", "2-1", "root", "1-1")
        self.assertTrue(ok)
        self.assertIn(["pacman", "-S", "--noconfirm", "chaotic-aur/x"], calls)


if __name__ == "__main__":
    unittest.main()
