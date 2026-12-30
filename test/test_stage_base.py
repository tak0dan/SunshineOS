"""Installed systems get the fastfetch and Sun identity files from sunshine-base."""
import os
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "pkgs/sunshine-base/sunshine-base-src.tar.zst"


class StagedBaseFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = os.environ.copy()
        env["SUNSHINE_REPO_SRC"] = str(ROOT.parent / "sunshineos-repo")
        subprocess.run(["bash", "tools/sync-overlay.sh"], cwd=ROOT, env=env, check=True)
        subprocess.run(["bash", "tools/stage-base.sh"], cwd=ROOT, env=env, check=True)
        listing = subprocess.run(
            ["tar", "--zstd", "-tf", str(SOURCE)], cwd=ROOT,
            check=True, capture_output=True, text=True,
        ).stdout.splitlines()
        cls.entries = {path.removeprefix("./") for path in listing}
        cls.verbose = subprocess.run(
            ["tar", "--zstd", "-tvf", str(SOURCE)], cwd=ROOT,
            check=True, capture_output=True, text=True,
        ).stdout

    def test_fastfetch_config_and_new_user_logo_link_are_staged(self):
        for path in (
            "etc/sunshine/edition-logo.png",
            "etc/xdg/fastfetch/config.jsonc",
            "etc/skel/.config/fastfetch/logo/current",
            "etc/profile.d/sunshine-fastfetch-logo.sh",
            "etc/fish/conf.d/sunshine-fastfetch-logo.fish",
        ):
            with self.subTest(path=path):
                self.assertIn(path, self.entries)
        self.assertIn("etc/skel/.config/fastfetch/logo/current -> /etc/sunshine/edition-logo.png", self.verbose)
        self.assertIn("etc/sunshine/edition-logo.png -> /usr/share/sunshine/editions/sol/logo.png", self.verbose)
        self.assertNotIn("etc/environment", self.entries)  # Arch's pam package owns this path.
        self.assertIn("FASTFETCH_LOGO_ALIAS_DIR=/usr/share/sunshine/fastfetch/logos", (ROOT / "profile/airootfs/etc/environment").read_text())
        for sun in ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "eirwen", "eliz"):
            self.assertIn(f"usr/share/sunshine/fastfetch/logos/{sun}.png -> ../../flavors/{sun}/logo.png", self.verbose)
        self.assertIn("usr/share/sunshine/fastfetch/logos/sunshineos.txt -> ../sunshine_os.txt", self.verbose)

    def test_sun_identity_visuals_and_login_defaults_are_staged(self):
        for path in (
            "usr/bin/sunshine-identity",
            "usr/bin/sunshine-flavor-install",
            "usr/bin/sunshine-visuals",
            "usr/bin/sunshine-visuals-gui",
            "usr/share/applications/sunshine-visuals.desktop",
            "usr/share/sunshine/wallpaper.png",
            "usr/share/sunshine/logos/fastfetch/sol.txt",
            "usr/share/sunshine/visuals/profiles/plasma-look/config/kdeglobals",
            "etc/xdg/autostart/sunshine-user-palette.desktop",
            "etc/xdg/autostart/sunshine-de-visuals.desktop",
            "usr/share/sunshine/adopt/etc/sddm.conf.d/10-sunshine.conf",
            "usr/share/sunshine/adopt/etc/sddm.conf.d/20-sunshine-sessions.conf",
        ):
            with self.subTest(path=path):
                self.assertIn(path, self.entries)

        for sun in ("sirius", "betelgeuse", "capella", "polaris", "canopus"):
            self.assertNotIn(f"usr/share/sunshine/logos/fastfetch/{sun}.txt", self.entries)

        pkgbuild = (ROOT / "pkgs/sunshine-base/PKGBUILD").read_text()
        for sun in ("betelgeuse", "capella", "polaris", "canopus"):
            self.assertIn(f"sunshine-art-{sun}", pkgbuild)
        self.assertNotIn("sunshine-art-sirius", pkgbuild)
        self.assertNotIn("sunshine-art-eirwen", pkgbuild)

    def test_eirwen_configuration_is_staged_and_artwork_is_fetched_on_demand(self):
        for path in (
            "usr/share/sunshine/nixos/eirwen/configuration.nix",
            "usr/share/sunshine/nixos/eirwen/configure-install.py",
            "usr/share/sunshine/nixos/eirwen/sunshine-fastfetch",
        ):
            with self.subTest(path=path):
                self.assertIn(path, self.entries)
        self.assertNotIn("usr/share/sunshine/nixos/eirwen/assets/logo.png", self.entries)
        self.assertNotIn("usr/share/sunshine/nixos/eirwen/assets/wallpaper-5-3840x2160.jpg", self.entries)
        self.assertTrue((ROOT / "profile/airootfs/usr/local/bin/sunshine-fetch-eirwen-assets").is_file())
        self.assertNotIn("usr/share/sunshine/nixos/eirwen/flake.nix", self.entries)
        self.assertNotIn("usr/share/sunshine/nixos/eirwen/flake.lock", self.entries)

    def test_base_is_registered_before_text_installer_creates_first_user(self):
        script = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        register = script.index("/usr/local/bin/sunshine-register-base || echo", script.index(".sunshine-chroot.sh"))
        create = script.index('useradd -m -G wheel,audio,video,storage,optical,lp,network,power,input,i2c')
        self.assertLess(register, create)

    def test_calamares_registers_base_and_applies_flavor_before_users(self):
        settings = (ROOT / "profile/airootfs/etc/calamares/settings.conf").read_text()
        sequence = settings.split("- exec:\n", 1)[1].split("- show:\n", 1)[0]
        self.assertLess(sequence.index("shellprocess@ownbase"), sequence.index("shellprocess@flavor"))
        self.assertLess(sequence.index("shellprocess@flavor"), sequence.index("- users\n"))


if __name__ == "__main__":
    unittest.main()
