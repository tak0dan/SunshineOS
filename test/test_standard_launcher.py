"""The menu is KDE's application launcher, also on systems that already have the old Sunshine widget in their panel."""
import os
import pathlib
import shlex
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class StandardLauncher(unittest.TestCase):
    def test_saved_panel_is_converted_at_login(self):
        with tempfile.TemporaryDirectory() as work:
            home = pathlib.Path(work, "u")
            (home / ".config").mkdir(parents=True)
            layout = home / ".config/plasma-org.kde.plasma.desktop-appletsrc"
            layout.write_text("[Containments][2][Applets][3]\nplugin=com.sunshineos.startmenu\n")
            subprocess.run(["bash", str(ROOT / "overlay/system/usr/share/sunshine/migrations/0018-standard-launcher.sh")],
                           check=True, capture_output=True, env={**os.environ, "SUNSHINE_HOMES": str(home)})
            entry = home / ".config/autostart/sunshine-standard-launcher.desktop"
            line = next(l for l in entry.read_text().splitlines() if l.startswith("Exec="))
            # a desktop entry halves backslashes before it splits the command line
            command = shlex.split(line[5:].replace("\\\\", "\\"))[2]
            fakes = pathlib.Path(work, "bin")
            fakes.mkdir()
            for name in ("sleep", "systemctl"):
                (fakes / name).write_text("#!/bin/sh\nexit 0\n")
                (fakes / name).chmod(0o755)
            subprocess.run([shutil.which("sh"), "-c", command], check=True,
                           env={**os.environ, "HOME": str(home), "PATH": f"{fakes}:{os.environ['PATH']}"})
            self.assertIn("plugin=org.kde.plasma.kickoff\n", layout.read_text())
            self.assertFalse(entry.exists())


if __name__ == "__main__":
    unittest.main()
