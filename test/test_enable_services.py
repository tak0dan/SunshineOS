"""sunshine-enable-services: units are enabled one by one in a fake root; the one that failed is named."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

TOOL = ROOT / "profile/airootfs/usr/local/bin/sunshine-enable-services"
ARGS = ("--required", "net.service", "dm.service", "--optional", "bt.service", "cups.socket")


class Enable(StubCase):
    def run_tool(self, *units, broken=""):
        self.stub("systemctl", f'[ "${{@: -1}}" != "{broken}" ] || {{ echo "Failed to enable: boom" >&2; exit 1; }}')
        for unit in units:
            self.write(f"root/usr/lib/systemd/system/{unit}")
        return self.bash(str(TOOL), "--root", str(self.d / "root"), *ARGS)

    def enabled(self):
        return [c.split()[-1] for c in self.calls() if c.startswith("systemctl")]

    def test_all_present(self):
        units = ("net.service", "dm.service", "bt.service", "cups.socket")
        for _ in range(2):   # idempotent
            r = self.run_tool(*units)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.enabled(), list(units) * 2)
        self.assertIn(f"systemctl --root={self.d}/root enable net.service", self.calls())

    def test_missing_optional_is_a_warning(self):
        r = self.run_tool("net.service", "dm.service", "cups.socket")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bt.service", r.stderr)
        self.assertEqual(self.enabled(), ["net.service", "dm.service", "cups.socket"])

    def test_missing_required_fails_after_the_others(self):
        r = self.run_tool("dm.service", "bt.service", "cups.socket")
        self.assertEqual(r.returncode, 1)
        self.assertIn("net.service", r.stderr)
        self.assertEqual(self.enabled(), ["dm.service", "bt.service", "cups.socket"])

    def test_a_failed_enable_shows_why(self):
        r = self.run_tool("net.service", "dm.service", "bt.service", "cups.socket", broken="dm.service")
        self.assertEqual(r.returncode, 1)
        self.assertIn("boom", r.stderr)
        self.assertIn("cups.socket", self.enabled())


class Installer(unittest.TestCase):
    def test_the_installer_uses_it_with_login_and_network_required(self):
        text = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        self.assertNotRegex(text, r"systemctl enable ")
        call = text[text.index("/usr/local/bin/sunshine-enable-services"):].split("--optional")[0]
        self.assertIn("--required NetworkManager.service sddm.service", call)


if __name__ == "__main__":
    unittest.main()
