import io, json, os, random, sys, unittest
from contextlib import redirect_stdout
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from test_unison import Base, read
from unison import design, tokens, cli
from unison.catalogue import UnisonError


class Derive(unittest.TestCase):
    def test_values_come_from_the_tokens(self):
        t = tokens.make("#f5a97f", 16)
        v = design.derive("#f5a97f", 16, True)
        self.assertEqual(v["appearance.accent_color"], t["color"]["dark"]["accent"])
        self.assertEqual(v["windows.gaps"], t["space"][-2])
        self.assertEqual(v["windows.corner_radius"], t["radius"][-1])
        self.assertEqual(v["appearance.font_size"], 12)
        self.assertEqual(v["windows.border_width"], 1)
        self.assertEqual(design.derive("#f5a97f", 16, False)["appearance.color_scheme"], "light")

    def test_every_value_passes_the_catalogue(self):
        from unison.catalogue import Catalogue
        cat = Catalogue()
        rng = random.Random(5)
        for _ in range(60):
            seed = "#%06x" % rng.randrange(1 << 24)
            for key, val in design.derive(seed, rng.choice([8, 12, 14, 16, 20, 32]), rng.random() < .5).items():
                cat.check(key, val)

    def test_bad_input(self):
        for seed, base in (("f5a97f", 16), ("#12", 16), (None, 16), ("#f5a97f", 7), ("#f5a97f", 33), ("#f5a97f", True)):
            with self.assertRaises(ValueError):
                design.derive(seed, base)

    def test_contrast_targets_on_random_seeds(self):
        rng = random.Random(11)
        for _ in range(120):
            seed = "#%06x" % rng.randrange(1 << 24)
            for dark in (True, False):
                for pair, ratio in design.contrast_report(seed, 16, dark):
                    self.assertGreaterEqual(ratio, design.TARGETS[pair] - 0.05, (seed, dark, pair))

    def test_palette_and_gui_tokens(self):
        css = design.palette_css("#f5a97f")
        self.assertEqual(len([l for l in css.splitlines() if l.startswith("@define-color sunshine_")]), 13)
        q = design.qml_tokens("#f5a97f")
        t = tokens.make("#f5a97f", 16)
        self.assertEqual((q["radius"], q["quick"], q["smooth"]), (t["radius"][0], t["motion"][16], t["motion"][256]))
        self.assertRegex(q["pane"], r"^#[0-9a-f]{6}$")

    def test_write_is_idempotent_and_clean(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            design.write_palette("#f5a97f", 16, True, d)
            first = {n: read(os.path.join(d, n)) for n in os.listdir(d)}
            design.write_palette("#f5a97f", 16, True, d)
            self.assertEqual(sorted(os.listdir(d)), ["design.json", "sunshine-colors.css"])
            self.assertEqual(first, {n: read(os.path.join(d, n)) for n in os.listdir(d)})
            self.assertEqual(json.loads(first["design.json"])["seed"], "#f5a97f")


class Cli(Base):
    def run_cli(self, *a):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(list(a))
        return code, out.getvalue()

    def test_print_only_changes_nothing(self):
        code, out = self.run_cli("design", "#f5a97f", "--report")
        self.assertIn("windows.gaps", out)
        self.assertIn("contrast text/surface", out)
        self.assertEqual(self.e.__class__().stacks[0]["settings"], {})

    def test_into_a_stack_then_plan_accepts(self):
        self.run_cli("stack", "add", "Look", "hyprland")
        self.run_cli("design", "#f5a97f", "--stack", "Look")
        self.assertEqual(self.e.__class__().stack("Look")["settings"]["windows.gaps"], tokens.make("#f5a97f", 16)["space"][-2])
        changes, _ = self.e.__class__().plan()
        self.assertTrue(any(c["key"] == "windows.gaps" and c["new"] == "8" for c in changes), changes)

    def test_bad_seed_is_reported(self):
        code, _ = self.run_cli("design", "nope")
        self.assertNotEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
