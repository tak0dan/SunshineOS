#!/usr/bin/env python3
"""sunshine-install: a bad secret file stops the installation, and the chpasswd file never survives a failure.
The installer cannot run here, so its own functions and input checks are cut out of it and run in bash with harmless stand-ins."""
import os
import pathlib
import subprocess
import tempfile
import unittest

TEXT = (pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/usr/local/bin/sunshine-install").read_text()


def cut(first, last):
    start = TEXT.index(first)
    return TEXT[start:TEXT.index("\n", TEXT.index(last, start)) + 1]


FUNCTIONS = cut("die()  {", "trap 'cleanup' EXIT")
READ = cut("PASS=\n", 'LUKSPASS=$(read_secret_file')
CHECK = cut('[ -n "$PASS" ] || die "Empty password."', "LUKSPASS=$PASS") + "fi\n"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = pathlib.Path(tmp.name)
        for name in ("mountpoint", "umount", "cryptsetup", "dialog"):        # never the host's
            (self.t / name).write_text("#!/bin/sh\nexit 1\n")
            (self.t / name).chmod(0o755)

    def file(self, name, text):
        (self.t / name).write_text(text)
        return str(self.t / name)

    def bash(self, body, **env):
        base = {"PATH": f"{self.t}:{os.environ['PATH']}", "SUNSHINE_PASS_FILE": self.file("pass", "login-pw\n")}
        script = f'set -uo pipefail\nAUTO=1 PREPARED=${{PREPARED:-0}} MNT={self.t}/target TITLE=t LOG=/dev/null\n{FUNCTIONS}{body}'
        return subprocess.run(["bash", "-c", script], env={**base, **env}, capture_output=True, text=True, timeout=20)


class Secrets(Base):
    def run_inputs(self, **env):
        return self.bash(f'{READ}{CHECK}echo "LUKS=$LUKSPASS"\n', SUNSHINE_ENCRYPT="yes", **env)

    def test_a_good_luks_file_is_used(self):
        r = self.run_inputs(SUNSHINE_LUKS_PASS_FILE=self.file("luks", "disk-pw\n"))
        self.assertEqual((r.returncode, r.stdout), (0, "LUKS=disk-pw\n"), r.stderr)

    def test_bad_or_missing_luks_files_stop_the_installation(self):
        for env in ({"SUNSHINE_LUKS_PASS_FILE": self.file("empty", "")}, {"SUNSHINE_LUKS_PASS_FILE": str(self.t / "none")}, {}):
            r = self.run_inputs(**env)
            self.assertEqual(r.returncode, 1, (env, r.stdout, r.stderr))
            self.assertNotIn("LUKS=", r.stdout)

    def test_an_empty_login_password_file_stops_at_once(self):
        r = self.run_inputs(SUNSHINE_PASS_FILE=self.file("empty", ""))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.count("ERROR:"), 1, r.stderr)


class Leftover(Base):
    def test_a_failure_removes_the_credential_file(self):
        for prepared in ("0", "1"):
            cred = self.t / "target/root/.sunshine-cred"
            cred.parent.mkdir(parents=True, exist_ok=True)
            cred.write_text("user:pw\n")
            r = self.bash('SECRET_TMP=\ndie "Configuration in chroot failed"\n', PREPARED=prepared)
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertFalse(cred.exists(), f"PREPARED={prepared}")


if __name__ == "__main__":
    unittest.main()
