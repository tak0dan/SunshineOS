#!/usr/bin/env python3
"""App setup must run after pacman has released its transaction lock."""

from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent.parent


class AppHookTests(unittest.TestCase):
    def test_no_alpm_hook_runs_pacman_dependent_app_setup_inside_a_transaction(self):
        hooks = ROOT / "profile/airootfs/usr/share/libalpm/hooks"
        self.assertFalse((hooks / "92-sunshine-apps.hook").exists())
        update = (ROOT / "profile/airootfs/usr/local/bin/sunshine-update-run").read_text()
        self.assertLess(update.index("pacman -Su"), update.index("sunshine-apps apply"))

    def test_base_package_hook_runs_the_versioned_migration_engine(self):
        hook = (ROOT / "profile/airootfs/usr/share/libalpm/hooks/94-sunshine-migrate.hook").read_text()
        self.assertIn("Operation = Install", hook)
        self.assertIn("Operation = Upgrade", hook)
        self.assertIn("Target = sunshine-base", hook)
        self.assertIn("When = PostTransaction", hook)
        self.assertIn("Exec = /usr/local/bin/sunshine-migrate", hook)
        migrations = (ROOT / "profile/airootfs/usr/local/bin/sunshine-migrate").read_text()
        self.assertIn("for f in \"$DIR\"/*.sh", migrations)

    @unittest.skipUnless(shutil.which("bsdtar"), "bsdtar is needed to inspect the ISO's offline package")
    def test_offline_base_package_does_not_restore_the_removed_transaction_hook(self):
        packages = ROOT / "profile/airootfs/usr/share/sunshine/pkgs"
        candidates = sorted(packages.glob("sunshine-base-*.pkg.tar.zst"))
        self.assertTrue(candidates, "the ISO needs an offline sunshine-base package")
        payload = subprocess.run(["bsdtar", "-tf", str(candidates[-1])], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertNotIn("usr/share/libalpm/hooks/92-sunshine-apps.hook", payload)
        self.assertIn("usr/share/libalpm/hooks/94-sunshine-migrate.hook", payload)


if __name__ == "__main__":
    unittest.main()
