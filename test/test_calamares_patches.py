"""The patch series of the installer: all of it is applied, and Next waits for the partitioning scans."""
import pathlib
import re
import unittest

PKG = pathlib.Path(__file__).resolve().parent.parent / "pkgs/calamares"


def changed(patch, sign):
    return "\n".join(line[1:] for line in (PKG / patch).read_text().splitlines()
                     if line.startswith(sign) and not line.startswith(sign * 3))


class Series(unittest.TestCase):
    def test_every_patch_is_a_source_and_is_applied_in_order(self):
        text = (PKG / "PKGBUILD").read_text()
        patches = sorted(p.name for p in PKG.glob("*.patch"))
        self.assertEqual(re.findall(r'patch -Np1 -i "\$srcdir/(.*?)"', text), patches)
        self.assertEqual(re.findall(r'source\+=\("(\d.*?\.patch)"\)', text), patches)
        sums = re.search(r"sha256sums=\((.*?)\)", text).group(1).split()
        self.assertEqual(len(sums), len(re.findall(r"(?m)^source\+?=\(", text)))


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
