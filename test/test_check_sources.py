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
        (self.root / "pkgs/test-git").mkdir()
        (self.root / "pkgs/test-git/PKGBUILD").write_text(
            "pkgname=test-git\npkgver=1.2.r2.gabcdef0\npkgrel=1\n"
            "url=https://github.com/tak0dan/test-git\n"
            "source=(test-git::git+https://github.com/tak0dan/test-git)\n"
        )
        (self.root / "pkgs/test-release").mkdir()
        (self.root / "pkgs/test-release/PKGBUILD").write_text(
            "pkgname=test-release\npkgver=2.0\npkgrel=1\n"
            "url=https://github.com/tak0dan/test-release\n"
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
    version = os.environ.get("MOCK_AUR_VERSION", "")
    results = [{"Version": version}] if version else []
    print(json.dumps({"results": results}))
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
print(os.environ.get("MOCK_DB_ENTRY", "test-gate-1.0-1/") + "\\n")
''')
        (bindir / "git").write_text('''#!/usr/bin/python3
import os, sys
args = sys.argv[1:]
if "--tags" in args:
    tag = os.environ.get("MOCK_TAG", "v2.0")
    print("0123456789abcdef0123456789abcdef01234567\\trefs/tags/" + tag)
elif "ls-remote" in args:
    head = os.environ.get("MOCK_GIT_HEAD", "abcdef0123456789abcdef0123456789abcdef01")
    if head:
        print(head + "\\tHEAD")
else:
    raise SystemExit(2)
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

    def run_checker(self, *packages, **overrides):
        return subprocess.run(
            ["bash", str(self.root / "tools/check-sources.sh"), *(packages or ("test-gate",))],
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

    def test_accepts_git_package_at_pushed_source_head_past_release_tag(self):
        result = self.run_checker(
            "test-git", MOCK_DB_ENTRY="test-git-1.2.r2.gabcdef0-1/"
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_accepts_prepacked_repo_release_with_lower_pkgrel_when_aur_is_current(self):
        result = self.run_checker(
            "test-git",
            MOCK_DB_ENTRY="test-git-1.2.r2.gabcdef0-0.1/",
            MOCK_AUR_VERSION="1.2.r2.gabcdef0-1",
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_rejects_repo_copy_with_older_upstream_pkgver_even_when_aur_is_current(self):
        result = self.run_checker(
            "test-git",
            MOCK_DB_ENTRY="test-git-1.2.r1.g1234567-0.1/",
            MOCK_AUR_VERSION="1.2.r2.gabcdef0-1",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pkgver 1.2.r2.gabcdef0 here, 1.2.r1.g1234567", result.stdout)

    def test_rejects_git_package_when_version_commit_is_not_remote_head(self):
        result = self.run_checker(
            "test-git", MOCK_DB_ENTRY="test-git-1.2.r2.gabcdef0-1/",
            MOCK_GIT_HEAD="1234567890abcdef1234567890abcdef12345678",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stale VCS source", result.stdout)

    def test_fails_closed_when_git_source_head_cannot_be_verified(self):
        result = self.run_checker(
            "test-git", MOCK_DB_ENTRY="test-git-1.2.r2.gabcdef0-1/", MOCK_GIT_HEAD=""
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot verify pushed VCS source revision", result.stdout)

    def test_release_package_still_requires_a_matching_published_tag(self):
        result = self.run_checker(
            "test-release", MOCK_DB_ENTRY="test-release-2.0-1/", MOCK_TAG="v1.9"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("NEWER than its repository", result.stdout)


if __name__ == "__main__":
    unittest.main()
