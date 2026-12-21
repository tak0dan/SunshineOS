"""The Sunshine CLI adapter preserves upstream Fastfetch and Sun logo support."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKGBUILD = ROOT / "pkgs/sunshine-fastfetch/PKGBUILD"
EIRWEN = ROOT / "profile/airootfs/usr/share/sunshine/nixos/eirwen"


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

    def test_cli_adapter_and_runtime_regressions_are_checked_by_package(self):
        text = PKGBUILD.read_text()
        self.assertIn("sunshine-fastfetch", text)
        self.assertIn('install -Dm755 "$srcdir/sunshine-fastfetch" "$pkgdir/usr/bin/fastfetch"', text)
        self.assertIn("test_wrapper.py", text)
        self.assertIn("logo-aliases.sh", text)
        self.assertIn("ctest --test-dir build --output-on-failure", text)
        self.assertNotIn("patch -p1", text)

    def test_arch_adapter_keeps_eirwen_source_patch_available(self):
        patch = ROOT / "pkgs/sunshine-fastfetch/fastfetch-logo-aliases.patch"
        self.assertEqual((ROOT / "nixos/eirwen/fastfetch-logo-aliases.patch").read_bytes(), patch.read_bytes())

    def test_eirwen_uses_the_same_patch_and_exposes_every_sun_alias(self):
        config = (EIRWEN / "configuration.nix").read_text()
        self.assertIn("pkgs.fastfetch-unwrapped.overrideAttrs", config)
        self.assertIn("pkgs.fastfetch.override", config)
        self.assertIn('environment.sessionVariables.FASTFETCH_LOGO_ALIAS_DIR = "/etc/sunshine/fastfetch/logos"', config)
        self.assertIn('environment.etc."xdg/fastfetch/config.jsonc".text', config)
        self.assertIn('"logo": { "type": "auto", "source": "Eirwen" }', config)
        for sun in ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "eirwen", "eliz"):
            with self.subTest(sun=sun):
                art = ROOT / f"pkgs/sunshine-starmap/flavors/{sun}/logo.png"
                self.assertEqual((ROOT / f"nixos/eirwen/assets/fastfetch/{sun}.png").read_bytes(), art.read_bytes())
        self.assertIn('ln -s ${./assets/fastfetch}/sunshine_os.txt "$out/sunshineos.txt"', config)
        fetcher = (ROOT / "profile/airootfs/usr/local/bin/sunshine-fetch-eirwen-assets").read_text()
        self.assertIn("22568dd30751289445407643e0339fd95c5cf35d", fetcher)
        self.assertIn("git -C \"$work/repo\" sparse-checkout set eirwen", fetcher)
        self.assertIn("assets source unexpectedly contains software patches", fetcher)


if __name__ == "__main__":
    unittest.main()
