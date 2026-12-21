"""BlackArch setup trusts its pinned primary fingerprint, not mutable UID text."""

import os
import pathlib
import subprocess
import tempfile
import textwrap
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "profile/airootfs/usr/share/sunshine/apps-setup/blackarch.sh"
FINGERPRINT = "4345771566D76038C7FEB43863EC0ADBEA87E4E3"


class BlackArchSetupTests(unittest.TestCase):
    def run_setup(self, fingerprint=FINGERPRINT, sign_ok="yes"):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = pathlib.Path(temporary.name)
        bindir = root / "bin"
        bindir.mkdir()
        conf = root / "pacman.conf"
        conf.write_text("[options]\n")
        (bindir / "pacman-key").write_text(textwrap.dedent("""\
            #!/usr/bin/env bash
            case $1 in
              --recv-keys) exit 0 ;;
              --finger) printf 'pub   ed25519 2026-01-01 [SC]\\n      %s\\nuid           [ unknown] Evan Teitelman <key@example.invalid>\\n' "$BLACKARCH_TEST_FPR" ;;
              --lsign-key) [[ ${BLACKARCH_TEST_SIGN_OK:-yes} == yes ]] ;;
              --delete) exit 0 ;;
              *) exit 88 ;;
            esac
        """))
        (bindir / "pacman").write_text("#!/usr/bin/env bash\nexit 0\n")
        (bindir / "gpg").write_text(textwrap.dedent("""\
            #!/usr/bin/env bash
            printf 'pub:::::::::\\nfpr:::::::::%s:\\nuid:::::::::Evan Teitelman <key@example.invalid>:\\n' "$BLACKARCH_TEST_FPR"
        """))
        for path in bindir.iterdir():
            path.chmod(0o755)
        env = {
            **os.environ,
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "PACMAN_CONF": str(conf),
            "PACMAN_GNUPG_HOME": str(root / "gnupg"),
            "BLACKARCH_TEST_FPR": fingerprint,
            "BLACKARCH_TEST_SIGN_OK": sign_ok,
        }
        result = subprocess.run(
            ["bash", str(SCRIPT), "blackarch", "tester", "/home/tester"],
            env=env, capture_output=True, text=True,
        )
        return result, conf.read_text()

    def test_pinned_key_is_accepted_when_its_uid_is_not_blackarch(self):
        result, conf = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("[blackarch]", conf)

    def test_a_different_primary_fingerprint_is_rejected(self):
        result, conf = self.run_setup("0" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("[blackarch]", conf)

    def test_local_signing_failure_does_not_enable_the_repository(self):
        result, conf = self.run_setup(sign_ok="no")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("[blackarch]", conf)


if __name__ == "__main__":
    unittest.main()
