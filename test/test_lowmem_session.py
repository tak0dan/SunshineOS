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
        self.stub("Hyprland", f"echo hyprland >> {self.d}/ran; echo \"lowspec=${{SUNSHINE_LOWSPEC:-no}}\" >> {self.d}/env; exit ${{HYPR_RC:-0}}")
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

    def lowspec(self):
        return (self.d / "env").read_text().split()[-1]

    def test_three_gib_runs_hyprland_in_lowspec_mode(self):
        self.run_session(2_950_000)
        self.assertEqual(self.lowspec(), "lowspec=1")

    def test_four_gib_runs_the_full_desktop(self):
        self.run_session(3_900_000)
        self.assertEqual(self.lowspec(), "lowspec=no")

    def test_the_full_effects_file_turns_lowspec_off(self):
        (self.d / ".config/sunshine").mkdir(parents=True)
        (self.d / ".config/sunshine/full-effects").touch()
        self.run_session(2_950_000)
        self.assertEqual(self.lowspec(), "lowspec=no")

    def test_the_lowspec_dots_files_exist_and_are_gated(self):
        base = ROOT / "hyprland/root/etc/skel/.config/hypr/custom"
        for name in ("env.lua", "general.lua"):
            self.assertIn('os.getenv("SUNSHINE_LOWSPEC") == "1"', (base / name).read_text())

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


GPU = ROOT / "hyprland/root/usr/local/bin/sunshine-gpu-order"


class HybridGraphics(unittest.TestCase):
    def machine(self, cards):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        d = pathlib.Path(t.name)
        for i, (slot, vendor) in enumerate(cards):
            dev = d / f"sys/devices/pci0000:00/{slot}"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text(vendor + "\n")
            (d / f"sys/class/drm/card{i}").mkdir(parents=True)
            (d / f"sys/class/drm/card{i}/device").symlink_to(dev)
            (d / f"sys/class/drm/card{i}-eDP-1").mkdir()
        r = subprocess.run(["bash", str(GPU)], env={"PATH": "/usr/bin:/bin", "SUNSHINE_SYS": str(d / "sys"), "SUNSHINE_DRI": "/dev/dri/by-path"},
                           capture_output=True, text=True, timeout=30)
        return r.stdout.strip()

    def test_the_integrated_card_comes_first_whatever_the_card_numbers(self):
        self.assertEqual(self.machine([("0000:01:00.0", "0x10de"), ("0000:00:02.0", "0x8086")]),
                         "/dev/dri/by-path/pci-0000:00:02.0-card:/dev/dri/by-path/pci-0000:01:00.0-card")

    def test_amd_plus_nvidia(self):
        self.assertTrue(self.machine([("0000:05:00.0", "0x1002"), ("0000:01:00.0", "0x10de")]).startswith("/dev/dri/by-path/pci-0000:05:00.0-card:"))

    def test_one_kind_of_card_prints_nothing(self):
        self.assertEqual(self.machine([("0000:01:00.0", "0x10de")]), "")
        self.assertEqual(self.machine([("0000:00:02.0", "0x8086"), ("0000:03:00.0", "0x1002")]), "")

    def test_the_session_exports_it_unless_the_user_set_one(self):
        text = SESSION.read_text()
        self.assertIn("export AQ_DRM_DEVICES=$order", text)
        self.assertIn('[ -z "${AQ_DRM_DEVICES:-}"', text)


@unittest.skipUnless(__import__("shutil").which("lua"), "lua missing")
class LowspecLua(unittest.TestCase):
    """custom/env.lua wraps hl.exec_cmd: heavy autostart apps are dropped only in low-spec mode."""
    ENV = ROOT / "hyprland/root/etc/skel/.config/hypr/custom/env.lua"

    def run_lua(self, lowspec):
        prog = ('hl = { exec_cmd = function(c, o) print("RUN " .. c) end }\n'
                f'dofile("{self.ENV}")\n'
                'hl.exec_cmd("/usr/local/bin/sunshine-shell-watch ii")\nhl.exec_cmd("Telegram", { workspace = "7 silent" })\n'
                'hl.exec_cmd("foot -e btop", { workspace = "3 silent" })\nhl.exec_cmd("firefox", { workspace = "2 silent" })\n'
                'hl.exec_cmd("sleep 6; /usr/local/bin/sunshine-welcome --autostart", { workspace = 1 })\n')
        env = {"PATH": "/usr/bin:/bin"}
        if lowspec:
            env["SUNSHINE_LOWSPEC"] = "1"
        return subprocess.run(["lua", "-e", prog], env=env, capture_output=True, text=True, timeout=10).stdout.splitlines()

    def test_lowspec_keeps_the_shell_and_welcome_only(self):
        self.assertEqual(self.run_lua(True), ["RUN /usr/local/bin/sunshine-shell-watch ii",
                                              "RUN sleep 6; /usr/local/bin/sunshine-welcome --autostart"])

    def test_normal_mode_starts_everything(self):
        self.assertEqual(len(self.run_lua(False)), 5)
