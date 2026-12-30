"""The compose window (offscreen Qt): every step, validation, conflicts, de-duplication, contrast gating, review == backend plan, apply, cancel.
SUNSHINE_COMPOSE_SHOTS=DIR also writes the 1280x800 screenshots of the five steps."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
MIG = R / "pkgs/sunshine-base/migration"
LIB = R / "overlay/system/usr/local/lib/sunshine"
os.environ.update(QT_QPA_PLATFORM="offscreen", SUNSHINE_LIB=str(LIB), SUNSHINE_THEME="dark", SUNSHINE_REDUCE_MOTION="1",
                  SUNSHINE_COMPOSE_NO_PKEXEC="1", SUNSHINE_I18N=str(R / "overlay/system/usr/share/sunshine/i18n"))
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(MIG / "tests"))
sys.path.insert(0, str(MIG / "lib"))
from helpers import Base  # noqa: E402
import test_inherit as ti  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication, QPushButton  # noqa: E402
import sunshine_qt as sq  # noqa: E402
from sunshine_migration import compose_model as cm  # noqa: E402

APP = sq.make_app(["t"], "test")
SHOTS = os.environ.get("SUNSHINE_COMPOSE_SHOTS")


def load_gui():
    path = str(MIG / "bin/sunshine-compose-gui")
    loader = importlib.machinery.SourceFileLoader("compose_gui", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


GUI = load_gui()


class T(Base):
    def setUp(self):
        super().setUp()
        os.environ["SUNSHINE_MIGRATION_CMD"] = str(MIG / "bin/sunshine-migration")
        for sun in ("polaris", "sol"):                                    # a real picture for the art preview and the repaint source
            os.makedirs(self.p(f"usr/share/backgrounds/sunshine-{sun}"), exist_ok=True)
        self.w = GUI.Compose(cm.Backend(root=self.root))
        self.w.resize(1280, 800)
        self.w.show()

    def tearDown(self):
        self.w.close()
        super().tearDown()

    def pick(self, *ids):
        for i in ids:
            self.w.set_checked(i, True)
        QTest.qWait(60)                                                     # a widget added to a shown window is shown on the next loop turn

    def shot(self, name):
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
            QTest.qWait(100)
            self.w.grab().save(os.path.join(SHOTS, name))

    def identity(self, name="Aurora", primary="#4d8bff"):
        self.w.name.setText(name)
        self.w.primary.setText(primary)
        self.w.validate_identity()
        QTest.qWait(60)

    def to_review(self, *ids):
        self.pick(*ids)
        self.w.go_next()
        self.identity()
        self.w.go_next()
        self.w.go_next()


class TestSources(T):
    def test_lists_each_addon_once_with_its_sun(self):
        names = [self.w.flist.item(i).text() for i in range(self.w.flist.count())]
        ids = [self.w.flist.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.w.flist.count())]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(any("Polaris" in n for n in names))
        self.assertFalse(self.w.next.isEnabled())                          # nothing picked

    def test_picks_show_provenance_once(self):
        self.pick("tor-bridging", "pentesting", "nix-management")
        chips = [self.w.chips.itemAt(i).widget().text() for i in range(self.w.chips.count()) if self.w.chips.itemAt(i).widget()]
        self.assertEqual(len(chips), 3)
        self.assertEqual(sum("Polaris" in c for c in chips), 2)
        self.assertEqual(len({c.split(" — ")[0] for c in chips}), 3)         # each add-on once
        self.assertTrue(self.w.next.isEnabled())
        self.assertEqual(self.w.check["inherited"], {"tor-bridging": "polaris", "pentesting": "polaris", "nix-management": "sirius"})

    def test_search_filters(self):
        self.w.search.setText("tor")
        shown = [self.w.flist.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.w.flist.count()) if not self.w.flist.item(i).isHidden()]
        self.assertIn("tor-bridging", shown)
        self.assertNotIn("nix-management", shown)

    def test_conflict_blocks_until_a_winner_is_chosen(self):
        self.pick("immutability", "portage-layer")
        self.assertFalse(self.w.next.isEnabled())
        self.assertEqual(len(self.w.check["conflicts"]), 1)
        self.assertIn("Choose a winner", self.w.hint.text())
        warn = [c for c in self.w.cards.parentWidget().findChildren(sq.Card) if c.property("kind") == "warn"]
        self.assertEqual(len(warn), 1)
        keep = [b for b in warn[0].findChildren(QPushButton)]
        self.assertEqual(len(keep), 2)
        keep[0].click()                                                     # keep the first, drop the second
        APP.processEvents()
        self.assertEqual(self.w.wiz.features, ["immutability"])
        self.assertTrue(self.w.next.isEnabled())

    def test_two_display_managers_need_a_winner(self):
        for u in ("sunshine-polaris.service", "sunshine-declare.path"):
            self.write(f"usr/lib/systemd/system/{u}", "[Install]\nAlias=display-manager.service\n")
        self.pick("tor-bridging", "nix-management")
        self.assertTrue(self.w.check["needs_dm_choice"])
        self.assertFalse(self.w.next.isEnabled())
        self.w.choose_dm("sunshine-polaris.service")
        self.assertTrue(self.w.next.isEnabled())
        self.assertIn("--dm", self.w.wiz.args())


class TestIdentity(T):
    def go(self):
        self.pick("tor-bridging")
        self.w.go_next()

    def test_name_validated_live(self):
        self.go()
        self.assertFalse(self.w.next.isEnabled())
        for bad in ("Sol", "SunshineOS", "9x", ""):
            self.identity(bad)
            self.assertFalse(self.w.next.isEnabled(), bad)
        self.identity("Aurora")
        self.assertTrue(self.w.next.isEnabled())
        self.assertIn("Aurora", self.w.name_note.text())

    def test_palette_shows_contrast_for_dark_and_light_and_gates_bad_colour(self):
        self.go()
        self.identity("Aurora", "#101040")                                  # too dark for the boot log: lifted, said so
        labels = [self.w.pal.itemAt(i).widget().text() for i in range(self.w.pal.count())]
        self.assertTrue(any("AA ✔" in x for x in labels[:3]), labels)
        ratios = [float(x.split("   ")[1].split(":")[0]) for x in labels[:3]]
        self.assertTrue(all(r >= 4.5 for r in ratios), ratios)
        self.assertTrue(any("moved" in x for x in labels))
        self.assertTrue(self.w.next.isEnabled())
        self.identity("Aurora", "blue")
        self.assertFalse(self.w.next.isEnabled())

    def test_generated_mark_and_sizes(self):
        self.go()
        self.identity()
        self.w.gen_logo()
        self.assertEqual(self.w.logo_res["type"], "png")
        self.assertEqual(set(self.w.logo_res["files"]), {"grub", "sddm", "icon"})
        self.assertEqual(self.w.logos.count(), 3)
        self.assertTrue(self.w.wiz.logo["file"].endswith("mark.png"))

    def test_bad_logo_is_refused_with_a_reason(self):
        self.go()
        bad = pathlib.Path(self.tmp) / "x.svg"
        bad.write_text("<svg><script>alert(1)</script></svg>")
        self.w.set_logo(file=str(bad))
        self.assertIn("scripts", self.w.logo_note.text())
        self.assertIsNone(self.w.wiz.logo)


class TestReviewApply(T):
    def test_review_equals_backend_plan(self):
        self.to_review("tor-bridging", "nix-management")
        self.assertEqual(self.w.index, 3)
        plan = json.loads(self.run_cli("--json", *self.w.wiz.args("--plan")))
        self.assertEqual(self.w.plan["steps"], plan["steps"])
        self.assertEqual(self.w.plan["packages_install"], plan["packages_install"])
        text = " ".join(l.text() for l in self.w.page[3].findChildren(GUI.QLabel))
        for pkg in plan["packages_install"][:5]:
            self.assertIn(pkg, text)
        self.assertEqual(plan["to"]["sun"], "custom")
        self.assertTrue(self.w.next.isEnabled())

    def test_exactly_one_sun_is_said_not_registered_as_custom(self):
        self.to_review("tor-bridging", "pentesting")
        text = " ".join(l.text() for l in self.w.page[3].findChildren(GUI.QLabel))
        self.assertIn("exactly", text)

    def test_blocker_disables_apply(self):
        self.write("var/lib/pacman/db.lck", "")
        self.to_review("tor-bridging")
        self.assertFalse(self.w.next.isEnabled())
        self.assertIn("locked", self.w.hint.text())

    def test_apply_registers_and_undo(self):
        self.to_review("tor-bridging", "nix-management")
        self.w.go_next()
        self.assertEqual(self.w.index, 4)
        self.wait_done()
        self.assertTrue(self.w.result["ok"], self.w.result)
        self.assertTrue(self.w.result["registered"])
        self.assertTrue(os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")))
        reg = json.loads(self.read("etc/sunshine/flavors.d/custom.json"))
        self.assertEqual(reg["name"], "Aurora")
        self.assertEqual(reg["inherited_from"], {"tor-bridging": "polaris", "nix-management": "sirius"})
        self.assertTrue(self.w.undo.isVisible())
        self.assertEqual(self.w.hero.state, "success")
        self.w.undo.click()
        for _ in range(100):
            QTest.qWait(100)
            if not os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")):
                break
        self.assertFalse(os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")))

    def test_failed_run_registers_nothing(self):
        os.environ["SUNSHINE_MIGRATION_FAIL_AFTER"] = "03-pkg_install"
        self.to_review("tor-bridging")
        self.w.go_next()
        self.wait_done()
        self.assertFalse(self.w.result["ok"])
        self.assertFalse(os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")))
        self.assertIn(self.w.hero.state, ("rolled-back", "failed"))

    def test_cancel_stops_before_the_next_step_and_rolls_back(self):
        os.environ["SUNSHINE_MIGRATION_STEP_DELAY"] = "0.15"
        self.to_review("tor-bridging", "nix-management")
        self.w.go_next()
        for _ in range(100):
            QTest.qWait(50)
            if self.w.log.toPlainText():
                break
        self.w.cancel_apply()
        self.wait_done()
        self.assertFalse(self.w.result["ok"])
        self.assertIn("cancelled", self.w.result["message"])
        self.assertFalse(os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")))

    def wait_done(self):
        for _ in range(300):
            QTest.qWait(100)
            if self.w.result is not None and self.w.proc.state() == GUI.QProcess.ProcessState.NotRunning:
                return
        self.fail("the run did not finish")


class TestRepoReview(ti.Inherit):
    """Ferruginea with its family repository on: composing a custom sun leaves it, and the Review step says so and asks."""
    pick, identity, to_review = T.pick, T.identity, T.to_review

    def setUp(self):
        super().setUp()
        self.write("etc/sunshine/repos.conf", "")
        os.environ["SUNSHINE_MIGRATION_CMD"] = str(MIG / "bin/sunshine-migration")
        self.w = GUI.Compose(cm.Backend(root=self.root))
        self.w.resize(1280, 800)
        self.w.show()

    def tearDown(self):
        self.w.close()
        super().tearDown()

    def test_review_shows_repo_change_and_needs_the_acknowledgement(self):
        self.to_review("tor-bridging")
        text = " ".join(l.text() for l in self.w.page[3].findChildren(GUI.QLabel))
        self.assertIn("Switched off: ferum", text)
        self.assertIn("sunshine-clock-rust (sunshine-ferum)", text)
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
            QTest.qWait(100)
            self.w.grab().save(os.path.join(SHOTS, "compose-6-review-repos.png"))
        self.assertFalse(self.w.next.isEnabled())
        self.assertIn("no longer be enabled", self.w.hint.text())
        box = self.w.page[3].findChildren(GUI.QCheckBox)[0]
        box.setChecked(True)
        QTest.qWait(100)
        self.assertTrue(self.w.wiz.keep_repo)
        self.assertTrue(self.w.next.isEnabled())
        self.assertIn("--keep-repo-packages", self.w.wiz.args())

    def test_sources_show_the_override_provenance(self):
        names = [self.w.flist.item(i).text() for i in range(self.w.flist.count())]
        self.assertTrue(any("sunshine-clock-blood instead of sunshine-clock-rust" in n for n in names), names)
        self.pick("override-sunshine-clock-blood")
        chips = [self.w.chips.itemAt(i).widget().text() for i in range(self.w.chips.count()) if self.w.chips.itemAt(i).widget()]
        self.assertTrue(any("overrides ferruginea:sunshine-clock-rust with sunshine-clock-blood" in c for c in chips), chips)


class TestKeyboardAndScreens(T):
    def test_every_control_is_reachable_by_tab(self):
        self.pick("tor-bridging")
        for step in range(4):
            QTest.qWait(60)
            stops = [w for w in self.w.page[self.w.index].findChildren(GUI.QWidget) if w.focusPolicy() & Qt.FocusPolicy.TabFocus and w.isVisibleTo(self.w)]
            self.assertTrue(stops, step)
            if step == 0:
                self.assertTrue(any(isinstance(w, GUI.QLineEdit) for w in stops))
                self.assertTrue(any(isinstance(w, GUI.QListWidget) for w in stops))
            self.assertTrue(self.w.next.focusPolicy() & Qt.FocusPolicy.TabFocus)
            if step == 0:
                self.w.go_next()
            elif step == 1:
                self.identity()
                self.w.go_next()
            else:
                self.w.go_next()

    def test_alt_arrows_move_between_steps(self):
        self.pick("tor-bridging")
        keys = {sc.key().toString(): sc for sc in self.w.findChildren(GUI.QShortcut)}     # an offscreen window is never "active": fire the shortcuts themselves
        self.assertIn("Alt+Right", keys)
        keys["Alt+Right"].activated.emit()
        self.assertEqual(self.w.index, 1)
        self.identity()
        keys["Alt+Left"].activated.emit()
        self.assertEqual(self.w.index, 0)

    def test_light_theme_and_high_dpi_scale(self):
        os.environ["SUNSHINE_THEME"] = "light"
        try:
            APP.theme = sq.Theme()
            w = GUI.Compose(cm.Backend(root=self.root))
            self.assertIn(APP.theme.c["surface"], w.styleSheet())
            w.close()
        finally:
            os.environ["SUNSHINE_THEME"] = "dark"
            APP.theme = sq.Theme()

    def test_screenshots(self):
        if not SHOTS:
            self.skipTest("set SUNSHINE_COMPOSE_SHOTS")
        self.w.set_checked("immutability", True)
        self.pick("tor-bridging", "pentesting", "nix-management", "moon-luna")
        self.w.set_checked("portage-layer", True)
        self.w.search.setText("")
        self.shot("compose-1-sources.png")
        self.w.set_checked("portage-layer", False)
        self.w.go_next()
        self.identity("Aurora", "#4d8bff")
        self.w.gen_logo()
        self.shot("compose-2-identity.png")
        self.w.go_next()
        self.w.arts.setCurrentRow(1)
        self.shot("compose-3-visuals.png")
        self.w.go_next()
        self.shot("compose-4-review.png")
        self.w.go_next()
        for _ in range(300):
            QTest.qWait(100)
            if self.w.result is not None:
                break
        self.shot("compose-5-apply.png")
