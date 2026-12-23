"""One update notification: pending updates + Arch news that concern installed packages + orphans + .pacnew files + restart flag."""
import datetime
import email.utils
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from stubs import stub  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "overlay/system/usr/local/lib/sunshine"
NOTIFIER = REPO / "profile/airootfs/usr/local/bin/sunshine-update-notifier"


def item(title, days_ago, body="", slug="x"):
    when = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_ago))
    return (f"<item><title>{title}</title><link>https://archlinux.org/news/{slug}/</link>"
            f"<pubDate>{when}</pubDate><description>{body}</description></item>")


class Notices(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = pathlib.Path(self.tmp.name)
        stub(self.d, "pacman", 'case "$*" in "-Qq") printf "linux\\nnvidia\\nfirefox\\nbase\\n";; "-Qdtq") printf "old-lib\\nold-tool\\n";; *) exit 1;; esac')
        stub(self.d, "checkupdates", "printf 'a 1 2\\nb 1 2\\nc 1 2\\n'")
        self.feed = self.d / "feed.xml"
        self.env = {"PATH": f"{self.d}/bin:/usr/bin:/bin", "HOME": str(self.d), "XDG_CACHE_HOME": str(self.d / "cache"),
                    "XDG_CONFIG_HOME": str(self.d / "conf"), "XDG_STATE_HOME": str(self.d / "state"), "SUNSHINE_ROOT": str(self.d),
                    "SUNSHINE_ARCH_NEWS_URL": self.feed.as_uri(), "SUNSHINE_NEWS_URL": "file:///nonexistent", "SUNSHINE_NEWS_FILE": "/nonexistent",
                    "SUNSHINE_I18N": str(REPO / "overlay/system/usr/share/sunshine/i18n"), "LC_ALL": "C", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}

    def write_feed(self, *items):
        self.feed.write_text("<rss><channel>" + "".join(items) + "</channel></rss>")

    def summary(self, *args, **env):
        r = subprocess.run([sys.executable, "-I", str(LIB / "sunshine_notices.py"), "--json", *args], capture_output=True, text=True,
                           env={**self.env, **env}, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_only_news_about_installed_packages(self):
        self.write_feed(item("Nvidia 600 driver needs manual intervention", 2, "Requires action before upgrading nvidia", "a"),
                        item("Plasma 7 in testing", 1, "KDE plasma and kwin", "b"),
                        item("Old news about firefox", 40, "firefox", "c"))
        s = self.summary()
        self.assertEqual([n["title"] for n in s["news"]], ["Nvidia 600 driver needs manual intervention"])
        self.assertTrue(s["news"][0]["action"])
        self.assertEqual(s["news"][0]["packages"], ["nvidia"])

    def test_package_names_match_whole_words_only(self):
        self.write_feed(item("The linux-lts kernel moves", 1, "only linux-lts", "a"), item("Linuxfest", 1, "", "b"))
        self.assertEqual(self.summary()["news"], [])

    def test_orphans_pacnew_reboot_and_updates_are_counted(self):
        (self.d / "etc/ssh").mkdir(parents=True)
        (self.d / "etc/ssh/sshd_config.pacnew").write_text("x")
        (self.d / "etc/foo.pacsave").write_text("x")
        (self.d / "var/lib/sunshine").mkdir(parents=True)
        (self.d / "var/lib/sunshine/reboot-recommended").write_text("linux\nnvidia\n")
        self.write_feed()
        s = self.summary()
        self.assertEqual((s["updates"], s["orphans"], s["pacnew"], s["reboot"]), (3, 2, 1, ["linux", "nvidia"]))

    def test_a_restart_flag_from_before_the_last_boot_is_gone(self):
        (self.d / "var/lib/sunshine").mkdir(parents=True)
        mark = self.d / "var/lib/sunshine/reboot-recommended"
        mark.write_text("linux\n")
        (self.d / "proc").mkdir()
        (self.d / "proc/stat").write_text("cpu 1\nbtime %d\n" % (mark.stat().st_mtime + 60))   # booted a minute after the update
        self.write_feed()
        self.assertEqual(self.summary()["reboot"], [])
        (self.d / "proc/stat").write_text("cpu 1\nbtime %d\n" % (mark.stat().st_mtime - 60))   # booted before it
        self.assertEqual(self.summary()["reboot"], ["linux"])

    def test_news_are_told_once(self):
        self.write_feed(item("firefox needs manual intervention", 1, "", "a"))
        self.assertEqual(len(self.summary()["news"]), 1)
        self.summary("--mark-told")
        self.assertEqual(self.summary()["news"], [])
        self.assertEqual(len(self.summary("--all")["news"]), 1)

    def test_the_feed_is_remembered_for_six_hours_and_survives_an_offline_start(self):
        self.write_feed(item("firefox needs manual intervention", 1, "", "a"))
        self.summary()
        self.feed.unlink()                       # offline now: the remembered copy answers
        self.assertEqual(len(self.summary("--all")["news"]), 1)

    def test_message_puts_everything_in_one_notification(self):
        (self.d / "var/lib/sunshine").mkdir(parents=True)
        (self.d / "var/lib/sunshine/reboot-recommended").write_text("linux\n")
        self.write_feed(item("firefox needs manual intervention", 1, "", "a"))
        r = subprocess.run([sys.executable, "-I", str(LIB / "sunshine_notices.py"), "--message"], capture_output=True, text=True, env=self.env, timeout=30)
        title, _, body = r.stdout.partition("\n")
        self.assertEqual(title, "Updates are waiting")
        for want in ("3 package updates", "firefox needs manual intervention", "2 orphaned packages", "restart is recommended"):
            self.assertIn(want, body)

    def test_nothing_to_say_prints_nothing(self):
        stub(self.d, "checkupdates", "exit 2")
        stub(self.d, "pacman", 'case "$*" in "-Qq") echo base;; *) exit 1;; esac')
        self.write_feed()
        r = subprocess.run([sys.executable, "-I", str(LIB / "sunshine_notices.py"), "--message"], capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_waits_while_pacman_runs_or_the_battery_is_low(self):
        (self.d / "var/lib/pacman").mkdir(parents=True)
        (self.d / "var/lib/pacman/db.lck").write_text("")
        self.write_feed()
        self.assertTrue(self.summary()["busy"])
        (self.d / "var/lib/pacman/db.lck").unlink()
        bat = self.d / "sys/class/power_supply/BAT0"
        bat.mkdir(parents=True)
        (bat / "status").write_text("Discharging\n")
        (bat / "capacity").write_text("9\n")
        self.assertTrue(self.summary()["low_battery"])
        (bat / "capacity").write_text("80\n")
        self.assertFalse(self.summary()["low_battery"])


class Notifier(unittest.TestCase):
    def test_the_notifier_uses_the_shared_message_and_offers_the_news(self):
        text = NOTIFIER.read_text()
        self.assertIn("sunshine_notices.py", text)
        self.assertIn("exec sunshine-welcome --news", text)
        self.assertIn("exec sunshine-update-gui", text)


if __name__ == "__main__":
    unittest.main()
