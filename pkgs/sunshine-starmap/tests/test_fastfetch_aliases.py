import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUNS = ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "eirwen", "eliz")


class FastfetchAliases(unittest.TestCase):
    def test_package_installs_all_png_aliases_and_sunshineos_ascii(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkgdir = Path(tmp) / "pkg"
            subprocess.run(
                ["bash", "-c", "source PKGBUILD; startdir=$1; pkgdir=$2; package", "test", str(ROOT), str(pkgdir)],
                cwd=ROOT, check=True,
            )
            aliases = pkgdir / "usr/share/sunshine/fastfetch/logos"
            for sun in SUNS:
                alias = aliases / f"{sun}.png"
                self.assertEqual(os.readlink(alias), f"/usr/share/sunshine/flavors/{sun}/logo.png")
                image = pkgdir / "usr/share/sunshine/flavors" / sun / "logo.png"
                self.assertTrue(image.is_file(), sun)
            ascii_logo = aliases / "sunshineos.txt"
            self.assertTrue(ascii_logo.is_file())
            self.assertEqual(ascii_logo.read_bytes(), (ROOT / "fastfetch/sunshineos.txt").read_bytes())


if __name__ == "__main__":
    unittest.main()
