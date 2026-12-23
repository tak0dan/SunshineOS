"""research/360 B3: a 2 GiB computer starts Plasma, not a Hyprland without a shell; more memory (or the force file) keeps Hyprland."""
import os, pathlib, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SESSION = ROOT / "hyprland/root/usr/local/bin/sunshine-hyprland-session"
NOTICE = ROOT / "overlay/system/usr/local/bin/sunshine-session-notice"


class LowMemory(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = pathlib.Path(t.name)
        self.stub("Hyprland", f"echo hyprland >> {self.d}/ran; exit ${{HYPR_RC:-0}}")
        self.stub("start-hyprland", "exec Hyprland")   # the host may ship the real watchdog
        self.stub("plasma", f"echo plasma >> {self.d}/ran")
        self.stub("notify-send", f'echo "$*" > {self.d}/notified')
        self.stub("systemd-detect-virt", "exit 1")

    def stub(self, name, body):
        (self.d / name).write_text(f"#!/bin/sh\n{body}\n")
        (self.d / name).chmod(0o755)

    def run_session(self, mem_kb, **extra):
        (self.d / "meminfo").write_text(f"MemTotal:       {mem_kb} kB\nMemFree: 1 kB\n")
        env = {"PATH": f"{self.d}:/usr/bin:/bin", "HOME": str(self.d), "SUNSHINE_MEMINFO": str(self.d / "meminfo"),
               "SUNSHINE_PLASMA_START": str(self.d / "plasma"), **extra}
        return subprocess.run(["bash", str(SESSION)], env=env, capture_output=True, text=True, timeout=30)

    def ran(self):
        f = self.d / "ran"
        return f.read_text().split() if f.exists() else []

    def marker(self):
        return (self.d / ".local/state/sunshine/hyprland-failed").read_text().strip()

    def test_two_gib_starts_plasma_and_says_why(self):
        self.run_session(1_950_000)
        self.assertEqual(self.ran(), ["plasma"])
        self.assertEqual(self.marker(), "lowmem")
        self.assertIn("only 1904 MB", (self.d / ".local/state/sunshine/session.log").read_text())

    def test_three_gib_keeps_hyprland(self):
        self.run_session(2_950_000)
        self.assertEqual(self.ran(), ["hyprland"])
        self.assertFalse((self.d / ".local/state/sunshine/hyprland-failed").exists())

    def test_the_force_file_keeps_hyprland_on_little_memory(self):
        (self.d / ".config/sunshine").mkdir(parents=True)
        (self.d / ".config/sunshine/force-hyprland").touch()
        self.run_session(1_950_000)
        self.assertEqual(self.ran(), ["hyprland"])

    def test_an_early_crash_still_falls_back_and_is_marked_as_a_crash(self):
        self.run_session(8_000_000, HYPR_RC="1")
        self.assertEqual(self.ran(), ["hyprland", "plasma"])
        self.assertEqual(self.marker(), "crash")

    def test_the_notice_names_the_memory_reason(self):
        self.run_session(1_950_000)
        env = {"PATH": f"{self.d}:/usr/bin:/bin", "HOME": str(self.d)}
        self.stub("sleep", "exit 0")
        subprocess.run(["bash", str(NOTICE)], env=env, timeout=30)
        text = (self.d / "notified").read_text()
        self.assertIn("little memory", text)
        self.assertFalse((self.d / ".local/state/sunshine/hyprland-failed").exists())


if __name__ == "__main__":
    unittest.main()
