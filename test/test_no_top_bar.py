"""The top bar is removed from the project, and from installed systems that have it."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class NoTopBar(unittest.TestCase):
    def test_nothing_creates_it(self):
        self.assertFalse((ROOT / "overlay/system/usr/local/bin/sunshine-topbar").exists())
        for p in ("overlay/system/usr/local/bin/sunshine-reset-plasma", "tools/stage-base.sh"):
            self.assertNotIn("topbar", (ROOT / p).read_text(), p)

    def test_only_users_with_our_bar_get_the_removal(self):
        with tempfile.TemporaryDirectory() as work:
            for user, layout in (("ours", "plugin=com.sunshineos.graphs\n"), ("own", "plugin=org.kde.plasma.kickoff\n")):
                os.makedirs(f"{work}/{user}/.config")
                pathlib.Path(f"{work}/{user}/.config/plasma-org.kde.plasma.desktop-appletsrc").write_text(layout)
            script = ROOT / "overlay/system/usr/share/sunshine/migrations/0017-remove-top-bar.sh"
            subprocess.run(["bash", str(script)], check=True, capture_output=True,
                           env={**os.environ, "SUNSHINE_HOMES": f"{work}/ours {work}/own"})
            entry = pathlib.Path(f"{work}/ours/.config/autostart/sunshine-remove-top-bar.desktop")
            self.assertIn("p.remove()", entry.read_text())
            self.assertFalse(os.path.exists(f"{work}/own/.config/autostart"))


if __name__ == "__main__":
    unittest.main()
