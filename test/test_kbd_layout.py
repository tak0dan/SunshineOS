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


class ShellWatch(unittest.TestCase):
    def test_the_shell_is_started_by_the_watcher(self):
        patch = (ROOT / "hyprland/patches/sunshineos.patch").read_text(errors="replace")
        self.assertIn("sunshine-shell-watch $qsConfig", patch)
        self.assertIn("sunshine-shell-watch", (ROOT / "tools/sunshineos-edits.py").read_text())

    def test_it_restarts_then_says_so(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "qs").write_text("#!/bin/sh\necho crash >> $T/ran\nexit 3\n")
            (d / "notify-send").write_text("#!/bin/sh\necho \"$*\" > $T/notified\n")
            for n in ("qs", "notify-send"):
                (d / n).chmod(0o755)
            env = {"PATH": f"{d}:/usr/bin:/bin", "T": str(d), "HOME": str(d), "SUNSHINE_SHELL_TRIES": "2"}
            # no sleeping in a test: the pause is tries*3 s, so run only two tries
            r = subprocess.run(["bash", str(ROOT / "hyprland/root/usr/local/bin/sunshine-shell-watch")], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 1)
            self.assertEqual((d / "ran").read_text().split(), ["crash", "crash"])
            self.assertIn("did not start", (d / "notified").read_text())


class FirstLoginSequence(unittest.TestCase):
    """research/390 item 4: browser and btop silent first, Welcome last on top, the Pet waits."""
    def test_edits_and_patch_agree(self):
        edits = (ROOT / "tools/sunshineos-edits.py").read_text()
        patch = (ROOT / "hyprland/patches/sunshineos.patch").read_text(errors="replace")
        for text in (edits, patch):
            self.assertIn('hl.exec_cmd(web, { workspace = "2 silent" })', text)
            self.assertIn('"sleep 6; /usr/local/bin/sunshine-welcome --autostart", { workspace = 1 }', text)
            self.assertIn('sleep 12; /usr/local/bin/sunshine-pet --background', text)
            self.assertLess(text.index('workspace = "2 silent"'), text.index("sunshine-welcome --autostart"))
            self.assertLess(text.index("sunshine-welcome --autostart"), text.index("sunshine-pet --background"))
        self.assertNotIn('sunshine-welcome --autostart", { workspace = 1 })\n    local web', edits)
