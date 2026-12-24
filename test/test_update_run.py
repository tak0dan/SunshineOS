"""sunshine-update-run: the pre-update checks (news and NVIDIA pair) behave as before, with stubbed curl and pacman."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "overlay/system/usr/local/bin/sunshine-update-run")


def functions():
    text = Path(SCRIPT).read_text()
    start = text.index("arch_news() {")
    end = text.index("arch_news\nsay \"Checking for updates\"")
    return text[start:end]


FEED = """<rss><channel><title>Arch Linux: Recent news updates</title>
<item><title>%s</title><pubDate>%s</pubDate><description>%s</description></item></channel></rss>"""


class Checks(unittest.TestCase):
    def run_bash(self, body, feed="", installed="", stdin=""):
        with tempfile.TemporaryDirectory() as d:
            bindir = os.path.join(d, "bin"); os.mkdir(bindir)
            Path(d, "feed").write_text(feed)
            Path(d, "installed").write_text(installed)
            stubs = {
                "curl": f'#!/bin/sh\n[ -s {d}/feed ] && cat {d}/feed || exit 22\n',
                "pacman": f'#!/bin/sh\ncase "$1" in -Qq) if [ -n "$2" ]; then grep -qx "$2" {d}/installed; else cat {d}/installed; fi;; *) exit 1;; esac\n',
            }
            for name, code in stubs.items():
                path = os.path.join(bindir, name); Path(path).write_text(code); os.chmod(path, 0o755)
            script = ('say() { echo "SAY $*"; }; bad() { echo "BAD $*"; }; finish() { echo "FINISH $1"; exit "$1"; }\n'
                      'Y=; B=; N=\n' + functions() + body)
            r = subprocess.run(["bash", "-c", script], input=stdin, capture_output=True, text=True,
                               env={"PATH": bindir + ":/usr/bin:/bin"})
            return r

    def test_headlines_listed(self):
        feed = FEED % ("Qt update", "Mon, 01 Jan 2024 00:00:00 +0000", "nothing special")
        r = self.run_bash("arch_news\n", feed=feed)
        self.assertIn("Latest Arch Linux news", r.stdout)
        self.assertIn("Qt update", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_offline_feed_is_not_fatal(self):
        r = self.run_bash("arch_news; echo DONE\n", feed="")
        self.assertIn("DONE", r.stdout)

    def test_recent_manual_intervention_asks_and_stops_on_no(self):
        import email.utils, datetime
        now = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
        feed = FEED % ("glibc: manual intervention required", now, "do it before upgrading")
        r = self.run_bash("arch_news; echo CONTINUED\n", feed=feed, stdin="n\n")
        self.assertIn("may need your action", r.stdout)
        self.assertIn("FINISH 0", r.stdout)
        self.assertNotIn("CONTINUED", r.stdout)

    def test_recent_manual_intervention_continues_on_yes(self):
        import email.utils, datetime
        now = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
        feed = FEED % ("glibc: manual intervention required", now, "x")
        r = self.run_bash("arch_news; echo CONTINUED\n", feed=feed, stdin="y\n")
        self.assertIn("CONTINUED", r.stdout)

    def test_old_intervention_news_is_ignored(self):
        feed = FEED % ("old: manual intervention required", "Mon, 01 Jan 2024 00:00:00 +0000", "x")
        r = self.run_bash("arch_news; echo CONTINUED\n", feed=feed)
        self.assertIn("CONTINUED", r.stdout)
        self.assertNotIn("may need your action", r.stdout)

    def test_nvidia_kernel_without_driver_blocks(self):
        r = self.run_bash('nvidia_pair_check "linux\nfoo"; echo PASSED\n', installed="linux\nnvidia-open\n")
        self.assertIn("BAD The update has a new linux but not yet a matching nvidia-open", r.stdout)
        self.assertIn("FINISH 1", r.stdout)
        self.assertNotIn("PASSED", r.stdout)

    def test_nvidia_pair_together_passes(self):
        r = self.run_bash('nvidia_pair_check "linux\nnvidia-open"; echo PASSED\n', installed="linux\nnvidia-open\n")
        self.assertIn("PASSED", r.stdout)

    def test_no_nvidia_installed_skips(self):
        r = self.run_bash('nvidia_pair_check "linux"; echo PASSED\n', installed="linux\n")
        self.assertIn("PASSED", r.stdout)

    def test_script_runs_one_doctor_pass_and_fetches_news_once(self):
        text = Path(SCRIPT).read_text()
        self.assertEqual(len(re.findall(r"archlinux\.org/feeds/news/", text)), 1)
        self.assertEqual(text.count("sunshine-doctor --fix"), 1)          # one repairing pass ...
        self.assertEqual(text.count("sunshine-doctor --before-update"), 1)   # ... and one quick look before the update

    def test_aur_updates_do_not_accept_builds_without_review(self):
        text = Path(SCRIPT).read_text()
        aur = text[text.index('aurh=$(command -v paru'):text.index('\nsay "Tidying up"')]
        self.assertIn('--review', aur)
        self.assertNotIn('--noconfirm', aur)
        self.assertIn('AUR', aur)


class UpdateFinished(unittest.TestCase):
    """B4 of research/240: the update's own doctor --fix installed a package after the last full upgrade; the doctor then said 'partially upgraded'."""
    def test_marker_line_makes_both_partial_upgrade_checks_quiet(self):
        text = Path(SCRIPT).read_text()
        m = re.search(r"^mark_update_finished\(\) \{.*?^\}\n", text, re.S | re.M)
        self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as d:
            log = Path(d, "pacman.log")
            log.write_text("[t] [PACMAN] starting full system upgrade\n[t] [PACMAN] synchronizing package lists\n[t] [ALPM] upgraded a (1 -> 2)\n")
            bindir = Path(d, "bin"); bindir.mkdir()
            (bindir / "pacman").write_text("#!/bin/sh\nexit 0\n"); (bindir / "pacman").chmod(0o755)
            subprocess.run(["bash", "-c", m.group(0) + "\nmark_update_finished"], env={"PATH": f"{bindir}:/usr/bin:/bin", "SUNSHINE_PACMAN_LOG": str(log)}, check=True)
            lines = log.read_text().splitlines()
            self.assertIn("[SUNSHINE] update finished", lines[-1])
            doctor = (Path(ROOT) / "profile/airootfs/usr/local/bin/sunshine-doctor").read_text()
            awk = re.search(r"awk '(/synchronizing.*?)' /var/log/pacman.log", doctor).group(1)
            r = subprocess.run(["awk", awk, str(log)])
            self.assertEqual(r.returncode, 1)          # exit !bad: no partial upgrade


