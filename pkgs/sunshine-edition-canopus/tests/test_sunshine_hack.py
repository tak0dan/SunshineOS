"""Tests of sunshine-hack (not shipped). Run: python3 -m unittest discover -s tests   inside the package source directory.
Docker, git, qemu are stubs that log their calls; nothing is built or booted."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
TOOL = SRC / "bin" / "sunshine-hack"
DATA = SRC / "data" / "canopus"


class Env:
    def __init__(self, tools=("docker", "git", "qemu-system-x86_64", "qemu-img")):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"; (self.home / "Projects").mkdir(parents=True)
        self.bin = self.tmp / "bin"; self.bin.mkdir()
        self.log = self.tmp / "calls.log"
        for t in tools:
            self.stub(t)
        (self.bin / "bash").symlink_to("/usr/bin/bash")
        self.proj = self.home / "Projects/SunshineOS"
        (self.proj / "test").mkdir(parents=True); (self.proj / ".git").mkdir(); (self.proj / "docs").mkdir()
        for f in ("make-iso.sh", "build.sh"):
            (self.proj / f).write_text("#!/bin/sh\n")
        (self.proj / "Dockerfile").write_text("FROM scratch\n")
        (self.proj / "VERSION").write_text("1.2\n")
        (self.proj / "test/test_ok.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self): pass\n")
        (self.proj / "test/test_bad.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self): self.fail('x')\n")
        (self.proj / "test/static.sh").write_text("#!/bin/sh\necho static ran\n")
        (self.proj / "docs/RELEASING.md").write_text("# R\n\n## Publishing a release (the normal way)\n\n1. Bump.\n2. Build.\n\n## Next\nignored\n")

    def stub(self, name):
        f = self.bin / name
        f.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\n[ "{name}" = qemu-img ] && for last; do :; done && : > "$last"\nexit 0\n')
        f.chmod(0o755)

    def run(self, *args, cwd=None, extra=None):
        env = {"HOME": str(self.home), "PATH": str(self.bin), "SUNSHINE_HACK_DATA": str(DATA), "LANG": "C", "USER": "tester"}
        env.update(extra or {})
        return subprocess.run([sys.executable, "-I", str(TOOL), *args], capture_output=True, text=True, env=env, cwd=cwd or self.tmp)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""


class Tests(unittest.TestCase):
    def test_help(self):
        e = Env()
        for sub in ([], ["setup"], ["builder"], ["test"], ["iso"], ["vm"], ["release-check"], ["access"], ["envrc"]):
            r = e.run(*sub, "--help")
            self.assertEqual(r.returncode, 0, (sub, r.stderr)); self.assertIn("usage", r.stdout)

    def test_repos_toml_valid_and_complete(self):
        import tomllib
        repos = tomllib.loads((DATA / "repos.toml").read_text())["repo"]
        names = [r["name"] for r in repos]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(sum(bool(r.get("hub")) for r in repos), 1)
        for r in repos:
            self.assertRegex(r["url"], r"^https://github\.com/tak0dan/[A-Za-z0-9._-]+$")
        # every tak0dan url= of the project's own PKGBUILDs is listed, when run inside the checkout
        pk = SRC.parent
        if (pk / "sunshine-starmap/PKGBUILD").exists():
            import re
            for f in pk.glob("*/PKGBUILD"):
                m = re.search(r'^url=["\'](https://github\.com/tak0dan/[^"\']+)', f.read_text(), re.M)
                if m and "sunshine-edition" not in str(f):
                    self.assertIn(m.group(1), [r["url"] for r in repos], str(f))

    def test_setup_clone_and_keep(self):
        e = Env()
        (e.home / "Projects/spkg/.git").mkdir(parents=True)
        r = e.run("setup")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn(f"git clone https://github.com/tak0dan/sunshine-keyring {e.home}/Projects/sunshine-keyring", c)
        self.assertNotIn("clone https://github.com/tak0dan/spkg ", c)
        self.assertIn("= spkg", r.stdout)
        e.log.unlink(); e.run("setup", "--update", "--only", "spkg")
        self.assertIn("pull --ff-only", e.calls())

    def test_setup_dry_and_list(self):
        e = Env()
        self.assertEqual(e.run("setup", "--dry-run").returncode, 0); self.assertEqual(e.calls(), "")
        self.assertIn("SunshineOS", e.run("setup", "--list").stdout)
        self.assertEqual(e.run("setup", "--only", "nope").returncode, 1)

    def test_builder(self):
        e = Env()
        self.assertEqual(e.run("builder", "--pull", cwd=e.proj).returncode, 0)
        self.assertIn("docker build --pull -t sunshineos-builder .", e.calls())
        self.assertEqual(Env(tools=()).run("builder").returncode, 1)

    def test_no_project(self):
        e = Env(); import shutil; shutil.rmtree(e.proj)
        r = e.run("test"); self.assertEqual(r.returncode, 1); self.assertIn("no SunshineOS checkout", r.stderr)

    def test_test_runs_and_reports(self):
        e = Env()
        r = e.run("test", cwd=e.proj)
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stdout, r"ok\s+test_ok.py"); self.assertRegex(r.stdout, r"FAIL\s+test_bad.py"); self.assertRegex(r.stdout, r"ok\s+static.sh")
        r = e.run("test", "ok", cwd=e.proj); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("static.sh", r.stdout.split("not run here")[0].split("\n\n")[-1])
        self.assertEqual(e.run("test", "zzz", cwd=e.proj).returncode, 1)

    def test_iso_env(self):
        e = Env()
        r = e.run("iso", "--fast", "--edition", "Sirius", "--zstd", "15", "--cache", "/x/c", "--repo-src", "/x/b", "--dry-run", cwd=e.proj)
        self.assertEqual(r.returncode, 0)
        for s in ("FAST=1", "SUNSHINE_EDITION=Sirius", "ZSTD_LEVEL=15", "SUNSHINE_CACHE=/x/c", "SUNSHINE_REPO_SRC=/x/b", "./make-iso.sh"):
            self.assertIn(s, r.stdout)
        self.assertIn("./build.sh", e.run("iso", "--build-only", "--dry-run", cwd=e.proj).stdout)
        self.assertEqual(e.calls(), "")

    def test_iso_runs_script_with_env(self):
        e = Env(); (e.proj / "make-iso.sh").write_text('#!/bin/sh\necho "FAST=$FAST ED=$SUNSHINE_EDITION" > "$0.out"\n'); (e.proj / "make-iso.sh").chmod(0o755)
        r = e.run("iso", "--fast", "--edition", "Sol", cwd=e.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((e.proj / "make-iso.sh.out").read_text().strip(), "FAST=1 ED=Sol")

    def test_vm(self):
        e = Env()
        r = e.run("vm", cwd=e.proj); self.assertEqual(r.returncode, 1); self.assertIn("no ISO", r.stderr)
        (e.proj / "out/fast").mkdir(parents=True); iso = e.proj / "out/fast/a.iso"; iso.write_text("x")
        r = e.run("vm", cwd=e.proj)
        if not any(Path(p).is_file() for p in ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/edk2-ovmf/x64/OVMF_CODE.4m.fd")):
            self.skipTest("no OVMF on this host")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn("qemu-img create -f qcow2", c); self.assertIn(f"-cdrom {iso}", c); self.assertIn("OVMF_CODE", c)
        self.assertTrue((e.proj / "test/tmp/hack-OVMF_VARS.fd").exists())

    def test_release_check(self):
        e = Env()
        r = e.run("release-check", cwd=e.proj)
        self.assertIn("1. Bump.", r.stdout); self.assertNotIn("ignored", r.stdout); self.assertIn("1.2", r.stdout)
        (e.proj / "docs/RELEASING.md").unlink()
        self.assertIn("Release checklist", e.run("release-check", cwd=e.proj).stdout)

    def test_access_changes_nothing(self):
        e = Env(); r = e.run("access")
        self.assertEqual(r.returncode, 0); self.assertIn("usermod -aG docker tester", r.stdout); self.assertNotIn("sudo -n", e.calls())

    def test_envrc(self):
        e = Env()
        self.assertIn("sync-overlay.sh", e.run("envrc").stdout)
        self.assertEqual(e.run("envrc", "--install", cwd=e.proj).returncode, 0)
        self.assertEqual(e.run("envrc", "--install", cwd=e.proj).returncode, 1)
        self.assertEqual(subprocess.run(["bash", "-n", str(e.proj / ".envrc")]).returncode, 0)

    def test_envrc_syncs_only_when_overlay_newer(self):
        e = Env(); p = e.proj
        (p / "tools").mkdir(); (p / "overlay/system").mkdir(parents=True); (p / "profile/airootfs").mkdir(parents=True)
        (p / "tools/sync-overlay.sh").write_text(f'#!/bin/sh\necho sync >> "{e.log}"\ntouch profile/airootfs/.gitignore\n'); (p / "tools/sync-overlay.sh").chmod(0o755)
        (p / "overlay/system/f").write_text("1")
        (p / "profile/airootfs/.gitignore").write_text("")
        os.utime(p / "overlay/system/f", (1, 1))   # overlay older: no sync
        harness = f'log_status(){{ :; }}; PATH_add(){{ :; }}; watch_dir(){{ :; }}; cd {p}; . {DATA}/envrc.sample'
        subprocess.run(["bash", "-c", harness], env={"PATH": f"/usr/bin:{e.bin}"}, check=True)
        self.assertEqual(e.calls().count("sync"), 0)
        os.utime(p / "profile/airootfs/.gitignore", (1, 1)); os.utime(p / "overlay/system/f", (2, 2))   # overlay newer: sync
        subprocess.run(["bash", "-c", harness], env={"PATH": f"/usr/bin:{e.bin}"}, check=True)
        self.assertEqual(e.calls().count("sync"), 1)


if __name__ == "__main__":
    unittest.main()
