"""sunshine-fix first-aid walks the repair domains and stops when the system is healthy; reset runs sunshine-factory-reset after a restore point."""
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, stub, run

TOOL = BIN / "sunshine-fix"


class FirstAid(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.calls = Path(self.d, "calls")
        self.tty = Path(self.d, "tty")
        for name in ("pacman", "sunshine-snapshot", "sunshine-fix-pacman", "sunshine-factory-reset"):
            stub(self.d, name, f'echo "{name} $*" >> {self.calls}')
        stub(self.d, "id", "echo 0")
        Path(self.d, "var/cache/pacman/pkg").mkdir(parents=True)

    def health(self, body):
        stub(self.d, "sunshine-health", f'echo "sunshine-health $*" >> {self.calls}\n{body}')

    def go(self, *args, answer=""):
        self.tty.write_text(answer)
        return run(self.d, [TOOL, *args], env={"HOME": self.d, "SUNSHINE_FIX_TTY": str(self.tty), "SUNSHINE_ROOT": self.d})

    def log(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def test_stops_at_the_first_domain_after_which_everything_is_healthy(self):
        fixed = Path(self.d, "fixed")
        # the packages domain has an issue until --fix ran; then the whole system is healthy
        self.health(f'case "$*" in *"--fix --domain packages"*) touch {fixed};; *"--domain packages --issues"*) [ -e {fixed} ] || exit 1;; esac\n'
                    f'case "$*" in "--issues --brief") [ -e {fixed} ] || exit 1;; esac\nexit 0')
        r = self.go("first-aid", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.log()
        self.assertIn("sunshine-health --fix --domain packages --yes", log)
        self.assertNotIn("--domain keyring", log)                     # stopped: nothing after the repair that worked
        self.assertIn("sunshine-snapshot create", log)                # restore point first

    def test_a_missing_health_tool_is_restored_from_the_cache_then_the_mirror(self):
        r = run(self.d, [TOOL, "first-aid", "--yes"], env={"HOME": self.d, "SUNSHINE_FIX_TTY": str(self.tty), "SUNSHINE_HEALTH": "sunshine-health-absent"})
        self.assertNotEqual(r.returncode, 0)
        log = self.log()
        self.assertIn("sunshine-fix-pacman", log)
        self.assertIn("pacman -S --noconfirm --needed sunshine-health", log)
        self.assertIn("sunshine-rescue repair", r.stdout)             # last rung: the exact manual command

    def test_reset_needs_a_yes_and_keeps_data(self):
        self.health("exit 0")
        r = self.go("reset")
        self.assertNotIn("sunshine-factory-reset", self.log())
        r = self.go("reset", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.log().splitlines()
        i = [n for n, l in enumerate(log) if "sunshine-snapshot create" in l][0]
        j = [n for n, l in enumerate(log) if l.startswith("sunshine-factory-reset system --yes")][0]
        self.assertLess(i, j)
        self.assertIn("never deleted", r.stdout)


if __name__ == "__main__":
    unittest.main()
