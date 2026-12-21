"""BlackArch setup trusts its pinned primary fingerprint, not mutable UID text."""

import os
import pathlib
import subprocess
import tempfile
import textwrap
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "profile/airootfs/usr/share/sunshine/apps-setup/blackarch.sh"
FINGERPRINTS = (
    "8F9A9793CB8591147C2EC70566E0CDBD1E01F333",
    "A0917C4147A37007CB54C1CFD295AA940EFDDF62",
    "4345771566D76038C7FEB43863EC0ADBEA87E4E3",
    "F9A6E68A711354D84A9B91637533BAFE69A25079",
)


class BlackArchSetupTests(unittest.TestCase):
    def run_setup(self, mismatch="no", sign_ok="yes", configured=False):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = pathlib.Path(temporary.name)
        bindir = root / "bin"
        bindir.mkdir()
        conf = root / "pacman.conf"
        conf.write_text("[options]\n" + ("[blackarch]\n" if configured else ""))
        calls = root / "calls.log"
        (bindir / "pacman-key").write_text(textwrap.dedent("""\
            #!/usr/bin/env bash
            printf '%s\\n' "$*" >> "$BLACKARCH_TEST_CALLS"
            case $1 in
              --recv-keys) exit 0 ;;
              --lsign-key) [[ ${BLACKARCH_TEST_SIGN_OK:-yes} == yes ]] ;;
              --delete) exit 0 ;;
              *) exit 88 ;;
            esac
        """))
        (bindir / "pacman").write_text("#!/usr/bin/env bash\nexit 0\n")
        (bindir / "gpg").write_text(textwrap.dedent("""\
            #!/usr/bin/env bash
            fpr=${!#}
            [[ ${BLACKARCH_TEST_MISMATCH:-no} == yes ]] && fpr=0000000000000000000000000000000000000000
            printf 'pub:::::::::\\nfpr:::::::::%s:\\nuid:::::::::Evan Teitelman <key@example.invalid>:\\n' "$fpr"
        """))
        for path in bindir.iterdir():
            path.chmod(0o755)
        env = {
            **os.environ,
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "PACMAN_CONF": str(conf),
            "PACMAN_GNUPG_HOME": str(root / "gnupg"),
            "BLACKARCH_TEST_SIGN_OK": sign_ok,
            "BLACKARCH_TEST_MISMATCH": mismatch,
            "BLACKARCH_TEST_CALLS": str(calls),
        }
        result = subprocess.run(
            ["bash", str(SCRIPT), "blackarch", "tester", "/home/tester"],
            env=env, capture_output=True, text=True,
        )
        return result, conf.read_text(), calls.read_text() if calls.exists() else ""

    def test_pinned_key_is_accepted_when_its_uid_is_not_blackarch(self):
        result, conf, calls = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("[blackarch]", conf)
        self.assertEqual(sum("--recv-keys" in line for line in calls.splitlines()), len(FINGERPRINTS))
        self.assertEqual(sum("--lsign-key" in line for line in calls.splitlines()), len(FINGERPRINTS))

    def test_a_different_primary_fingerprint_is_rejected(self):
        result, conf, calls = self.run_setup(mismatch="yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("[blackarch]", conf)

    def test_local_signing_failure_does_not_enable_the_repository(self):
        result, conf, calls = self.run_setup(sign_ok="no")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("[blackarch]", conf)

    def test_existing_repository_is_repaired_and_not_duplicated(self):
        result, conf, calls = self.run_setup(configured=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(conf.count("[blackarch]"), 1)
        self.assertEqual(sum("--lsign-key" in line for line in calls.splitlines()), len(FINGERPRINTS))


if __name__ == "__main__":
    unittest.main()
