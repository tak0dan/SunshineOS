"""Power and network are warnings in the installer, never a reason to refuse an offline installation."""
import pathlib, re, unittest

MODULE = (pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares/modules/welcome.conf").read_text()


def listed(key):
    return [x.strip() for x in re.search(rf"^ *{key}: *\[(.*)\]", MODULE, re.M).group(1).split(",")]


class Checks(unittest.TestCase):
    def test_power_and_internet_are_checked_but_not_required(self):
        self.assertTrue({"power", "internet"} <= set(listed("check")))
        self.assertFalse({"power", "internet"} & set(listed("required")))


if __name__ == "__main__":
    unittest.main()
