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


RELEASE = cut("# ---------- partition ----------", "if ! release_disk; then")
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

    def test_only_mounts_and_swap_of_the_target_disk_are_released(self):
        calls = self.run_release()
        self.assertIn("umount -R /mnt/mine", calls)
        self.assertIn("umount -R /mnt/with space", calls)
        self.assertNotIn("umount -R /mnt/other", calls)
        self.assertEqual([c for c in calls if c.startswith("swapoff")], ["swapoff /mnt/mine/swapfile"])


class LiveMedium(StubCase):
    """The USB stick is sdz; the internal disk is sdy."""

    def guard(self, disk, mounts=None, cmdline="", blkid="", loop=""):
        cases = "".join(f'*"{k}") echo "{v}" ;; ' for k, v in (mounts or {}).items())
        self.stub("findmnt", f'case "$*" in {cases}*) exit 1 ;; esac')
        self.stub("blkid", f'echo "{blkid}"')
        self.stub("losetup", f'echo "{loop}"')
        self.stub("lsblk", 'dev=${@: -1}; case "$*" in *-dnro*) echo disk ;; *) case "$dev" in '
                           '/dev/mapper/ventoy) printf "%s\\n" "$dev dm" "/dev/sdz1 part" "/dev/sdz disk" ;; '
                           '/dev/loop0) echo "$dev loop" ;; /dev/sdz1) printf "%s\\n" "$dev part" "/dev/sdz disk" ;; '
                           '*) echo "$dev disk" ;; esac ;; esac')
        self.write("cmdline", cmdline)
        return self.bash("-c", f'set -uo pipefail\ndie() {{ echo "DIE $*"; exit 1; }}\nDISK={disk} PREPARED=0\n{LIVE}echo ALLOWED',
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

    def test_copy_to_ram_with_nothing_left_mounted(self):
        self.check(cmdline="quiet archisosearchuuid=2026-12-17-00", blkid="/dev/sdz1")

    def test_img_dev_on_the_command_line(self):
        self.check(cmdline="img_dev=UUID=abcd img_loop=/s.iso", blkid="/dev/sdz1")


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
