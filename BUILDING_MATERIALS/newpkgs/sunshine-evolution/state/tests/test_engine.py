import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import fake
from fake import NEW_DEFAULT, NOW, OLD_DEFAULT, FakeBase, context, engine, get, put, system_view
from sunshine_state.packages import Blocked
from sunshine_state.util import StateError

KEYS = None


def setUpModule():
    global KEYS
    KEYS = fake.Keys()


def tearDownModule():
    KEYS.close()


class Case(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="sst-")
        self.root = fake.make_system(KEYS, self.base)
        self.rel = fake.standard_release(KEYS, os.path.join(self.base, "r5"))
        self.addCleanup(shutil.rmtree, self.base, True)

    def apply(self, rel=None, ctx=None, **kw):
        return engine.apply(ctx or context(self.root), rel or self.rel, log=lambda *_: None, now=NOW, **kw)

    def rel_(self, name, serial, **kw):
        return fake.publish(KEYS, os.path.join(self.base, name), serial, **kw)

    def fake_set(self, **kw):
        f = FakeBase(self.root)
        d = f.read()
        d.update(kw)
        f.write(d)


class Converge(Case):
    def test_upgrade_from_old_state(self):
        self.apply()
        self.assertEqual(get(self.root, "/etc/sunshine/untouched.conf"), NEW_DEFAULT)
        # edited by the person before there was any ledger: kept, new defaults offered beside it
        self.assertIn("color=green", get(self.root, "/etc/sunshine/edited.conf"))
        self.assertEqual(get(self.root, "/etc/sunshine/edited.conf.sunshine-new"), NEW_DEFAULT)
        self.assertIsNone(get(self.root, "/etc/sunshine/legacy.conf"))
        self.assertEqual(get(self.root, "/etc/app.conf"), "[main]\nmode=new\n# mode=commented\nextra=1\n")
        v = system_view(self.root)
        self.assertEqual(v["packages"], {"linux": "2.0-1", "bash": "5.0-1", "sunshine-new": "2.0-1", "tool": "1.0-1"})
        self.assertTrue(v["units"]["new.timer"])
        ctx = context(self.root)
        self.assertIsNone(ctx.pending_id())
        self.assertEqual(ctx.installed()["serial"], 5)

    def test_three_way_merge_on_next_release_and_choices_are_respected(self):
        self.apply()
        put(self.root, "/etc/sunshine/untouched.conf", NEW_DEFAULT.replace("color=blue", "color=red"))
        put(self.root, "/etc/app.conf", "[main]\nmode=mine\nextra=1\n")
        os.unlink(os.path.join(self.root, "etc/skel/.seeded"))
        d = FakeBase(self.root).read()
        del d["installed"]["tool"]
        FakeBase(self.root).write(d)
        newer = NEW_DEFAULT.replace("speed=fast", "speed=faster")
        old = fake.standard_release(KEYS, os.path.join(self.base, "r6"), serial=6)
        m = json.load(open(old + "/target.json"))
        tree = old + ".tree"
        put(tree, "f0", newer)
        for f, i in zip(m["files"], range(4)):
            f.pop("sha256"), f.update(source=f"f{i}")
        fake.release.build(m, tree, old, now=NOW)
        fake.release.sign(old, [KEYS.fp["old"]], KEYS.home)
        self.apply(old)
        self.assertEqual(get(self.root, "/etc/sunshine/untouched.conf"), newer.replace("color=blue", "color=red"))
        self.assertIn("mode=mine", get(self.root, "/etc/app.conf"))        # a step acts once; the later choice stays
        self.assertIsNone(get(self.root, "/etc/skel/.seeded"))
        self.assertNotIn("tool", system_view(self.root)["packages"])      # a removed default is not forced back

    def test_conflict_resolved_by_person(self):
        self.apply()
        put(self.root, "/etc/sunshine/edited.conf", "merged by hand\n")
        engine.resolve_conflict(context(self.root), "/etc/sunshine/edited.conf")
        self.assertIsNone(get(self.root, "/etc/sunshine/edited.conf.sunshine-new"))
        self.apply()
        self.assertEqual(get(self.root, "/etc/sunshine/edited.conf"), "merged by hand\n")

    def test_user_override_is_never_written(self):
        put(self.root, "/etc/sunshine/state/user-paths", "/etc/sunshine/untouched.conf\n/etc/app.conf\n")
        self.apply()
        self.assertEqual(get(self.root, "/etc/sunshine/untouched.conf"), OLD_DEFAULT)
        self.assertIn("mode=old", get(self.root, "/etc/app.conf"))

    def test_check_changes_nothing(self):
        before = system_view(self.root)
        report = engine.check(context(self.root), self.rel, now=NOW)
        self.assertEqual(report["blockers"], [])
        self.assertIn(("/etc/sunshine/edited.conf", "conflict"), report["files"])
        self.assertEqual(system_view(self.root), before)

    def test_replace_line_without_a_match_fails_before_any_change(self):
        rel = self.rel_("bad", 7, steps=[{"id": "x", "type": "replace_line", "path": "/etc/app.conf", "match": "nope", "replacement": "y"}])
        before = system_view(self.root)
        with self.assertRaisesRegex(StateError, "not guessing"):
            self.apply(rel)
        self.assertEqual(system_view(self.root), before)
        self.assertIsNone(context(self.root).installed())


