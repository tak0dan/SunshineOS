"""Calamares must not copy its loader over EFI/BOOT/BOOTX64.EFI by itself: a shared EFI partition may hold another system's loader there."""
import pathlib
import unittest

CAL = pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares"


class Fallback(unittest.TestCase):
    def test_the_bootloader_module_leaves_the_fallback_path_alone(self):
        self.assertIn("\ninstallEFIFallback: false\n", (CAL / "modules/bootloader.conf").read_text())

    def test_it_is_written_through_the_helper_around_the_bootloader_module(self):
        text = (CAL / "settings.conf").read_text()
        order = [text.index(f"  - {step}\n") for step in ("shellprocess@espkeep", "bootloader", "shellprocess@espfallback")]
        self.assertEqual(order, sorted(order))
        for name, option in (("espkeep", "--record"), ("espfallback", "--install")):
            conf = (CAL / f"modules/shellprocess-{name}.conf").read_text()
            self.assertIn(f"/usr/local/bin/sunshine-esp-fallback {option} ${{ROOT}}/boot/efi", conf)


if __name__ == "__main__":
    unittest.main()
