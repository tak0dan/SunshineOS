"""The Sunshine CLI adapter preserves upstream Fastfetch and Sun logo support."""
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKGBUILD = ROOT / "pkgs/sunshine-fastfetch/PKGBUILD"
EIRWEN = ROOT / "profile/airootfs/usr/share/sunshine/nixos/eirwen"


class FastfetchPackage(unittest.TestCase):
    def test_system_logo_is_scaled_for_konsole_without_distorting_aspect_ratio(self):
        config = (ROOT / "profile/airootfs/etc/xdg/fastfetch/config.jsonc").read_text()
        logo = config.split('"logo": {', 1)[1].split("\n  },", 1)[0]
        self.assertIn('"width": 20', logo)
        self.assertNotIn('"height"', logo)

    def test_terminal_text_logos_are_scaled_once_to_24_columns(self):
        tool = ROOT / "tools/scale-fastfetch-text.py"
        spec = importlib.util.spec_from_file_location("scale_fastfetch_text", tool)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        paths = [ROOT / "overlay/system/usr/share/sunshine/editions/sol/fastfetch.txt"]
        for sun in ("betelgeuse", "canopus", "capella", "polaris", "sirius"):
            paths.extend((ROOT / f"branding/editions/{sun}/fastfetch.txt",
                          ROOT / f"pkgs/sunshine-art-{sun}/art/fastfetch.txt"))
        for path in paths:
            rows = module.parse(path)
            self.assertLessEqual(len(rows[0]), 24, str(path))
            self.assertLessEqual(len(rows), 22, str(path))
        with tempfile.TemporaryDirectory() as temp:
            copy = pathlib.Path(temp) / "fastfetch.txt"
            shutil.copy(paths[0], copy)
            self.assertFalse(module.scale(copy))

    def test_ascii_sun_logos_fit_fastfetch_limit(self):
        spec = importlib.util.spec_from_file_location("logos", ROOT / "tools/make-fastfetch-logos.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for png in (ROOT / "pkgs/sunshine-starmap/flavors").glob("*/logo.png"):
            lines = re.sub(r"\x1b\[[0-9;]*m", "", module.ascii_art(png)).splitlines()
            self.assertLess(len(lines), 20, png)
            self.assertLess(max(map(len, lines)), 50, png)
            self.assertGreaterEqual(len(lines), 18, png)

    def test_package_adds_to_stock_fastfetch_without_replacing_it(self):
        text = PKGBUILD.read_text()
        self.assertIn("depends=('bash' 'fastfetch')", text)
        for field in ("provides=", "conflicts=", "replaces=", "/usr/bin/fastfetch\"\n  install"):
            self.assertNotIn(field, text)
        self.assertNotIn('"$pkgdir/usr/bin', text)

    def test_removing_the_package_removes_the_injection(self):
        script = (ROOT / "pkgs/sunshine-fastfetch/sunshine-fastfetch.install").read_text()
        with tempfile.TemporaryDirectory() as temp:
            link = pathlib.Path(temp) / "bin/fastfetch"
            run = lambda call: subprocess.run(
                ["bash", "-c", script.replace("_link=/usr/local/bin/fastfetch", f"_link={link}") + call], check=True,
                capture_output=True)
            run("post_install")
            self.assertEqual(os.readlink(link), "/usr/lib/sunshine-fastfetch/launcher")
            run("post_upgrade; pre_remove")
            self.assertFalse(link.is_symlink())
            link.write_text("mine")
            run("post_install; pre_remove")
            self.assertEqual(link.read_text(), "mine")

    def test_sunshineos_art_is_shipped_only_until_upstream_has_it(self):
        self.assertEqual((ROOT / "pkgs/sunshine-fastfetch/sunshineos.txt").read_bytes(),
                         (ROOT / "profile/airootfs/usr/share/sunshine/fastfetch/sunshine_os.txt").read_bytes())
        self.assertIn("--list-logos | grep -qiE '\"sunshine_?os\"'", PKGBUILD.read_text())

    def test_iso_installs_fastfetch_and_the_logos(self):
        packages = (ROOT / "profile/packages.x86_64").read_text().splitlines()
        self.assertIn("sunshine-fastfetch", packages)
        self.assertIn("fastfetch", packages)

    def test_upstream_compatibility_covers_oldest_published_baseline(self):
        script = (ROOT / "pkgs/sunshine-fastfetch/test-upstream-compat.sh").read_text()
        self.assertIn("for version in 2.15.0", script)
        self.assertIn("2.72.0", script)

    def test_eirwen_uses_upstream_neutral_alias_adapter(self):
        config = (EIRWEN / "configuration.nix").read_text()
        self.assertIn("pkgs.writeShellApplication", config)
        self.assertNotIn("overrideAttrs", config)
        self.assertNotIn("fastfetch-logo-aliases.patch", config)
        self.assertIn("exec ${pkgs.bash}/bin/bash ${./sunshine-fastfetch}", config)
        self.assertIn('environment.sessionVariables.FASTFETCH_LOGO_ALIAS_DIR = "/etc/sunshine/fastfetch/logos"', config)
        self.assertIn('environment.etc."xdg/fastfetch/config.jsonc".text', config)
        self.assertIn('"logo": { "type": "auto", "source": "/etc/sunshine/fastfetch/logos/eirwen.png" }', config)
        for sun in ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "eirwen", "eliz"):
            with self.subTest(sun=sun):
                art = ROOT / f"pkgs/sunshine-starmap/flavors/{sun}/logo.png"
                self.assertEqual((ROOT / f"nixos/eirwen/assets/fastfetch/{sun}.png").read_bytes(), art.read_bytes())
        self.assertIn('ln -s ${./assets/fastfetch}/sunshine_os.txt "$out/sunshineos.txt"', config)
        self.assertTrue((EIRWEN / "sunshine-fastfetch").is_file())
        fetcher = (ROOT / "profile/airootfs/usr/local/bin/sunshine-fetch-eirwen-assets").read_text()
        self.assertIn("22568dd30751289445407643e0339fd95c5cf35d", fetcher)
        self.assertIn("git -C \"$work/repo\" sparse-checkout set eirwen", fetcher)

    def test_eirwen_lists_locally_installed_logo_aliases(self):
        wrapper = EIRWEN / "sunshine-fastfetch"
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            aliases = root / "aliases"
            aliases.mkdir()
            (aliases / "eirwen.png").touch()
            (aliases / "sunshineos.txt").write_text("ASCII\n")
            upstream = root / "fastfetch"
            upstream.write_text("#!/bin/sh\nprintf 'Builtin logos:\\n  Linux\\n'\n")
            upstream.chmod(0o755)
            result = subprocess.run(
                [str(wrapper), "--list-logos"], capture_output=True, text=True, check=True,
                env={**os.environ, "SUNSHINE_FASTFETCH_REAL": str(upstream),
                     "FASTFETCH_LOGO_ALIAS_DIR": str(aliases)},
            )
        self.assertTrue(result.stdout.startswith("Builtin logos:\n  Linux\n"))
        self.assertIn("  Eirwen\n", result.stdout)
        self.assertIn("  SunshineOS\n", result.stdout)


if __name__ == "__main__":
    unittest.main()
