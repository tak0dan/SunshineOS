"""research/550 #5: a Broadcom chip that needs the wl driver is recognised on the live medium from the sunshine-hwdetect list, and the person is told what to do."""
import os, pathlib, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "profile/airootfs/usr/local/bin/sunshine-live-wifi"
PROFILES = ('[[profile]]\nid = "wifi-broadcom-sta"\nwhen = { physical = true, pci = { class = "02", vendor = ["14e4"], ids = ["4311", "432b", "43a0"] } }\n')


class LiveWifi(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d = pathlib.Path(t.name)
        (self.d / "bin").mkdir()
        (self.d / "profiles.toml").write_text(PROFILES)
        (self.d / "modules/7.0.0-arch1").mkdir(parents=True)
        self.calls = self.d / "calls"; self.calls.touch()
        (self.d / "bin/modprobe").write_text(f'#!/bin/sh\necho "modprobe $*" >> {self.calls}\n'); (self.d / "bin/modprobe").chmod(0o755)

    def card(self, vendor, device, cls="0x028000"):
        p = self.d / f"sys/bus/pci/devices/0000:03:00.{len(list((self.d / 'sys/bus/pci/devices').glob('*'))) if (self.d / 'sys/bus/pci/devices').exists() else 0}"
        p.mkdir(parents=True)
        for n, v in (("vendor", vendor), ("device", device), ("class", cls)):
            (p / n).write_text(v + "\n")

    def run_tool(self):
        env = {"PATH": f"{self.d / 'bin'}:/usr/bin:/bin", "SUNSHINE_SYS": str(self.d / "sys"), "SUNSHINE_PROFILES": str(self.d / "profiles.toml"),
               "SUNSHINE_MODULES": str(self.d / "modules"), "SUNSHINE_RUN": str(self.d / "run")}
        return subprocess.run(["bash", str(TOOL)], env=env, capture_output=True, text=True, timeout=30)

    def note(self):
        f = self.d / "run/wifi-note"
        return f.read_text() if f.exists() else ""

    def test_other_hardware_is_left_alone(self):
        self.card("0x8086", "0x2723")
        r = self.run_tool()
        self.assertEqual((r.returncode, self.note(), self.calls.read_text()), (0, "", ""))

    def test_a_broadcom_chip_the_open_drivers_run_is_left_alone(self):
        self.card("0x14e4", "0x4313")      # not in the list
        self.run_tool()
        self.assertEqual(self.note(), "")

    def test_a_wl_chip_without_a_module_gets_a_note_with_the_way_out(self):
        self.card("0x14e4", "0x432b")
        r = self.run_tool()
        self.assertEqual(r.returncode, 0)
        self.assertIn("432b", self.note())
        self.assertIn("cable or USB tethering", self.note())
        self.assertIn("broadcom-wl-dkms", self.note())
        self.assertEqual(self.calls.read_text(), "")

    def test_a_prebuilt_wl_module_is_loaded_after_the_open_drivers_leave(self):
        self.card("0x14e4", "0x43a0")
        (self.d / "modules/7.0.0-arch1/wl.ko.zst").write_text("")
        self.run_tool()
        lines = self.calls.read_text().splitlines()
        self.assertEqual(lines[0].split()[:2], ["modprobe", "-r"])
        self.assertEqual(lines[-1], "modprobe wl")
        self.assertIn("wl", self.note())


class Shipped(unittest.TestCase):
    def test_the_service_is_live_only_and_enabled_and_the_tool_is_listed_executable(self):
        unit = (ROOT / "profile/airootfs/etc/systemd/system/sunshine-live-wifi.service").read_text()
        self.assertIn("ConditionPathExists=/run/archiso", unit)
        self.assertTrue((ROOT / "profile/airootfs/etc/systemd/system/multi-user.target.wants/sunshine-live-wifi.service").is_symlink())
        self.assertIn('"/usr/local/bin/sunshine-live-wifi"]="0:0:755"', (ROOT / "profile/profiledef.sh").read_text())


if __name__ == "__main__":
    unittest.main()