class Failure(Case):
    def test_failed_verification_rolls_everything_back(self):
        self.fake_set(units={"new.timer": False})
        ctx = context(self.root)
        ctx.units.set = lambda name, enabled: None           # "succeeds" and does nothing
        before = system_view(self.root)
        with self.assertRaisesRegex(StateError, "rolled back"):
            self.apply(ctx=ctx)
        self.assertEqual(system_view(self.root), before)
        self.assertIsNone(context(self.root).installed())
        self.assertIsNone(context(self.root).pending_id())
        self.assertEqual(context(self.root).ledger.data["files"], {})

    def test_hook_failure_is_a_failure(self):
        self.fake_set(fail="hook")
        before = system_view(self.root)
        with self.assertRaisesRegex(StateError, "hook failed"):
            self.apply()
        self.assertEqual(system_view(self.root), before)

    def test_restore_point_failure_changes_nothing(self):
        before = system_view(self.root)
        with self.assertRaisesRegex(StateError, "restore point"):
            self.apply(ctx=context(self.root, snapshots=fake.FakeSnapshots(works=False)))
        self.assertEqual(system_view(self.root), before)
        self.assertIsNone(context(self.root).pending_id())

    def test_space_and_lock_block_before_any_change(self):
        before = system_view(self.root)
        with self.assertRaisesRegex(StateError, "MB free on /boot"):
            self.apply(ctx=context(self.root, free=lambda p: 3 if p.endswith(("boot", "efi")) else 100_000))
        put(self.root, "/db.lck", "")
        with self.assertRaisesRegex(StateError, "lock"):
            self.apply()
        os.unlink(os.path.join(self.root, "db.lck"))
        self.assertEqual(system_view(self.root), before)

    def test_unexpected_conflict_blocks(self):
        self.fake_set(conflicts={"sunshine-new": ["sunshine-old", "bash"]})
        with self.assertRaisesRegex(StateError, "conflict"):
            self.apply()

    def test_rollback_of_installed_release_restores_boot_and_esp(self):
        before = system_view(self.root)
        self.apply()
        put(self.root, "/boot/efi/EFI/SunshineOS/grubx64.efi", "grub new")
        engine.rollback(context(self.root), log=lambda *_: None)
        self.assertEqual(system_view(self.root), before)
        self.assertIsNone(context(self.root).installed())

    def test_rollback_refused_after_packages_changed(self):
        self.apply()
        d = FakeBase(self.root).read()
        d["installed"]["mine"] = "1-1"
        FakeBase(self.root).write(d)
        with self.assertRaisesRegex(StateError, "changed after"):
            engine.rollback(context(self.root), log=lambda *_: None)
        engine.rollback(context(self.root), log=lambda *_: None, even_if_changed=True)
        self.assertIn("mine", system_view(self.root)["packages"])


