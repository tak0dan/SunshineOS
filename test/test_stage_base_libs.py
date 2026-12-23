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

    def test_ui_library_files_are_staged(self):
        # the style file and the Python module belong to ui.sh: a tool that imports sunshine_ui or sources ui.sh needs both on an installed system
        for name in ("ui-style.conf", "sunshine_ui.py", "ui.sh", "i18n.py"):
            self.assertIn(f"/{name}", STAGE, f"{name} is not staged into sunshine-base")

    def test_python_libs_imported_by_tools_are_staged(self):
        used = set()
        for f in list(BIN.glob("sunshine-*")) + list((ROOT / "profile/airootfs/usr/local/bin").glob("sunshine-*")):
            if f.is_file():
                used |= set(re.findall(r"^\s*(?:import|from) (sunshine_ui|i18n)\b", f.read_text(errors="ignore"), re.M))
        for mod in sorted(used):
            self.assertIn(f"/{mod}.py", STAGE, f"{mod}.py is imported by tools but not staged")


if __name__ == "__main__":
    unittest.main()
