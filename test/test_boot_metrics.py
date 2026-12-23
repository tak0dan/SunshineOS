"""Cold-boot time and memory are measured in the VM test runner (research/550 #8) and kept next to the other evidence."""
import json, pathlib, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "test"))
import boot_metrics, installed_boot_probe  # noqa: E402

ANALYZE = "Startup finished in 3.512s (firmware) + 2.1s (loader) + 1.804s (kernel) + 4.2s (initrd) + 21.067s (userspace) = 32.683s\ngraphical.target reached after 20.9s in userspace.\n"
ANALYZE_MIN = "Startup finished in 1.804s (kernel) + 1min 2.5s (userspace) = 1min 4.304s\n"


class Parse(unittest.TestCase):
    def test_seconds_from_systemd_analyze(self):
        self.assertEqual(boot_metrics.boot_seconds(ANALYZE), {"firmware": 3.512, "loader": 2.1, "kernel": 1.804, "initrd": 4.2, "userspace": 21.067, "total": 32.683})

    def test_minutes_are_converted(self):
        got = boot_metrics.boot_seconds(ANALYZE_MIN)
        self.assertEqual((got["userspace"], got["total"]), (62.5, 64.304))

    def test_no_output_gives_no_numbers(self):
        self.assertEqual(boot_metrics.boot_seconds("Bootup is not yet finished.\n"), {})

    def test_memory_from_meminfo(self):
        meminfo = "MemTotal:  1950000 kB\nMemFree: 100000 kB\nMemAvailable: 900000 kB\nSwapTotal: 400000 kB\nSwapFree: 22000 kB\n"
        self.assertEqual(boot_metrics.memory_mb(meminfo), {"total": 1904, "available": 878, "used": 1026, "swap_used": 369})

    def test_collect_combines_everything_a_run_reports(self):
        out = "\n".join(["--analyze", ANALYZE, "--meminfo", "MemTotal: 2048000 kB\nMemAvailable: 1024000 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB",
                          "--processes", "quickshell\nHyprland\nsddm"])
        got = boot_metrics.collect(out)
        self.assertEqual(got["boot"]["total"], 32.683)
        self.assertEqual(got["memory_mb"]["used"], 1000)
        self.assertTrue(got["shell_running"])

    def test_shell_missing_is_reported_when_hyprland_runs_without_quickshell(self):
        got = boot_metrics.collect("--analyze\n\n--meminfo\nMemTotal: 1 kB\nMemAvailable: 1 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n--processes\nHyprland\n")
        self.assertIs(got["shell_running"], False)

    def test_session_not_hyprland_has_no_shell_verdict(self):
        got = boot_metrics.collect("--analyze\n\n--meminfo\nMemTotal: 1 kB\nMemAvailable: 1 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n--processes\nplasmashell\n")
        self.assertIsNone(got["shell_running"])

    def test_the_command_only_reads(self):
        for word in ("rm ", "pacman", "systemctl start", "sudo"):
            self.assertNotIn(word, boot_metrics.COMMAND)

    def test_the_command_prints_what_collect_expects(self):
        r = subprocess.run(["bash", "-c", boot_metrics.COMMAND], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0)
        got = boot_metrics.collect(r.stdout)
        self.assertGreater(got["memory_mb"]["total"], 0)


class Recorded(unittest.TestCase):
    def test_probe_saves_the_numbers_beside_the_evidence(self):
        calls = []
        def qvm(args, env, timeout=0):
            calls.append(args)
            out = ""
            if args[0] == "ssh" and "systemd-analyze" in args[1]:
                out = "--analyze\n" + ANALYZE + "--meminfo\nMemTotal: 2048000 kB\nMemAvailable: 1024000 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n--processes\nquickshell\nHyprland\n"
            return subprocess.CompletedProcess(args, 0, out, "")
        case = {"sun": "sol", "moons": "none", "encryption": "off", "firmware": "uefi", "id": "t"}
        with tempfile.TemporaryDirectory() as d:
            ok = installed_boot_probe.probe({}, case, "pw", "lk", pathlib.Path(d), qvm=qvm, sleep=lambda s: None)
            self.assertTrue(ok)
            saved = json.loads((pathlib.Path(d) / "installed-metrics.json").read_text())
        self.assertEqual(saved["boot"]["userspace"], 21.067)
        self.assertTrue(saved["shell_running"])


if __name__ == "__main__":
    unittest.main()
