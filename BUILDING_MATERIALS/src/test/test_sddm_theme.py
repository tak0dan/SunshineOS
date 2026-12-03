#!/usr/bin/env python3
"""The Sunshine SDDM theme is selected in a drop-in, with a backup, and nothing else in the login configuration moves."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
HELPER = SRC / "overlay/system/usr/local/bin/sunshine-sddm-theme"
if not HELPER.exists():                       # a checkout that only has the profile tree
    HELPER = SRC / "profile/airootfs/usr/local/bin/sunshine-sddm-theme"
DROPIN = pathlib.Path("etc/sddm.conf.d/zz-sunshine-theme.conf")
EXPECTED = "[Theme]\nCurrent=sunshine-sunrise\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.theme = self.write("usr/share/sddm/themes/sunshine-sunrise/Main.qml", "")

    def path(self, name):
        return self.root / name

    def write(self, name, text):
        p = self.path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def run_helper(self, *args):
        return subprocess.run(["bash", str(HELPER), "--root", str(self.root), *args],
                              capture_output=True, text=True, timeout=20)

    def apply(self):
        r = self.run_helper()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r


class Select(Base):
    def test_creates_a_drop_in_when_there_is_no_theme(self):
        self.apply()
        self.assertEqual(self.path(DROPIN).read_text(), EXPECTED)
        self.assertEqual(self.path(DROPIN).stat().st_mode & 0o777, 0o644)
        self.assertFalse(self.path(str(DROPIN) + ".pre-sunshine").exists())

    def test_keeps_other_login_settings_and_backs_up_another_theme(self):
        original = "[Theme]\nCurrent=breeze\n\n[Autologin]\nUser=alice\nSession=plasma\nRelogin=false\n"
        user = self.write("etc/sddm.conf.d/50-user.conf", original)
        autologin = self.write("etc/sddm.conf.d/10-autologin.conf", "[Autologin]\nUser=alice\n")
        self.apply()
        self.assertEqual(user.read_text(), original)                       # the user's file is not rewritten
        self.assertEqual(self.path(str(user) + ".pre-sunshine").read_text(), original)
        self.assertEqual(autologin.read_text(), "[Autologin]\nUser=alice\n")
        self.assertEqual(self.path(DROPIN).read_text(), EXPECTED)

    def test_an_existing_drop_in_keeps_its_other_keys(self):
        original = "[Theme]\nCurrent=breeze\n\n[Autologin]\nUser=alice\nSession=plasma\nRelogin=false\n"
        target = self.write(DROPIN, original)
        self.apply()
        text = target.read_text()
        self.assertIn("Current=sunshine-sunrise", text)
        self.assertNotIn("Current=breeze", text)
        self.assertIn("[Autologin]\nUser=alice\nSession=plasma\nRelogin=false", text)
        self.assertEqual(self.path(str(DROPIN) + ".pre-sunshine").read_text(), original)

    def test_theme_set_in_the_main_config_is_backed_up_and_left_alone(self):
        original = "[Theme]\nCurrent=breeze\n\n[Autologin]\nUser=alice\n"
        main = self.write("etc/sddm.conf", original)
        self.apply()
        self.assertEqual(main.read_text(), original)
        self.assertEqual(self.path(str(main) + ".pre-sunshine").read_text(), original)
        self.assertEqual(self.path(DROPIN).read_text(), EXPECTED)

    def test_a_later_user_drop_in_is_backed_up(self):
        original = "[Theme]\nCurrent=breeze\n[Users]\nMaximumUid=60000\n"
        user = self.write("etc/sddm.conf.d/99-user.conf", original)
        self.apply()
        self.assertEqual(user.read_text(), original)
        self.assertEqual(self.path(str(user) + ".pre-sunshine").read_text(), original)
        self.assertEqual(self.path(DROPIN).read_text(), EXPECTED)

    def test_the_drop_in_wins_over_the_main_config(self):
        self.write("etc/sddm.conf", "[Theme]\nCurrent=breeze\n")
        self.apply()
        self.assertEqual(self.path(DROPIN).read_text(), EXPECTED)


class Idempotent(Base):
    def test_second_run_changes_nothing(self):
        self.apply()
        target = self.path(DROPIN)
        before = (target.read_text(), target.stat().st_mtime_ns)
        r = self.apply()
        self.assertIn("already selected", r.stdout)
        self.assertEqual((target.read_text(), target.stat().st_mtime_ns), before)
        self.assertFalse(self.path(str(DROPIN) + ".pre-sunshine").exists())

    def test_check_and_status(self):
        self.assertEqual(self.run_helper("check").returncode, 1)
        self.apply()
        self.assertEqual(self.run_helper("check").returncode, 0)
        status = self.run_helper("status")
        self.assertEqual(status.returncode, 0)
        self.assertIn("sunshine-sunrise", status.stdout)

    def test_dry_run_writes_nothing(self):
        r = self.run_helper("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("would", r.stdout)
        self.assertFalse(self.path(DROPIN).exists())


class Undo(Base):
    def test_undo_restores_an_existing_drop_in(self):
        original = "[Theme]\nCurrent=breeze\n[Autologin]\nUser=alice\n"
        target = self.write(DROPIN, original)
        self.apply()
        r = self.run_helper("undo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(target.read_text(), original)
        self.assertFalse(self.path(str(DROPIN) + ".pre-sunshine").exists())

    def test_undo_removes_a_new_drop_in(self):
        self.apply()
        r = self.run_helper("undo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.path(DROPIN).exists())

    def test_undo_without_anything_to_undo(self):
        r = self.run_helper("undo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nothing to undo", r.stdout)


class RealSystem(Base):
    def test_an_empty_root_means_the_real_system(self):
        r = subprocess.run(["bash", str(HELPER), "--root", "", "--help"], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Safety(Base):
    def test_a_symlinked_drop_in_is_not_written_through(self):
        outside = self.write("outside.conf", "[Theme]\nCurrent=breeze\n")
        (self.root / "etc/sddm.conf.d").mkdir(parents=True)
        os.symlink(outside, self.path(DROPIN))
        r = self.run_helper()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(outside.read_text(), "[Theme]\nCurrent=breeze\n")
        self.assertTrue(self.path(DROPIN).is_symlink())


class NewTheme(Base):
    OLD = "[Theme]\nCurrent=sunshine\n"

    def test_refuses_to_select_a_theme_that_is_not_installed(self):
        self.theme.unlink()
        r = self.run_helper()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertFalse(self.path(DROPIN).exists())

    def test_the_retired_theme_does_not_count_as_selected(self):
        self.write(DROPIN, self.OLD)
        self.assertEqual(self.run_helper("check").returncode, 1)

    def test_our_old_drop_in_is_replaced_and_never_restored(self):
        installed = self.write("etc/sddm.conf.d/10-sunshine.conf", self.OLD)
        self.write(DROPIN, self.OLD)
        self.apply()
        self.assertEqual(self.path(DROPIN).read_text(), EXPECTED)
        self.assertFalse(self.path(str(DROPIN) + ".pre-sunshine").exists())
        self.assertFalse(self.path(str(installed) + ".pre-sunshine").exists())
        self.assertEqual(self.run_helper("undo").returncode, 0)
        self.assertFalse(self.path(DROPIN).exists())

    def test_the_shipped_configuration_selects_the_new_theme(self):
        found = [p for p in (SRC / "overlay/system/etc/sddm.conf.d/10-sunshine.conf",
                             SRC / "profile/airootfs/etc/sddm.conf.d/10-sunshine.conf",
                             SRC / "profile/airootfs/usr/local/bin/sunshine-install") if p.exists()]
        for p in found:
            self.assertIn("Current=sunshine-sunrise\n", p.read_text(), p)
        packages = SRC / "profile/packages.x86_64"
        if packages.exists():
            self.assertIn("sunshine-sddm-sunrise", packages.read_text().split())


if __name__ == "__main__":
    unittest.main()