class RestorePoints(unittest.TestCase):
    """B6 of research/210: the first update left 49 restore points although 20 are kept; the doctor then complained."""
    def run_fn(self, fstype, conf_exists):
        text = Path(SCRIPT).read_text()
        m = re.search(r"^trim_restore_points\(\) \{.*?^\}\n", text, re.S | re.M)
        self.assertIsNotNone(m, "sunshine-update-run has no trim_restore_points")
        with tempfile.TemporaryDirectory() as d:
            bindir = Path(d, "bin"); bindir.mkdir()
            (bindir / "findmnt").write_text(f"#!/bin/sh\necho {fstype}\n")
            (bindir / "snapper").write_text(f'#!/bin/sh\necho "$@" >> {d}/calls\n')
            for f in bindir.iterdir():
                f.chmod(0o755)
            conf = Path(d, "root"); conf.touch() if conf_exists else None
            r = subprocess.run(["bash", "-c", 'ok() { echo "OK $*"; }\n' + m.group(0) + "\ntrim_restore_points"],
                               env={"PATH": f"{bindir}:/usr/bin:/bin", "SUNSHINE_SNAPPER_CONF": str(conf)}, capture_output=True, text=True)
            calls = Path(d, "calls").read_text().splitlines() if Path(d, "calls").exists() else []
        return r, calls

    def test_btrfs_with_snapper_is_cleaned_to_the_configured_limit(self):
        r, calls = self.run_fn("btrfs", True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, ["-c root cleanup number"])

    def test_other_systems_are_left_alone(self):
        for fstype, conf in (("ext4", True), ("btrfs", False)):
            r, calls = self.run_fn(fstype, conf)
            self.assertEqual((r.returncode, calls), (0, []))


if __name__ == "__main__":
    unittest.main()


class OneRestorePoint(unittest.TestCase):
    def test_the_run_marks_its_session_for_the_snapshot_hook(self):
        text = Path(SCRIPT).read_text()
        self.assertIn("export SUNSHINE_ONE_RESTORE_POINT=1", text)
        self.assertIn("rm -f /run/sunshine/restore-point-session", text)


class FinishedBeforeHealth(unittest.TestCase):
    def test_the_marker_is_written_before_the_health_check_runs(self):
        text = Path(SCRIPT).read_text()
        a = text.index('say "Health check"')
        self.assertIn("mark_update_finished", text[a - 300:a])


class HeaderOnce(unittest.TestCase):
    def test_the_header_is_not_printed_again_after_the_inhibit_restart(self):
        import pathlib
        text = (pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-update-run").read_text()
        i = text.index('say "Sunshine OS update"')
        self.assertIn('[ -n "${SUN_INHIBITED:-}" ] || {', text[i - 200:i])


class MdMonitor(unittest.TestCase):
    def test_the_array_monitor_has_an_alert_command(self):
        import pathlib
        p = pathlib.Path(__file__).resolve().parent.parent / "overlay/system/etc/systemd/system/mdmonitor.service.d/sunshine.conf"
        text = p.read_text()
        self.assertIn("--program=", text)
        self.assertRegex(text, r"(?m)^ExecStart=$")
