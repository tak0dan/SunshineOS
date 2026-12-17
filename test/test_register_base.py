#!/usr/bin/env python3
"""The installer registers the base, updater, and opt-in crypto profile in one offline transaction."""
import os
import pathlib
import re
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-register-base"
CRYPTO_RECIPE = pathlib.Path(__file__).resolve().parent.parent / "pkgs/sunshine-crypto-profile/PKGBUILD"


def crypto_package_filename():
    recipe = CRYPTO_RECIPE.read_text()
    version = re.search(r"^pkgver=(.+)$", recipe, re.MULTILINE).group(1)
    release = re.search(r"^pkgrel=(.+)$", recipe, re.MULTILINE).group(1)
    return f"sunshine-crypto-profile-{version}-{release}-any.pkg.tar.zst"


class Register(unittest.TestCase):
    def test_all_packages_in_one_offline_transaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            names = ["sunshine-base-0.9-9-any.pkg.tar.zst", "sunshine-update-1.0.0-3-x86_64.pkg.tar.zst",
                     crypto_package_filename()]
            for name in names:
                (t / name).touch()
            for name, body in (("pacman", 'echo "$@" >>"$T/calls"'), ("rm", "exit 0")):      # rm: the real script clears a state file
                (t / name).write_text(f"#!/bin/sh\n{body}\n")
                (t / name).chmod(0o755)
            env = {"PATH": f"{t}:{os.environ['PATH']}", "T": tmp, "SUNSHINE_PKG_DIR": tmp}
            r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual([l for l in (t / "calls").read_text().splitlines() if l.startswith("-U")],
                             ["-U --noconfirm --overwrite * " + " ".join(str(t / n) for n in names)])

    def test_missing_crypto_package_fails_before_a_partial_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            for name in ("sunshine-base-0.9-9-any.pkg.tar.zst", "sunshine-update-1.0.0-3-x86_64.pkg.tar.zst"):
                (t / name).touch()
            pacman = t / "pacman"
            pacman.write_text('#!/bin/sh\necho "$@" >>"$T/calls"\n')
            pacman.chmod(0o755)
            env = {"PATH": f"{t}:{os.environ['PATH']}", "T": tmp, "SUNSHINE_PKG_DIR": tmp}
            r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=20)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("sunshine-crypto-profile", r.stderr)
            self.assertFalse((t / "calls").exists())


FAKE_PACMAN = """#!/bin/sh
echo "$@" >>"$T/calls"
case "$1" in
  -Qpi) echo "Depends On      : ${DEPS:-None}" ;;
  -T) for d in "$@"; do [ "$d" = -T ] || case " $INSTALLED " in *" $d "*) ;; *) echo "$d"; rc=127;; esac; done; exit ${rc:-0} ;;
  -U) exit ${U_RC:-0} ;;
esac
"""


class Preflight(unittest.TestCase):
    def run_script(self, deps, installed, u_rc=0):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        t = pathlib.Path(tmp.name)
        for name in ("sunshine-base-0.9-9-any.pkg.tar.zst", "sunshine-update-1.0.0-3-x86_64.pkg.tar.zst", crypto_package_filename()):
            (t / name).touch()
        (t / "pacman").write_text(FAKE_PACMAN)
        (t / "rm").write_text("#!/bin/sh\nexit 0\n")
        for n in ("pacman", "rm"):
            (t / n).chmod(0o755)
        env = {"PATH": f"{t}:{os.environ['PATH']}", "T": tmp.name, "SUNSHINE_PKG_DIR": tmp.name, "DEPS": deps,
               "INSTALLED": installed, "U_RC": str(u_rc)}
        r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=20)
        calls = (t / "calls").read_text().splitlines() if (t / "calls").exists() else []
        return r, calls

    def test_dependency_that_is_neither_installed_nor_shipped_stops_before_pacman_needs_the_network(self):
        r, calls = self.run_script("bash  sunshine-art-eliz>=1.0  sunshine-base>=0.9", "bash")
        self.assertEqual(r.returncode, 1)
        self.assertIn("sunshine-art-eliz", r.stderr)
        self.assertIn("offline", r.stderr)
        self.assertFalse([c for c in calls if c.startswith("-U")], calls)

    def test_dependencies_on_the_shipped_packages_and_installed_ones_are_fine(self):
        r, calls = self.run_script("bash  sunshine-base>=0.9", "bash")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len([c for c in calls if c.startswith("-U")]), 1)

    def test_failed_transaction_is_reported_clearly(self):
        r, _ = self.run_script("None", "", u_rc=1)
        self.assertEqual(r.returncode, 1)
        self.assertIn("could not register", r.stderr)


class CalamaresModules(unittest.TestCase):
    def test_no_module_relies_on_the_ignoreErrors_key(self):
        """Calamares 3.4 has no such key (shellprocess only knows a '-' prefix on a command): a module that sets it still aborts
        the installation when its command fails, so the setting only misleads (B1 of research/210)."""
        mods = pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares/modules"
        bad = [m.name for m in mods.glob("*.conf") if re.search(r"^\s*ignoreErrors\s*:", m.read_text(), re.MULTILINE)]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
