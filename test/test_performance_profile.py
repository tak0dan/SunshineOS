"""sunshine-performance and its migrations, run against a temporary root with stubbed system commands."""
import os, pathlib, subprocess, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
BIN = REPO / "overlay/system/usr/local/bin"
MIGRATIONS = REPO / "overlay/system/usr/share/sunshine/migrations"
SHIPPED_ZRAM = (REPO / "profile/airootfs/etc/systemd/zram-generator.conf").read_text()
OLD_ZRAM = "[zram0]\nzram-size = min(ram / 2, 8192)\ncompression-algorithm = zstd\n"


class Root(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "root"
        stubs = pathlib.Path(self.tmp.name) / "bin"
        stubs.mkdir(parents=True)
        self.calls = pathlib.Path(self.tmp.name) / "calls"
        for name in ("systemctl", "sysctl", "udevadm", "systemd-tmpfiles", "pacman", "modinfo", "systemd-detect-virt"):
            f = stubs / name
            f.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.calls}"\n' + ("exit 1\n" if name == "systemd-detect-virt" else "exit 0\n"))
            f.chmod(0o755)
        self.env = {**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}", "SUNSHINE_PERF_ROOT": str(self.root), "SUNSHINE_ROOT": str(self.root)}

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, script, *args):
        r = subprocess.run(["bash", str(script), *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def file(self, name, text=None):
        p = self.root / name
        if text is not None:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        return p


class Scx(Root):
    """sched_ext schedulers: only on a kernel that has sched_ext, only a scheduler the installed scx package ships, off unless asked."""
    CONF = "etc/default/scx"

    def setUp(self):
        super().setUp()
        self.sys = pathlib.Path(self.tmp.name) / "sys"
        self.bin = pathlib.Path(self.tmp.name) / "usrbin"
        self.bin.mkdir()
        for n in ("scx_lavd", "scx_rusty", "scx_bpfland", "scx_loader"):
            (self.bin / n).write_text("")
        self.env.update(SUNSHINE_PERF_SYS=str(self.sys), SUNSHINE_PERF_BIN=str(self.bin))

    def kernel(self, on=True, running=None):
        d = self.sys / "kernel/sched_ext"
        if on:
            d.mkdir(parents=True, exist_ok=True)
            (d / "state").write_text("enabled\n" if running else "disabled\n")
            if running:
                (d / "root").mkdir(exist_ok=True)
                (d / "root/ops").write_text(running + "\n")

    def scx(self, *args):
        return subprocess.run(["bash", str(BIN / "sunshine-performance"), "scx", *args], env=self.env, capture_output=True, text=True)

    def conf_text(self):
        p = self.file(self.CONF)
        return p.read_text() if p.exists() else ""

    def calls_text(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def test_list_names_the_schedulers_of_the_package_not_its_helpers(self):
        self.kernel()
        r = self.scx("list")
        self.assertEqual((r.returncode, r.stdout.split()), (0, ["scx_bpfland", "scx_lavd", "scx_rusty"]), r.stderr)

    def test_a_kernel_without_sched_ext_is_refused_and_nothing_is_written(self):
        self.kernel(on=False)
        r = self.scx("set", "scx_lavd")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sched_ext", r.stdout + r.stderr)
        self.assertFalse(self.file(self.CONF).exists())
        self.assertNotIn("enable", self.calls_text())

    def test_set_writes_our_file_and_starts_the_service(self):
        self.kernel()
        r = self.scx("set", "scx_lavd")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.file(self.CONF).read_text(), "# SUNSHINE\nSCX_SCHEDULER=scx_lavd\n")
        self.assertIn("systemctl enable --now scx.service", self.calls_text())

    def test_without_the_package_nothing_is_written(self):
        self.kernel()
        (pathlib.Path(self.tmp.name) / "bin/pacman").write_text("#!/bin/sh\nexit 1\n")
        r = self.scx("set", "scx_lavd")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("scx-scheds", r.stdout + r.stderr)
        self.assertFalse(self.file(self.CONF).exists())

    def test_an_unknown_scheduler_is_refused(self):
        self.kernel()
        r = self.scx("set", "scx_loader")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(self.file(self.CONF).exists())

    def test_a_config_the_user_edited_is_left_alone(self):
        self.kernel()
        self.file(self.CONF, "SCX_SCHEDULER=scx_rusty\nSCX_FLAGS='-v'\n")
        stub = pathlib.Path(self.tmp.name) / "bin/pacman"
        stub.write_text('#!/bin/sh\ncase "$*" in "-Qii scx-scheds") echo "/etc/default/scx [modified]";; esac\nexit 0\n')
        r = self.scx("set", "scx_lavd")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.file(self.CONF).read_text(), "SCX_SCHEDULER=scx_rusty\nSCX_FLAGS='-v'\n")

    def test_off_stops_the_service_and_removes_only_our_lines(self):
        self.kernel()
        self.scx("set", "scx_lavd")
        r = self.scx("off")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("SUNSHINE", self.conf_text())
        self.assertIn("systemctl disable --now scx.service", self.calls_text())

    def test_the_profile_never_turns_a_scheduler_on_and_its_off_turns_ours_off(self):
        self.kernel()
        self.run_script(BIN / "sunshine-performance", "on")
        self.assertFalse(self.file(self.CONF).exists())
        self.assertNotIn("scx.service", self.calls_text())
        self.scx("set", "scx_lavd")
        self.run_script(BIN / "sunshine-performance", "off")
        self.assertNotIn("SUNSHINE", self.conf_text())

    def test_status_shows_the_running_scheduler_and_the_honest_note(self):
        self.kernel(running="lavd")
        r = self.scx("status")
        self.assertIn("lavd", r.stdout)
        self.assertIn("not measured", r.stdout)


class Zram(Root):
    ZRAM = "etc/systemd/zram-generator.conf"

    def on(self):
        self.run_script(BIN / "sunshine-performance", "on")
        return self.file(self.ZRAM).read_text()

    def test_the_shipped_default_is_replaced_and_off_restores_it(self):
        self.file(self.ZRAM, SHIPPED_ZRAM)
        self.assertTrue(self.on().startswith("# SUNSHINE\n"))
        self.run_script(BIN / "sunshine-performance", "off")
        self.assertEqual(self.file(self.ZRAM).read_text(), SHIPPED_ZRAM)

    def test_a_users_own_file_is_left_alone(self):
        self.file(self.ZRAM, "[zram0]\nzram-size = 123\n")
        self.assertEqual(self.on(), "[zram0]\nzram-size = 123\n")

    def test_migration_marks_only_the_unchanged_shipped_text(self):
        self.file(self.ZRAM, OLD_ZRAM)
        self.run_script(MIGRATIONS / "0011-zram-marker.sh")
        self.assertEqual(self.file(self.ZRAM).read_text(), SHIPPED_ZRAM)
        self.run_script(MIGRATIONS / "0011-zram-marker.sh")
        self.assertEqual(self.file(self.ZRAM).read_text(), SHIPPED_ZRAM)
        self.file(self.ZRAM, OLD_ZRAM + "swap-priority = 5\n")
        self.run_script(MIGRATIONS / "0011-zram-marker.sh")
        self.assertEqual(self.file(self.ZRAM).read_text(), OLD_ZRAM + "swap-priority = 5\n")


class FirstBoot(Root):
    def test_without_installing_it_configures_only_what_the_image_has(self):
        self.env["SUNSHINE_PERF_NO_INSTALL"] = "1"
        self.run_script(BIN / "sunshine-performance", "on")
        self.assertFalse([c for c in self.calls.read_text().splitlines() if c.startswith("pacman -S ")])
        self.assertTrue(self.file("etc/sysctl.d/99-sunshine-performance.conf").exists())

    def test_off_is_remembered_and_on_forgets_it(self):
        self.run_script(BIN / "sunshine-performance", "off")
        self.assertTrue(self.file("etc/sunshine/no-performance").exists())
        self.run_script(BIN / "sunshine-performance", "on")
        self.assertFalse(self.file("etc/sunshine/no-performance").exists())

    def test_the_unit_is_enabled_in_the_image_and_skips_the_live_system(self):
        unit = (REPO / "overlay/system/usr/lib/systemd/system/sunshine-performance-boot.service").read_text()
        self.assertIn("ConditionPathExists=!/run/archiso", unit)
        self.assertIn("ConditionPathExists=!/etc/sunshine/no-performance", unit)
        link = REPO / "overlay/system/etc/systemd/system/multi-user.target.wants/sunshine-performance-boot.service"
        self.assertEqual(os.readlink(link), "/usr/lib/systemd/system/sunshine-performance-boot.service")


class FileLimit(Root):
    CONF = "etc/security/limits.d/90-sunshine-gaming.conf"
    OURS = "* soft nofile 1048576\n* hard nofile 1048576\n"

    def test_no_tool_raises_the_soft_limit_any_more(self):
        for name in ("sunshine-gaming", "sunshine-performance"):
            text = (BIN / name).read_text()
            self.assertNotIn("nofile 1048576", text)
            self.assertNotIn("DefaultLimitNOFILE=1048576", text)

    def test_migration_removes_only_the_file_we_wrote(self):
        self.file(self.CONF, self.OURS)
        self.run_script(MIGRATIONS / "0012-gaming-file-limit.sh")
        self.assertFalse(self.file(self.CONF).exists())
        self.file(self.CONF, "* soft nofile 4096\n")
        self.run_script(MIGRATIONS / "0012-gaming-file-limit.sh")
        self.assertTrue(self.file(self.CONF).exists())


class UserSettings(Root):
    OOM = "etc/default/earlyoom"

    def pacman_says(self, state):
        stub = pathlib.Path(self.tmp.name) / "bin/pacman"
        stub.write_text(f'#!/bin/sh\n[ "$1" = -Qii ] && echo "Backup Files    : /etc/default/earlyoom [{state}]"\nexit 0\n')

    def on(self, state, text):
        self.pacman_says(state)
        self.file(self.OOM, text)
        self.run_script(BIN / "sunshine-performance", "on")
        return self.file(self.OOM).read_text()

    def test_the_packaged_earlyoom_file_is_replaced(self):
        self.assertTrue(self.on("unmodified", "EARLYOOM_ARGS=\"-r 3600\"\n").startswith("# SUNSHINE\n"))

    def test_a_changed_earlyoom_file_is_kept(self):
        self.assertEqual(self.on("modified", "EARLYOOM_ARGS=\"-m 10\"\n"), "EARLYOOM_ARGS=\"-m 10\"\n")

    def test_rerunning_sysctl_keeps_the_zram_swappiness(self):
        sys_dir = pathlib.Path(self.tmp.name) / "sys"
        self.env["SUNSHINE_PERF_SYS"] = str(sys_dir)
        conf = self.file("etc/sysctl.d/99-sunshine-performance.conf")
        self.run_script(BIN / "sunshine-performance", "on")
        self.assertIn("vm.swappiness = 100\n", conf.read_text())
        (sys_dir / "block/zram0").mkdir(parents=True)
        self.run_script(BIN / "sunshine-performance", "on")
        self.assertIn("vm.swappiness = 150\n", conf.read_text())


class Regdom(Root):
    """The Wi-Fi regulatory domain from the time zone: without it the world domain hides 5 GHz channels and limits power."""
    FILE = "etc/modprobe.d/sunshine-regdom.conf"

    def zone(self, name, country="ES"):
        zi = pathlib.Path(self.tmp.name) / "zoneinfo"
        (zi / name).parent.mkdir(parents=True, exist_ok=True)
        (zi / name).write_text("")
        (zi / "zone.tab").write_text(f"# comment\n{country}\t+4024-00341\t{name}\tMain part\nXX\t+0000+0000\tOther/Zone\n")
        link = pathlib.Path(self.tmp.name) / "localtime"
        link.symlink_to(zi / name)
        self.env.update(SUNSHINE_PERF_ZONEINFO=str(zi), SUNSHINE_PERF_LOCALTIME=str(link))

    def on(self):
        self.run_script(BIN / "sunshine-performance", "on")

    def test_the_country_of_the_time_zone_is_set(self):
        self.zone("Europe/Madrid")
        self.on()
        self.assertEqual(self.file(self.FILE).read_text(), "# Sunshine OS performance profile\noptions cfg80211 ieee80211_regdom=ES\n")

    def test_no_zone_or_a_zone_without_country_sets_nothing(self):
        self.zone("UTC", country="")
        self.on()
        self.assertFalse(self.file(self.FILE).exists())

    def test_a_domain_the_user_chose_is_kept(self):
        self.zone("Europe/Madrid")
        self.file("etc/conf.d/wireless-regdom", 'WIRELESS_REGDOM="DE"\n')
        self.on()
        self.assertFalse(self.file(self.FILE).exists())

    def test_off_removes_exactly_that_file(self):
        self.zone("Europe/Madrid")
        self.on()
        self.run_script(BIN / "sunshine-performance", "off")
        self.assertFalse(self.file(self.FILE).exists())


if __name__ == "__main__":
    unittest.main()
