"""The icon theme stays the prebuilt [sunshine] package: listing it makes the installer rebuild it from git (15+ minutes in a VM)."""
import os, subprocess, sys, tempfile, tomllib, unittest

GEN = os.path.join(os.path.dirname(__file__), "..", "tools", "gen-preinstalled.py")


class Preinstalled(unittest.TestCase):
    def test_icon_theme_is_not_handed_to_a_source_build(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("sunshine-icon-theme-2026.08.31-2-any", "windfall-0.7.0-1-x86_64"):
                open(os.path.join(d, name + ".pkg.tar.zst"), "w").close()
            out = os.path.join(d, "out", "preinstalled.toml")
            subprocess.run([sys.executable, GEN, d, out, d], check=True, capture_output=True)
            with open(out, "rb") as f:
                self.assertEqual([p["name"] for p in tomllib.load(f)["package"]], ["windfall"])


if __name__ == "__main__":
    unittest.main()
