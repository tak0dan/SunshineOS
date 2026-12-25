"""The patch series of the installer: all of it is applied, and Next waits for the partitioning scans."""
import pathlib
import re
import unittest

PKG = pathlib.Path(__file__).resolve().parent.parent / "pkgs/calamares"


def changed(patch, sign):
    return "\n".join(line[1:] for line in (PKG / patch).read_text().splitlines()
                     if line.startswith(sign) and not line.startswith(sign * 3))


class Series(unittest.TestCase):
    def test_patches_come_from_the_tagged_source_and_are_applied_in_order(self):
        text = (PKG / "PKGBUILD").read_text()
        self.assertIn('for p in "$srcdir"/sunshine/patches/*.patch; do patch -Np1 -i "$p"; done', text)
        self.assertIn("calamares-sunshine.git#tag=v$pkgver-$pkgrel", text)
        self.assertEqual(len(re.findall(r"(?m)^source\+?=\(", text)), 3)
        self.assertEqual(len(re.search(r"sha256sums=\((.*?)\)", text).group(1).split()), 3)


class NextButton(unittest.TestCase):
    def test_every_scan_of_the_choice_page_is_counted(self):
        patch = "0008-partition-keep-Next-disabled-while-scanning.patch"
        self.assertEqual(changed(patch, "-").count("ScanningDialog::run("), 6)
        added = changed(patch, "+")
        # six calls, the declaration and the definition
        self.assertEqual(len(re.findall(r"(?m)^\s*(?:void |ChoicePage::)?runScan\(", added)), 8)
        self.assertIn("if ( m_scansRunning > 0 )", added)

    def test_state_is_reported_after_the_signal_is_connected(self):
        self.assertIn("nextPossiblyChanged( true );", changed("0007-partition-report-Next-state-after-loading.patch", "+"))


if __name__ == "__main__":
    unittest.main()


class NoEraseWithoutChoice(unittest.TestCase):
    """H1 of research/270: patch 0010 clears a preset choice that the page does not offer and publishes the erase target."""
    def test_patch_0010_is_wired(self):
        root = pathlib.Path(__file__).resolve().parent.parent / "pkgs/calamares"
        patch = (root / "0010-partition-no-erase-without-choice.patch").read_text()
        pkgbuild = (root / "PKGBUILD").read_text()
        self.assertTrue((root / "0010-partition-no-erase-without-choice.patch").exists())
        self.assertIn('for p in "$srcdir"/sunshine/patches/*.patch; do patch -Np1 -i "$p"; done', pkgbuild)
        self.assertIn("choiceIsHidden( m_config->installChoice() )", patch)
        self.assertIn("InstallChoice::NoChoice", patch)
        self.assertIn("Lvm2_PV", patch)
        self.assertIn("sunshineEraseDevice", patch)


class KeptEsp(unittest.TestCase):
    def test_0013_is_wired_and_uses_the_minimum_for_an_existing_partition(self):
        root = pathlib.Path(__file__).resolve().parent.parent / "pkgs/calamares"
        pkgbuild = (root / "PKGBUILD").read_text()
        self.assertTrue((root / "0013-partition-kept-esp-minimum-size.patch").exists())
        self.assertIn('for p in "$srcdir"/sunshine/patches/*.patch; do patch -Np1 -i "$p"; done', pkgbuild)
        patch = (root / "0013-partition-kept-esp-minimum-size.patch").read_text()
        self.assertIn("Partition::State::None", patch)
        self.assertIn("isEfiFilesystemMinimumSize", patch)


class LowPatches(unittest.TestCase):
    def test_0011_and_0012_are_wired(self):
        root = pathlib.Path(__file__).resolve().parent.parent / "pkgs/calamares"
        pkgbuild = (root / "PKGBUILD").read_text()
        for name in ("0011-users-select-suggestion-on-focus.patch", "0012-partition-summary-says-encrypted.patch"):
            self.assertTrue((root / name).exists())
        self.assertIn('for p in "$srcdir"/sunshine/patches/*.patch; do patch -Np1 -i "$p"; done', pkgbuild)
        self.assertIn("encrypted", (root / "0012-partition-summary-says-encrypted.patch").read_text())
        self.assertIn("selectAll", (root / "0011-users-select-suggestion-on-focus.patch").read_text())
