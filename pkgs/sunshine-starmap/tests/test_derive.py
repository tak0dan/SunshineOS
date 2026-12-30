"""Every Arch Sun is Sol plus a delta: parents, inherited lists, the one place the effective Sun is computed, derived stability."""
import glob, importlib.machinery, importlib.util, json, os, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FLAVORS = os.path.join(HERE, "..", "flavors")
os.environ["SUNSHINE_FLAVORS"] = FLAVORS
loader = importlib.machinery.SourceFileLoader("sunshine_flavor_derive", os.path.join(HERE, "..", "bin", "sunshine-flavor"))
spec = importlib.util.spec_from_loader(loader.name, loader)
SF = importlib.util.module_from_spec(spec); loader.exec_module(SF)
RAW = {d["id"]: d for d in (json.load(open(p)) for p in glob.glob(f"{FLAVORS}/*.json"))}
EVIDENCE = json.load(open(os.path.join(HERE, "..", "evidence.json")))
LISTS = ("packages", "sunshine", "apps")
UNEVIDENCED = {"priorus"}       # flagged stable on main without a result on file (docs/STABLE-CRITERIA.md, 2026-12-25): remove it from here when evidence lands or the flag goes back to beta


class Derive(unittest.TestCase):
    def test_every_arch_sun_descends_from_sol(self):
        for i, d in RAW.items():
            if d.get("base") or d.get("package_backend", "arch") != "arch" or i == "sol":
                continue
            ch = SF.chain(RAW, i)
            self.assertEqual(ch[-1], "sol", f"{i}: chain {ch} does not end at sol (add `parent`)")
        self.assertEqual(SF.chain(RAW, "sangvinius"), ["sangvinius", "ferruginea", "sol"])

    def test_a_child_repeats_nothing_of_its_ancestors(self):
        for i, d in RAW.items():
            anc = [RAW[a] for a in SF.chain(RAW, i)[1:]]
            for k in LISTS:
                dup = set(d.get(k, [])) & {x for a in anc for x in a.get(k, [])}
                self.assertEqual(dup, set(), f"{i}.{k} repeats what its parent already brings: remove it")

    def test_effective_lists_are_parent_first_without_the_parents_identity(self):
        eff = SF.flavors()
        s = eff["sangvinius"]["sunshine"]
        self.assertIn("sunshine-ferum-tools", s)                              # the parent's tools come with the child
        self.assertNotIn("sunshine-art-ferruginea", s); self.assertNotIn("sunshine-edition-ferruginea", s)
        self.assertIn("sunshine-art-sangvinius", s)
        self.assertEqual(len(s), len(set(s)))
        self.assertEqual(eff["sol"]["desktop_selection"], eff["ferruginea"]["desktop_selection"])

    def test_remove_and_defaults_and_cycles(self):
        known = {"a": {"id": "a", "packages": ["x", "y"], "desktop_selection": {"primary": "p"}}, "b": {"id": "b", "parent": "a", "packages": ["z"], "remove": {"packages": ["x"]}}}
        eff = SF.inherit(known)
        self.assertEqual(eff["b"]["packages"], ["y", "z"]); self.assertEqual(eff["b"]["desktop_selection"], {"primary": "p"})
        self.assertEqual(eff["a"]["packages"], ["x", "y"])
        known["a"]["parent"] = "b"                                              # a cycle ends the chain, it does not hang
        self.assertEqual(sorted(SF.inherit(known)["a"]["packages"]), ["x", "y", "z"])


class Stability(unittest.TestCase):
    def test_a_stable_flag_needs_evidence_and_a_child_never_beats_its_parent(self):
        for i, d in RAW.items():
            if d.get("stability") != "stable":
                continue
            has = SF.effective_stability(RAW, i, EVIDENCE) == "stable"
            self.assertEqual(has, i not in UNEVIDENCED, f"{i}: flag stable, evidence {'on file' if has else 'missing'} (evidence.json; UNEVIDENCED in this test)")
        order = SF.LEVELS.index
        for i, d in RAW.items():
            p = d.get("parent")
            if p in RAW and SF.effective_stability(RAW, p, EVIDENCE) != "stable":
                self.assertLess(order(SF.effective_stability(RAW, i, EVIDENCE)), order("stable"), i)

    def test_sol_has_both_firmwares_on_file_and_the_rest_only_installs(self):
        text = " ".join(EVIDENCE["sol"]["matrix"])
        self.assertIn("BIOS", text); self.assertIn("UEFI", text)
        for i, e in EVIDENCE.items():
            if i != "sol" and not i.startswith("_"):
                self.assertTrue(e.get("installs") or e.get("delta"), i)
                self.assertTrue(i in RAW, f"evidence for an unknown Sun {i}")

    def test_the_rule_on_a_toy_tree(self):
        k = {"r": {"stability": "stable"}, "c": {"parent": "r", "stability": "stable"}, "d": {"parent": "c", "stability": "beta"}}
        self.assertEqual(SF.effective_stability(k, "r", {}), "beta")                                  # no matrix: not stable
        self.assertEqual(SF.effective_stability(k, "c", {"r": {"matrix": ["x"]}}), "beta")            # parent stable, child has no delta tests
        self.assertEqual(SF.effective_stability(k, "c", {"r": {"matrix": ["x"]}, "c": {"delta": ["t"]}}), "stable")
        self.assertEqual(SF.effective_stability(k, "c", {"c": {"delta": ["t"]}}), "beta")             # delta tests do not replace the parent's matrix
        self.assertEqual(SF.effective_stability(k, "d", {"r": {"matrix": ["x"]}, "c": {"delta": ["t"]}}), "beta")


if __name__ == "__main__":
    unittest.main()
