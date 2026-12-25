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
    def test_state_drops_pacnew_of_base_config(self):
        self.stub("pacman", 'case " $* " in *" -Qii "*) printf "Backup Files : \\nMODIFIED\\t/etc/sunshine/snapshots.conf\\nUNMODIFIED\\t/etc/x.conf\\n";; esac')
        (self.target / "etc/sunshine").mkdir(parents=True)
        mine, other = self.target / "etc/sunshine/snapshots.conf.pacnew", self.target / "etc/sunshine/other.conf.pacnew"
        mine.write_text("x"); other.write_text("y")
        self.assertEqual(self.run_tidy("state").returncode, 0)
        self.assertFalse(mine.exists())
        self.assertTrue(other.exists())

    def test_state_completes_shadow_files(self):
        self.stub("pwconv", f'echo pwconv >> {self.calls}')
        self.stub("grpconv", f'echo grpconv >> {self.calls}')
        self.assertEqual(self.run_tidy("state").returncode, 0)
        calls = self.calls.read_text()
        self.assertIn("pwconv", calls)
        self.assertIn("grpconv", calls)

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

    def test_state_marks_the_installation_complete(self):
        self.assertEqual(self.run_tidy("state").returncode, 0)
        self.assertTrue((self.target / "var/lib/sunshine/install-complete").exists())

    def test_state_tells_the_health_check_the_installation_is_complete(self):
        log = self.target / "var/log/pacman.log"
        log.parent.mkdir(parents=True)
        log.write_text("[t] [PACMAN] synchronizing package lists\n[t] [ALPM] installed a (1)\n")
        self.assertEqual(self.run_tidy("state").returncode, 0)
        self.assertRegex(log.read_text().splitlines()[-1], r"^\[[^\]]+\] \[SUNSHINE\] installation finished: the package state is complete$")

    def test_repos_asks_sunshine_repo_for_chaotic_so_pacman_conf_matches_repos_conf(self):
        self.assertEqual(self.run_tidy("repos").returncode, 0)
        self.assertEqual(self.calls_made(), [f"chroot {self.target}", "repo chaotic", f"chroot {self.target}", "repo order fix"])    # then the order: core, extra, multilib, chaotic-aur, sunshine, others

    def test_a_failing_step_never_fails_the_installation(self):
        self.stub("pacman", 'case " $* " in *" -Qq "*) echo syslinux;; *) exit 1;; esac')
        self.assertEqual(self.run_tidy("packages").returncode, 0)


class Fstab(Tidy):
    """B1 of research/240: the Calamares fstab job wrote only "/" for a btrfs install, the other subvolumes it had mounted never came back."""
    MOUNTS = ("/ 1111-2222 rw,noatime,subvol=/@\n/home 1111-2222 rw,noatime,subvol=/@home\n/var/log 1111-2222 rw,subvol=/@log\n"
              "/boot/efi 9999 rw\n/swap 1111-2222 rw,subvol=/@swap\n/mnt/top 1111-2222 rw,subvolid=5\n")

    def prepare(self, fstab):
        (self.target / "etc").mkdir(parents=True, exist_ok=True)
        (self.target / "etc/fstab").write_text(fstab)
        self.stub("findmnt", f"printf '%s' '{self.MOUNTS}'")

    def lines(self):
        return [l for l in (self.target / "etc/fstab").read_text().splitlines() if l and not l.startswith("#")]

    def test_missing_subvolume_mounts_are_added_and_root_gets_its_subvolume(self):
        self.prepare("UUID=1111-2222 / btrfs defaults,noatime,compress=zstd 0 0\nUUID=9999 /boot/efi vfat umask=0077 0 2\n")
        self.assertEqual(self.run_tidy("fstab").returncode, 0)
        lines = self.lines()
        self.assertIn("UUID=1111-2222 / btrfs subvol=/@,defaults,noatime,compress=zstd 0 0", lines)
        self.assertIn("UUID=1111-2222 /home btrfs subvol=/@home,defaults,noatime,compress=zstd 0 0", lines)
        self.assertIn("UUID=1111-2222 /var/log btrfs subvol=/@log,defaults,noatime,compress=zstd 0 0", lines)
        self.assertFalse([l for l in lines if "/swap" in l or "/mnt/top" in l])      # not ours to add; the top level is no subvolume mount

    def test_a_complete_fstab_is_left_alone_and_a_second_run_changes_nothing(self):
        self.prepare("UUID=1111-2222 / btrfs subvol=/@,defaults 0 0\nUUID=1111-2222 /home btrfs subvol=/@home,defaults 0 0\n")
        self.run_tidy("fstab")
        once = (self.target / "etc/fstab").read_text()
        self.run_tidy("fstab")
        self.assertEqual((self.target / "etc/fstab").read_text(), once)
        self.assertEqual(len([l for l in self.lines() if " /home " in l]), 1)

    def test_a_system_without_btrfs_mounts_is_untouched(self):
        self.prepare("UUID=a / ext4 defaults 0 1\n")
        self.stub("findmnt", "exit 0")
        self.run_tidy("fstab")
        self.assertEqual(self.lines(), ["UUID=a / ext4 defaults 0 1"])

    def test_both_calamares_and_the_text_installer_have_the_step_before_snapshots(self):
        self.assertIn("sunshine-install-tidy fstab", POST.read_text())


