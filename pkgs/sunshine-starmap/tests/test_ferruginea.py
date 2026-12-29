"""Ferruginea: the Rust Sun. Its flavor identity is derived by tools/make-ferruginea-art.py (design maths), so the child Sun
Sangvinius can inherit the ramp and override only the anchors; these tests keep flavor, art package and generator in step."""
import hashlib, importlib.util, json, os, re, unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(f"{HERE}/../../..")
FLAVORS = f"{HERE}/../flavors"


def flavor(name="ferruginea"):
    with open(f"{FLAVORS}/{name}.json", encoding="utf-8") as f:
        return json.load(f)


def generator():
    try:
        spec = importlib.util.spec_from_file_location("make_ferruginea_art", f"{REPO}/tools/make-ferruginea-art.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return mod
    except ImportError as e:   # design-math or numpy missing on this machine
        raise unittest.SkipTest(str(e))


class Identity(unittest.TestCase):
    def test_flavor_facts(self):
        f = flavor()
        self.assertTrue(f["available"] and f["network_required"])
        self.assertEqual(f["stability"], "alpha")              # no stable flag without install evidence
        self.assertEqual(f["connected_to"], ["sol"])
        self.assertEqual(f["repo_order"], ["sunshine-ferum", "sunshine-sangvine", "sunshine"])
        self.assertEqual(f["sunshine"], ["sunshine-art-ferruginea", "sunshine-edition-ferruginea", "sunshine-ferum-tools"])
        self.assertTrue(f["needs_network"].strip())
        self.assertTrue(2 <= len(f["features"]) <= 5)

    def test_order_leaves_the_next_slot_free_for_sangvinius(self):
        orders = sorted(flavor(n[:-5])["order"] for n in os.listdir(FLAVORS) if n.endswith(".json"))
        self.assertEqual(flavor()["order"], 13)
        self.assertEqual(flavor("sangvinius")["order"], 14)    # Sangvinius took the reserved slot: no renumbering, no code change (StarMap.cpp sorts by `order`)
        self.assertEqual(orders, list(range(1, 15)))

    def test_colours_are_the_design_maths_ones(self):
        g = generator(); rm = g.ramps(); ident = g.identity(rm)
        f = flavor()
        self.assertEqual((f["color"], f["accent"]), (ident["color"], ident["accent"]))
        self.assertEqual(f["palette"]["hues"], g.ANCHORS["hues"])
        self.assertEqual((f["palette"]["chroma"], f["palette"]["gray_chroma"]), (g.ANCHORS["chroma"], g.ANCHORS["gray_chroma"]))
        hues = g.ANCHORS["hues"]                               # the order of the identity: red < rust < rusted orange < orange
        self.assertTrue(hues["red"] < hues["rust"] < hues["rusted_orange"] < hues["orange"])

    def test_logo_is_deterministic_valid_svg_and_mono_is_flat(self):
        g = generator(); rm = g.ramps()
        svg = g.logo_svg(rm)
        self.assertEqual(svg, g.logo_svg(rm))
        ET.fromstring(svg); ET.fromstring(g.logo_svg(rm, mono=True))
        self.assertNotIn("filter", g.logo_svg(rm, mono=True))
        self.assertEqual(set(re.findall(r'fill="(#[0-9a-f]{6})"', g.logo_svg(rm, mono=True))) - {"#ffffff"}, set())


class ArtPackage(unittest.TestCase):
    def test_recipe(self):
        with open(f"{REPO}/pkgs/sunshine-art-ferruginea/PKGBUILD") as f:
            recipe = f.read()
        self.assertIn('"$startdir/IMAGES-LICENSE"', recipe)
        self.assertIn("LicenseRef-SunshineOS-Images", recipe)
        sums = re.search(r"sha256sums=\(([^)]*)\)", recipe).group(1).split()
        self.assertEqual(len(sums), 3 + 10)                    # three logos, five wallpapers in two sizes
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", s) for s in sums))

    def test_image_license_is_the_same_text_as_the_other_art_packages(self):
        def read(p):
            with open(f"{REPO}/pkgs/{p}/IMAGES-LICENSE", "rb") as f: return hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(read("sunshine-art-ferruginea"), read("sunshine-art-priorus"))


if __name__ == "__main__":
    unittest.main()
