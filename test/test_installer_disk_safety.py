"""sunshine-install touches only the chosen disk, never the live medium, and never accepts an empty initramfs.
The installer cannot run here: the blocks under test are cut out of it and run in bash with stub commands."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

TEXT = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()


def cut(first, last):
    start = TEXT.index(first)
    return TEXT[start:TEXT.index(last, start)]


RELEASE = cut("# ---------- partition ----------", "# every refusal comes before the first change")
ERASE = cut("# ---------- partition ----------", 'sgdisk --zap-all "$DISK"')
LIVE = cut("# never allow installing onto the medium", "HOSTNAME_=${")
SANITY = cut("# sanity checks before declaring success", 'if [ -n "${SUNSHINE_POST_HOOK')
QUIET = ("umount swapoff mountpoint cryptsetup dmsetup losetup fuser wipefs blockdev partprobe partx udevadm "
         "sleep sync btrfs nsenter mdadm").split()


class Release(StubCase):
    """Target sdz (an open LUKS mapping on sdz2); a second disk sdy holds another open mapping and swap."""

    def run_release(self):
        for name in QUIET:
            self.stub(name)
        self.stub("dmsetup", '[ "$1" = ls ] && printf "mine\\t(253:0)\\nforeign\\t(253:1)\\n"; true')
        self.stub("lsblk", 'case "$*" in *MOUNTPOINTS*) ;; *NAME,TYPE*) printf "%s\\n" "/dev/sdz disk" "/dev/sdz1 part" "/dev/sdz2 part" '
                           '"/dev/mapper/mine crypt" ;; *) printf "%s\\n" /dev/sdz /dev/sdz1 /dev/sdz2 /dev/mapper/mine ;; esac')
        self.stub("findmnt", 'case "$*" in *"-T /mnt/mine/swapfile"*) echo /dev/mapper/mine ;; *"-T /mnt/other/swapfile"*) echo /dev/mapper/foreign ;; esac')
        self.write("proc/mounts", "/dev/mapper/mine /mnt/mine ext4 rw 0 0\n/dev/sdz1 /mnt/with\\040space vfat rw 0 0\n"
                                  "/dev/mapper/foreign /mnt/other ext4 rw 0 0\ntmpfs /tmp tmpfs rw 0 0\n")
        self.write("proc/swaps", "Filename Type Size Used Priority\n/mnt/mine/swapfile file 1 0 -2\n"
                                 "/mnt/other/swapfile file 1 0 -3\n/dev/sdy2 partition 1 0 -4\n")
        r = self.bash("-c", f"set -uo pipefail\nDISK=/dev/sdz MNT={self.d}/target BOOT=uefi\ninfo() {{ :; }}\n{RELEASE}release_disk",
                      SUNSHINE_PROC=str(self.d / "proc"))
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.calls()

    def test_only_mappings_of_the_target_disk_are_closed(self):
        calls = self.run_release()
        self.assertIn("cryptsetup close mine", calls)
        self.assertFalse([c for c in calls if "foreign" in c])

    def test_a_swap_file_with_a_space_in_its_path_is_switched_off(self):
        self.stub("findmnt", 'case "$*" in *"-T /mnt/with space/swapfile"*) echo /dev/sdz1 ;; esac')
        self.write("proc/swaps", "Filename Type Size Used Priority\n/mnt/with\\040space/swapfile file 1 0 -2\n")
        self.write("proc/mounts", "")
        for name in QUIET:
            self.stub(name)
        self.stub("lsblk", 'case "$*" in *NAME,TYPE*) printf "%s\\n" "/dev/sdz disk" "/dev/sdz1 part" ;; *) printf "%s\\n" /dev/sdz /dev/sdz1 ;; esac')
        r = self.bash("-c", f"set -uo pipefail\nDISK=/dev/sdz MNT={self.d}/target BOOT=uefi\ninfo() {{ :; }}\n{RELEASE}release_disk",
                      SUNSHINE_PROC=str(self.d / "proc"))
        self.assertIn("swapoff /mnt/with space/swapfile", self.calls(), r.stderr)

    def test_an_array_on_the_target_is_stopped(self):
        for name in QUIET:
            self.stub(name)
        self.write("proc/mounts", "")
        self.write("proc/swaps", "Filename Type Size Used Priority\n")
        self.stub("lsblk", 'case "$*" in *NAME,TYPE*) printf "%s\\n" "/dev/sdz disk" "/dev/sdz1 part" "/dev/md127 raid1" ;; *) printf "%s\\n" /dev/sdz /dev/sdz1 /dev/md127 ;; esac')
        self.bash("-c", f"set -uo pipefail\nDISK=/dev/sdz MNT={self.d}/target BOOT=uefi\ninfo() {{ :; }}\n{RELEASE}release_disk",
                  SUNSHINE_PROC=str(self.d / "proc"))
        self.assertIn("mdadm --stop /dev/md127", self.calls())

    def test_only_mounts_and_swap_of_the_target_disk_are_released(self):
        calls = self.run_release()
        self.assertIn("umount -R /mnt/mine", calls)
        self.assertIn("umount -R /mnt/with space", calls)
        self.assertNotIn("umount -R /mnt/other", calls)
        self.assertEqual([c for c in calls if c.startswith("swapoff")], ["swapoff /mnt/mine/swapfile"])


class Refusals(StubCase):
    """Nothing on the target may be released, killed or wiped before the installer knows that it may erase the disk."""

    DESTRUCTIVE = ("wipefs", "umount", "swapoff", "fuser", "cryptsetup close", "dmsetup remove", "partprobe")

    def erase(self, holder="", above="", fs="", pvs="", cryptroot=False, encrypt="no"):
        for name in QUIET + ["pvs", "sgdisk"]:
            self.stub(name)
        self.stub("pvs", f'printf "{pvs}"')
        self.stub("dmsetup", f'[ "$1" != info ] || exit {0 if cryptroot else 1}')
        tree = "/dev/sdz disk\\n/dev/sdz1 part\\n" + holder
        self.stub("lsblk", f'case "$*" in *-snrpo*) printf "{above}" ;; *NAME,FSTYPE,UUID*) printf "{fs}" ;; *MOUNTPOINTS*) ;; '
                           f'*NAME,TYPE*) printf "{tree}" ;; *) printf "{tree}" | cut -d" " -f1 ;; esac')
        self.write("proc/mounts", "/dev/sdz1 /mnt/data ext4 rw 0 0\n")
        self.write("proc/swaps", "Filename Type Size Used Priority\n")
        return self.bash("-c", f'set -uo pipefail\nDISK=/dev/sdz MNT={self.d}/target BOOT=uefi ENCRYPT={encrypt}\ninfo() {{ :; }}\n'
                               f'die() {{ echo "DIE $*"; exit 1; }}\n{ERASE}echo ERASED', SUNSHINE_PROC=str(self.d / "proc")).stdout

    def refused(self, **disk):
        out = self.erase(**disk)
        self.assertIn("DIE", out)
        self.assertIn("No disk changes were made", out)
        self.assertEqual([c for c in self.calls() if c.startswith(self.DESTRUCTIVE)], [])

    def test_a_foreign_cryptroot_is_refused_before_anything_is_wiped(self):
        self.refused(cryptroot=True, encrypt="yes")

    def test_half_of_a_raid_is_left_alone(self):
        self.refused(holder="/dev/md0 raid1\\n", above="/dev/md0 raid1\\n/dev/sdz1 part\\n/dev/sdz disk\\n/dev/sdy1 part\\n/dev/sdy disk\\n")

    def test_one_path_of_a_multipath_disk_is_left_alone(self):
        self.refused(holder="/dev/mapper/mpatha mpath\\n", above="/dev/mapper/mpatha mpath\\n/dev/sdz disk\\n/dev/sdy disk\\n")

    def test_a_volume_group_reaching_another_disk_is_left_alone(self):
        self.refused(pvs="  vg /dev/sdz1\\n  vg /dev/sdy1\\n")

    def test_a_filesystem_or_inactive_array_spanning_another_disk_is_left_alone(self):
        for kind in ("btrfs", "linux_raid_member"):
            with self.subTest(kind):
                self.refused(fs=f"/dev/sdz1 {kind} U1\\n/dev/sdy1 {kind} U1\\n")

    def test_stacks_that_stay_on_the_target_are_erased(self):
        out = self.erase(holder="/dev/mapper/mine crypt\\n", above="/dev/mapper/mine crypt\\n/dev/sdz1 part\\n/dev/sdz disk\\n",
                         fs="/dev/sdz1 btrfs U1\\n/dev/sdy1 btrfs U2\\n/dev/sdy2 ext4 U1\\n", pvs="  vg /dev/sdz1\\n  other /dev/sdy2\\n")
        self.assertIn("ERASED", out)
        self.assertIn("wipefs -af /dev/sdz", self.calls())


class LiveMedium(StubCase):
    """The USB stick is sdz; the internal disk is sdy."""

    def guard(self, disk, mounts=None, cmdline="", blkid="", loop="", prepared=0):
        cases = "".join(f'*"{k}") echo "{v}" ;; ' for k, v in (mounts or {}).items())
        self.stub("findmnt", f'case "$*" in {cases}*) exit 1 ;; esac')
        self.stub("blkid", f'echo "{blkid}"')
        self.stub("losetup", f'echo "{loop}"')
        self.stub("lsblk", 'dev=${@: -1}; case "$*" in *-dnro*) echo disk ;; *) case "$dev" in '
                           '/dev/mapper/ventoy) printf "%s\\n" "$dev dm" "/dev/sdz1 part" "/dev/sdz disk" ;; '
                           '/dev/loop0) echo "$dev loop" ;; /dev/sdz1) printf "%s\\n" "$dev part" "/dev/sdz disk" ;; '
                           '*) echo "$dev disk" ;; esac ;; esac')
        self.write("cmdline", cmdline)
        return self.bash("-c", f'set -uo pipefail\ndie() {{ echo "DIE $*"; exit 1; }}\nDISK={disk} PREPARED={prepared} BOOT=bios\n{LIVE}echo ALLOWED $DISK',
                         SUNSHINE_CMDLINE=str(self.d / "cmdline")).stdout

    def check(self, **boot):
        self.assertIn("live boot medium", self.guard("/dev/sdz", **boot))
        self.assertIn("ALLOWED", self.guard("/dev/sdy", **boot))

    def test_plain_usb(self):
        self.check(mounts={"/run/archiso/bootmnt": "/dev/sdz1"})

    def test_ventoy_device_mapper(self):
        self.check(mounts={"/run/archiso/bootmnt": "/dev/mapper/ventoy"})

    def test_iso_file_booted_over_a_loop_device(self):
        self.check(mounts={"/run/archiso/bootmnt": "/dev/loop0", "-T /run/archiso/img_dev/s.iso": "/dev/sdz1"},
                   loop="/run/archiso/img_dev/s.iso")

    def test_the_loop_device_of_the_live_iso_is_not_a_target(self):
        mounts = {"/run/archiso/bootmnt": "/dev/loop0", "-T /run/archiso/img_dev/s.iso": "/dev/sdz1"}
        self.assertIn("live boot medium", self.guard("/dev/loop0", mounts=mounts, loop="/run/archiso/img_dev/s.iso"))

    def test_a_glob_character_on_the_command_line_is_not_expanded(self):
        (self.d / "archisolabel=EVIL").write_text("")
        self.stub("blkid", 'echo "blkid $*" >> /dev/null')
        self.guard("/dev/sdy", cmdline="quiet *")
        self.assertEqual([c for c in self.calls() if "EVIL" in c], [])

    def test_copy_to_ram_with_nothing_left_mounted(self):
        self.check(cmdline="quiet archisosearchuuid=2026-12-17-00", blkid="/dev/sdz1")

    def test_another_disk_with_the_same_iso_can_be_installed_to(self):
        self.check(mounts={"/run/archiso/bootmnt": "/dev/sdz1"}, cmdline="archisosearchuuid=2026-12-17-00", blkid="/dev/sdz1\n/dev/sdy")

    def test_a_prepared_logical_volume_root_gets_the_whole_disk(self):
        # sunshine-upgrade passes the parent of the root device, which is a partition under LVM
        self.assertIn("ALLOWED /dev/sdz\n", self.guard("/dev/sdz1", prepared=1))

    def test_img_dev_on_the_command_line(self):
        self.check(cmdline="img_dev=UUID=abcd img_loop=/s.iso", blkid="/dev/sdz1")


class Chroot(unittest.TestCase):
    def test_the_fallback_initramfs_is_built(self):
        self.assertRegex(TEXT, r"(?m)^mkinitcpio .*-g /boot/initramfs-linux-fallback\.img -S autodetect")


class Initramfs(StubCase):
    def sanity(self, initramfs):
        self.stub("blkid", "echo ROOTUUID")
        self.write("t/boot/grub/grub.cfg", "search ROOTUUID\n")
        self.write("t/boot/initramfs-linux.img", initramfs)
        return self.bash("-c", f'die() {{ echo "DIE $*"; exit 1; }}\nBOOT=bios ROOT=x MNT={self.d}/t\n{SANITY}echo OK').stdout

    def test_an_empty_initramfs_is_not_success(self):
        self.assertIn("initramfs", self.sanity(""))
        self.assertIn("OK", self.sanity("cpio"))


if __name__ == "__main__":
    unittest.main()
