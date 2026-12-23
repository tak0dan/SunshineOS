"""Every shared library that an installed tool sources must be staged into sunshine-base (a missing common.sh broke toolsync and drivers)."""
import re, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = (ROOT / "tools/stage-base.sh").read_text()
BIN = ROOT / "overlay/system/usr/local/bin"


class StageBaseLibs(unittest.TestCase):
    def test_sourced_libs_are_staged(self):
        used = set()
        for f in BIN.glob("sunshine-*"):
            if f.is_file():
                used |= set(re.findall(r"lib/sunshine/([A-Za-z0-9_.-]+\.sh)", f.read_text(errors="ignore")))
        self.assertTrue(used)
        for lib in sorted(used):
            self.assertIn(f"/{lib}", STAGE, f"{lib} is sourced by tools but not staged into sunshine-base")


if __name__ == "__main__":
    unittest.main()
