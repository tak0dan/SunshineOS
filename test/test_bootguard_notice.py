#!/usr/bin/env python3
"""B4 of research/210-iso-break-test.md: where the boot guard cannot work (BIOS, ext4) the installer and the doctor say so."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUARD = ROOT / "overlay/system/usr/local/bin/sunshine-bootguard"
INSTALL = ROOT / "profile/airootfs/usr/local/bin/sunshine-install"
CAL = ROOT / "profile/airootfs/usr/local/bin/sunshine-calamares-bootguard"
DOCTOR = ROOT / "profile/airootfs/usr/local/bin/sunshine-doctor"


class Notice(unittest.TestCase):
    def guard(self, *args):
        with tempfile.TemporaryDirectory() as d:        # a root without /sys/firmware/efi: a BIOS system
            return subprocess.run(["bash", str(GUARD), *args], env={"PATH": os.environ["PATH"], "SUNSHINE_ROOT": d},
                                  capture_output=True, text=True, timeout=30)

    def test_enable_on_bios_exits_3_and_explains_what_is_missing_and_what_is_not(self):
        r = self.guard("enable")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("needs UEFI", r.stderr)
        self.assertIn("is off", r.stderr)
        self.assertIn("previous system", r.stderr)     # what the person loses
        self.assertIn("estore points", r.stderr)      # what is still there

    def test_script_installer_prints_the_notice_and_repeats_it_at_the_end(self):
        text = INSTALL.read_text()
        self.assertIn("BOOTGUARD_NOTE", text)
        self.assertGreater(text.count("BOOTGUARD_NOTE"), 2)

    def test_calamares_step_prints_the_notice(self):
        self.assertIn("NOTICE", CAL.read_text())

    def test_calamares_step_leaves_the_notice_in_the_installed_system(self):
        with tempfile.TemporaryDirectory() as d:
            t = pathlib.Path(d)
            (t / "usr/local/bin").mkdir(parents=True)
            (t / "usr/local/bin/sunshine-bootguard").write_text("#!/bin/sh\nexit 3\n")
            (t / "usr/local/bin/sunshine-bootguard").chmod(0o755)
            chroot = t / "chroot"
            chroot.write_text('#!/bin/sh\nshift\nexit 3\n'); chroot.chmod(0o755)
            r = subprocess.run(["bash", str(CAL), str(t)], env={"PATH": f"{t}:/usr/bin:/bin", "SUNSHINE_FLAVOR_FILE": "/nonexistent"},
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("NOTICE", (t / "var/log/sunshine/install-notes.log").read_text())

    def test_doctor_reports_an_unsupported_boot_guard(self):
        text = DOCTOR.read_text()
        self.assertIn("sunshine-bootguard status", text)
        self.assertIn("Boot guard is off", text)

    def test_a_system_without_btrfs_gets_an_information_line_not_a_warning(self):
        text = DOCTOR.read_text()
        self.assertIn('"the system is not on btrfs") note "Boot guard is off', text)
        self.assertIn("note() {", text)


if __name__ == "__main__":
    unittest.main()
