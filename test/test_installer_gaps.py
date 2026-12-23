"""Installer options added for the competitive gaps: kernel choice, CachyOS optimised repositories and the gaming setup.
Static checks of the catalogue and the setup scripts, plus a real run of each script offline and of `sunshine-repos cpu-level`."""
import os
import pathlib
import stat
import subprocess
import tempfile
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPS = {a["id"]: a for a in tomllib.loads((ROOT / "catalogue/apps.toml").read_text())["app"]}
SETUP = ROOT / "profile/airootfs/usr/share/sunshine/apps-setup"
REPOS = ROOT / "overlay/system/usr/local/bin/sunshine-repos"


class Catalogue(unittest.TestCase):
    def test_the_profile_copy_is_the_catalogue(self):
        self.assertEqual((ROOT / "profile/airootfs/usr/share/sunshine/catalogue.toml").read_text(), (ROOT / "catalogue/apps.toml").read_text())

    def test_options_are_unchecked_and_need_what_they_use(self):
        for ident, needs in {"kernel-zen": ["online"], "kernel-cachyos": ["online"], "cachyos-repos": ["online", "cpu-v3"]}.items():
            self.assertEqual(APPS[ident]["needs"], needs, ident)
        for ident in ("kernel-zen", "kernel-cachyos", "cachyos-repos", "gaming"):
            self.assertFalse(APPS[ident].get("selected") or APPS[ident].get("first_update"), ident)
            self.assertTrue((SETUP / f"{APPS[ident]['setup']}.sh").is_file(), ident)
        self.assertNotIn("needs", APPS["gaming"], "gaming waits for the network by itself, so an offline install still records it")

    def test_every_setup_only_app_has_a_generated_package_in_the_tree(self):
        for ident in ("kernel-cachyos", "cachyos-repos", "gaming"):
            (name,) = APPS[ident]["sunshine"]
            self.assertTrue((ROOT / "pkgs" / name / "PKGBUILD").is_file(), name)
            self.assertIn(f"pending/{ident}", (ROOT / "pkgs" / name / f"{name}.install").read_text())

    def test_scripts_call_the_existing_tools(self):
        self.assertIn("sunshine-gaming install base", (SETUP / "gaming.sh").read_text())
        self.assertIn("sunshine-repos enable cachyos", (SETUP / "cachyos-repos.sh").read_text())
        self.assertIn('sunshine-kernel install "linux-${ID#kernel-}"', (SETUP / "kernel-install.sh").read_text())


class Offline(unittest.TestCase):
    def run_script(self, name, *args):
        with tempfile.TemporaryDirectory() as d:
            curl = pathlib.Path(d) / "curl"
            curl.write_text("#!/bin/sh\nexit 7\n")
            curl.chmod(curl.stat().st_mode | stat.S_IXUSR)
            return subprocess.run(["bash", str(SETUP / name), *args], capture_output=True, text=True, env={**os.environ, "PATH": f"{d}:{os.environ['PATH']}"})

    def test_each_script_waits_with_75_when_there_is_no_network(self):
        for name, args in (("gaming.sh", ("gaming", "u", "/home/u")), ("cachyos-repos.sh", ("cachyos-repos", "u", "/home/u")), ("kernel-install.sh", ("kernel-cachyos", "u", "/home/u"))):
            r = self.run_script(name, *args)
            self.assertEqual(r.returncode, 75, (name, r.stdout, r.stderr))


class CpuLevel(unittest.TestCase):
    def level(self, forced):
        env = {**os.environ, "SUNSHINE_REPOS_CPU_LEVEL": forced}
        return subprocess.run(["python3", str(REPOS), "cpu-level"], capture_output=True, text=True, env=env)

    def test_v3_and_v4_are_printed_lower_levels_say_nothing(self):
        for lvl in ("v3", "v4"):
            r = self.level(lvl)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, lvl))
        for lvl in ("v2", "v1"):
            r = self.level(lvl)
            self.assertEqual((r.returncode, r.stdout), (1, ""))


if __name__ == "__main__":
    unittest.main()
