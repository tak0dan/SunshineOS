"""What's new: the site's news.json (with a remembered and a shipped fallback), Arch news flags, unseen counting, sunshine-news."""
import datetime
import email.utils
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "overlay/system/usr/local/lib/sunshine"
BIN = REPO / "overlay/system/usr/local/bin/sunshine-news"
SHIPPED = REPO / "overlay/system/usr/share/sunshine/news.json"


def feed(title, days_ago, body=""):
    when = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_ago))
    return (f"<rss><channel><item><title>{title}</title><link>https://archlinux.org/news/x/</link>"
            f"<pubDate>{when}</pubDate><description>{body}</description></item></channel></rss>")


class News(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = pathlib.Path(self.d.name)
        self.env = {**os.environ, "HOME": str(self.p), "XDG_CACHE_HOME": str(self.p / "cache"), "XDG_CONFIG_HOME": str(self.p / "conf"),
                    "SUNSHINE_NEWS_URL": "file:///nonexistent", "SUNSHINE_ARCH_NEWS_URL": "file:///nonexistent",
                    "SUNSHINE_NEWS_FILE": str(SHIPPED), "SUNSHINE_LIB": str(LIB), "SUNSHINE_I18N": str(REPO / "overlay/system/usr/share/sunshine/i18n"),
                    "LC_ALL": "C", "LANG": "C"}

    def tearDown(self):
        self.d.cleanup()

    def py(self, code, **env):
        return subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(LIB)!r})\nimport sunshine_news as n\n" + code],
                              capture_output=True, text=True, env={**self.env, **env}, timeout=30)

    def site(self, items):
        f = self.p / "site.json"
        f.write_text(json.dumps({"items": items}))
        return {"SUNSHINE_NEWS_URL": f.as_uri()}

    def test_the_site_wins_is_sorted_and_is_remembered(self):
        env = self.site([{"date": "2026-01-01", "title": "old"}, {"date": "2026-02-01", "title": "new", "title_uk": "нове"}])
        self.assertEqual(self.py("print([i['title'] for i in n.sunshine_news()])", **env).stdout.strip(), "['new', 'old']")
        self.assertEqual(self.py("print(n.sunshine_news('uk')[0]['title'])", **env).stdout.strip(), "нове")
        # the site is gone: the remembered copy answers
        self.assertEqual(self.py("print(len(n.sunshine_news()))").stdout.strip(), "2")

    def test_without_site_or_memory_the_shipped_news_is_used(self):
        r = self.py("print(len(n.sunshine_news()) >= 1, len(n.sunshine_news(online=False)) >= 1)")
        self.assertEqual(r.stdout.strip(), "True True", r.stderr)

    def test_broken_site_data_does_not_break_anything(self):
        (self.p / "bad.json").write_text("{not json")
        self.assertEqual(self.py("print(len(n.sunshine_news()) >= 1)", SUNSHINE_NEWS_URL=(self.p / "bad.json").as_uri()).stdout.strip(), "True")

    def test_arch_news_flags_recent_manual_intervention_only(self):
        for title, days, flag in (("glibc: manual intervention required", 2, "True"), ("glibc: manual intervention required", 400, "False"), ("Plasma 6.9", 1, "False")):
            f = self.p / "feed.xml"
            f.write_text(feed(title, days))
            r = self.py("print(n.arch_news()[0]['action'])", SUNSHINE_ARCH_NEWS_URL=f.as_uri())
            self.assertEqual(r.stdout.strip(), flag, (title, days, r.stderr))

    def test_offline_arch_news_is_empty(self):
        self.assertEqual(self.py("print(n.arch_news(), n.arch_news(online=False))").stdout.strip(), "[] []")

    def test_unseen_counts_newer_items_and_marking_seen_clears_them(self):
        env = self.site([{"date": "2026-01-01", "title": "a"}, {"date": "2026-02-01", "title": "b"}])
        code = "i = n.sunshine_news(); print(len(n.unseen(i))); n.mark_seen(i); print(len(n.unseen(i)))"
        self.assertEqual(self.py(code, **env).stdout.split(), ["2", "0"])

    def test_the_command(self):
        env = {**self.env, **self.site([{"date": "2026-02-01", "title": "Hello news", "body": "text"}])}
        run = lambda *a: subprocess.run([sys.executable, str(BIN), *a], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(run("--count").stdout.strip(), "1")
        self.assertEqual(run("--count").stdout.strip(), "1")      # counting marks nothing
        self.assertIn("Hello news", run().stdout)
        self.assertEqual(run("--count").stdout.strip(), "0")      # reading marks it
        self.assertEqual(json.loads(run("--json", "--offline").stdout)["items"][0]["title"], "Hello news")

    def test_shipped_news_is_valid(self):
        items = json.loads(SHIPPED.read_text())["items"]
        self.assertTrue(all(i["date"] and i["title"] and i["body"] for i in items))


if __name__ == "__main__":
    unittest.main()
