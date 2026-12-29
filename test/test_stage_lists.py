"""The package list of a converted system must not contain the offline installer's block (pentest tools, Steam, Wine, VirtualBox...)."""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = "# --- Deferred first-update package catalogue"


class StageLists(unittest.TestCase):
    def test_the_marker_exists_and_stage_base_cuts_at_it(self):
        self.assertIn(MARKER, (ROOT / "profile/packages.x86_64").read_text())
        self.assertIn(f"sed '/^{MARKER}/,$d'", (ROOT / "tools/stage-base.sh").read_text())

    def test_generated_desktop_list_has_no_offline_only_names(self):
        cmd = (f"sed '/^{MARKER}/,$d' profile/packages.x86_64 | sed 's/#.*//' | awk 'NF{{print $1}}' | sed -n '/^plasma-desktop$/,$p'")
        names = subprocess.run(["bash", "-c", cmd], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        self.assertIn("plasma-desktop", names)
        for offline_only in ("metasploit", "steam", "virtualbox", "docker"):
            self.assertNotIn(offline_only, names)


if __name__ == "__main__":
    unittest.main()
