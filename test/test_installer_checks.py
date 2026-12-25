"""Power and network are warnings in the installer, never a reason to refuse an offline installation."""
import pathlib, re, unittest

MODULE = (pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares/modules/welcome.conf").read_text()
ROOT = pathlib.Path(__file__).resolve().parent.parent


def listed(key):
    return [x.strip() for x in re.search(rf"^ *{key}: *\[(.*)\]", MODULE, re.M).group(1).split(",")]


class Checks(unittest.TestCase):
    def test_power_and_internet_are_checked_but_not_required(self):
        self.assertTrue({"power", "internet"} <= set(listed("check")))
        self.assertFalse({"power", "internet"} & set(listed("required")))

    def test_installer_enforces_calamares_storage_minimum_without_swap(self):
        installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        minimum = installer.index('requiredStorage:" {print int($2)}')
        self.assertNotIn('if [ "$1" -gt 0 ]; then', installer[minimum - 250:minimum])
        self.assertIn('floor=$(( (${req:-0} + 3 + $1) * 1073741824 ))', installer)

    def test_flavor_setup_failure_cannot_be_reported_as_install_success(self):
        installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        setup = (ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install").read_text()
        self.assertIn('sunshine-flavor-install "$MNT" "$FLAVOR" "$MOONS" "${flavor_install_args[@]}" ||', installer)
        self.assertIn('die "The selected Sun or Moon could not be configured on the target disk', installer)
        self.assertNotIn('sunshine-flavor-install "$MNT" "$FLAVOR" "$MOONS" "${flavor_install_args[@]}" || true', installer)
        self.assertIn("set -euo pipefail", setup)

    def test_calamares_only_suns_are_refused_by_the_text_installer_before_partitioning(self):
        installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        guard = installer.index("temple|asmodeus) die")
        self.assertIn("eirwen) die", installer[guard - 400:guard])
        self.assertLess(guard, installer.index("# ---------- partition"))

    def test_midra_text_install_checks_come_before_partitioning_and_use_the_hook(self):
        installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        part = installer.index("# ---------- partition")
        self.assertNotIn("temple|midra) die", installer)
        for needle in ("sunshine-midra-preflight", "MIDRA_NEED_GIB", "Midra's encrypted root", "SUNSHINE_DRY_RUN"):
            self.assertLess(installer.index(needle), part, needle)
        # the dry run exits before any disk change, the hook replaces the Arch-only finishing steps
        self.assertLess(installer.index('"${SUNSHINE_DRY_RUN:-0}" = 1'), installer.index("wipefs -af"))
        self.assertIn('/usr/local/bin/sunshine-midra-install "$MNT"', installer)
        self.assertIn('initramfs-*.img', installer)


if __name__ == "__main__":
    unittest.main()
