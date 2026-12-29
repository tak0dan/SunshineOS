"""The care GUI layer: model, theme contrast, motion switch, windows, keyboard, tray state, no hand-picked colours."""
import json, os, pathlib, re, runpy, subprocess, sys, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "overlay/system/usr/local/lib/sunshine"
BIN = REPO / "overlay/system/usr/local/bin"
WELCOME = REPO / "profile/airootfs/usr/local/bin/sunshine-welcome"
os.environ.update(QT_QPA_PLATFORM="offscreen", SUNSHINE_LIB=str(LIB), SUNSHINE_THEME="dark")
os.environ.pop("SUNSHINE_REDUCE_MOTION", None)
sys.path.insert(0, str(LIB))
import care_model as cm  # noqa: E402
import update_progress as up  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QLabel  # noqa: E402
import sunshine_qt as sq  # noqa: E402

APP = sq.make_app(["t"], "test")


def FIXTURE():
    return json.loads((REPO / "test/fixtures/health-report.json").read_text())


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class Model(unittest.TestCase):
    def test_events_build_steps_ladder_and_restart(self):
        m = cm.CareModel()
        for ev in ({"type": "update.stage", "stage": "download", "state": "running", "pkgs_done": 5, "pkgs_total": 20},
                   {"type": "update.stage", "stage": "download", "state": "succeeded", "duration_s": 12.4},
                   {"type": "fix.start", "fix_id": "boot"},
                   {"type": "strategy", "fix_id": "boot", "strategy": "reinstall", "kind": "strategy", "state": "failed", "stderr_tail": "no space", "duration_s": 3},
                   {"type": "strategy", "fix_id": "boot", "strategy": "from-cache", "kind": "alt-source", "state": "succeeded", "duration_s": 2},
                   {"type": "verify", "fix_id": "boot", "state": "verified"},
                   {"type": "txn", "id": "t1", "state": "open", "restore_point": {"kind": "btrfs", "id": "42"}},
                   {"type": "restart", "services": [], "reboot": {"needed": True, "reason": "kernel"}},
                   {"type": "from-the-future", "x": 1}, "not json", 5):
            m.apply_event(ev)
        self.assertEqual([s["id"] for s in m.steps], ["download", "boot"])
        self.assertEqual(m.steps[0]["state"], "succeeded")
        self.assertEqual(m.steps[1]["state"], "verified")
        self.assertEqual([r["strategy"] for r in m.steps[1]["tried"]], ["reinstall", "from-cache"])
        self.assertEqual(m.restore_point["kind"], "btrfs")
        self.assertTrue(m.reboot["needed"])
        self.assertEqual(m.fraction, 0.25)

    def test_nothing_to_repair_is_skipped_not_success(self):
        m = cm.CareModel()
        m.apply_event({"type": "strategy", "fix_id": "f", "strategy": "reinstall", "state": "skipped", "skipped_why": "no-issue"})
        self.assertEqual((m.steps[0]["state"], m.steps[0]["kind"]), ("skipped", "no-issue"))

    def test_impossible_duration_is_nothing(self):
        self.assertIsNone(cm.seconds(34228 * 3600))
        self.assertIsNone(cm.seconds(-1))
        self.assertIsNone(cm.seconds("x"))
        self.assertEqual(cm.seconds(3), 3.0)

    def test_health_document_issues_first_by_severity(self):
        doc = FIXTURE()
        m = cm.from_health(doc)
        self.assertEqual([s["id"] for s in m.steps], ["kernel-image", "disk-root", "smart"])
        self.assertTrue(m.steps[0]["auto"] and not m.steps[1]["auto"])
        self.assertEqual(m.steps[1]["manual"], ["sunshine-cleanup --caches"])
        self.assertEqual(m.status, "needs-attention")
        self.assertEqual(cm.from_health(dict(doc, checks=[c for c in doc["checks"] if c["status"] == "ok"])).status, "success")

    def test_legacy_run_gives_timed_steps_and_the_restore_point(self):
        t = [0]
        r = up.Run(clock=lambda: t[0])
        r.feed_progress("STEP\tA\n"); t[0] = 5
        r.feed_progress("STEP\tB\nISSUE\tbroke\n"); t[0] = 9
        r.feed_log("Restore point made\n")
        r.finish()
        self.assertEqual([(s["title"], s["state"], s["seconds"]) for s in r.steps], [("A", "succeeded", 5), ("B", "failed", 4)])
        self.assertEqual(r.steps[1]["evidence"], ["broke"])
        self.assertTrue(r.restore_point)


