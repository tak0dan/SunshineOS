#!/usr/bin/env python3
"""H1 of research/270: the Calamares path must refuse to erase a disk that holds LVM or RAID volumes, before the partition job writes."""
import importlib.util
import pathlib
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
MOD = SRC / "profile/airootfs/usr/lib/calamares/modules/sunshinediskguard"


def load():
    spec = importlib.util.spec_from_file_location("diskguard", MOD / "main.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LSBLK_LVM = """/dev/vda disk
/dev/vda1 part
/dev/mapper/vgx-lvx lvm
"""
LSBLK_PLAIN = """/dev/vda disk
/dev/vda1 part
"""
LSBLK_RAID = """/dev/vda disk
/dev/vda1 part
/dev/md0 raid1
"""
LSBLK_LUKS = """/dev/vda disk
/dev/vda2 part
/dev/mapper/cryptroot crypt
"""


class Guard(unittest.TestCase):
    def setUp(self):
        self.g = load()

    def test_lvm_and_raid_holders_are_refused(self):
        for out in (LSBLK_LVM, LSBLK_RAID):
            self.assertIsNotNone(self.g.refusal("/dev/vda", lambda dev, out=out: out), out)

    def test_a_plain_disk_and_a_luks_disk_pass(self):
        for out in (LSBLK_PLAIN, LSBLK_LUKS):
            self.assertIsNone(self.g.refusal("/dev/vda", lambda dev, out=out: out))

    def test_the_message_names_the_disk_and_the_way_out(self):
        title, text = self.g.refusal("/dev/vda", lambda dev: LSBLK_LVM)
        self.assertIn("/dev/vda", text)
        self.assertIn("manual", text.lower())

    def test_nothing_is_checked_when_erase_was_not_chosen(self):
        self.assertIsNone(self.g.decide({"sunshineEraseDevice": ""}, lambda dev: LSBLK_LVM))
        self.assertIsNone(self.g.decide({}, lambda dev: LSBLK_LVM))

    def test_erase_of_a_disk_with_volumes_is_refused_by_the_job(self):
        r = self.g.decide({"sunshineEraseDevice": "/dev/vda"}, lambda dev: LSBLK_LVM)
        self.assertIsNotNone(r)

    def test_the_module_is_in_front_of_the_partition_job(self):
        text = (SRC / "profile/airootfs/etc/calamares/settings.conf").read_text()
        sequence = text.split("- exec:\n", 1)[1]
        self.assertLess(sequence.index("  - sunshinediskguard"), sequence.index("  - partition"))
        self.assertLess(sequence.index("  - partition"), sequence.index("  - mount"))


if __name__ == "__main__":
    unittest.main()


class Fit(unittest.TestCase):
    """B1 of research/300: a reused 30 GiB root passed the page and failed after the format (27 GiB free). Same numbers, before the write."""
    def setUp(self):
        self.g = load()

    def test_a_30_gib_root_cannot_hold_a_30_gib_system(self):
        r = self.g.decide({"sunshineRootBytes": 30 * 1024 ** 3, "requiredStorageGiB": 30, "sunshineSwap": {"mode": "none", "sizeGiB": 0}})
        self.assertIsNotNone(r)
        self.assertNotIn("0 GiB of swap", r[1])
        self.assertIn("Nothing was changed", r[1])

    def test_a_big_enough_root_passes(self):
        self.assertIsNone(self.g.decide({"sunshineRootBytes": 40 * 1024 ** 3, "requiredStorageGiB": 30, "sunshineSwap": {"mode": "swap", "sizeGiB": 3}}))

    def test_swap_counts(self):
        self.assertIsNotNone(self.g.decide({"sunshineRootBytes": 36 * 1024 ** 3, "requiredStorageGiB": 30, "sunshineSwap": {"mode": "swap", "sizeGiB": 4}}))

    def test_an_unknown_size_passes_here(self):
        self.assertIsNone(self.g.decide({"sunshineRootBytes": 0, "requiredStorageGiB": 30}))

    def test_page_and_guard_use_the_same_ratio(self):
        cpp = (SRC / "pkgs/calamares/sunshineswap/SwapPage.cpp").read_text()
        self.assertIn("rootBytes / 10 * 9 / GiB", cpp)
        self.assertEqual(self.g.USABLE_PERCENT, 90)

    def test_the_message_of_the_swap_tool_does_not_speak_of_zero_gib_of_swap(self):
        text = (SRC / "profile/airootfs/usr/local/bin/sunshine-swap").read_text()
        self.assertIn("not enough room for the system", text)


class EfiSize(unittest.TestCase):
    def test_an_existing_esp_of_100_mib_is_enough_while_a_new_one_is_made_2g(self):
        text = (SRC / "profile/airootfs/etc/calamares/modules/partition.conf").read_text()
        self.assertRegex(text, r"(?m)^efi:\n(    .*\n)*    minimumSize: 100MiB")
        self.assertRegex(text, r"(?m)^    recommendedSize: 2G$")


class Rounding(unittest.TestCase):
    """research/330: the page said 27 GiB, the job 26 GiB for the same 30 GiB partition."""
    def test_a_30_gib_root_leaves_27_like_the_page(self):
        spec = importlib.util.spec_from_file_location("g2", SRC / "profile/airootfs/usr/lib/calamares/modules/sunshinediskguard/main.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        text = " ".join(m.fit_refusal({"sunshineRootBytes": 30 * 1024 ** 3, "requiredStorageGiB": 30}) or ())
        self.assertIn("about 27 GiB", text)


class NetProbe(unittest.TestCase):
    """B3 of research/330: a network that is up without uplink held the packages step for 14 minutes and then failed the install."""
    def load(self):
        spec = importlib.util.spec_from_file_location("netprobe", SRC / "profile/airootfs/usr/lib/calamares/modules/sunshinenetprobe/main.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_no_answer_means_no_internet(self):
        import subprocess
        m = self.load()
        fake = lambda *a, **k: subprocess.CompletedProcess(a, 28)
        self.assertFalse(m.probe(runner=fake))

    def test_one_answer_is_enough(self):
        import subprocess
        m = self.load()
        calls = []

        def fake(cmd, **k):
            calls.append(cmd[-1])
            return subprocess.CompletedProcess(cmd, 0 if len(calls) == 2 else 28)
        self.assertTrue(m.probe(runner=fake))
        self.assertEqual(len(calls), 2)

    def test_the_job_runs_before_the_packages_and_a_failed_refresh_is_not_fatal(self):
        text = (SRC / "profile/airootfs/etc/calamares/settings.conf").read_text()
        self.assertLess(text.index("  - sunshinenetprobe\n"), text.index("  - packages\n"))
        self.assertIn("ignore_update_db_error: true", (SRC / "profile/airootfs/etc/calamares/modules/packages.conf").read_text())
