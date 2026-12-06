#!/usr/bin/env python3
"""The installer registers the shipped sunshine-base package in one transaction."""
import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/usr/local/bin/sunshine-register-base"


class Register(unittest.TestCase):
    def run_register(self, pacman_body):
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            root = t / "root"
            name = "sunshine-base-0.9-15-any.pkg.tar.zst"
            for package in (name, "sunshine-update-1.0.0-5-x86_64.pkg.tar.zst"):
                (t / package).touch()
            for path in ("usr/bin/sunshine-update-run", "usr/bin/sunshine-migrate"):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
            extra = root / "etc/fish/conf.d/sunshine-repair.fish"
            extra.parent.mkdir(parents=True, exist_ok=True); extra.touch()
            (t / "pacman").write_text(f"#!/bin/sh\necho \"$@\" >>\"$T/calls\"\n{pacman_body}\n")
            (t / "pacman").chmod(0o755)
            # rm: the real script clears a state file after registration
            (t / "rm").write_text("#!/bin/sh\nexit 0\n")
            (t / "rm").chmod(0o755)
            env = {"PATH": f"{t}:{os.environ['PATH']}", "T": tmp, "SUNSHINE_PKG_DIR": tmp, "SUNSHINE_ROOT": str(root)}
            r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=20)
            calls = (t / "calls").read_text().splitlines() if (t / "calls").exists() else []
            return calls, r

    def test_base_package_registration_and_ownership_are_verified(self):
        calls, r = self.run_register('''case "$1" in
  -U) touch "$T/registered" ;;
  -Qq) [ -e "$T/registered" ] ;;
  -Qlp) printf '%s\\n' 'sunshine-base /usr/bin/sunshine-update-run' 'sunshine-base /usr/bin/sunshine-migrate' 'sunshine-base /etc/fish/conf.d/sunshine-repair.fish' ;;
  -Qqo) [ -e "$T/registered" ] && echo sunshine-base || exit 1 ;;
esac''')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls[0], "-Qq sunshine-base")
        u_call = next(c for c in calls if c.startswith("-U "))
        self.assertEqual(u_call, "-U --noconfirm --overwrite usr/bin/sunshine-update-run,usr/bin/sunshine-migrate,etc/fish/conf.d/sunshine-repair.fish " + str(pathlib.Path(calls[1].split()[-1])))
        self.assertTrue(u_call.endswith("/sunshine-base-0.9-15-any.pkg.tar.zst"))
        self.assertNotIn("*", u_call)
        self.assertIn("-Qqo /usr/bin/sunshine-update-run", calls)
        self.assertIn("-Qqo /usr/bin/sunshine-migrate", calls)
        self.assertNotIn("sunshine-update-1.0.0-5-x86_64.pkg.tar.zst", u_call)

    def test_refuses_paths_owned_by_another_package_before_pacman_transaction(self):
        calls, r = self.run_register('''case "$1" in
  -Qq) exit 1 ;;
  -Qlp) printf '%s\\n' 'sunshine-base /usr/bin/sunshine-update-run' ;;
  -Qqo) echo unrelated-package ;;
  -U) echo unexpected-pacman-transaction >&2; exit 99 ;;
esac''')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing to replace /usr/bin/sunshine-update-run owned by unrelated-package", r.stderr)
        self.assertFalse(any(c.startswith("-U ") for c in calls))

    def test_pacman_registration_failure_is_not_hidden(self):
        _, r = self.run_register('case "$1" in -U) exit 1 ;; -Qq) exit 1 ;; -Qlp) echo "sunshine-base /usr/bin/sunshine-update-run" ;; -Qqo) exit 1 ;; esac')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pacman could not register", r.stderr)

    def test_ownership_mismatch_fails_install_step(self):
        _, r = self.run_register('case "$1" in -U) touch "$T/registered" ;; -Qq) [ -e "$T/registered" ] ;; -Qlp) echo "sunshine-base /usr/bin/sunshine-update-run" ;; -Qqo) [ -e "$T/registered" ] && echo another-package || exit 1 ;; esac')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not sunshine-base", r.stderr)

    def test_keeps_a_repository_registered_base_instead_of_reinstalling_the_iso_copy(self):
        calls, r = self.run_register('case "$1" in -U) echo unexpected >&2; exit 99 ;; -Qq) exit 0 ;; -Qqo) echo sunshine-base ;; esac')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("-U", "\n".join(calls))
        self.assertIn("keeping the repository-installed sunshine-base", r.stdout)

    def test_sunshine_update_is_not_required_to_be_owned_by_sunshine_base(self):
        calls, r = self.run_register('''case "$1" in
  -U) touch "$T/registered" ;;
  -Qq) [ -e "$T/registered" ] ;;
  -Qlp) printf '%s\\n' 'sunshine-base /usr/bin/sunshine-update-run' 'sunshine-base /usr/bin/sunshine-migrate' ;;
  -Qqo) case "$2" in */sunshine-update) echo sunshine-update ;; *) [ -e "$T/registered" ] && echo sunshine-base ;; esac ;;
esac''')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("-Qqo /usr/bin/sunshine-update", calls)

    def test_calamares_does_not_ignore_base_registration_failure(self):
        config = (SCRIPT.parents[3] / "etc/calamares/modules/shellprocess-ownbase.conf").read_text()
        self.assertIn("ignoreErrors: false", config)


if __name__ == "__main__":
    unittest.main()
