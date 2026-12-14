"""The patched Fastfetch replaces the distro binary while keeping repository priority rules intact."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKGBUILD = ROOT / "pkgs/sunshine-fastfetch/PKGBUILD"


class FastfetchPackage(unittest.TestCase):
    def test_sunshine_package_provides_and_replaces_upstream(self):
        text = PKGBUILD.read_text()
        self.assertIn("pkgname=sunshine-fastfetch", text)
        self.assertIn("provides=('fastfetch=2.72.0')", text)
        self.assertIn("conflicts=('fastfetch')", text)
        self.assertIn("replaces=('fastfetch')", text)

    def test_iso_installs_patched_package_not_official_fastfetch(self):
        packages = (ROOT / "profile/packages.x86_64").read_text().splitlines()
        self.assertIn("sunshine-fastfetch", packages)
        self.assertNotIn("fastfetch", packages)

    def test_patch_and_runtime_regressions_are_checked_by_package(self):
        text = PKGBUILD.read_text()
        self.assertIn("fastfetch-logo-aliases.patch", text)
        self.assertIn("logo-aliases.sh", text)
        self.assertIn("ctest --test-dir build --output-on-failure", text)


if __name__ == "__main__":
    unittest.main()
