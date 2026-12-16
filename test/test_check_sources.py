"""Trust-boundary tests for the source-first release gate."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest


SOURCE = pathlib.Path(__file__).parents[1]
PIN = "D529E172B85954614BE625CDA74372511A583EBA"


class CheckSourcesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "tools").mkdir()
        (self.root / "pkgs/test-gate").mkdir(parents=True)
        (self.root / "tools/source-exceptions.txt").write_text("")
        shutil.copy(SOURCE / "tools/check-sources.sh", self.root / "tools/check-sources.sh")
        shutil.copy(SOURCE / "tools/verify-gpg-signer.py", self.root / "tools/verify-gpg-signer.py")
        (self.root / "pkgs/test-gate/PKGBUILD").write_text(
            "pkgname=test-gate\npkgver=1.0\npkgrel=1\nurl=https://example.invalid\n"
        )
        bindir = self.root / "bin"
        bindir.mkdir()
        (bindir / "curl").write_text('''#!/usr/bin/python3
import json, os, pathlib, sys
args = sys.argv[1:]
if "-o" in args:
    path = pathlib.Path(args[args.index("-o") + 1])
    url = next(arg for arg in args if arg.startswith("https://"))
    if url.endswith(".sig") and os.environ.get("MOCK_NO_SIG"):
        raise SystemExit(22)
    path.write_text("sig" if url.endswith(".sig") else "db")
elif "/rpc/" in args[-1]:
    print(json.dumps({"results": []}))
else:
    raise SystemExit(22)
''')
        (bindir / "gpg").write_text(f'''#!/usr/bin/python3
import os, sys
if os.environ.get("MOCK_BAD_SIG"):
    print("[GNUPG:] BADSIG")
    raise SystemExit(1)
print("[GNUPG:] VALIDSIG {PIN} 20261216 1 4 0 1 10 00 {PIN}")
''')
        (bindir / "bsdtar").write_text('''#!/usr/bin/python3
import os, sys
if os.environ.get("MOCK_BAD_DB"):
    raise SystemExit(1)
print("test-gate-1.0-1/\\ntest-gate-1.0-1/desc")
''')
        for path in bindir.iterdir():
            path.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "SAUR_DB": "https://repo.invalid/sunshine.db",
            "SAUR_SIGNER": PIN,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def run_checker(self, **overrides):
        return subprocess.run(
            ["bash", str(self.root / "tools/check-sources.sh"), "test-gate"],
            cwd=self.root, env={**self.env, **overrides}, capture_output=True, text=True,
        )

    def test_accepts_package_version_from_pinned_signed_database(self):
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_fails_closed_when_database_signature_is_missing(self):
        result = self.run_checker(MOCK_NO_SIG="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refused unverified Sunshine repository database", result.stderr)

    def test_fails_closed_when_database_signature_is_invalid(self):
        result = self.run_checker(MOCK_BAD_SIG="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refused unverified Sunshine repository database", result.stderr)

    def test_fails_closed_when_signed_database_cannot_be_parsed(self):
        result = self.run_checker(MOCK_BAD_DB="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("database is unreadable", result.stderr)


if __name__ == "__main__":
    unittest.main()
