"""The integrity check reports lost or altered package contents, and not what Sunshine OS changes on purpose."""
import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "overlay/system/usr/local/bin/sunshine-sanity"


class PackageIntegrity(unittest.TestCase):
    def run_check(self, paccheck_output, status):
        source = SCRIPT.read_text()
        start = source.index("check_package_integrity() {")
        function = source[start:source.index("\n}\n", start) + 3]
        with tempfile.TemporaryDirectory() as bin_dir:
            fake = pathlib.Path(bin_dir) / "paccheck"
            fake.write_text(f"#!/bin/sh\ncat <<'END'\n{paccheck_output}\nEND\nexit {status}\n")
            fake.chmod(0o755)
            stubs = 'pass() { echo "PASS $*"; }; fail() { echo "FAIL $*"; }\n'
            return subprocess.run(["bash", "-c", stubs + function + "check_package_integrity"], capture_output=True,
                                  text=True, env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"})

    def test_a_damaged_file_is_named(self):
        run = self.run_check("broken: '/usr/bin/broken' sha256sum mismatch\nconfig: '/etc/x' sha256sum mismatch", 1)
        self.assertEqual(run.returncode, 2)
        self.assertIn("/usr/bin/broken", run.stdout)
        self.assertNotIn("/etc/x", run.stdout)

    def test_intended_changes_are_not_damage(self):
        run = self.run_check("filesystem: '/usr/lib/os-release' sha256sum mismatch", 1)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("PASS", run.stdout)

    def test_a_check_that_could_not_run_is_not_a_pass(self):
        run = self.run_check("error: could not open database", 1)
        self.assertEqual(run.returncode, 2)
        self.assertIn("could not be checked", run.stdout)


if __name__ == "__main__":
    unittest.main()
