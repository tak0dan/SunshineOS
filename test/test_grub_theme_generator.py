"""The GRUB theme generator must preserve the tested scrolling menu layout."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent


class GrubThemeGenerator(unittest.TestCase):
    def test_generated_layout_matches_the_live_and_installed_theme(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            source = base / "graphite"
            out = base / "out"
            assets = source / "assets/assets/1080p"
            logos = source / "assets/logos/1080p"
            common = source / "common"
            for path in (source / "backgrounds/1080p", assets, logos, common):
                path.mkdir(parents=True, exist_ok=True)

            Image.new("RGB", (40, 40), (30, 30, 30)).save(source / "backgrounds/1080p/wave-dark.png")
            slices = {
                "menu_nw.png": (24, 24), "menu_n.png": (8, 24), "menu_ne.png": (24, 24),
                "menu_w.png": (24, 8), "menu_c.png": (8, 8), "menu_e.png": (24, 8),
                "menu_sw.png": (24, 24), "menu_s.png": (8, 24), "menu_se.png": (24, 24),
                "select_c.png": (8, 8), "select_e.png": (24, 8), "select_w.png": (24, 8),
                "info.png": (40, 10), "viewbox.png": (40, 40),
            }
            for name, size in slices.items():
                Image.new("RGBA", size, (50, 50, 50, 255)).save(assets / name)
            Image.new("RGBA", (20, 20), (255, 255, 255, 255)).save(logos / "linux.png")
            Image.new("RGBA", (40, 40), (255, 255, 255, 255)).save(base / "logo.png")
            Image.new("RGBA", (40, 40), (255, 255, 255, 255)).save(base / "icon.png")
            (common / "Unifont-Regular-16.pf2").write_bytes(b"fixture font")
            (common / "terminal_box_c.png").write_bytes(b"fixture terminal frame")

            subprocess.run(
                [sys.executable, str(ROOT / "tools/gen-grub-theme.py"), str(source), str(out),
                 str(base / "logo.png"), str(base / "icon.png")],
                check=True,
            )

            expected = (ROOT / "profile/grub/themes/sunshine/theme.txt").read_text()
            self.assertEqual((out / "theme.txt").read_text(), expected)
            for name in slices:
                self.assertTrue((out / name).is_file(), f"generated theme asset missing: {name}")
            self.assertIn('menu_pixmap_style = "menu_*.png"', expected)
            self.assertIn("item_height = 34", expected)


if __name__ == "__main__":
    unittest.main()
