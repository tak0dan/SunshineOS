"""The shared theme module: contrast of every theme and accent at the default 70%, settings precedence, safe fallbacks."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "overlay/system/usr/local/lib/sunshine"))
import sunshine_theme as t  # noqa: E402

SUNS = ["#ffc46b", "#ff0000", "#0000ff", "#ffffff", "#000000", "#2f7a2a"]


class Contrast(unittest.TestCase):
    def test_every_theme_and_accent_stays_readable(self):
        for theme in list(t.themes().values()) + [t.LIGHT]:
            for sun in SUNS:
                c = t.roles(theme, sun, env={"SUNSHINE_LOOK": "/nonexistent"})
                a = t.alphas(theme, 70)
                where = (theme["id"], sun)
                for bg in (c["surface"], c["surface_raised"]):
                    self.assertGreaterEqual(t.contrast(c["text"], bg), 4.5, where)
                    self.assertGreaterEqual(t.contrast(c["accent"], bg), 4.5, where)
                self.assertGreaterEqual(t.contrast(c["on_accent"], c["accent"]), 4.5, where)
                for desktop in ("#ffffff", "#000000"):
                    self.assertGreaterEqual(t.contrast(c["text"], t.over(c["surface"], a["window"], desktop)), 4.5, where)
                    # a card is painted on the window, so both layers lie between its text and the desktop
                    card = t.over(c["surface_raised"], a["card"], t.over(c["surface"], a["window"], desktop))
                    for role in ("text", "text_muted", "success_text", "warning_text", "danger_text", "info_text"):
                        self.assertGreaterEqual(t.contrast(c[role], card), 4.5, where + (role,))
                    if theme is t.DEFAULT:          # the spec's stricter figure: the card alone over the desktop
                        for role in ("text_muted", "success_text", "danger_text"):
                            self.assertGreaterEqual(t.contrast(c[role], t.over(c["surface_raised"], a["card"], desktop)), 4.5, where + (role,))

    def test_default_is_70_85_78(self):
        self.assertEqual(t.alphas(t.DEFAULT, 70), {"window": 70, "rail": 78, "card": 85})

    def test_status_colours_do_not_follow_the_theme(self):
        other = {"id": "x", "bg": "#101010", "surface": "#181818", "primary": "#ff00ff", "secondary": "#eeeeee"}
        self.assertEqual(t.roles(other)["success_text"], t.roles(t.DEFAULT)["success_text"])


class Settings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.system, self.user = d / "system.conf", d / "cfg/sunshine/tools.conf"
        self.env = {"SUNSHINE_TOOLS_CONF": str(self.system), "XDG_CONFIG_HOME": str(d / "cfg"), "SUNSHINE_LOOK": str(d / "look")}

    def test_defaults_without_any_file(self):
        self.assertEqual(t.settings(self.env), {"palette": t.DEFAULT_ID, "opacity": 70, "theme": "auto"})

    def test_person_wins_and_bad_values_fall_back(self):
        self.system.write_text("opacity=90\npalette=nordic\n")
        self.assertEqual(t.settings(self.env)["opacity"], 90)
        self.assertTrue(t.save({"opacity": 55}, self.env))
        self.assertEqual((t.settings(self.env)["opacity"], t.settings(self.env)["palette"]), (55, "nordic"))
        for bad, want in (("abc", 70), ("5", 40), ("500", 100)):
            self.user.write_text(f"opacity={bad}\ntheme=purple\n")
            self.assertEqual((t.settings(self.env)["opacity"], t.settings(self.env)["theme"]), (want, "auto"))
        self.user.write_text("palette=no-such-theme\n")
        self.assertEqual(t.current(self.env)["theme"]["id"], t.DEFAULT_ID)

    def test_save_keeps_other_lines_and_reports_failure(self):
        self.user.parent.mkdir(parents=True)
        self.user.write_text("# mine\ncozy=off\nopacity=60\n")
        t.save({"opacity": 80}, self.env)
        self.assertEqual(self.user.read_text(), "# mine\ncozy=off\nopacity=80\n")
        self.assertFalse(t.save({"a": 1}, {**self.env, "XDG_CONFIG_HOME": str(self.user)}))

    def test_main_colour_wins_and_a_broken_look_file_is_ignored(self):
        look = Path(self.env["SUNSHINE_LOOK"])
        for text in ("not json", "[1]", '{"accent_fill": "red; }"}'):
            look.write_text(text)
            self.assertEqual(t.look_accent(self.env), "", text)
        look.write_text('{"accent_fill": "#3366ff"}')
        other = {"id": "x", "bg": "#101010", "surface": "#181818", "primary": "#ff00ff", "secondary": "#eeeeee"}
        self.assertEqual(t.roles(other, env=self.env), t.roles({**other, "primary": "#3366ff"}, env={"SUNSHINE_LOOK": "/nonexistent"}))

    def test_light_mode_uses_the_light_twin_of_the_default_only(self):
        self.user.parent.mkdir(parents=True)
        self.user.write_text("theme=light\n")
        self.assertEqual(t.current(self.env)["theme"]["id"], "sol-light")
        self.assertEqual(t.current({**self.env, "SUNSHINE_TOOLS_CONF": "/nonexistent", "XDG_CONFIG_HOME": "/nonexistent"}, system_dark=False)["mode"], "light")


if __name__ == "__main__":
    unittest.main()
