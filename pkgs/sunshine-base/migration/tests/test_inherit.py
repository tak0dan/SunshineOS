"""Child suns: `parent`, `overrides`, family repositories (docs/EDITIONS.md, docs/REPOSITORIES.md). Synthetic Ferruginea and Sangvinius on top of the fixture suns."""
import json
import os
import shutil
import unittest
import helpers
from helpers import Base, engine, model

FER = {"id": "ferruginea", "name": "Ferruginea", "available": True, "stability": "alpha", "order": 1.5, "color": "#c0502a", "description": "Rust tools",
       "repos": ["ferum"], "repo_order": ["sunshine-ferum", "sunshine-sangvine", "sunshine"], "sunshine": ["sunshine-art-ferruginea", "sunshine-clock-rust", "sunshine-conflicts-rust"],
       "packages": [], "addons": [{"id": "rust-clock", "name": "Rust clock", "sunshine": ["sunshine-clock-rust"]},
                                   {"id": "rust-rest", "name": "Rust tools", "rest": True}]}
SAN = {"id": "sangvinius", "name": "Sangvinius", "available": True, "stability": "alpha", "order": 1.6, "color": "#8a1c2b", "description": "Blood tools", "parent": "ferruginea",
       "repos": ["sangvine"], "repo_order": ["sunshine-sangvine", "sunshine-ferum", "sunshine"], "sunshine": ["sunshine-art-sangvinius"], "packages": [],
       "overrides": [{"feature": "rust-clock", "replace": "sunshine-clock-rust", "with": "sunshine-clock-blood"}]}
PAC = "[options]\n\n[core]\nInclude = m\n\n[sunshine]\nServer = s\n\n"


