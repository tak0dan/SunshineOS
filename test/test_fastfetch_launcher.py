"""sunshine-fastfetch: stock fastfetch gets the Sun's logo unless the user named one."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "pkgs/sunshine-fastfetch/launcher"


class Launcher(unittest.TestCase):
    def run_it(self, config, *args):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "logos").mkdir()
            (d / "logos/sirius.png").write_text("x")
            (d / "os-release").write_text("VARIANT_ID=sirius\n")
            (d / "fastfetch").mkdir()
            if config is not None:
                (d / "fastfetch/config.jsonc").write_text(config)
            env = {**os.environ, "XDG_CONFIG_HOME": str(d), "FASTFETCH_LOGO_ALIAS_DIR": str(d / "logos"),
                   "SUNSHINE_OS_RELEASE": str(d / "os-release"), "SUNSHINE_FASTFETCH_SYSCONF": str(d / "none"),
                   "SUNSHINE_FASTFETCH_WRAPPER": "/usr/bin/echo"}
            return subprocess.run([str(BIN), *args], env=env, capture_output=True, text=True, check=True).stdout.strip()

    def test_logo_is_added_only_when_nobody_named_one(self):
        self.assertEqual(self.run_it(None), "--logo sirius")
        self.assertEqual(self.run_it('{"logo": {\n //"source": "a",\n "width": 46}}'), "--logo sirius")
        self.assertEqual(self.run_it('{"logo": {"source": "a"}}'), "")
        self.assertEqual(self.run_it('{"logo": null}'), "")
        self.assertEqual(self.run_it(None, "--logo", "arch"), "--logo arch")
        self.assertEqual(self.run_it(None, "-c", "none"), "-c none")

    def test_sol_wears_the_sunshineos_logo_natively_once_upstream_has_it(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "logos").mkdir()
            (d / "logos/sol.png").write_text("x")
            (d / "os-release").write_text("VARIANT_ID=sol\n")
            (d / "art").write_text("ART\n")
            env = {**os.environ, "XDG_CONFIG_HOME": str(d), "FASTFETCH_LOGO_ALIAS_DIR": str(d / "logos"),
                   "SUNSHINE_OS_RELEASE": str(d / "os-release"), "SUNSHINE_FASTFETCH_SYSCONF": str(d / "none"),
                   "SUNSHINE_FASTFETCH_WRAPPER": "/usr/bin/echo", "SUNSHINE_FASTFETCH_REAL": "/usr/bin/echo"}
            for art, expected in ((d / "art", f"--logo {d / 'art'}"), (d / "gone", "--logo sunshineos")):
                out = subprocess.run([str(BIN)], env={**env, "SUNSHINE_OS_ART": str(art)}, capture_output=True,
                                     text=True, check=True).stdout.strip()
                self.assertEqual(out, expected)


if __name__ == "__main__":
    unittest.main()
