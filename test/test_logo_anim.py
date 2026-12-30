"""The tools' logo animation (sunshine_anim.py, the website's hero) and the splash player."""
import importlib.util
import re
import unittest
from pathlib import Path

PLAY = (Path(__file__).resolve().parents[1] / "profile" / "airootfs" / "usr" / "share"
        / "sunshine" / "logo-anim" / "play.py")


class SplashPlayerTests(unittest.TestCase):
    def test_old_ui_sh_cannot_start_the_endless_player(self):
        # an older ui.sh runs play.py only if it mentions this flag; without tool mode it would loop until a key is pressed
        self.assertNotIn("--tool", PLAY.read_text())

    def test_player_compiles(self):
        compile(PLAY.read_text(), str(PLAY), "exec")


class NumpyIsOptionalTests(unittest.TestCase):
    def test_the_splash_is_skipped_without_numpy_and_numpy_is_an_optdepend(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("python3 -c 'import numpy'", (root / "profile/airootfs/usr/local/bin/sunshine-session").read_text())
        pkgbuild = (root / "pkgs/sunshine-base/PKGBUILD").read_text()
        self.assertRegex(pkgbuild, r"(?m)^optdepends=\(.*'python-numpy: ")
        self.assertNotRegex(pkgbuild, r"(?m)^depends=\(.*python-numpy")


def load_anim():
    spec = importlib.util.spec_from_file_location("sunshine_anim", PLAY.with_name("sunshine_anim.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ToolLogoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = load_anim()
        cls.meta, cls.frames = cls.a.load_logo()

    def test_the_sites_sprite_and_letters(self):
        self.assertEqual((self.meta["w"], self.meta["h"], self.meta["fps"], len(self.frames)), (64, 76, 20, 180))
        for letter, rows in self.a.FONT.items():
            self.assertEqual([len(r) for r in rows], [5] * 7, letter)
        self.assertEqual(self.a.FONT["S"], ".#### #.... #.... .###. ....# ....# ####.".split())   # copied from the site

    def test_every_update_message_fits_every_terminal(self):
        for cols in range(25, 161, 9):
            for rows in (13, 24, 40, 60):
                for message in ("System updated", "Систему оновлено", "Rest well, sunshine 🌙", "x" * 120):
                    plan = self.a.layout(message, cols, rows)
                    if plan is None:
                        continue
                    self.assertLess(plan["height"], rows)
                    for t in (0, 4.4, 5.2, 99):
                        lines = self.a.logo_frame(self.meta, self.frames, plan, t, night=t > 5)
                        self.assertEqual(len(lines), plan["height"])
                        self.assertLessEqual(max(len(re.sub(r"\x1b\[[0-9;]*m", "", l)) for l in lines), cols, (cols, rows, message))

    def test_the_name_strip(self):
        big = self.a.layout("System updated", 120, 45)
        self.assertEqual(big["lines"], ["SYSTEM UPDATED"])
        self.assertEqual(self.a.layout("Систему оновлено", 120, 45)["lines"], ["СИСТЕМУ ОНОВЛЕНО"])
        small = self.a.layout("System updated", 80, 24)
        self.assertEqual(small["label"], "S Y S T E M   U P D A T E D")
        final = [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in self.a.logo_frame(self.meta, self.frames, small, 99)]
        row = next(n for n, l in enumerate(final) if small["label"] in l)
        for neighbour in (final[row - 1], final[row + 1]):                    # a line above and below, nothing of the logo on them
            self.assertIn("─" * 20, neighbour)
        self.assertIsNone(self.a.layout("System updated", 20, 10))


if __name__ == "__main__":
    unittest.main()