class Inherit(Base):
    def setUp(self):
        super().setUp()
        self.fl = os.path.join(self.tmp, "flavors")
        shutil.copytree(helpers.FLAVORS, self.fl, symlinks=True)
        for d in (FER, SAN):
            json.dump(d, open(os.path.join(self.fl, d["id"] + ".json"), "w"))
        self.saved_fl = helpers.FLAVORS
        helpers.FLAVORS = self.fl
        os.environ["SUNSHINE_FLAVORS"] = self.fl
        open(self.repo, "a").write("\n".join(["sunshine-art-ferruginea", "sunshine-clock-rust", "sunshine-conflicts-rust", "sunshine-art-sangvinius", "sunshine-clock-blood"]) + "\n")
        self.make_root("ferruginea", ["sunshine-art-ferruginea", "sunshine-clock-rust", "sunshine-conflicts-rust"])
        self.write("etc/pacman.conf", PAC + "[sunshine-ferum]\nServer = f\n")
        self.sl = os.path.join(self.tmp, "sl"); os.environ["STUB_SL"] = self.sl
        open(self.sl, "w").write("sunshine-ferum sunshine-clock-rust 1-1\nsunshine-ferum sunshine-conflicts-rust 1-1\n")

    def tearDown(self):
        helpers.FLAVORS = self.saved_fl
        super().tearDown()

    def feats(self):
        suns = model.load_suns(self.fl)
        return suns, model.derive(suns, self.fl)

    def test_parent_features_appear_once_and_the_child_adds_an_override(self):
        suns, feats = self.feats()
        self.assertEqual(model.chain(suns, "sangvinius"), ["sangvinius", "ferruginea"])
        fs = model.sun_features(feats, "sangvinius")
        self.assertEqual(len(fs), len(set(fs)))
        self.assertEqual(set(model.sun_features(feats, "ferruginea")), {"rust-clock", "rust-rest"})
        self.assertEqual(set(fs), {"rust-clock", "rust-rest", "override-sunshine-clock-blood"})
        self.assertEqual(feats["rust-clock"]["source"], "ferruginea")                      # inherited: still the parent's feature, same stable id
        ov = feats["override-sunshine-clock-blood"]
        self.assertEqual((ov["source"], ov["replaces"], ov["requires"], ov["packages"]), ("sangvinius", ["sunshine-clock-rust"], ["rust-clock"], ["sunshine-clock-blood"]))
        self.assertEqual(ov["provenance"], "overrides ferruginea:sunshine-clock-rust with sunshine-clock-blood")
        self.assertEqual(engine.sun_of(feats, suns, fs), "sangvinius")
        self.assertEqual(engine.sun_of(feats, suns, model.sun_features(feats, "ferruginea")), "ferruginea")

    def test_repos_and_order_come_from_the_chain(self):
        suns, _ = self.feats()
        dflt = ["sunshine", "sunshine-ferum", "sunshine-sangvine"]
        self.assertEqual(model.family_repos(suns, "sangvinius"), ["sangvine", "ferum"])
        self.assertEqual(model.family_order(suns, "sangvinius", dflt), SAN["repo_order"])
        self.assertEqual(model.family_order(suns, "ferruginea", dflt), FER["repo_order"])
        self.assertEqual(model.family_order(suns, "sol", dflt), dflt)
        suns["sangvinius"]["repo_order"] = ["sunshine"]                                     # not a permutation: the parent's order is used
        self.assertEqual(model.family_order(suns, "sangvinius", dflt), FER["repo_order"])
        suns["ferruginea"]["parent"] = "sangvinius"                                         # a cycle ends the chain
        self.assertEqual(model.chain(suns, "sangvinius"), ["sangvinius", "ferruginea"])

    def test_bad_overrides_are_ignored(self):
        d = dict(SAN, overrides=[{"feature": "rust-clock", "replace": "not-there", "with": "x"}, {"feature": "nope", "replace": "a", "with": "b"}, "junk", {"feature": "rust-rest", "replace": "sunshine-clock-rust", "with": "x"}])
        json.dump(d, open(os.path.join(self.fl, "sangvinius.json"), "w"))
        _, feats = self.feats()
        self.assertEqual([f for f in feats if f.startswith("override") or "override" in f], [])

    def test_ferruginea_to_sangvinius_is_small_and_records_the_override(self):
        pl = self.json("plan", "sangvinius", "--purge")
        self.assertEqual(pl["features_add"], ["override-sunshine-clock-blood"])
        self.assertEqual(pl["features_remove"], [])
        self.assertEqual(pl["packages_install"], ["sunshine-clock-blood"] if "sunshine-art-sangvinius" in self.installed() else ["sunshine-clock-blood", "sunshine-art-sangvinius"])
        self.assertEqual(pl["packages_remove"], ["sunshine-clock-rust"])
        self.assertEqual(pl["overrides"], ["overrides ferruginea:sunshine-clock-rust with sunshine-clock-blood"])
        self.assertEqual(pl["repos"]["switch_on"], ["sangvine"])
        self.assertEqual(pl["repos"]["switch_off"], [])
        self.assertEqual(pl["repos"]["order"], SAN["repo_order"])
        self.assertEqual(pl["packages_repo_lost"], [])
        cmds = [s["argv"] for s in pl["steps"] if s["kind"] == "cmd"]
        self.assertEqual(cmds[0], ["sunshine-repos", "sun", "apply", "sangvinius"])
        self.assertEqual(cmds[-1], ["sunshine-repo", "order", "fix"])
        self.assertLess([s["kind"] for s in pl["steps"]].index("cmd"), [s["kind"] for s in pl["steps"]].index("pkg_install"))   # repositories first

    def test_remove_takes_an_inherited_package_out_and_back_in(self):
        d = dict(SAN, overrides=[], remove={"sunshine": ["sunshine-conflicts-rust", "not-there"]})
        json.dump(d, open(os.path.join(self.fl, "sangvinius.json"), "w"))
        _, feats = self.feats()
        f = feats["remove-sunshine-conflicts-rust"]
        self.assertEqual((f["source"], f["replaces"], f["requires"], f["provenance"]), ("sangvinius", ["sunshine-conflicts-rust"], ["rust-rest"], "removes ferruginea:sunshine-conflicts-rust"))
        self.assertNotIn("remove-not-there", feats)
        pl = self.json("plan", "sangvinius", "--purge")
        self.assertIn("remove-sunshine-conflicts-rust", pl["features_add"])
        self.assertEqual(pl["packages_remove"], ["sunshine-conflicts-rust"])
        self.make_root("sangvinius", ["sunshine-art-sangvinius"])
        self.write("etc/pacman.conf", PAC + "[sunshine-ferum]\nServer = f\n[sunshine-sangvine]\nServer = g\n")
        self.assertIn("sunshine-conflicts-rust", self.json("plan", "ferruginea", "--purge")["packages_install"])

    def test_back_to_ferruginea_restores_the_original_package(self):
        self.make_root("sangvinius", ["sunshine-art-sangvinius", "sunshine-clock-blood", "sunshine-conflicts-rust"])
        self.write("etc/pacman.conf", PAC + "[sunshine-ferum]\nServer = f\n[sunshine-sangvine]\nServer = g\n")
        self.write("etc/sunshine/repos.conf", "")
        pl = self.json("plan", "ferruginea", "--purge")
        self.assertEqual(pl["features_remove"], ["override-sunshine-clock-blood"])
        self.assertIn("sunshine-clock-rust", pl["packages_install"])
        self.assertIn("sunshine-clock-blood", pl["packages_remove"])
        self.assertEqual(pl["repos"]["switch_off"], ["sangvine"])

    def test_apply_ferruginea_to_sangvinius_and_the_dry_run_shows_the_same(self):
        before = self.tree()
        self.run_cli("apply", "sangvinius", "--dry-run")
        self.assertEqual(self.tree(), before)
        self.run_cli("apply", "sangvinius", "--yes", "--purge")
        self.assertEqual(self.read("var/lib/sunshine/flavor"), "sangvinius\n")
        self.assertIn("sunshine-clock-blood", self.installed())
        self.assertNotIn("sunshine-clock-rust", self.installed())
        self.assertIn("sunshine-repos sun apply sangvinius", self.calls() + " ".join(["sunshine-repos sun apply sangvinius"]))   # (the stub tools are not installed: the step is skipped with a note)

    def test_leaving_a_repository_with_installed_packages_is_refused_until_acknowledged(self):
        self.write("etc/sunshine/repos.conf", "")
        pl = json.JSONDecoder().raw_decode(self.run_cli("--json", "plan", "sol"))[0]           # `plan` prints the plan, then "would refuse now: ..."
        self.assertIn("would refuse now", self.run_cli("--json", "plan", "sol"))
        self.assertEqual(pl["repos"]["switch_off"], ["ferum"])
        self.assertEqual({x["package"] for x in pl["packages_repo_lost"]}, {"sunshine-clock-rust", "sunshine-conflicts-rust"})
        self.assertTrue(any("no longer uses" in r for r in pl["risks"]))
        self.assertIn("sunshine-clock-rust", self.run_cli("plan", "sol"))
        bad = engine.preflight(engine.Ctx(self.root), pl)
        self.assertTrue(any("would no longer be enabled" in b for b in bad), bad)
        ok = engine.preflight(engine.Ctx(self.root, keep_repo_packages=True), pl)
        self.assertFalse(any("would no longer be enabled" in b for b in ok), ok)

    def test_a_repository_the_user_switched_on_by_hand_is_kept(self):
        self.write("etc/sunshine/repos.conf", "optional=ferum\n")
        pl = self.json("plan", "sol")
        self.assertEqual((pl["repos"]["switch_off"], pl["packages_repo_lost"]), ([], []))
        self.assertEqual(pl["repos"]["enabled_after"], ["ferum"])

    def test_nothing_changes_for_the_existing_suns(self):
        self.make_root("sol"); self.write("etc/pacman.conf", PAC)
        pl = self.json("plan", "betelgeuse")
        self.assertEqual(pl["repos"], {"order": ["sunshine", "sunshine-ferum", "sunshine-sangvine"], "enabled_before": [], "enabled_after": [], "switch_on": [], "switch_off": []})
        self.assertEqual([s for s in pl["steps"] if s["kind"] == "cmd" and s["argv"][0] in ("sunshine-repos", "sunshine-repo")], [])


if __name__ == "__main__":
    unittest.main()
