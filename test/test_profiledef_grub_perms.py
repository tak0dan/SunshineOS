"""Every custom /etc/grub.d script must be executable in the ISO (grub-mkconfig skips the ones that are not)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class GrubScriptPermissions(unittest.TestCase):
    def test_custom_grub_scripts_are_executable_in_profiledef(self):
        text = (ROOT / "profile/profiledef.sh").read_text()
        scripts = sorted(p.name for p in (ROOT / "profile/airootfs/etc/grub.d").iterdir() if p.is_file())
        self.assertTrue(scripts)
        for name in scripts:
            self.assertRegex(text, r'\["/etc/grub\.d/%s"\]="0:0:755"' % re.escape(name))


if __name__ == "__main__":
    unittest.main()