class Trust(Case):
    def refuse(self, rel, text):
        before = system_view(self.root)
        with self.assertRaisesRegex(StateError, text):
            self.apply(rel)
        self.assertEqual(system_view(self.root), before)
        self.assertEqual(context(self.root).history() if not context(self.root).installed() else [], [])

    def test_unknown_key(self):
        self.refuse(self.rel_("s", 9, signers=("stranger",), accepted=("stranger",), key_files=("stranger",)), "not signed by a trusted")

    def test_tampered_manifest_and_payload(self):
        with open(self.rel + "/target.json", "a") as f:
            f.write(" ")
        self.refuse(self.rel, "not signed by a trusted")
        rel = fake.standard_release(KEYS, os.path.join(self.base, "t"))
        name = os.listdir(rel + "/payload")[0]
        put(rel, "payload/" + name, "evil")
        self.refuse(rel, "does not match")

    def test_downgrade_channel_expiry(self):
        self.apply()
        with self.assertRaisesRegex(StateError, "older than"):
            self.apply(self.rel_("a", 4))
        with self.assertRaisesRegex(StateError, "same|two different"):
            self.apply(self.rel_("b", 5))
        with self.assertRaisesRegex(StateError, "channel"):
            self.apply(self.rel_("c", 6, channel="testing"))
        with self.assertRaisesRegex(StateError, "expired"):
            engine.apply(context(self.root), self.rel_("d", 8), log=lambda *_: None, now=NOW + 4000 * 86400)

    def test_rollback_keeps_serial_floor(self):
        self.apply()
        engine.rollback(context(self.root), log=lambda *_: None)
        with self.assertRaisesRegex(StateError, "older than"):
            self.apply(self.rel_("a", 4))
        self.apply()

    def test_key_rotation_with_overlap(self):
        self.apply(self.rel_("jump", 2, signers=("old",), accepted=("old", "new"), key_files=("new",)))
        self.apply(self.rel_("by-new", 3, signers=("new",), accepted=("old", "new")))
        self.apply(self.rel_("drop-old", 4, signers=("new",), accepted=("new",), revoked=("old",)))
        with self.assertRaisesRegex(StateError, "not signed by a trusted"):
            self.apply(self.rel_("old-again", 10, signers=("old",)))
        with self.assertRaisesRegex(StateError, "revoked"):
            self.apply(self.rel_("re-add", 11, signers=("new",), accepted=("new", "old")))

    def test_rotation_without_overlap_or_signer_is_refused(self):
        self.refuse(self.rel_("a", 2, signers=("old",), accepted=("new",), key_files=("new",)), "overlap")
        self.refuse(self.rel_("b", 2, signers=("old",), accepted=("new", "stranger"), key_files=("new",)), "overlap")

    def test_manifest_cannot_carry_code_or_touch_private_places(self):
        from sunshine_state import manifest
        good = json.load(open(self.rel + "/target.json"))
        for change in ({"post_install": "rm -rf /"}, {"steps": [{"id": "a", "type": "shell", "path": "/etc/x"}]},
                       {"files": [{"path": "/etc/shadow", "class": "distro", "sha256": "0" * 64}]},
                       {"files": [{"path": "/etc/../x", "class": "distro", "sha256": "0" * 64}]},
                       {"steps": [{"id": "a", "type": "set_key", "path": "/etc/sunshine/fresh.conf", "key": "a", "value": "b"}]},
                       {"min_engine": "99.0"}, {"packages": {"required": ["-Rdd"]}}):
            with self.assertRaises(StateError, msg=str(change)):
                manifest.parse(json.dumps({**good, **change}).encode())

    def test_symlinked_directory_is_not_followed(self):
        outside = os.path.join(self.base, "outside")
        os.makedirs(outside)
        os.symlink(outside, os.path.join(self.root, "etc/link"))
        rel = self.rel_("l", 7, files=[("/etc/link/x", "distro", "x")])
        with self.assertRaisesRegex(StateError, "symbolic link"):
            self.apply(rel)
        self.assertEqual(os.listdir(outside), [])


