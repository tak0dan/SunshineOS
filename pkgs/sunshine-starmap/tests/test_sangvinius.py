"""Sangvinius: the Blood Sun, child of Ferruginea. Flavor, art package, edition package, palette and the repo rules, kept in step with the generator."""
import importlib.util, json, os, re, unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(f"{HERE}/../../..")
FLAVORS = f"{HERE}/../flavors"


def flavor(name="sangvinius"):
    with open(f"{FLAVORS}/{name}.json", encoding="utf-8") as f:
        return json.load(f)


def all_flavors():
    return {n[:-5]: flavor(n[:-5]) for n in os.listdir(FLAVORS) if n.endswith(".json")}


def generator():
    try:
        spec = importlib.util.spec_from_file_location("make_sangvinius_art", f"{REPO}/tools/make-sangvinius-art.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return mod
    except ImportError as e:   # design-math, numpy or Pillow missing on this machine
        raise unittest.SkipTest(str(e))


class Identity(unittest.TestCase):
    def test_flavor_facts(self):
        f = flavor()
        self.assertTrue(f["available"] and f["network_required"])
        self.assertEqual(f["stability"], "alpha")                # Blood is pre-alpha: no stable flag without evidence on file
        self.assertEqual((f["parent"], f["connected_to"], f["order"]), ("ferruginea", ["ferruginea"], 14))
        self.assertEqual(f["repos"], ["sangvine"])
        self.assertEqual(f["repo_order"], ["sunshine-sangvine", "sunshine-ferum", "sunshine"])
        self.assertTrue(f["needs_network"].strip())
        self.assertTrue(2 <= len(f["features"]) <= 5)
        orders = [d["order"] for d in all_flavors().values()]
        self.assertEqual(len(orders), len(set(orders)))          # no two Suns share a slot

    def test_colours_are_the_design_maths_ones(self):
        g = generator(); ident = g.identity(g.ramps()); f = flavor()
        self.assertEqual((f["color"], f["accent"]), (ident["color"], ident["accent"]))
        self.assertEqual(f["palette"]["hues"], g.ANCHORS["hues"])
        self.assertEqual((f["palette"]["chroma"], f["palette"]["gray_chroma"]), (g.ANCHORS["chroma"], g.ANCHORS["gray_chroma"]))
        h = g.ANCHORS["hues"]                                    # velvet < crimson (the seed is the deepest, the ramp names keep Ferruginea's order)
        self.assertTrue(h["velvet"] < h["blood"] < h["crimson"] < h["bright"])

    def test_every_sun_keeps_its_own_flags(self):
        # only these two carry family keys; every other Arch Sun is a plain child of Sol (docs/STABLE-CRITERIA.md)
        for name, d in all_flavors().items():
            if name not in ("ferruginea", "sangvinius"):
                self.assertFalse({"repos", "repo_order"} & set(d), name)
        self.assertEqual(flavor("ferruginea")["parent"], "sol")
        self.assertEqual(flavor("sangvinius")["parent"], "ferruginea")

    def test_logo_is_deterministic_valid_svg_and_mono_is_flat(self):
        g = generator(); rm = g.ramps()
        svg = g.logo_svg(rm)
        self.assertEqual(svg, g.logo_svg(rm))
        ET.fromstring(svg); mono = g.logo_svg(rm, mono=True); ET.fromstring(mono)
        self.assertEqual(set(re.findall(r'fill="(#[0-9a-f]{6})"', mono)) - {"#ffffff", "#000000"}, set())


class Packages(unittest.TestCase):
    def read(self, rel):
        with open(f"{REPO}/{rel}", encoding="utf-8") as f:
            return f.read()

    def test_every_package_of_the_flavor_exists(self):
        for pkg in flavor()["sunshine"]:
            self.assertTrue(os.path.exists(f"{REPO}/pkgs/{pkg}/PKGBUILD"), pkg)

    def test_art_recipe(self):
        recipe = self.read("pkgs/sunshine-art-sangvinius/PKGBUILD")
        self.assertIn('"$startdir/IMAGES-LICENSE"', recipe)
        self.assertIn("LicenseRef-SunshineOS-Images", recipe)
        sums = re.search(r"sha256sums=\(([^)]*)\)", recipe).group(1).split()
        self.assertEqual(len(sums), 3 + 10)                      # three logos, five wallpapers in two sizes; a plain unquoted list
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", s) for s in sums))
        self.assertRegex(recipe, r"_art_commit=[0-9a-f]{40}")
        self.assertIn(re.search(r"_art_commit=([0-9a-f]{40})", recipe).group(1), self.read("sunshineos_suns_logos.json"))

    def test_edition_installs_the_chain_dropin_and_nothing_else_changes_the_original_chain(self):
        ed = self.read("pkgs/sunshine-edition-sangvinius/PKGBUILD")
        self.assertIn('"$pkgdir/etc/sunshine/ports.chain.d/50-blood.chain"', ed)
        self.assertIn("'sunshine-rust-switch'", ed)
        chain = [l for l in self.read("pkgs/sunshine-edition-sangvinius/50-blood.chain").splitlines() if l.strip() and not l.startswith("#")]
        self.assertEqual(chain, ["blood rust"])
        self.assertNotIn("ports.chain'", ed.replace("ports.chain.d", ""))   # the base file belongs to sunshine-rust-switch: no file conflict

    def test_blood_ports_of_the_flavor_override_every_rust_twin(self):
        tools = {t["id"]: t for t in json.loads(self.read("pkgs/sunshine-ferum-tools/tools.json"))["tools"]}
        blood = {p[:-6] for p in flavor()["sunshine"] if p.endswith("-blood")}
        self.assertTrue(blood)
        for t in blood:
            self.assertEqual(tools[t]["blood_override"], f"overrides ferruginea:{t}-rust with {t}-blood", t)
        # a preview port (not yet in the shim's tools.list, docs/SANGVINIUS.md) is not offered by the flavor until a release round
        wired = set(self.read("pkgs/sunshine-rust-switch/tools.list").split())
        self.assertEqual({k for k, t in tools.items() if t["blood_override"] and k in wired}, blood)

    def test_blood_lang_is_opt_in_only(self):
        f = flavor()
        # a member of the Sun's list (the schema wants addon packages listed) but only installed with its own addon
        self.assertIn("sunshine-blood-lang", f["sunshine"])
        self.assertEqual([a["id"] for a in f["addons"] if a.get("rest")], ["blood-tools"])
        self.assertEqual([a["sunshine"] for a in f["addons"] if a["id"] == "blood-lang"], [["sunshine-blood-lang"]])
        self.assertTrue(os.path.exists(f"{REPO}/pkgs/sunshine-blood-lang/PKGBUILD"))


class Palette(unittest.TestCase):
    def test_tokens_check_includes_every_sun_incl_ferruginea_and_sangvinius(self):
        try:
            spec = importlib.util.spec_from_file_location("dt", f"{REPO}/tools/design-tokens.py")
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        except ImportError as e:
            raise unittest.SkipTest(str(e))
        o = m.build()
        self.assertEqual(len(o["suns"]), len(all_flavors()))
        self.assertIn("sangvinius", o["suns"]); self.assertIn("ferruginea", o["suns"])
        self.assertEqual(m.check(o), [])


if __name__ == "__main__":
    unittest.main()