class Theme(unittest.TestCase):
    def test_every_pair_the_stylesheet_uses_passes_contrast(self):
        tokens = sq.load_tokens()
        for sun, modes in tokens["suns"].items():
            for mode in ("light", "dark"):
                c = modes[mode]
                for surf in ("surface", "surface_raised", "surface_overlay"):
                    for role, need in (("text", 7), ("text_muted", 4.5), ("success_text", 4.5), ("warning_text", 4.5), ("danger_text", 4.5), ("info_text", 4.5)):
                        self.assertGreaterEqual(contrast(c[role], c[surf]), need - 1e-6, (sun, mode, role, surf))
                self.assertGreaterEqual(contrast(c["accent_ui"], c["surface"]), 3, (sun, mode, "accent_ui"))
                self.assertGreaterEqual(contrast(c["on_accent"], c["accent"]), 4.5, (sun, mode, "on_accent"))
                self.assertGreaterEqual(contrast(c["text_muted"], c["surface_inset"]) , 3, (sun, mode, "well"))

    def test_the_stylesheet_has_only_token_colours(self):
        t = sq.Theme()
        found = set(re.findall(r"#[0-9a-fA-F]{6}", t.qss()))
        allowed = {v.lower() for v in t.c.values() if isinstance(v, str)}
        self.assertTrue(found and found <= allowed, found - allowed)

    def test_light_and_dark_differ_and_unknown_sun_falls_back(self):
        self.assertNotEqual(sq.Theme(mode="light").c["surface"], sq.Theme(mode="dark").c["surface"])
        self.assertEqual(sq.Theme(sun="nope").sun, "sol")

    def test_no_script_carries_its_own_colour(self):
        for f in (BIN / "sunshine-update-gui", BIN / "sunshine-health-gui", BIN / "sunshine-update-tray", WELCOME):
            self.assertEqual(re.findall(r"#[0-9a-fA-F]{6}\b", f.read_text()), [], f.name)


class Tokens(unittest.TestCase):
    def test_one_source_synced_and_staged(self):
        self.assertFalse((LIB / "tools-style-tokens.json").exists(), "a second copy in the overlay")
        self.assertIn("docs/tools-style-tokens.json", (REPO / "tools/sync-overlay.sh").read_text())
        self.assertIn("tools-style-tokens.json", (REPO / "tools/stage-base.sh").read_text())
        self.assertEqual(sq.load_tokens(), json.loads((REPO / "docs/tools-style-tokens.json").read_text()))

    def test_the_source_equals_what_the_generator_makes(self):
        dm = os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math"))
        if not os.path.isdir(dm):
            self.skipTest("design-math not present")
        gen = runpy.run_path(str(REPO / "tools/design-tokens.py"), run_name="gen")
        made = json.loads(json.dumps(gen["build"]()))          # the same round trip the file went through
        self.assertEqual(made, json.loads((REPO / "docs/tools-style-tokens.json").read_text()))


