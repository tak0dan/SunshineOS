import os
import shutil
import tempfile
import unittest

import fake
from fake import NOW, context, put, system_view
from sunshine_state import sources
from sunshine_state.util import StateError

KEYS = None


def setUpModule():
    global KEYS
    KEYS = fake.Keys()


def tearDownModule():
    KEYS.close()


class Sources(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="sst-src-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.root = fake.make_system(KEYS, self.base)
        self.ctx = context(self.root)
        self.r5 = fake.publish(KEYS, os.path.join(self.base, "r5"), 5)
        self.r7 = fake.publish(KEYS, os.path.join(self.base, "r7"), 7)
        self.dead = os.path.join(self.base, "does-not-exist")

    def config(self, *lines):
        put(self.root, "/etc/sunshine/state/source", "# mirrors\n" + "\n".join(lines) + "\n")

    def choose(self, cands, **kw):
        return sources.choose(self.ctx, cands, now=NOW, **kw)

    def test_read_conf_plain_lines_only(self):
        p = os.path.join(self.base, "c.conf")
        open(p, "w").write("# c\nA_B=https://x/y\nlower=1\nC=$(touch /tmp/pwned)\nnoequals\n  D=1\n")
        got = sources.read_conf(p)
        self.assertEqual(got["A_B"], "https://x/y")
        self.assertEqual(got["C"], "$(touch /tmp/pwned)")      # data, never evaluated
        self.assertNotIn("lower", got)
        self.assertNotIn("D", got)
        self.assertEqual(sources.read_conf(p + ".missing"), {})

    def test_candidate_order_and_dedup(self):
        put(self.root, "/var/lib/sunshine/state/last-good", self.r7 + "\n")
        self.config(self.r5, self.r7)
        put(self.root, "/usr/share/sunshine/channels.conf", "SUNSHINE_STATE_URL=https://example.invalid/state\n")
        self.assertEqual(sources.candidates(self.ctx), [self.r7, self.r5, "https://example.invalid/state"])

    def test_explicit_wins(self):
        self.config(self.r5)
        self.assertEqual(sources.candidates(self.ctx, self.r7), [self.r7])

    def test_unacceptable_dropped_and_nothing_configured(self):
        self.config("http://insecure.invalid/x", "relative/dir", "ftp://x/y", self.r5)
        self.assertEqual(sources.candidates(self.ctx), [self.r5])
        self.config("http://insecure.invalid/x")
        with self.assertRaises(StateError) as e:
            sources.candidates(self.ctx)
        self.assertIn("http://insecure.invalid/x", str(e.exception))
        os.remove(os.path.join(self.root, "etc/sunshine/state/source"))
        with self.assertRaises(StateError):
            sources.candidates(self.ctx)

    def test_dead_first_mirror_falls_back(self):
        self.assertEqual(self.choose([self.dead, self.r5]), self.r5)

    def test_tampered_mirror_is_skipped(self):
        bad = fake.publish(KEYS, os.path.join(self.base, "bad"), 6, signers=("stranger",))
        self.assertEqual(self.choose([bad, self.r5]), self.r5)

    def test_stale_mirror_after_floor_is_skipped(self):
        floor = self.ctx.trust.load()
        floor["serial_floor"] = 7
        os.makedirs(self.ctx.trust.store_dir, exist_ok=True)
        import json
        open(self.ctx.trust.path, "w").write(json.dumps(floor))
        self.assertEqual(self.choose([self.r5, self.r7]), self.r7)

    def test_all_fail_names_every_source(self):
        bad = fake.publish(KEYS, os.path.join(self.base, "bad"), 6, signers=("stranger",))
        with self.assertRaises(StateError) as e:
            self.choose([self.dead, bad])
        self.assertIn(self.dead, str(e.exception))
        self.assertIn(bad, str(e.exception))

    def test_wrong_channel_is_skipped(self):
        beta = fake.publish(KEYS, os.path.join(self.base, "beta"), 9, channel="beta")
        self.assertEqual(self.choose([beta, self.r5]), self.r5)

    def test_prefer_newest(self):
        self.assertEqual(self.choose([self.r5, self.r7], prefer_newest=True), self.r7)
        self.assertEqual(self.choose([self.r5, self.r7]), self.r5)

    def test_remember_round_trip(self):
        sources.remember(self.ctx, self.r5)
        self.assertEqual(sources.candidates(self.ctx), [self.r5])
        with self.assertRaises(StateError):
            sources.remember(self.ctx, "a\nb")

    def test_choose_changes_nothing(self):
        before = system_view(self.root)
        self.choose([self.dead, self.r5, self.r7], prefer_newest=True)
        self.assertEqual(system_view(self.root), before)

    def test_resolve_source_end_to_end_with_apply(self):
        self.config(self.dead, self.r5)
        where = sources.resolve_source(self.ctx, now=NOW)
        self.assertEqual(where, self.r5)

    def test_cli_apply_uses_the_mirror_and_remembers_it(self):
        from unittest import mock
        from sunshine_state import cli, engine
        self.config(self.dead, self.r5)
        with mock.patch.object(engine, "Context", lambda root: self.ctx), mock.patch("time.time", lambda: NOW):
            self.assertEqual(cli.main(["apply", "--root", self.root]), 0)
        with open(os.path.join(self.root, "var/lib/sunshine/state/last-good")) as f:
            self.assertEqual(f.read().strip(), self.r5)
        self.assertEqual(sources.candidates(self.ctx)[0], self.r5)


if __name__ == "__main__":
    unittest.main()
