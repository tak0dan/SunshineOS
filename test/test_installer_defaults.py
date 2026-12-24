"""Installer defaults promised to users: btrfs is preselected and listed first, ext4 and xfs stay selectable."""
import pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PART = (ROOT / "profile/airootfs/etc/calamares/modules/partition.conf").read_text()


class Filesystem(unittest.TestCase):
    def test_btrfs_is_default_and_first_with_ext4_and_xfs_selectable(self):
        self.assertRegex(PART, r'(?m)^defaultFileSystemType: "btrfs"')
        types = re.search(r"(?m)^availableFileSystemTypes: \[(.*)\]", PART).group(1)
        self.assertEqual([t.strip().strip('"') for t in types.split(",")], ["btrfs", "ext4", "xfs"])

    def test_calamares_patch_shows_the_default_in_the_box(self):
        self.assertIn("setCurrentText( m_config->eraseFsType() )", (ROOT / "pkgs/calamares/0004-erase-filesystem-box-shows-default.patch").read_text())


if __name__ == "__main__":
    unittest.main()
