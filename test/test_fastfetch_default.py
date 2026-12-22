"""Without sunshine-fastfetch the updater only makes the SunshineOS logo the default, and only while upstream lacks it."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "overlay/system/usr/local/bin/sunshine-fastfetch-default"
SELF = "/usr/local/bin/sunshine-fastfetch-default"


class Default(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.link = self.d / "local/fastfetch"
        self.env = {**os.environ, "PATH": f"{self.d}:{os.environ['PATH']}", "XDG_CONFIG_HOME": str(self.d),
                    "SUNSHINE_FASTFETCH_REAL": str(self.d / "real"), "SUNSHINE_FASTFETCH_LINK": str(self.link),
                    "SUNSHINE_OS_ART": str(self.d / "art"), "SUNSHINE_FASTFETCH_SYSCONF": str(self.d / "none")}
        (self.d / "art").write_text("ART\n")

    def script(self, name, body):
        (self.d / name).write_text(f"#!/bin/sh\n{body}\n")
        (self.d / name).chmod(0o755)

    def ensure(self, installed, logos):
        self.script("pacman", "exit 0" if installed else "exit 1")
        self.script("real", f"""[ "$1" = --list-logos ] && echo '{logos}' || echo "$@" """)
        subprocess.run([str(TOOL)], env=self.env, check=True)
        return self.link.is_symlink() and os.readlink(self.link)

    def test_linked_only_without_the_addon_and_without_an_upstream_logo(self):
        self.assertEqual(self.ensure(False, '1) "Arch"'), SELF)
        self.assertFalse(self.ensure(True, '1) "Arch"'))
        self.assertEqual(self.ensure(False, '1) "Arch"'), SELF)
        self.assertFalse(self.ensure(False, '2) "Sunshine_OS" "sunshineos"'))

    def test_a_fastfetch_of_the_users_own_is_left_alone(self):
        self.link.parent.mkdir()
        self.link.write_text("mine")
        self.ensure(False, '1) "Arch"')
        self.assertEqual(self.link.read_text(), "mine")

    def test_as_fastfetch_it_adds_the_logo_unless_one_was_chosen(self):
        self.script("real", 'echo "$@"')
        (self.d / "fastfetch").symlink_to(TOOL)
        run = lambda *a: subprocess.run([str(self.d / "fastfetch"), *a], env=self.env, check=True,
                                        capture_output=True, text=True).stdout.strip()
        self.assertEqual(run(), f"--logo {self.d / 'art'}")
        self.assertEqual(run("--logo", "arch"), "--logo arch")


if __name__ == "__main__":
    unittest.main()
