"""The compose backend contract (check, palette, name, logo preview, plan, events, cancel) and the terminal screen. No Qt here."""
import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest

from helpers import Base, HERE
import test_inherit as ti
from sunshine_migration import cli, compose_model as cm, compose_tui as tui, model

BIN = os.path.join(HERE, "..", "bin", "sunshine-migration")


class Contract(Base):
    def test_check_lists_each_feature_once_with_its_sun(self):
        r = self.json("compose", "--check", "--features", "tor-bridging,pentesting,tor-bridging,nix-management", "--moons", "luna")
        self.assertEqual(r["order"], ["tor-bridging", "pentesting", "nix-management", "moon-luna"])
        self.assertEqual(r["inherited"], {"tor-bridging": "polaris", "pentesting": "polaris", "nix-management": "sirius"})
        self.assertEqual((r["conflicts"], r["errors"], r["needs_dm_choice"]), ([], [], False))

    def test_check_names_both_sides_of_a_conflict_once(self):
        r = self.json("compose", "--check", "--features", "immutability,portage-layer")
        self.assertEqual(len(r["conflicts"]), 1)
        self.assertEqual({r["conflicts"][0]["a"], r["conflicts"][0]["b"]}, {"immutability", "portage-layer"})
        self.assertTrue(r["conflicts"][0]["why"])

    def test_check_unknown_and_empty(self):
        self.assertIn("unknown add-on 'nope'", self.json("compose", "--check", "--features", "nope")["errors"][0])
        self.assertEqual(self.json("compose", "--check", "--features", "")["order"], [])

    def test_check_finds_two_display_managers(self):
        for u in ("sunshine-polaris.service", "sunshine-declare.path"):
            self.write(f"usr/lib/systemd/system/{u}", "[Install]\nAlias=display-manager.service\n")
        r = self.json("compose", "--check", "--features", "tor-bridging,nix-management")
        self.assertTrue(r["needs_dm_choice"])
        self.assertEqual(sorted(r["display_managers"]), ["sunshine-declare.path", "sunshine-polaris.service"])

    def test_check_changes_nothing(self):
        before = self.tree()
        self.json("compose", "--check", "--features", "tor-bridging")
        self.json("look", "palette", "--primary", "#4d8bff")
        self.assertEqual(self.tree(), before)

    def test_palette_numbers_pass_for_any_colour_and_say_what_moved(self):
        for c in ("#101040", "#ffffff", "#000000", "#4d8bff", "#e8ff00", "polaris"):
            r = self.json("look", "palette", "--primary", c)
            self.assertTrue(r["ok"], c)
            self.assertTrue(all(v >= 4.5 for v in r["contrast"].values()), (c, r["contrast"]))
        self.assertTrue(self.json("look", "palette", "--primary", "#101040")["notes"])
        self.assertFalse(self.json("look", "palette", "--primary", "red")["ok"])

    def test_name_rules(self):
        self.assertTrue(self.json("look", "check-name", "--name", "Aurora 2")["ok"])
        for bad in ("Sol", "SunshineOS", "", "9x", "x" * 30):
            self.assertFalse(self.json("look", "check-name", "--name", bad)["ok"], bad)

    def test_logo_preview_sizes_generated_and_refusals(self):
        out = os.path.join(self.tmp, "o")
        r = self.json("look", "logo-preview", "--generate", "--primary", "#4d8bff", "--out", out)
        self.assertTrue(r["ok"])
        self.assertEqual(set(r["files"]), {"grub", "sddm", "icon"})
        from PIL import Image
        self.assertEqual({k: Image.open(v).size for k, v in r["files"].items()}, {"grub": (150, 150), "sddm": (128, 128), "icon": (256, 256)})
        r2 = self.json("look", "logo-preview", r["source"], "--out", os.path.join(self.tmp, "o2"))
        self.assertEqual(r2["type"], "png")
        evil = os.path.join(self.tmp, "e.svg")
        open(evil, "w").write("<svg><script>1</script></svg>")
        self.assertFalse(self.json("look", "logo-preview", evil, "--out", out)["ok"])
        txt = os.path.join(self.tmp, "a.txt")
        open(txt, "w").write("\x1b[38;2;1;2;3m#\x1b[0m\n")
        self.assertEqual(self.json("look", "logo-preview", txt, "--out", out), {"ok": True, "type": "txt", "source": txt, "files": {}})
        self.assertFalse(self.json("look", "logo-preview", "/nonexistent", "--out", out)["ok"])

    def test_art_is_independent_of_the_features(self):
        a = ("compose", "--plan", "--features", "tor-bridging", "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff")
        self.assertEqual(self.json(*a, "--art", "polaris")["to"]["look"]["sun"], "polaris")
        self.assertEqual(self.json(*a)["to"]["look"]["sun"], "sol")
        self.json(*a, "--art", "nothere", expect=3)

    def test_plan_flag_is_the_dry_run_plan_plus_blockers(self):
        a = ("compose", "--features", "tor-bridging", "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff")
        p = self.json(*a, "--plan")
        d = self.json(*a, "--dry-run")
        self.assertEqual({k: v for k, v in p.items() if k != "would_refuse"}, d)
        self.write("var/lib/pacman/db.lck", "")
        self.assertTrue(any("locked" in b for b in self.json(*a, "--plan")["would_refuse"]))

    def test_events_are_json_lines_ending_in_a_result(self):
        out = self.run_cli("compose", "--features", "tor-bridging", "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff", "--yes", "--events")
        evs = [json.loads(l) for l in out.splitlines()]
        self.assertTrue(all(isinstance(e, dict) for e in evs))
        steps = [e for e in evs if e["type"] == "step"]
        self.assertTrue(steps and steps[0]["state"] == "running" and steps[0]["of"] == len({s["id"] for s in steps}))
        self.assertEqual(evs[-1]["type"], "result")
        self.assertTrue(evs[-1]["ok"] and evs[-1]["registered"] and all(v["ok"] for v in evs[-1]["verify"]))
        self.assertEqual(sum(1 for e in steps if e["state"] == "done"), len({s["id"] for s in steps}))

    def test_failed_run_has_no_registration_and_a_failed_event(self):
        os.environ["SUNSHINE_MIGRATION_FAIL_AFTER"] = "03-pkg_install"
        out = self.run_cli("compose", "--features", "tor-bridging", "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff", "--yes", "--events", expect=1)
        evs = [json.loads(l) for l in out.splitlines()]
        self.assertTrue(any(e["type"] == "step" and e["state"] == "failed" for e in evs))
        self.assertFalse(evs[-1]["ok"] or evs[-1]["registered"])
        self.assertFalse(os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")))

    def test_cancel_line_on_stdin_stops_and_rolls_back(self):
        os.environ["SUNSHINE_MIGRATION_STEP_DELAY"] = "0.05"
        old, sys.stdin = sys.stdin, io.StringIO("cancel\n")
        try:
            out = self.run_cli("compose", "--features", "tor-bridging,pentesting", "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff", "--yes", "--events", expect=1)
        finally:
            sys.stdin = old
        res = json.loads(out.splitlines()[-1])
        self.assertIn("cancelled", res["message"])
        self.assertFalse(os.path.exists(self.p("etc/sunshine/flavors.d/custom.json")))

    def test_features_json_has_what_the_screens_list(self):
        rows = self.json("features")
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertTrue(all("source_name" in r and "services" in r for r in rows))

    def test_compose_without_features_is_still_refused_when_not_interactive(self):
        self.run_cli("compose", "--yes", expect=3)


class Repos(ti.Inherit):
    """The system is Ferruginea (family repository ferum on, two packages from it installed): composing a custom sun leaves ferum."""
    A = ("compose", "--features", "tor-bridging", "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff")

    def test_check_and_plan_say_what_happens_to_the_repositories(self):
        self.write("etc/sunshine/repos.conf", "")
        c = self.json("compose", "--check", "--features", "tor-bridging")
        self.assertEqual((c["repos"]["switch_off"], c["chain"], c["inherited"]), (["ferum"], [], {"tor-bridging": "polaris"}))
        pl = self.json(*self.A, "--plan")
        self.assertEqual({x["package"] for x in pl["packages_repo_lost"]}, {"sunshine-clock-rust", "sunshine-conflicts-rust"})
        self.assertTrue(any("would no longer be enabled" in b for b in pl["would_refuse"]))
        ok = self.json(*self.A, "--plan", "--keep-repo-packages")
        self.assertFalse(any("would no longer be enabled" in b for b in ok["would_refuse"]))
        w = cm.Wizard(); w.features, w.name = ["tor-bridging"], "Aurora"
        self.assertNotIn("--keep-repo-packages", w.args())
        w.keep_repo = True
        self.assertIn("--keep-repo-packages", w.args())

    def test_review_rows_show_repositories_lost_packages_overrides_and_the_chain(self):
        self.write("etc/sunshine/repos.conf", "")
        rows = dict(cm.plan_rows(self.json(*self.A, "--plan")))
        self.assertEqual(rows["Repositories"], ["Order: sunshine, sunshine-ferum, sunshine-sangvine", "Switched off: ferum"])
        self.assertEqual(sorted(rows["Packages from a repository that is no longer enabled"]), ["sunshine-clock-rust (sunshine-ferum)", "sunshine-conflicts-rust (sunshine-ferum)"])
        suns, feats = self.feats()
        sang = ",".join(model.sun_features(feats, "sangvinius"))
        pl = self.json("compose", "--plan", "--features", sang, "--look", "custom", "--name", "Aurora", "--primary", "#4d8bff")
        self.assertEqual(pl["to"]["sun"], "sangvinius")
        rows = dict(cm.plan_rows(pl))
        self.assertEqual(rows["Parent chain"], ["ferruginea → sangvinius"])
        self.assertEqual(rows["Overrides"], ["overrides ferruginea:sunshine-clock-rust with sunshine-clock-blood"])
        self.assertEqual(self.json("features")[[f["id"] for f in self.json("features")].index("override-sunshine-clock-blood")]["provenance"], rows["Overrides"][0])

    def test_tui_review_asks_before_leaving_a_repository(self):
        self.write("etc/sunshine/repos.conf", "")
        w = cm.Wizard(); w.features, w.name, w.primary = ["tor-bridging"], "Aurora", "#4d8bff"
        ui = Scripted(yesno=[True, True])
        self.assertTrue(tui.review(ui, cm.Backend(cmd=[BIN], root=self.root), w))
        self.assertTrue(w.keep_repo)
        self.assertIn("Switched off: ferum", [t for k, t in ui.shown if k == "yesno"][1])
        ui = Scripted(yesno=[False])
        w.keep_repo = False
        self.assertFalse(tui.review(ui, cm.Backend(cmd=[BIN], root=self.root), w))


class OneChain(unittest.TestCase):
    def test_only_model_chain_reads_the_parent_key(self):
        """Prepared for the multi-parent plan (docs/ALTAIR.md section 6): when `parent` may be a list, model.chain is the only place that changes."""
        import re
        lib = os.path.join(HERE, "..", "lib", "sunshine_migration")
        users = {f: len(re.findall(r'\.get\("parent"\)|\["parent"\]', open(os.path.join(lib, f)).read())) for f in os.listdir(lib) if f.endswith(".py")}
        self.assertEqual({f: n for f, n in users.items() if n}, {"model.py": 1})


class Model(unittest.TestCase):
    def test_wizard_args_and_dedup(self):
        w = cm.Wizard()
        w.toggle("a"); w.toggle("a", True); w.toggle("b"); w.toggle("m", moon=True); w.toggle("b", False)
        self.assertEqual((w.features, w.moons), (["a"], ["m"]))
        w.name, w.dm, w.logo = "Aurora", "x.service", {"file": "/tmp/l.png"}
        a = w.args("--plan")
        self.assertEqual(a[:5], ["compose", "--features", "a", "--moons", "m"])
        self.assertIn("--dm", a); self.assertIn("--logo", a); self.assertEqual(a[-1], "--plan")
        self.assertNotIn("--dm", w.source_args(dm=False))

    def test_provenance_line_groups_by_sun(self):
        self.assertEqual(cm.provenance_line({"a": "polaris", "b": "polaris", "c": "sirius"}, {"polaris": "Polaris", "sirius": "Sirius"}),
                         "Inherited from Polaris (a, b), Sirius (c)")
        self.assertEqual(cm.provenance_line({}, {}), "")

    def test_events_and_blockers(self):
        self.assertIsNone(cm.read_event("not json"))
        self.assertIsNone(cm.read_event("[1]"))
        self.assertEqual(cm.read_event('{"type":"from-the-future"}')["type"], "from-the-future")
        self.assertEqual(cm.blockers({"would_refuse": ["not root: run with sudo", "pacman is locked"]}), ["pacman is locked"])

    def test_apply_goes_through_pkexec_unless_root(self):
        os.environ.pop("SUNSHINE_COMPOSE_NO_PKEXEC", None)
        w = cm.Wizard()
        argv = cm.apply_argv(cm.Backend(cmd=["sm"]), w)
        self.assertEqual(argv[0] == "pkexec", os.geteuid() != 0)
        self.assertIn("--events", argv)


class Scripted:
    """The answers of a user, per kind of box; asking for more than were given fails the test."""

    def __init__(self, **a):
        self.a, self.shown = {k: list(v) for k, v in a.items()}, []

    def _next(self, k, text):
        self.shown.append((k, text))
        return self.a[k].pop(0)

    def checklist(self, text, items):
        return self._next("checklist", text)

    def menu(self, text, items):
        return self._next("menu", text)

    def inputbox(self, text, default=""):
        return self._next("inputbox", text)

    def yesno(self, text):
        return self._next("yesno", text)

    def msgbox(self, text):
        self.shown.append(("msgbox", text))


class Tui(Base):
    def be(self):
        return cm.Backend(cmd=[BIN], root=self.root)

    def test_all_steps_then_apply_registers(self):
        os.environ["SUNSHINE_COMPOSE_NO_PKEXEC"] = "1"
        ui = Scripted(checklist=[["tor-bridging", "nix-management", "moon-luna"]], yesno=[True, True], inputbox=["Sol", "Aurora", "red", "#4d8bff"],
                      menu=["generate", "polaris"])
        rc = tui.run(self.be(), ui)
        self.assertEqual(rc, 0, ui.shown[-2:])
        reg = json.load(open(self.p("etc/sunshine/flavors.d/custom.json")))
        self.assertEqual((reg["name"], reg["inherited_from"]), ("Aurora", {"tor-bridging": "polaris", "nix-management": "sirius"}))
        said = " ".join(t for k, t in ui.shown if k == "msgbox")
        self.assertIn("is the name of a built-in sun", said)          # the first name was refused with the backend's reason
        self.assertIn("Not a usable colour", said)
        self.assertIn("registered in the Starmap", said)
        self.assertTrue(any("Inherited from Polaris (tor-bridging), Sirius (nix-management)" in t for k, t in ui.shown if k == "yesno"))

    def test_conflict_asks_for_a_winner_then_moves_on(self):
        ui = Scripted(checklist=[["immutability", "portage-layer"]], menu=["immutability"])
        w = cm.Wizard()
        w.features = []
        # one round: the conflict is shown, the loser is unticked, the loop asks the checklist again; the second answer is the winner only
        ui.a["checklist"].append(["immutability"])
        ui.a["yesno"] = [False]
        self.assertFalse(tui.sources(ui, self.be(), w))
        self.assertEqual(w.features, ["immutability"])
        self.assertIn("immutability / portage-layer", [t for k, t in ui.shown if k == "menu"][0])

    def test_review_stops_on_a_blocker(self):
        self.write("var/lib/pacman/db.lck", "")
        w = cm.Wizard()
        w.features, w.name, w.primary = ["tor-bridging"], "Aurora", "#4d8bff"
        ui = Scripted(yesno=[True])
        self.assertFalse(tui.review(ui, self.be(), w))
        self.assertTrue(any("locked" in t for k, t in ui.shown if k == "msgbox"))

    def test_plain_questions_without_dialog(self):
        feed = iter(["1,2"])
        import builtins
        real = builtins.input
        builtins.input = lambda *_: next(feed)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(tui.Plain().checklist("t", [("a", "A", False), ("b", "B", False), ("c", "C", False)]), ["a", "b"])
        finally:
            builtins.input = real

    def test_dialog_wrapper_clears_every_box_but_the_infobox(self):
        log = os.path.join(self.tmp, "dialog.log")
        stub = os.path.join(self.tmp, "dialog")
        open(stub, "w").write(f"#!/bin/sh\necho \"$*\" >> {log}\ncase \"$*\" in *--checklist*) echo '\"a\" \"c\"';; *--yesno*) exit 1;; *) echo x;; esac\n")
        os.chmod(stub, 0o755)
        d = tui.Dialog(stub)
        self.assertEqual(d.checklist("t", [("a", "A", True), ("b", "B", False), ("c", "C", False)]), ["a", "c"])
        self.assertFalse(d.yesno("q"))
        d.run("--infobox", "wait", "5", "40")
        d.msgbox("m")
        lines = open(log).read().splitlines()
        self.assertTrue(all("--clear" in l for l in lines if "--infobox" not in l), lines)
        self.assertTrue(all("--clear" not in l for l in lines if "--infobox" in l), lines)
        self.assertTrue(all("--stdout" in l for l in lines))

    def test_cli_compose_tui_refuses_without_a_terminal(self):
        os.environ.pop("SUNSHINE_COMPOSE_SCRIPTED", None)
        self.run_cli("compose", "--tui", expect=3)


if __name__ == "__main__":
    unittest.main()
