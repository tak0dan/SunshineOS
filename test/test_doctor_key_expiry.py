"""sunshine-doctor warns when a Sunshine signing key has expired or expires within 30 days (competition row: keyring hygiene)."""
import datetime
import unittest

from test_system_tools import Case, ISO, function, text

DOCTOR = text("doctor", ISO)
FN = function(DOCTOR, "keys_expiring")
day = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()


class KeyExpiry(Case):
    def run_fn(self, listing):
        self.stub("pacman-key", f"cat <<'E'\n{listing}\nE")
        return self.sh(FN + "\nkeys_expiring 30").stdout.strip()

    def key(self, uid, expiry=""):
        tag = f" [{expiry}]" if expiry else ""
        return f"pub   ed25519 2026-01-01 [SC]{tag}\n      AAAA\nuid           [  full  ] {uid}\n"

    def test_expired_and_soon_are_reported(self):
        self.assertEqual(self.run_fn(self.key("Sunshine OS Signing", "expired: 2026-01-02")), "expired 2026-01-02")
        self.assertEqual(self.run_fn(self.key("Sunshine OS Signing", f"expires: {day(10)}")), f"expires {day(10)}")

    def test_far_or_no_expiry_is_quiet(self):
        self.assertEqual(self.run_fn(self.key("Sunshine OS Signing", f"expires: {day(400)}")), "")
        self.assertEqual(self.run_fn(self.key("Sunshine OS Signing")), "")

    def test_other_keys_are_not_our_business(self):
        self.assertEqual(self.run_fn(self.key("Old Packager", "expired: 2020-01-01")), "")

    def test_the_doctor_calls_it_with_a_translatable_warning(self):
        self.assertIn('keys_expiring 30', DOCTOR)


if __name__ == "__main__":
    unittest.main()
