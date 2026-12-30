import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class InstallMethods(unittest.TestCase):
    def test_manifest_covers_every_sun_and_uses_known_methods(self):
        with open(os.path.join(ROOT, "install-methods.json"), encoding="utf-8") as source:
            manifest = json.load(source)
        flavors = {}
        for name in os.listdir(os.path.join(ROOT, "flavors")):
            if name.endswith(".json"):
                with open(os.path.join(ROOT, "flavors", name), encoding="utf-8") as source:
                    flavors[name[:-5]] = json.load(source)
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["stability_levels"], ["stable", "beta", "alpha", "preview"])
        self.assertIn(manifest["default_stability"], manifest["stability_levels"])
        self.assertEqual(set(manifest["suns"]), set(flavors))
        self.assertIn("offline", manifest["suns"]["sol"])
        self.assertIn("online", manifest["suns"]["eirwen"])
        self.assertEqual(manifest["suns"]["eirwen"], ["online"])
        self.assertEqual(manifest["suns"]["sirius"], ["online"])
        self.assertEqual(manifest["suns"]["priorus"], ["online"])
        self.assertEqual(manifest["suns"]["ferruginea"], ["online"])
        self.assertEqual(manifest["suns"]["sangvinius"], ["online"])
        for sun, methods in manifest["suns"].items():
            self.assertTrue(methods, sun)
            self.assertTrue(set(methods) <= {"online", "offline"}, sun)
            self.assertIn(flavors[sun]["stability"], manifest["stability_levels"], sun)
            if flavors[sun].get("network_required"):
                self.assertIn("online", methods, sun)

    def test_online_only_suns_say_so_in_json_and_in_the_map_note(self):
        """Eirwen, Sirius, Priorus, Midra and Temple need the internet; the map greys them out offline from network_required."""
        with open(os.path.join(ROOT, "install-methods.json"), encoding="utf-8") as source:
            manifest = json.load(source)
        for sun, methods in manifest["suns"].items():
            with open(os.path.join(ROOT, "flavors", sun + ".json"), encoding="utf-8") as source:
                flavor = json.load(source)
            self.assertEqual(methods == ["online"], bool(flavor.get("network_required")), sun)
            if flavor.get("network_required"):
                self.assertTrue(flavor.get("needs_network", "").strip(), sun)

    def test_filters_are_unique_exhaustive_and_have_one_default(self):
        with open(os.path.join(ROOT, "install-methods.json"), encoding="utf-8") as source:
            manifest = json.load(source)
        filters = manifest["filters"]
        self.assertEqual({item["id"] for item in filters}, {"online-and-offline", "online-only"})
        self.assertEqual(sum(bool(item.get("default")) for item in filters), 1)
        requirements = {item["id"]: item["require"] for item in filters}
        self.assertEqual(requirements, {"online-and-offline": "offline", "online-only": "online-only"})


if __name__ == "__main__":
    unittest.main()
