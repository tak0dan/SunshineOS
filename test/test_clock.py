"""sunshine-clock: a wrong clock is found before signed downloads (stub timedatectl and date, fake pacman database)."""
import tempfile
import time
import unittest
from pathlib import Path

from stubs import BIN, put, run, stub

BUILT = 1767225600   # 2026-01-01
Y2000 = 946684800


class Clock(unittest.TestCase):
    def check(self, *args, synced="no", now=BUILT + 3600, packages=((BUILT, "pgp"),), timedatectl=None):
        with tempfile.TemporaryDirectory() as d:
            for i, (built, validation) in enumerate(packages):
                put(f"{d}/var/lib/pacman/local/p{i}-1/desc",
                    f"%NAME%\np{i}\n\n%BUILDDATE%\n{built}\n\n%INSTALLDATE%\n1\n\n%VALIDATION%\n{validation}\n")
            stub(d, "date", f'[ "$*" = +%s ] && {{ echo {now}; exit 0; }}\nexec /usr/bin/date "$@"')
            stub(d, "timedatectl", timedatectl or f'[ "$1" = show ] && echo {synced}; exit 0')
            start = time.monotonic()
            r = run(d, [BIN / "sunshine-clock", *args])
            r.took = time.monotonic() - start
            r.log = Path(d, "log").read_text() if Path(d, "log").exists() else ""
            return r

    def test_synchronised_is_fine_whatever_the_date(self):
        self.assertEqual(self.check("check", synced="yes", now=Y2000).returncode, 0)

    def test_offline_with_a_plausible_clock_passes(self):
        self.assertEqual(self.check("check").returncode, 0)
        self.assertEqual(self.check("check", now=BUILT - 3600).returncode, 0)

    def test_clock_behind_the_packages_is_refused_with_advice(self):
        r = self.check("check", now=Y2000)
        self.assertEqual(r.returncode, 2)
        self.assertIn("2000-01-01", r.stderr)
        self.assertIn("timedatectl set-time", r.stderr)

    def test_nothing_to_compare_with(self):
        self.assertEqual(self.check("check", packages=()).returncode, 1)

    def test_locally_built_package_does_not_raise_the_bound(self):
        r = self.check("check", packages=((BUILT, "pgp"), (BUILT + 10 ** 8, "none")))
        self.assertEqual(r.returncode, 0)

    def test_one_future_dated_package_is_ignored(self):
        normal = tuple((BUILT, "pgp") for _ in range(3))
        r = self.check("check", packages=normal + ((BUILT + 10 ** 8, "pgp"),))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.check("check", packages=normal + ((BUILT + 10 ** 8, "pgp"),), now=Y2000).returncode, 2)

    def test_checksum_and_signature_validation_counts_as_signed(self):
        packages = ((BUILT, "sha256\npgp"),) * 3 + ((BUILT + 10 ** 8, "none"),) * 3
        self.assertEqual(self.check("check", packages=packages).returncode, 0)

    def test_check_changes_nothing(self):
        r = self.check("check", timedatectl='echo "$*" >> $SUNSHINE_ROOT/log; echo no')
        self.assertNotIn("set-ntp", r.log)

    def test_ensure_waits_a_limited_time(self):
        r = self.check("ensure", "--wait", "2", timedatectl='echo "$*" >> $SUNSHINE_ROOT/log; echo no')
        self.assertEqual(r.returncode, 0)
        self.assertIn("set-ntp true", r.log)
        self.assertLess(r.took, 4)

    def test_ensure_takes_the_sync_that_arrives_later(self):
        stubbed = ('[ "$1" = show ] || exit 0\necho x >> $SUNSHINE_ROOT/log\n'
                   '[ $(wc -l < $SUNSHINE_ROOT/log) -ge 3 ] && echo yes || echo no')
        r = self.check("ensure", "--wait", "10", now=Y2000, timedatectl=stubbed)
        self.assertEqual(r.returncode, 0)

    def test_without_timedatectl_only_the_comparison_counts(self):
        r = self.check("ensure", "--wait", "20", timedatectl="exit 127")
        self.assertEqual(r.returncode, 0)
        self.assertLess(r.took, 5)
        self.assertEqual(self.check("ensure", now=Y2000, timedatectl="exit 1").returncode, 2)


if __name__ == "__main__":
    unittest.main()
