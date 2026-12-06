#!/usr/bin/env python3
"""The ISO stages only sunshine-base; live update entrypoints are copied to the installed root."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
STAGER = ROOT / "tools/stage-sunshine-base.sh"


class PackageStage(unittest.TestCase):
    def test_newest_base_replaces_only_base_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            packages, staged = root / "packages", root / "staged"
            packages.mkdir()
            staged.mkdir()
            for name in (
                "sunshine-base-0.9-14-any.pkg.tar.zst",
                "sunshine-base-0.9-15-any.pkg.tar.zst",
                "sunshine-update-1.0.0-5-x86_64.pkg.tar.zst",
            ):
                (packages / name).write_text(name)
            (packages / "sunshine-base-0.9-15-any.pkg.tar.zst.sig").write_text("signature")
            (staged / "sunshine-base-0.9-9-any.pkg.tar.zst").touch()
            (staged / "sunshine-update-1.0.0-4-x86_64.pkg.tar.zst").touch()

            subprocess.run([str(STAGER), str(packages), str(staged)], check=True)

            self.assertEqual(
                sorted(p.name for p in staged.iterdir()),
                [
                    "sunshine-base-0.9-15-any.pkg.tar.zst",
                    "sunshine-base-0.9-15-any.pkg.tar.zst.sig",
                    "sunshine-update-1.0.0-4-x86_64.pkg.tar.zst",
                ],
            )

    def test_installer_copies_live_update_entrypoints_and_wrapper_calls_runner(self):
        installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        wrapper = ROOT / "profile/airootfs/usr/local/bin/sunshine-update"
        runner = ROOT / "profile/airootfs/usr/local/bin/sunshine-update-run"
        self.assertIn('rsync -aHAXx', installer)
        self.assertNotIn("/usr/local/bin", installer.split("copy_system() {", 1)[1].split("\n}", 1)[0])
        self.assertTrue(wrapper.is_file())
        self.assertTrue(runner.is_file())
        self.assertIn("/usr/local/bin/sunshine-update-run", wrapper.read_text())

    def test_profile_uses_wrapper_and_base_runner_without_standalone_update_package(self):
        packages = (ROOT / "profile/packages.x86_64").read_text().splitlines()
        self.assertNotIn("sunshine-update", packages)
        # sunshine-base is registered from the offline archive after the live
        # filesystem copy; it owns the runner, while the copied /usr/local
        # wrapper invokes that runner.
        installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        registrar = (ROOT / "profile/airootfs/usr/local/bin/sunshine-register-base").read_text()
        self.assertIn("sunshine-register-base", installer)
        self.assertIn("/usr/bin/sunshine-update-run", registrar)
        self.assertNotIn("/usr/bin/sunshine-update\"", registrar)
        self.assertTrue(any((ROOT / "profile/airootfs/usr/share/sunshine/pkgs").glob("sunshine-base-*.pkg.tar.zst")))


if __name__ == "__main__":
    unittest.main()
