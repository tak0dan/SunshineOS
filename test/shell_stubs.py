"""Fake system commands for shell-tool tests: every stub logs its call to calls.log, so nothing touches the host."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class StubCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = pathlib.Path(tmp.name)
        (self.d / "bin").mkdir()
        for name in ("sudo", "pkexec"):   # a tool that wants root must never reach the real one (it locks the account out)
            self.stub(name, "exit 1")

    def stub(self, name, body=""):
        path = self.d / "bin" / name
        path.write_text(f'#!/bin/bash\necho "{name} $*" >> {self.d}/calls.log\n{body}\n')
        path.chmod(0o755)

    def write(self, name, text=""):
        path = self.d / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def calls(self):
        log = self.d / "calls.log"
        return log.read_text().splitlines() if log.exists() else []

    def bash(self, *args, stdin="", **env):
        base = {"PATH": f"{self.d}/bin:{os.environ['PATH']}", "HOME": str(self.d)}
        return subprocess.run(["bash", *args], input=stdin, env={**base, **env}, capture_output=True, text=True, timeout=60)
