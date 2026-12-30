"""Installed systems start with a default-deny firewall and AppArmor on (competition row "Firewall and MAC on by default")."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

INSTALL = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
UNIT = (ROOT / "overlay/system/usr/lib/systemd/system/sunshine-firewall-firstboot.service").read_text()
MIGRATION = ROOT / "overlay/system/usr/share/sunshine/migrations/0004-firewall-on.sh"
PACKAGES = (ROOT / "profile/packages.x86_64").read_text().split()


class Defaults(unittest.TestCase):
    def test_packages_are_in_the_image(self):
        self.assertIn("ufw", PACKAGES)
        # apparmor is a Polaris-only package: deferred to first update since "Defer optional packages", listed in the payload catalogue, not on the live image
        payload = (ROOT / "profile/airootfs/usr/share/sunshine/offline-payload.txt").read_text().split("\n")
        self.assertTrue(any(l.split()[:1] == ["apparmor"] for l in payload))

    def test_installer_enables_both_units(self):
        enable = next(l for l in INSTALL.splitlines() if "--optional" in l)
        self.assertIn("apparmor.service", enable)
        self.assertIn("sunshine-firewall-firstboot.service", enable)

    def test_kernel_loads_apparmor(self):   # without lsm= the stock Arch kernel ignores AppArmor
        line = next(l for l in INSTALL.splitlines() if "s/^GRUB_CMDLINE_LINUX_DEFAULT=" in l)
        self.assertIn("lsm=landlock,lockdown,yama,integrity,apparmor,bpf", line)

    def test_unit_runs_once_on_installed_systems_only(self):
        self.assertIn("ConditionPathExists=!/run/archiso", UNIT)
        self.assertIn("ConditionPathExists=!/var/lib/sunshine/firewall-firstboot-done", UNIT)
        self.assertIn("ExecStart=/usr/share/sunshine/migrations/0004-firewall-on.sh", UNIT)
        self.assertTrue(MIGRATION.is_file())

    def test_unit_is_ignored_as_generated(self):
        self.assertIn("/usr/lib/systemd/system/sunshine-firewall-firstboot.service", (ROOT / "profile/airootfs/.gitignore").read_text())


class Migration(StubCase):
    def run_it(self, enable_ok=True):
        self.stub("ufw", 'case "$1" in status) echo "Status: inactive";; --force) [ "$2" != enable ] || ' + ("exit 0" if enable_ok else "exit 1") + ';; esac')
        self.stub("systemctl")
        return self.bash(str(MIGRATION), SUNSHINE_ROOT=str(self.d / "root"))

    def test_default_deny_then_enable(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = self.calls()
        self.assertIn("ufw default deny incoming", calls)
        self.assertIn("ufw --force enable", calls)
        self.assertIn("systemctl enable ufw.service", calls)

    def test_user_rules_are_kept(self):
        self.write("root/etc/ufw/user.rules", "### tuple ### allow tcp 22\n")
        self.assertEqual(self.run_it().returncode, 0)
        self.assertNotIn("ufw --force enable", self.calls())

    def test_failure_is_reported_so_the_next_boot_retries(self):
        self.assertEqual(self.run_it(enable_ok=False).returncode, 1)


if __name__ == "__main__":
    unittest.main()
