#!/usr/bin/env python3
"""research/360 B2: Hyprland used a fixed us,ua whatever the installer asked for."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "hyprland/root/usr/local/bin/sunshine-kbd-layout"


def ask(kind, layout=None, variant=None):
    with tempfile.TemporaryDirectory() as d:
        conf = pathlib.Path(d, "00-keyboard.conf")
        if layout is not None:
            body = f'Section "InputClass"\n        Identifier "keyboard"\n        Option "XkbLayout" "{layout}"\n'
            if variant:
                body += f'        Option "XkbVariant" "{variant}"\n'
            conf.write_text(body + "EndSection\n")
        r = subprocess.run(["sh", str(TOOL), kind], env={"SUNSHINE_KBD_CONF": str(conf), "PATH": "/usr/bin:/bin"},
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()


class Kbd(unittest.TestCase):
    def test_us_keeps_the_sunshine_default(self):
        self.assertEqual(ask("layout", "us"), "us,ua")
        self.assertEqual(ask("variant", "us"), "")

    def test_no_file_falls_back_to_the_default(self):
        self.assertEqual(ask("layout"), "us,ua")

    def test_the_installer_choice_comes_first_with_us_as_the_second(self):
        self.assertEqual(ask("layout", "cn"), "cn,us")
        self.assertEqual(ask("layout", "de", "nodeadkeys"), "de,us")
        self.assertEqual(ask("variant", "de", "nodeadkeys"), "nodeadkeys,")

    def test_ukrainian_gets_us_first(self):
        self.assertEqual(ask("layout", "ua"), "us,ua")

    def test_the_dots_read_it_at_every_start(self):
        patch = (ROOT / "hyprland/patches/sunshineos.patch").read_text(errors="replace")
        self.assertIn("sunshine-kbd-layout layout", patch)
        edits = (ROOT / "tools/sunshineos-edits.py").read_text()
        self.assertIn("sunshine-kbd-layout %s", edits)


if __name__ == "__main__":
    unittest.main()
