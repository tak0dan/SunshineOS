"""HoldPkg covers the packages the computer needs to start, on new systems and (by migration) on installed ones."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATION = ROOT / "overlay/system/usr/share/sunshine/migrations/0024-hold-boot-packages.sh"
NEED = ["pacman", "glibc", "mkinitcpio", "grub", "btrfs-progs", "sunshine-base"]


def held(text):
    return [n for line in re.findall(r"^\s*HoldPkg\s*=(.*)$", text, re.M) for n in line.split()]


class Migration(unittest.TestCase):
    def run_on(self, text):
        with tempfile.TemporaryDirectory() as d:
            conf = Path(d, "etc/pacman.conf")
            conf.parent.mkdir()
            conf.write_text(text)
            conf.chmod(0o644)
            r = subprocess.run(["bash", str(MIGRATION)], env={**os.environ, "SUNSHINE_ROOT": d}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(conf.stat().st_mode & 0o777, 0o644)
            return conf.read_text()

    def test_missing_names_are_appended_and_user_extras_stay_in_order(self):
        out = self.run_on("[options]\nHoldPkg     = pacman glibc my-tool\nColor\n\n[core]\nServer = x\n")
        self.assertIn("HoldPkg     = pacman glibc my-tool mkinitcpio grub btrfs-progs sunshine-base\n", out)
        self.assertEqual(out.count("HoldPkg"), 1)

    def test_names_are_added_before_a_trailing_comment(self):
        out = self.run_on("[options]\nHoldPkg = pacman glibc # mine\n")
        self.assertEqual(held(out.split("#")[0]), ["pacman", "glibc", "mkinitcpio", "grub", "btrfs-progs", "sunshine-base"])
        self.assertIn("# mine", out)

    def test_crlf_line_does_not_repeat_a_name(self):
        out = self.run_on("[options]\r\nHoldPkg = pacman glibc\r\nColor\r\n")
        self.assertEqual(held(out.replace("\r", "")).count("glibc"), 1)

    def test_second_run_changes_nothing(self):
        once = self.run_on("[options]\nHoldPkg = pacman glibc\n")
        self.assertEqual(self.run_on(once), once)

    def test_absent_line_is_added_under_options(self):
        out = self.run_on("# x\n[options]\nColor\n\n[core]\nServer = x\n")
        self.assertIn(f"[options]\nHoldPkg = {' '.join(NEED)}\nColor\n", out)
        self.assertEqual(out.count("HoldPkg"), 1)

    def test_a_line_in_a_repository_section_does_not_count(self):
        out = self.run_on("[options]\nColor\n[core]\nHoldPkg = pacman\n")
        self.assertIn(f"[options]\nHoldPkg = {' '.join(NEED)}\n", out)
        self.assertIn("[core]\nHoldPkg = pacman\n", out)

    def test_names_on_a_second_line_are_not_repeated(self):
        out = self.run_on("[options]\nHoldPkg = pacman glibc\nHoldPkg = grub\n")
        self.assertEqual(sorted(held(out)), sorted(NEED))

    def test_marker_keeps_the_file(self):
        text = "[options]\n# sunshine: keep-holdpkg-as-is\nHoldPkg = pacman\n"
        self.assertEqual(self.run_on(text), text)


class Shipped(unittest.TestCase):
    def test_every_configuration_we_ship_or_write_holds_them(self):
        for rel in ("profile/pacman.conf", "profile/airootfs/etc/pacman.conf",
                    "overlay/system/usr/local/bin/sunshine-fix-pacman",
                    "pkgs/sunshine-health/lib/sunshine_health/checks_pkg.py"):
            with self.subTest(rel=rel):
                line = re.search(r"HoldPkg\s*= ([a-z0-9. -]+)", (ROOT / rel).read_text()).group(1)
                self.assertEqual(line.split(), NEED)


class Cleanup(unittest.TestCase):
    def test_held_packages_are_not_in_the_unused_list(self):
        script = (ROOT / "profile/airootfs/usr/local/bin/sunshine-cleanup").read_text()
        line = next(l for l in script.splitlines() if l.startswith("orph="))
        code = ('pacman() { printf "%s\\n" grub leftover btrfs-progs; }; pacman-conf() { printf "%s\\n" grub btrfs-progs; }\n'
                + line + '\necho "$orph"')
        self.assertEqual(subprocess.run(["bash", "-c", code], capture_output=True, text=True).stdout, "leftover\n")


HELPER = ROOT / "overlay/system/usr/local/bin/sunshine-hold-explicit"
BIN = ROOT / "overlay/system/usr/local/bin"


class Explicit(unittest.TestCase):
    """--noconfirm answers the HoldPkg question with no: a held package that is only a dependency would stop 'pacman -Rs'.
    Held packages are therefore marked as explicit (never an orphan, never taken by a recursive removal)."""
    def test_installed_held_packages_are_marked_explicit_and_only_those(self):
        with tempfile.TemporaryDirectory() as d:
            stubs = {"id": "echo 0", "sudo": "exit 97", "pkexec": "exit 97", "su": "exit 97",
                     "pacman-conf": "echo pacman glibc grub btrfs-progs",
                     "pacman": f'case "$1" in -Qq) shift; for p; do [ "$p" = grub ] || [ "$p" = -- ] || echo $p; done;; -D) echo "$@" >> {d}/log;; esac'}
            for name, body in stubs.items():
                Path(d, name).write_text("#!/bin/sh\n" + body + "\n")
                Path(d, name).chmod(0o755)
            r = subprocess.run(["setpriv", "--no-new-privs", "bash", str(HELPER)], env={"PATH": f"{d}:/usr/bin:/bin"},
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(Path(d, "log").read_text(), "-D --asexplicit pacman glibc btrfs-progs\n")

    def test_every_script_that_removes_packages_runs_it_first(self):
        for rel in ("profile/airootfs/usr/local/bin/sunshine-cleanup", "overlay/system/usr/local/bin/sunshine-kernel",
                    "overlay/system/usr/local/bin/sunshine-desktops", "profile/airootfs/usr/local/bin/sunshine-live-nvidia"):
            text = (ROOT / rel).read_text()
            with self.subTest(rel=rel):
                first_removal = min(text.index(m) for m in ("pacman -Rns --noconfirm", "pacman -Rs --noconfirm") if m in text)
                self.assertIn("sunshine-hold-explicit", text[:first_removal])

    def test_the_migration_marks_installed_systems(self):
        self.assertIn("sunshine-hold-explicit", MIGRATION.read_text())

    def test_it_is_staged_into_images(self):
        self.assertRegex((ROOT / "tools/stage-base.sh").read_text(), r"for s in [^;]* hold-explicit ")


if __name__ == "__main__":
    unittest.main()
