"""btrfs scrub and balance timers: shipped units, and a doctor check for the timers, the age of the last scrub and its errors."""
import subprocess
import unittest

from stubs import ROOT
from test_system_tools import Case, ISO, function, text

DOCTOR = text("doctor", ISO)
UNITS = ROOT / "overlay/system/usr/lib/systemd/system"


class Maintenance(Case):
    def check(self, enabled=True, scrub="Scrub started:    Mon Dec  1 10:00:00 2026\nStatus:           finished\nError summary:    no errors found\n", fix=0):
        self.stub("date", 'case "$*" in "-d "*) /usr/bin/date "$@";; "+%s") echo 1798761600;; *) /usr/bin/date "$@";; esac')   # 2027-01-01
        self.stub("systemctl", f'case "$1" in is-enabled) [ "{int(enabled)}" = 1 ];; *) echo "systemctl $*" >> {self.d}/calls;; esac')
        self.stub("btrfs", f"cat <<'EOS'\n{scrub}EOS")
        code = ('ok() { echo "OK $*"; }; warn() { echo "WARN $*"; }; bad() { echo "BAD $*"; }; fx() { echo "FIX $*"; }\n'
                f"FIX={fix}\n{function(DOCTOR, 'check_btrfs_maintenance')}\ncheck_btrfs_maintenance")
        return self.sh(code)

    def test_healthy(self):
        r = self.check()
        self.assertIn("OK", r.stdout)
        self.assertNotIn("WARN", r.stdout)
        self.assertNotIn("BAD", r.stdout)

    def test_timers_off_warn_and_fix_enables_them(self):
        self.assertIn("WARN", self.check(enabled=False).stdout)
        r = self.check(enabled=False, fix=1)
        self.assertIn("FIX", r.stdout)
        self.assertIn("enable --now", (self.d / "calls").read_text())

    def test_old_scrub_warns(self):
        self.assertIn("WARN", self.check(scrub="Scrub started:    Mon Jun  1 10:00:00 2026\nError summary:    no errors found\n").stdout)

    def test_scrub_errors_are_a_problem(self):
        r = self.check(scrub="Scrub started:    Mon Dec  1 10:00:00 2026\nError summary:    csum=12\n")
        self.assertIn("BAD", r.stdout)

    def test_never_scrubbed_is_a_warning_not_a_failure(self):
        r = self.check(scrub="UUID: x\nno stats available\n")
        self.assertNotIn("BAD", r.stdout)

    def test_units_are_valid_and_only_act_on_btrfs(self):
        for name in ("sunshine-btrfs-balance.service", "sunshine-btrfs-balance.timer"):
            self.assertTrue((UNITS / name).is_file(), name)
        service = (UNITS / "sunshine-btrfs-balance.service").read_text()
        self.assertIn("ExecCondition=", service)
        self.assertIn("-dusage=", service)
        self.assertIn("Nice=19", service)
        timer = (UNITS / "sunshine-btrfs-balance.timer").read_text()
        self.assertIn("Persistent=true", timer)
        self.assertIn("OnCalendar=quarterly", timer)
        r = subprocess.run(["systemd-analyze", "verify", "--man=no", str(UNITS / "sunshine-btrfs-balance.service"), str(UNITS / "sunshine-btrfs-balance.timer")],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