class Interruption(Case):
    """Cut the process off (os._exit, like a power loss) at EVERY crash point, then resume, or roll back."""

    def drive(self, root, command, *args, crash=None):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("SUNSHINE_STATE_CRASH", None)
        if crash:
            env.update(SUNSHINE_STATE_TESTING="1", SUNSHINE_STATE_CRASH=crash)
        return subprocess.run([sys.executable, os.path.join(fake.HERE, "drive.py"), root, command, *args], env=env, capture_output=True,
                              text=True, timeout=120)

    def fresh(self, name):
        root = os.path.join(self.base, "copy-" + name)
        shutil.copytree(self.root, root, symlinks=True)
        return root

    def points(self):
        root = self.fresh("probe")
        self.apply(ctx=context(root))
        ids = [a["id"] for a in engine.Transaction(context(root), context(root).installed()["transaction"]).plan()["actions"]]
        pts = ["begin"] + [f"{p}:{i}" for i in ids for p in ("prepared", "applying", "applied", "verified")]
        return pts + ["before-commit", "ledger-written", "trust-written", "installed-written", "committed"], ids, system_view(root)

    def test_every_point_resume_and_rollback(self):
        points, ids, golden = self.points()
        before = system_view(self.root)
        reached = {"resume": 0, "rollback": 0}
        for n, point in enumerate(points):
            for way in ("resume", "rollback"):
                with self.subTest(point=point, way=way):
                    root = self.fresh(f"{n}-{way}")
                    r = self.drive(root, "apply", self.rel, crash=point)
                    if r.returncode == 0:
                        continue                  # an action that needed no apply has no applying/applied point
                    self.assertEqual(r.returncode, 137, r.stderr)
                    reached[way] += 1
                    if way == "resume":
                        r = self.drive(root, "resume")
                        self.assertEqual(r.returncode, 0, r.stderr)
                        self.assertEqual(system_view(root), golden)
                        self.assertEqual(context(root).installed()["serial"], 5)
                    else:
                        r = self.drive(root, "rollback")
                        self.assertEqual(r.returncode, 0, r.stderr)
                        self.assertEqual(system_view(root), before)
                        self.assertIsNone(context(root).installed())
                    self.assertIsNone(context(root).pending_id())
                    shutil.rmtree(root)
        self.assertGreater(reached["resume"], 30, reached)

    def test_crash_during_rollback(self):
        _, ids, _ = self.points()
        before = system_view(self.root)
        reached = 0
        for n, (kind, action) in enumerate((k, i) for i in ids for k in ("undoing", "undone")):
            with self.subTest(point=f"{kind}:{action}"):
                root = self.fresh(f"rb{n}")
                self.assertEqual(self.drive(root, "apply", self.rel, crash="before-commit").returncode, 137)
                r = self.drive(root, "rollback", crash=f"{kind}:{action}")
                if r.returncode == 137:
                    reached += 1
                    r = self.drive(root, "resume")
                    self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(system_view(root), before)
                self.assertIsNone(context(root).pending_id())
                shutil.rmtree(root)
        self.assertGreater(reached, 8)

    def test_interrupted_package_step_is_run_again_not_believed(self):
        self.assertEqual(self.drive(self.root, "apply", self.rel, crash="applied:packages").returncode, 137)
        self.assertEqual(self.drive(self.root, "resume").returncode, 0)
        self.assertEqual([x["interrupted"] for x in FakeBase(self.root).read()["runs"]], [False, True])

    def test_second_apply_refused_while_pending_and_stale_lock_is_not_removed(self):
        self.assertEqual(self.drive(self.root, "apply", self.rel, crash="applying:packages").returncode, 137)
        with self.assertRaisesRegex(StateError, "not finished"):
            self.apply()
        put(self.root, "/db.lck", "")
        with self.assertRaisesRegex(Blocked, "--clear-stale-lock"):
            engine.resume(context(self.root), log=lambda *_: None)
        self.assertTrue(os.path.exists(os.path.join(self.root, "db.lck")))
        engine.resume(context(self.root), log=lambda *_: None, clear_stale_lock=True)
        self.assertEqual(context(self.root).installed()["serial"], 5)

    def test_change_by_person_during_pause_is_not_overwritten(self):
        self.assertEqual(self.drive(self.root, "apply", self.rel, crash="applying:file-0").returncode, 137)
        put(self.root, "/etc/sunshine/untouched.conf", "typed while paused\n")
        with self.assertRaisesRegex(Blocked, "changed while"):
            engine.resume(context(self.root), log=lambda *_: None)
        self.assertEqual(get(self.root, "/etc/sunshine/untouched.conf"), "typed while paused\n")

    def test_torn_journal_line_is_dropped(self):
        self.assertEqual(self.drive(self.root, "apply", self.rel, crash="applied:packages").returncode, 137)
        txid = context(self.root).pending_id()
        with open(os.path.join(self.root, "var/lib/sunshine/state/tx", txid, "journal.jsonl"), "ab") as f:
            f.write(b'{"event": "verif')
        self.assertEqual(self.drive(self.root, "resume").returncode, 0)


if __name__ == "__main__":
    unittest.main()
