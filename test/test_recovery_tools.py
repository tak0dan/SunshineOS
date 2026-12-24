"""Recovery tools must never make a broken system worse. Runs without root: system commands are stubbed."""
import pathlib, re, subprocess, unittest

BIN = pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin"


def function(script, name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", script, re.M | re.S).group(0)


class Rescue(unittest.TestCase):
    script = (BIN / "sunshine-rescue").read_text()

    def run_shell(self, body):
        stubs = """
set -u
d=$(mktemp -d); M=$d/mnt; STATE=$d; LUKS_STATE=$d/luks; LOG=$d/log; CLEANED=0
loc() { printf '%s' "$*"; }; bad() { echo "bad $*"; }
mountpoint() { true; }; umount() { echo "umount"; }; findmnt() { :; }
cryptsetup() { echo "cryptsetup $*"; }
"""
        code = stubs + function(self.script, "do_release") + "\n" + function(self.script, "do_umount") + "\n" + body
        return subprocess.run(["bash", "-c", code], capture_output=True, text=True, check=True).stdout

    def test_release_keeps_the_encrypted_disk_open(self):
        out = self.run_shell('echo sunshine-luks-x > "$LUKS_STATE"; do_release; [ -f "$LUKS_STATE" ] && echo kept')
        self.assertIn("kept", out)
        self.assertNotIn("cryptsetup", out)

    def test_steps_between_mounts_do_not_close_luks(self):
        after_auth = re.findall(r"(?:fsck\)|^    do_mount)[^\n]*?target_auth; (\w+)", self.script, re.M)
        self.assertEqual(after_auth, ["do_release", "do_release"])  # repair and fsck

    def test_mount_leaves_the_system_mounted(self):
        line = re.search(r"^  mount\).*$", self.script, re.M).group(0)
        self.assertNotRegex(line, r"target_auth; do_umount")


class FactoryReset(unittest.TestCase):
    def test_never_moves_every_pacnew_over_the_live_file(self):
        script = (BIN / "sunshine-factory-reset").read_text()
        self.assertNotRegex(script, r"mv[^\n]*\.pacnew")
        self.assertIn("sunshine-pacnew auto", script)


class Update(unittest.TestCase):
    def test_a_failed_database_sync_stops_the_update(self):
        script = (BIN / "sunshine-update-run").read_text()
        block = re.search(r"^if ! ul_sync; then.*?^fi$", script, re.M | re.S).group(0)
        code = 'bad() { :; }; refresh_mirrors() { :; }; ul_sync() { return 1; }; finish() { exit "$1"; }\n' + block + "\necho continued"
        run = subprocess.run(["bash", "-c", code], capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stdout), (1, ""))


if __name__ == "__main__":
    unittest.main()
