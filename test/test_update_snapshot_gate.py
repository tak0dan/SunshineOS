"""The pacman guard hook aborts every transaction in a booted snapshot unless the updater, after its gate, says it may go on."""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "overlay/system/usr/local/bin/sunshine-update-run").read_text()
GATE = TEXT[TEXT.index("SNAPSHOT_BOOT_OK=\n"):TEXT.index("# The updater updates itself first")]
STUBS = 'loc() { printf %s "$*"; }; bad() { :; }; have_tty() { true; }; REAL_USER=root; Y= B= N=; random_code() { echo abc; }\n'


def run(typed):
    script = "set -uo pipefail\nunset SUNSHINE_SNAPSHOT_PACMAN\n" + STUBS + GATE + \
        'snapshot_boot_gate >/dev/null; bash -c \'echo "child=${SUNSHINE_SNAPSHOT_PACMAN:-unset}"\'\n'
    return subprocess.run(["bash", "-c", script], input=typed, capture_output=True, text=True).stdout


class SnapshotGate(unittest.TestCase):
    def test_passed_gate_reaches_the_pacman_hook(self):
        self.assertIn("child=1", run("abc\n"))

    def test_wrong_code_does_not_override_the_guard(self):
        self.assertIn("child=unset", run("nope\n"))


class CheckSpace(unittest.TestCase):
    MIGRATION = ROOT / "overlay/system/usr/share/sunshine/migrations/0021-pacman-check-space.sh"

    def migrate(self, conf):
        import os, tempfile
        with tempfile.TemporaryDirectory() as d:
            Path(d, "etc").mkdir()
            path = Path(d, "etc/pacman.conf")
            path.write_text(conf)
            for _ in range(2):
                subprocess.run(["bash", str(self.MIGRATION)], env={**os.environ, "SUNSHINE_ROOT": d}, check=True, capture_output=True)
            return path.read_text()

    def test_shipped_default_is_switched_on_once(self):
        self.assertEqual(self.migrate("[options]\n#CheckSpace\nColor\n"), "[options]\nCheckSpace\nColor\n")

    def test_other_text_is_left_alone(self):
        conf = "[options]\n# CheckSpace is off on purpose here\nColor\n"
        self.assertEqual(self.migrate(conf), conf)

    def test_installer_switches_it_on_in_the_installed_system(self):
        self.assertIn("0021-pacman-check-space.sh", (ROOT / "profile/airootfs/usr/local/bin/sunshine-post-install").read_text())


if __name__ == "__main__":
    unittest.main()
