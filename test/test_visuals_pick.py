"""Property tests for the visuals picker: contrast targets hold for every Sun and mode, output is deterministic and complete,
and an image-derived palette may take part in the pool."""
import json, os, pathlib, sys, unittest
REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools/visuals"))
if not os.path.isdir(os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math"))):
    raise unittest.SkipTest("design-math is not available")
import pick
import designmath as d

CONSUMERS = ("sway", "xfce")


class PickerTests(unittest.TestCase):
    def test_every_slot_meets_its_contrast_for_every_sun_and_mode(self):
        for name in CONSUMERS:
            for sun in pick.sun_colors():
                for mode in ("dark", "light"):
                    _, values, slots = pick.consumer(name, sun, mode)
                    for slot, spec in slots.items():
                        if spec.get("on"):
                            ratio = d.contrast(values[slot], values[spec["on"]])
                            self.assertGreaterEqual(ratio, spec["min_contrast"] - 1e-9, (name, sun, mode, slot, ratio))

    def test_deterministic_and_filled(self):
        for name in CONSUMERS:
            a = pick.consumer(name, "sol", "dark")[0]
            self.assertEqual(a, pick.consumer(name, "sol", "dark")[0])
            self.assertNotIn("{{", a)

    def test_surfaces_follow_the_mode(self):
        dark = pick.consumer("xfce", "sol", "dark")[1]["panel_bg"]
        light = pick.consumer("xfce", "sol", "light")[1]["panel_bg"]
        self.assertLess(d.parse(dark)[0], 0.5)
        self.assertGreater(d.parse(light)[0], 0.5)

    def test_accent_stays_near_the_sun_hue(self):
        for sun, seed in pick.sun_colors().items():
            accent = pick.consumer("sway", sun, "dark")[1]["accent"]
            if d.parse(seed)[1] > 0.04:                          # white Suns have no hue to keep
                self.assertLess(pick.hue_gap(accent, seed), 30, (sun, accent, seed))

    def test_image_palette_can_join_the_pool(self):
        pool = pick.build_pool("#ffc46b", True, {"image:primary": "#123456"})
        self.assertEqual(pool["image:primary"], "#123456")

    def test_missing_slot_is_an_error(self):
        with self.assertRaises(KeyError):
            pick.render("{{nope}}", {})


if __name__ == "__main__":
    unittest.main()