class Motion(unittest.TestCase):
    def test_reduced_motion_switches_everything_off(self):
        t = sq.Theme()
        t.reduced = True
        self.assertEqual(t.ms(16), 0)
        h = sq.Hero(t)
        h.show()
        h.set_state("working")
        self.assertFalse(h.timer.isActive())
        h.set_state("success")
        self.assertEqual(h.burst, 1.0)
        self.assertFalse(h.timer.isActive())

    def test_motion_runs_only_while_visible_and_moving(self):
        t = sq.Theme()
        t.reduced = False
        h = sq.Hero(t)
        h.show()
        h.set_state("working")
        self.assertTrue(h.timer.isActive())
        h.hide()
        self.assertFalse(h.timer.isActive())
        h.show()
        h.set_state("failed")
        self.assertFalse(h.timer.isActive())      # an error never moves

    def test_a_hidden_hero_never_waits_for_a_burst(self):
        t = sq.Theme()
        t.reduced = False
        h = sq.Hero(t)
        h.set_state("success")          # not shown: nobody sees the burst, the rays must be there when it is shown
        self.assertEqual(h.burst, 1.0)

    def test_env_switch(self):
        self.assertTrue(sq.reduced_motion({"SUNSHINE_REDUCE_MOTION": "1"}))
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "t.conf"); f.write_text("motion=reduced\n")
            self.assertTrue(sq.reduced_motion({"SUNSHINE_SYSTEM_CONF": str(f), "SUNSHINE_USER_CONF": "/nonexistent"}))
            self.assertFalse(sq.reduced_motion({"SUNSHINE_SYSTEM_CONF": "/nonexistent", "SUNSHINE_USER_CONF": "/nonexistent"}))

    def test_every_state_paints_and_makes_an_icon(self):
        for state in cm.HERO:
            self.assertFalse(sq.sun_icon(sq.Theme(), state, 32).isNull(), state)


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hg = runpy.run_path(str(BIN / "sunshine-health-gui"), run_name="gui")
        cls.ug = runpy.run_path(str(BIN / "sunshine-update-gui"), run_name="gui")
        cls.ug["detached"] = lambda cmd: None

    def health(self, doc):
        w = self.hg["Window"](autostart=False)
        w.out = json.dumps(doc).encode()
        w.on_finished(0)
        w.show()
        return w

    def test_health_window_shows_issues_and_offers_the_safe_fix(self):
        w = self.health(FIXTURE())
        self.assertEqual(w.hero.state, "needs-attention")
        self.assertEqual(len([r for r in w.steps.rows if r.isVisible()]), 3)
        self.assertFalse(w.fix.isHidden())

    def test_a_clean_report_is_a_success_without_fix_button(self):
        doc = FIXTURE()
        w = self.health(dict(doc, checks=[c for c in doc["checks"] if c["status"] == "ok"], summary=dict(doc["summary"], issue=0, **{"could-not-run": 0})))
        self.assertEqual(w.hero.state, "success")
        self.assertTrue(w.fix.isHidden())

    def test_headline_counts_only_applicable_checks(self):
        f = self.hg["passed_text"]
        live = {"total": 70, "ok": 2, "issue": 0, "not-applicable": 68, "could-not-run": 0}
        self.assertEqual(f(live), "All 2 applicable checks passed. (68 not applicable)")
        self.assertEqual(f({"total": 5, "ok": 5, "issue": 0, "not-applicable": 0, "could-not-run": 0}), "All 5 applicable checks passed.")
        self.assertEqual(f({"total": 10, "ok": 6, "issue": 2, "not-applicable": 2, "could-not-run": 0}), "6 of 8 applicable checks passed. (2 not applicable)")

    def test_garbage_output_is_a_calm_failure_not_a_crash(self):
        w = self.hg["Window"](autostart=False)
        w.out = b"Traceback..."
        w.on_finished(1)
        self.assertEqual(w.hero.state, "failed")

    def test_keyboard_enter_opens_the_drawer_and_escape_closes_it(self):
        w = self.health(FIXTURE())
        w.t.reduced = True
        w.activateWindow()
        APP.processEvents()
        row = w.steps.rows[1]
        row.setFocus()
        QTest.keyClick(row, Qt.Key.Key_Return)
        self.assertTrue(w.drawer.isVisible())
        self.assertIn("10%", w.drawer.parts["why"][1].text())
        self.assertTrue(w.drawer.parts["manual"][1].isVisible())
        QTest.keyClick(w, Qt.Key.Key_Escape)
        self.assertFalse(w.drawer.isVisible())
        QTest.keyClick(w, Qt.Key.Key_D, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(w.drawer.isVisible())

    def test_every_row_and_card_has_an_accessible_name(self):
        w = self.health(FIXTURE())
        self.assertTrue(all(": " in r.accessibleName() for r in w.steps.rows if r.isVisible()))
        c = w.add_card("restart", "A restart is needed", "why")
        self.assertEqual(c.accessibleName(), "A restart is needed")

    def test_drawer_copy_text_has_no_personal_data(self):
        w = self.health({"summary": {"total": 1, "ok": 0, "issue": 1, "not-applicable": 0, "could-not-run": 0}, "checks": [
            {"id": "x", "name": "x", "status": "issue", "severity": "low", "reason": "r", "evidence": [os.path.expanduser("~") + "/secret.txt"], "auto_fixable": False}]})
        w.open_step(0)
        text = w.drawer.text()
        self.assertNotIn(os.path.expanduser("~"), text)
        self.assertIn("~/secret.txt", text)

    def update(self, final, reboot=False):
        w = self.ug["Window"](autostart=False)
        w.run.feed_progress("STEP\tOne\n")
        self.ug["up"].reboot_needed = lambda: reboot
        w.run.feed_progress("RESULT\t%d\n" % final)
        w.on_finished(final)
        w.show()
        return w

    def test_update_success_with_restart_has_one_primary_action_in_the_card(self):
        w = self.update(0, reboot=True)
        self.assertEqual(w.hero.state, "needs-reboot")
        self.assertEqual([c.property("kind") for c in w.cards], ["restart"])
        self.assertTrue(w.restart.isHidden())
        self.assertEqual(len([b for b in w.cards[0].findChildren(sq.QPushButton) if b.objectName() == "primary"]), 1)

    def test_update_failure_opens_the_drawer_with_the_evidence(self):
        w = self.ug["Window"](autostart=False)
        w.run.feed_progress("STEP\tDownload\nISSUE\tmirror down\nRESULT\t1\n")
        w.on_finished(1)
        self.assertEqual(w.hero.state, "failed")
        self.assertTrue(w.drawer.isVisible() or not w.drawer.isHidden())
        self.assertIn("mirror down", w.drawer.parts["evidence"][1].text())

    def test_welcome_tiles_wrap_and_do_not_show_double_ampersands(self):
        t = sq.Tile("❓  Help && tips\nWhat to do if something is wrong", lambda: None)
        self.assertEqual(t.accessibleName(), "❓  Help & tips")
        self.assertTrue(t.minimumHeight() > 60)


class Tray(unittest.TestCase):
    def test_tray_state(self):
        g = runpy.run_path(str(BIN / "sunshine-update-tray"), run_name="tray")
        s = g["tray_state"]
        self.assertEqual(s({"packages": 0, "state": "none"})[0], "success")
        self.assertEqual(s({"packages": 3, "state": "dot"})[0], "idle")
        self.assertEqual(s({"packages": 80, "state": "arrow"})[0], "needs-attention")
        self.assertEqual(s({"packages": 1, "distro": True})[0], "needs-attention")
        self.assertEqual(s({})[0], "success")
        self.assertEqual(s(None)[0], "idle")
        self.assertEqual(s({"packages": "x"})[0], "idle")


class Shots(unittest.TestCase):
    def test_the_capture_tool_renders_every_screen_in_light_mode_too(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, str(REPO / "tools/gui-shot.py"), d, "light"], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            names = {p.name for p in pathlib.Path(d).iterdir()}
            for n in ("update-working", "update-success", "update-restart", "update-failed", "update-needs-you", "health", "first-aid", "health-clean", "welcome"):
                self.assertIn(f"gui-{n}-light.png", names)
            self.assertTrue(all(p.stat().st_size > 3000 for p in pathlib.Path(d).iterdir()))


if __name__ == "__main__":
    unittest.main()


class WelcomeFits(unittest.TestCase):
    """VM test of the 13.4.8.1.19 ISO: on a 1280x800 live screen the Welcome tiles were squeezed and their sentences clipped."""

    def test_tiles_keep_their_height_and_the_window_fits_a_short_screen(self):
        real = os.path.exists
        os.path.exists = lambda p: True if p == "/run/archiso" else real(p)   # the live medium: the Install tile and Repair tile exist
        try:
            g = runpy.run_path(str(WELCOME), run_name="welcome")
        finally:
            os.path.exists = real
        w = g["Welcome"]()
        w.show()
        APP.processEvents()
        room = w.screen().availableGeometry().height()
        self.assertLessEqual(w.height(), room)
        self.assertTrue(w.scroll.widgetResizable())   # the middle scrolls when the screen is short
        tiles = w.findChildren(sq.Tile)
        self.assertGreater(len(tiles), 10)
        for tile in tiles:
            self.assertGreaterEqual(tile.height(), tile.minimumHeight(), tile.label)
            for lab in tile.findChildren(QLabel):   # a sentence that wraps needs its wrapped height, or it paints over the title
                self.assertGreaterEqual(lab.height(), lab.heightForWidth(lab.width()), (tile.label, lab.text()))
        w.close()
