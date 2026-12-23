"""sunshine-health-scan writes health.json for the tray widget; whatever the doctor prints, the file stays valid JSON (break-7)."""
import json
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, put, run

TOOL = BIN / "sunshine-health-scan"


class HealthScan(unittest.TestCase):
    def scan(self, doctor_output):
        with tempfile.TemporaryDirectory() as d:
            doctor = put(Path(d, "doctor"), f"#!/bin/sh\ncat <<'EOF'\n{doctor_output}\nEOF\n", 0o755)
            r = run(d, [TOOL], env={"SUNSHINE_STATE_DIR": f"{d}/state", "SUNSHINE_DOCTOR": str(doctor)})
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(Path(d, "state/health.json").read_text())

    def test_counts_problems_and_warnings(self):
        data = self.scan("  ✘ pacman is broken\n  ✘ no boot entry\n  ! a note")
        self.assertEqual((data["problems"], data["warnings"]), (2, 1))
        self.assertEqual(data["first"], "pacman is broken;no boot entry;")

    def test_backslash_quote_and_tab_in_a_finding_keep_the_file_valid(self):
        data = self.scan('  ✘ mount C:\\data "x"\ty')
        self.assertEqual(data["problems"], 1)
        self.assertIn('C:\\data "x" y', data["first"])

    def test_nothing_wrong_is_zero(self):
        data = self.scan("All good")
        self.assertEqual((data["problems"], data["warnings"], data["first"]), (0, 0, ""))


if __name__ == "__main__":
    unittest.main()
