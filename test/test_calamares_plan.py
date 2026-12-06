#!/usr/bin/env python3
"""Keep the erase-disk preview aligned with the filesystem layout Sunshine installs."""
import pathlib
import re
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent


class CalamaresPlan(unittest.TestCase):
    def test_automatic_erase_layout_is_btrfs_only_and_has_firmware_aware_esp(self):
        partition = (SRC / "profile/airootfs/etc/calamares/modules/partition.conf").read_text()
        default = re.search(r'^defaultFileSystemType:\s*["\']?([^"\'\s]+)', partition, re.M)
        available = re.search(r'^availableFileSystemTypes:\s*\[([^]]*)\]', partition, re.M)
        self.assertIsNotNone(default)
        self.assertEqual(default.group(1), "btrfs")
        self.assertIsNotNone(available)
        self.assertEqual(re.findall(r'["\']([^"\']+)["\']', available.group(1)), ["btrfs"])
        self.assertIn('efiSystemPartitionSize: 2G', partition)
        self.assertIn('efiSystemPartition: "/boot/efi"', partition)

    def test_mount_plan_uses_home_subvolume_and_a_separate_swap_subvolume(self):
        mount = (SRC / "profile/airootfs/etc/calamares/modules/mount.conf").read_text()
        self.assertRegex(mount, r'mountPoint:\s*/home\s*\n\s*subvolume:\s*/@home')
        self.assertIsNotNone(re.search(r'^btrfsSwapSubvol:\s*/@swap$', mount, re.M))
        self.assertIn('filesystem: btrfs_swap', mount)

    def test_swap_page_explains_uefi_and_bios_layouts_separately(self):
        page = (SRC / "pkgs/calamares/sunshineswap/SwapPage.cpp").read_text()
        self.assertIn("UEFI install: the plan includes a 2 GiB EFI System Partition", page)
        self.assertIn("BIOS install: no EFI System Partition is needed", page)
        self.assertIn("Btrfs system partition mounted at /", page)
        self.assertIn("/home is a Btrfs subvolume, not a separate partition", page)
        self.assertIn("selected swap is a file inside the system partition", page)


if __name__ == "__main__":
    unittest.main()
