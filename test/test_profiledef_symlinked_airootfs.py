"""mkiso-profiles.sh builds each compression profile from a directory whose airootfs is a symlink; the executable bits
must still be listed in file_permissions (the final 12-23 ISO shipped /usr/local/bin scripts as 0644: installs failed)."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class SymlinkedAirootfs(unittest.TestCase):
    def test_executable_files_are_listed_when_airootfs_is_a_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            real = tmp / "real/airootfs/usr/local/bin"
            real.mkdir(parents=True)
            (real / "tool").write_text("#!/bin/sh\n")
            (real / "tool").chmod(0o755)
            (real / "data").write_text("x")
            derived = tmp / "derived"
            derived.mkdir()
            (derived / "airootfs").symlink_to(tmp / "real/airootfs")
            (derived / "profiledef.sh").write_text((ROOT / "profile/profiledef.sh").read_text())
            out = subprocess.run(["bash", "-c", 'declare -A file_permissions; source "$1"; printf "%s\\n" "${!file_permissions[@]}"', "_", str(derived / "profiledef.sh")],
                                 capture_output=True, text=True, check=True).stdout.split("\n")
            self.assertIn("/usr/local/bin/tool", out)
            self.assertNotIn("/usr/local/bin/data", out)


if __name__ == "__main__":
    unittest.main()
