#!/usr/bin/env python3
"""A fresh install must not carry live-session leftovers or fail its own doctor (B3, B7, B8 of research/210-iso-break-test.md)."""
import os
import pathlib
import re
import stat
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TIDY = ROOT / "profile/airootfs/usr/local/bin/sunshine-install-tidy"
INSTALL = ROOT / "profile/airootfs/usr/local/bin/sunshine-install"
POST = ROOT / "profile/airootfs/usr/local/bin/sunshine-post-install"
SETTINGS = ROOT / "profile/airootfs/etc/calamares/settings.conf"


class Tidy(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = pathlib.Path(d.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.target = self.tmp / "target"
        (self.target / "var/lib/sunshine").mkdir(parents=True)
        self.calls = self.tmp / "calls"
        self.stub("pacman", f'case " $* " in *" -Qq "*) printf "%s\\n" $INSTALLED;; *) echo "pacman $@" >> {self.calls};; esac')
        self.stub("chroot", f'echo "chroot $1" >> {self.calls}; shift; exec "$@"')
        self.stub("repo", f'echo "repo $@" >> {self.calls}')

    def stub(self, name, body):
        p = self.bin / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(p.stat().st_mode | stat.S_IEXEC)

    def run_tidy(self, mode, installed="bash"):
        env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", INSTALLED=installed, SUNSHINE_REPO_BIN=str(self.bin / "repo"))
        return subprocess.run(["bash", str(TIDY), mode, str(self.target)], env=env, capture_output=True, text=True, timeout=30)

    def calls_made(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_live_only_packages_are_removed_from_the_target_and_nothing_else(self):
        r = self.run_tidy("packages", "bash mkinitcpio-archiso syslinux livecd-sounds memtest86+ mkinitcpio")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls_made(), [f"chroot {self.target}", "pacman -Rns --noconfirm mkinitcpio-archiso livecd-sounds syslinux"])

    def test_nothing_to_remove_makes_no_pacman_call(self):
        self.assertEqual(self.run_tidy("packages", "bash").returncode, 0)
        self.assertEqual([c for c in self.calls_made() if c.startswith("pacman")], [])

    def test_state_clears_the_partial_upgrade_marker_the_installer_itself_wrote(self):
        marker = self.target / "var/lib/sunshine/partial_upgrade"
        marker.touch()
        self.assertEqual(self.run_tidy("state").returncode, 0)
        self.assertFalse(marker.exists())

    def test_state_tells_the_health_check_the_installation_is_complete(self):
        log = self.target / "var/log/pacman.log"
        log.parent.mkdir(parents=True)
        log.write_text("[t] [PACMAN] synchronizing package lists\n[t] [ALPM] installed a (1)\n")
        self.assertEqual(self.run_tidy("state").returncode, 0)
        self.assertRegex(log.read_text().splitlines()[-1], r"^\[[^\]]+\] \[SUNSHINE\] installation finished: the package state is complete$")

    def test_repos_asks_sunshine_repo_for_chaotic_so_pacman_conf_matches_repos_conf(self):
        self.assertEqual(self.run_tidy("repos").returncode, 0)
        self.assertEqual(self.calls_made(), [f"chroot {self.target}", "repo chaotic"])

    def test_a_failing_step_never_fails_the_installation(self):
        self.stub("pacman", 'case " $* " in *" -Qq "*) echo syslinux;; *) exit 1;; esac')
        self.assertEqual(self.run_tidy("packages").returncode, 0)


class Wiring(unittest.TestCase):
    def test_script_installer_sets_a_sane_umask_before_it_writes_anything(self):
        text = INSTALL.read_text()
        m = re.search(r"^umask 022\b", text, re.M)
        self.assertIsNotNone(m, "sunshine-install must set umask 022 (B7)")
        self.assertLess(m.start(), text.index("mkdir -p") if "mkdir -p" in text else len(text))
        self.assertLess(m.start(), text.index("DIALOGRC"))

    def test_both_installers_run_the_tidy_steps(self):
        text = INSTALL.read_text()
        for mode in ("packages", "repos", "state"):
            self.assertRegex(text, rf"sunshine-install-tidy {mode}")
        self.assertRegex(POST.read_text(), r"sunshine-install-tidy packages")
        self.assertRegex(POST.read_text(), r"sunshine-install-tidy repos")
        self.assertIn("shellprocess@tidy", SETTINGS.read_text())

    def test_the_marker_is_cleared_after_the_last_package_transaction_of_the_script_installer(self):
        text = INSTALL.read_text()
        self.assertGreater(text.index("sunshine-install-tidy state"), text.index("sunshine-flavor-install"))

    def test_calamares_clears_the_marker_after_the_last_pacman_step(self):
        seq = SETTINGS.read_text()
        self.assertGreater(seq.index("shellprocess@tidy"), seq.index("shellprocess@sources"))
        self.assertGreater(seq.index("shellprocess@tidy"), seq.index("shellprocess@flavor"))


if __name__ == "__main__":
    unittest.main()