class InstallerRemoved(Tidy):
    def test_calamares_is_taken_off_the_installed_system(self):
        r = self.run_tidy("packages", "bash calamares")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any("-Rns" in c and "calamares" in c for c in self.calls_made()), self.calls_made())


class OsProber(Tidy):
    """B4 of research/300: the stock /etc/default/grub has the switch only as a comment, the other system never reached the menu."""
    def grub(self, text):
        (self.target / "etc/default").mkdir(parents=True, exist_ok=True)
        (self.target / "etc/default/grub").write_text(text)

    def test_a_commented_switch_is_turned_on(self):
        self.grub("GRUB_TIMEOUT=5\n#GRUB_DISABLE_OS_PROBER=false\nGRUB_DEFAULT=0\n")
        self.run_tidy("osprober")
        self.assertEqual((self.target / "etc/default/grub").read_text(), "GRUB_TIMEOUT=5\nGRUB_DISABLE_OS_PROBER=false\nGRUB_DEFAULT=0\n")

    def test_a_true_switch_is_turned_off_and_a_missing_one_added(self):
        self.grub("GRUB_DISABLE_OS_PROBER=true\n")
        self.run_tidy("osprober")
        self.assertEqual((self.target / "etc/default/grub").read_text(), "GRUB_DISABLE_OS_PROBER=false\n")
        self.grub("GRUB_TIMEOUT=5\n")
        self.run_tidy("osprober")
        self.assertIn("GRUB_DISABLE_OS_PROBER=false\n", (self.target / "etc/default/grub").read_text())

    def test_both_installers_run_it(self):
        self.assertIn("tidy osprober", INSTALL.read_text())
        self.assertIn("sunshine-install-tidy osprober", SETTINGS.parent.joinpath("modules/shellprocess-tidy.conf").read_text())


class Vconsole(Tidy):
    """B10 of research/300: KEYMAP=cn made systemd-vconsole-setup fail at every boot."""
    def conf(self, keymap):
        (self.target / "etc").mkdir(exist_ok=True)
        (self.target / "etc/vconsole.conf").write_text(f"KEYMAP={keymap}\nFONT=eurlatgr\n")
        d = self.target / "usr/share/kbd/keymaps/i386/qwerty"
        d.mkdir(parents=True, exist_ok=True)
        (d / "us.map.gz").write_text("")

    def test_an_unknown_keymap_becomes_us(self):
        self.conf("cn")
        r = self.run_tidy("vconsole")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.target / "etc/vconsole.conf").read_text(), "KEYMAP=us\nFONT=eurlatgr\n")
        self.assertIn("cn", r.stdout)

    def test_a_known_keymap_is_left_alone(self):
        self.conf("us")
        before = (self.target / "etc/vconsole.conf").read_text()
        self.run_tidy("vconsole")
        self.assertEqual((self.target / "etc/vconsole.conf").read_text(), before)

    def test_both_installers_run_it(self):
        self.assertIn("sunshine-install-tidy vconsole", SETTINGS.parent.joinpath("modules/shellprocess-tidy.conf").read_text())
        self.assertIn("tidy vconsole", INSTALL.read_text())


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


class Launchers(Tidy):
    """research/390 item 7: no Btrfs Assistant launcher on ext4."""
    def run_fs(self, fs):
        env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", SUNSHINE_FSTYPE=fs)
        r = subprocess.run(["bash", str(TIDY), "launchers", str(self.target)], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.target / "usr/local/share/applications/btrfs-assistant.desktop"

    def test_ext4_hides_it(self):
        f = self.run_fs("ext4")
        self.assertIn("Hidden=true", f.read_text())

    def test_btrfs_leaves_it_and_removes_our_override(self):
        self.assertFalse(self.run_fs("btrfs").exists())
        self.run_fs("ext4")
        self.assertFalse(self.run_fs("btrfs").exists())

    def test_a_launcher_the_user_made_is_never_touched(self):
        f = self.target / "usr/local/share/applications/btrfs-assistant.desktop"
        f.parent.mkdir(parents=True)
        f.write_text("[Desktop Entry]\nName=mine\n")
        self.run_fs("btrfs")
        self.assertEqual(f.read_text(), "[Desktop Entry]\nName=mine\n")
        self.run_fs("ext4")
        self.assertEqual(f.read_text(), "[Desktop Entry]\nName=mine\n")

    def test_it_is_called_by_both_installers(self):
        self.assertIn("sunshine-install-tidy launchers", INSTALL.read_text())
        self.assertIn("sunshine-install-tidy launchers", (ROOT / "profile/airootfs/etc/calamares/modules/shellprocess-tidy.conf").read_text())
        self.assertIn("sunshine-install-tidy launchers", (ROOT / "profile/airootfs/usr/local/bin/sunshine-doctor").read_text())
