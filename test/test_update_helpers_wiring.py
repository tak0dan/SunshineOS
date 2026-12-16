"""The updater, doctor, installer and package staging use sunshine-clock, sunshine-update-space and sunshine-services."""
import re
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, ROOT, put, run, stub

UPDATER = (BIN / "sunshine-update-run").read_text()
ISO = ROOT / "profile/airootfs/usr/local/bin"


def shell_function(text, name):
    """The source of a shell function, written on one line or closed by a brace in the first column."""
    start = text.index(f"\n{name}() {{") + 1
    line = text[start:text.index("\n", start)]
    return line if line.endswith("}") else text[start:text.index("\n}\n", start) + 3]


def block(start, end):
    return UPDATER[UPDATER.index(start):UPDATER.index(end)]


PRE = 'say() { echo "$*"; }; ok() { echo "$*"; }; bad() { echo "BAD $*"; }; loc() { printf %s "$*"; }\n' \
      'finish() { echo "FINISH $1"; exit "$1"; }\n'


class Wiring(unittest.TestCase):
    def bash(self, d, script, env=None):
        return run(d, ["bash", "-c", PRE + block("# --- helper commands", "# --- end of helper commands") + script], env=env)

    def helper(self, d, name, body):
        put(Path(d, name), "#!/bin/sh\n" + body + "\n", 0o755)
        return str(Path(d, name))

    def test_wrong_clock_stops_before_anything(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"SUNSHINE_CLOCK": self.helper(d, "clock", "exit 2")}
            r = self.bash(d, "clock_gate; echo WENT-ON", env)
            self.assertIn("FINISH 1", r.stdout)
            self.assertNotIn("WENT-ON", r.stdout)
            env = {"SUNSHINE_CLOCK": self.helper(d, "clock", "exit 1")}
            self.assertIn("WENT-ON", self.bash(d, "clock_gate; echo WENT-ON", env).stdout)

    def test_clock_gate_comes_before_the_first_download(self):
        gate = UPDATER.index("\n  clock_gate")
        for first in ('"$key_hook"; krc=$?', "sync_tools || true", "if ! sun_online", "self_update\n"):
            self.assertLess(gate, UPDATER.index(first), first)

    def test_signature_errors_with_a_wrong_clock_keep_the_cache(self):
        with tempfile.TemporaryDirectory() as d:
            cache = put(f"{d}/cache/x-1.pkg.tar.zst", "data")
            stub(d, "script", 'for log; do :; done\n'
                              'echo "error: failed to commit transaction (invalid or corrupted package (PGP signature))" > "$log"\n'
                              f'echo "{cache} is corrupted" >> "$log"; exit 1')
            stub(d, "rm", f'echo "$*" >> {d}/removed; exec /usr/bin/rm "$@"')
            fn = block("run_update() {", "\nif grep -qE 'subvol=@?/.snapshots")
            fn = fn.replace("/var/log/sunshine", f"{d}/log").replace("/var/cache/pacman/pkg", f"{d}/cache")
            env = {"SUNSHINE_CLOCK": self.helper(d, "clock", "exit 2")}
            r = self.bash(d, "HOLD_ARGS=(); SKIP_ARGS=(); SUNSHINE_SPACE=/nonexistent\n" + fn + "\nrun_update; echo RC $?", env)
            self.assertIn("RC 1", r.stdout)
            self.assertIn("clock", r.stdout)
            self.assertTrue(cache.exists(), r.stdout)

    def test_update_stops_before_pacman_when_the_disk_is_too_small(self):
        with tempfile.TemporaryDirectory() as d:
            stub(d, "script", f"touch {d}/ran")
            env = {"SUNSHINE_SPACE": self.helper(d, "space", f'echo "$*" > {d}/args; exit 2')}
            fn = block("run_update() {", "\nif grep -qE 'subvol=@?/.snapshots").replace("/var/log/sunshine", f"{d}/log")
            r = self.bash(d, "HOLD_ARGS=(--ignore k); SKIP_ARGS=()\n" + fn + "\nrun_update; echo RC $?", env)
            self.assertIn("RC 1", r.stdout)
            self.assertFalse(Path(d, "ran").exists())
            self.assertEqual(Path(d, "args").read_text(), "--ignore k\n")

    def test_floor_is_checked_before_the_keyring(self):
        self.assertLess(UPDATER.index("space_ok --floor"), UPDATER.index("--needed archlinux-keyring"))
        self.assertNotIn("-lt 1500", UPDATER)

    def services(self, d, answer_tty):
        tool = self.helper(d, "services", f'echo "$*" >> {d}/calls\n[ "$1" = list ] && {{ echo sshd.service; exit 10; }}; exit 1')
        script = shell_function(UPDATER, "offer_service_restart")
        r = self.bash(d, script + "\noffer_service_restart; echo RC $?", {"SUNSHINE_SERVICES": tool})
        return r, Path(d, "calls").read_text()

    def test_non_interactive_update_reports_and_restarts_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            r, calls = self.services(d, False)
            self.assertIn("sshd.service", r.stdout)
            self.assertIn("RC 0", r.stdout)
            self.assertEqual(calls, "list --mark\n")
            self.assertIn("\noffer_service_restart\n", UPDATER)

    def test_doctor_reports_services(self):
        self.assertIn("sunshine-services list", (ISO / "sunshine-doctor").read_text())

    def test_installer_skips_online_steps_when_the_clock_is_wrong(self):
        text = (ISO / "sunshine-install").read_text()
        self.assertLess(text.index("sunshine-clock"), text.index('ask_input HOSTNAME_'))
        with tempfile.TemporaryDirectory() as d:
            fn = shell_function(text, "estimate_flavor_packages")
            stub(d, "sunshine-flavor", f"touch {d}/ran; echo online:5")
            r = run(d, ["bash", "-c", "PREPARED=0; AUTO=1; CLOCK_BAD=1; FLAVOR=x; MOONS=\n" + fn +
                        '\nestimate_flavor_packages; echo "$FLAVOR_OFFLINE $PACKAGE_BYTES"'])
            self.assertEqual(r.stdout, "1 0\n", r.stderr)
        self.assertRegex(text, r'CLOCK_BAD[^\n]*\n?[^\n]*sunshine-sources-install')

    def test_new_commands_are_packaged(self):
        stage = (ROOT / "tools/stage-base.sh").read_text()
        names = re.search(r"^for s in (.*?); do$", stage, re.M | re.S).group(1).split()
        for name in ("clock", "services", "update-space"):
            self.assertIn(name, names)


if __name__ == "__main__":
    unittest.main()
