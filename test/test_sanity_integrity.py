import pathlib
import re
import subprocess
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "overlay/system/usr/local/bin/sunshine-sanity"


class PackageIntegrity(unittest.TestCase):
    def test_counts_missing_files_from_quiet_pacman_output(self):
        source = SCRIPT.read_text()
        match = re.search(
            r"(?ms)^count_missing_package_files\(\) \{.*?^\}", source
        )
        self.assertIsNotNone(match, "sanity must define its package-file counter")
        fixture = """broken-pkg /usr/bin/broken
config-pkg /etc/example.conf
backup-pkg /etc/example.conf.pacnew
second-broken /usr/lib/second
"""
        result = subprocess.run(
            ["bash", "-c", match.group(0) + "\ncount_missing_package_files"],
            input=fixture,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "2")


if __name__ == "__main__":
    unittest.main()
