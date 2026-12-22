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
HANDOFF = Path(os.environ.get("SUNSHINE_HANDOFF_SRC", ROOT.parent / "sunshine-handoff"))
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


class Greeting(Tmp):
    def test_default_carries_no_date(self):
        patch = (ROOT / "hyprland/patches/sunshineos.patch").read_text(errors="replace")
        self.assertIn('+      "since": "install",', patch)
        self.assertIsNone(re.search(r'^\+.*"since": "\d', patch, re.M))

    @unittest.skipUnless((ROOT / "cache/end4-up/.git").exists() and (ROOT / "cache/sunshine-end4/patch").exists(), "no end-4 cache")
    def test_patched_greeting(self):
        tree = self.tmp / "tree"
        ff = tree / "dots/.config/fastfetch"
        ff.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(tree)], check=True)
        for name in ("custom-info.sh", "custom-info.json"):
            r = subprocess.run(["git", "-C", str(ROOT / "cache/end4-up"), "show", f"{PIN}:dots/.config/fastfetch/{name}"], capture_output=True)
            if r.returncode == 0:
                (ff / name).write_bytes(r.stdout)
        for p in (ROOT / "cache/sunshine-end4/patch/dots-hyprland.patch", ROOT / "hyprland/patches/sunshineos.patch"):
            subprocess.run(["git", "-C", str(tree), "apply", "--whitespace=nowarn", "--include=dots/.config/fastfetch/custom-info.*", str(p)], check=True)

        def greet(born, home=self.tmp / "home"):
            script(self.bin / "stat", f"printf '%s\\n' {born}")
            r = subprocess.run(["bash", str(ff / "custom-info.sh")], env=self.env(HOME=str(home)), capture_output=True, text=True, check=True)
            return re.sub(r"\x1b\[[0-9;]*m", "", r.stdout)

        then = int(time.time()) - 5 * 86400
        out = greet(f"0 {then} {then + 86400 * 3} 0")                  # the oldest known birth time wins, unknown (0) ignored
        self.assertIn(f"Running Sunshine OS (since {date.fromtimestamp(then)})", out)
        self.assertRegex(out, r"└[45] days")                          # 4 or 5 across a clock change
        self.assertIn(f"(since {date.today()})", greet(str(int(time.time()))))
        if os.path.exists("/etc/machine-id"):                          # no birth times on this filesystem
            self.assertIn(f"(since {date.fromtimestamp(os.path.getmtime('/etc/machine-id'))})", greet("0 0 0 0"))
        own = self.tmp / "own/.config/fastfetch/from_tak_0"
        own.mkdir(parents=True)
        (own / "custom-info.json").write_text('{"entries":[{"title":"Mine","since":"2020-01-01","units":["years"]},{"title":"Bad","since":"soon"}]}')
        out = greet(str(then), self.tmp / "own")
        self.assertIn("Mine (since 2020-01-01)", out)
        self.assertIn("invalid date", out)


class BuildAur(Tmp):
    def build(self, recipe, *built, package="x", aur_recipe=None, ambiguous=False):
        work = self.tmp / "w"
        (work / f"pkgs/{package}").mkdir(parents=True, exist_ok=True)
        (work / "repo").mkdir(exist_ok=True)
        (work / f"aur/{package}").mkdir(parents=True, exist_ok=True)
        (work / "tools").mkdir(exist_ok=True)
        (work / "tools/ambiguous-aur.txt").write_text(f"{package}\n" if ambiguous else "")
        (work / "tools/native-packages.txt").write_text("gemato\nopenpgp-keys-gentoo-release\nportage-unprefixed\n")
        if aur_recipe is not None:
            (work / f"aur/{package}/PKGBUILD").write_text(aur_recipe)
        for old in (work / "repo").iterdir():
            if old.is_file(): old.unlink()
        for f in built:
            (work / "repo" / f"{package}-{f}-any.pkg.tar.zst").touch()
        (work / "build-aur.sh").write_bytes((ROOT / "build-aur.sh").read_bytes())
        (work / f"pkgs/{package}/PKGBUILD").write_text(recipe)
        script(self.bin / "docker", "exit 0")
        r = subprocess.run(["bash", str(work / "build-aur.sh"), package], env=self.env(SUNSHINE_CACHE=str(self.tmp / "cache")), capture_output=True, text=True, check=True)
        return "nothing to build" not in r.stdout

    def test_fixed_version_follows_the_recipe(self):
        recipe = "pkgname=x\npkgver=1.2.0\npkgrel=1\n"
        self.assertTrue(self.build(recipe))
        self.assertFalse(self.build(recipe, "1.2.0-0.1"))   # a prepacked upstream package sorts below upstream's own
        self.assertTrue(self.build(recipe, "1.2.0-1"))
        self.assertTrue(self.build(recipe, "1.1.0-1"))

    def test_explicit_native_package_follows_normal_release(self):
        recipe = "pkgname=gemato\npkgver=20.15\npkgrel=1\n"
        self.assertFalse(self.build(recipe, "20.15-1", package="gemato"))
        self.assertTrue(self.build(recipe, "20.15-0.1", package="gemato"))

    def test_git_version_follows_upstream(self):
        up = self.tmp / "up"
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@localhost", "-C", str(up)]
        subprocess.run(["git", "init", "-q", str(up)], check=True)
        subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "a"], check=True)
        head = subprocess.run(git + ["rev-parse", "--short=7", "HEAD"], capture_output=True, text=True).stdout.strip()
        recipe = f'pkgname=x\npkgver=0.6.0\npkgrel=1\nurl="file://{up}"\nsource=("$pkgname::git+$url")\npkgver() {{ :; }}\n'
        self.assertTrue(self.build(recipe, "r21.76cfcd0-1"))
        self.assertFalse(self.build(recipe, f"0.6.0.r45.g{head}-1"))
        self.assertFalse(self.build(recipe.replace(f"file://{up}", f"file://{up}-gone"), "r21.76cfcd0-1"))   # offline: keep

    def test_ambiguous_package_uses_aur_recipe_freshness_not_the_sunshine_copy(self):
        package = "sunshine-store-git"
        stale_sunshine = f"pkgname={package}\npkgver=0.6.0\npkgrel=1\n"
        current_aur = f"pkgname={package}\npkgver=1.2.0\npkgrel=1\n"
        self.assertFalse(self.build(stale_sunshine, "1.2.0-1", package=package, aur_recipe=current_aur, ambiguous=True))
        self.assertTrue(self.build(stale_sunshine, "0.6.0-1", package=package, aur_recipe=current_aur, ambiguous=True))

    def test_ambiguous_package_without_cached_aur_recipe_is_rebuilt(self):
        package = "sunshine-store-git"
        self.assertTrue(self.build(f"pkgname={package}\npkgver=0.6.0\npkgrel=1\n", "1.2.0-1", package=package, ambiguous=True))

    def test_aur_list_builds_uni_before_its_store_frontend(self):
        script(self.bin / "docker", "printf 'sunshine-store-git\\nuni-pkg-git\\n'")
        result = subprocess.run(["bash", str(ROOT / "tools/aur-list.sh")], env=self.env(),
                                capture_output=True, text=True, check=True)
        packages = result.stdout.splitlines()
        self.assertLess(packages.index("uni-pkg-git"), packages.index("sunshine-store-git"))


if __name__ == "__main__":
    unittest.main()
