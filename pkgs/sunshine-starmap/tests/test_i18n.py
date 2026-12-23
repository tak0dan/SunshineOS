"""Starmap translations (flavors/i18n/<lang>.json): complete for uk, es, fr; English is the fallback for anything missing."""
import glob, json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = f"{HERE}/../bin/sunshine-flavor"
FLAVORS = f"{HERE}/../flavors"
LANGS = ("uk", "es", "fr")
english = {}
for p in glob.glob(f"{FLAVORS}/*.json"):
    with open(p, encoding="utf-8") as f:
        d = json.load(f); english[d["id"]] = d


def load(lang):
    with open(f"{FLAVORS}/i18n/{lang}.json", encoding="utf-8") as f:
        return json.load(f)


class Complete(unittest.TestCase):
    def test_every_flavor_has_every_text_in_every_language(self):
        for lang in LANGS:
            table = load(lang)
            self.assertEqual(set(table), set(english), lang)
            for ident, en in english.items():
                mine = table[ident]
                with self.subTest(lang=lang, flavor=ident):
                    for key in ("tagline", "description", "needs_network"):
                        self.assertEqual(key in mine, key in en, key)
                        if key in en:
                            self.assertTrue(mine[key].strip())
                    self.assertEqual(len(mine["features"]), len(en["features"]))
                    for group in ("moons", "options"):
                        for e in en.get(group, []):
                            self.assertTrue(mine[group][e["id"]]["description"].strip(), (group, e["id"]))
                        self.assertEqual(set(mine.get(group, {})), {e["id"] for e in en.get(group, [])})

    def test_translations_really_differ_from_english(self):
        for lang in LANGS:
            table = load(lang)
            same = [i for i, en in english.items() if table[i]["description"] == en["description"]]
            self.assertEqual(same, [], lang)

    def test_product_names_stay(self):
        for lang in LANGS:   # Sun and Moon are product terms and the commands are code
            for ident, mine in load(lang).items():
                for key in ("pacman -S", "sunshine-hack", "sunshine-portage"):
                    en = english[ident]
                    if key in en["description"] or any(key in x for x in en["features"]):
                        self.assertIn(key, json.dumps(mine, ensure_ascii=False), (lang, ident, key))


class Fallback(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.w, True)
        shutil.copytree(FLAVORS, f"{self.w}/flavors", symlinks=True)

    def run_(self, lang, *a):
        env = dict(os.environ, SUNSHINE_FLAVORS=f"{self.w}/flavors", SUNSHINE_LANG=lang, HOME=self.w)
        return subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, env=env)

    def test_list_in_each_language(self):
        for lang in LANGS:
            self.assertIn(load(lang)["sol"]["tagline"], self.run_(lang, "list").stdout)

    def test_unknown_language_and_english_use_the_json(self):
        for lang in ("en", "zz"):
            self.assertIn("The Sunshine system", self.run_(lang, "list").stdout)

    def test_missing_keys_fall_back_to_english(self):
        t = load("es"); del t["sol"]["tagline"]; del t["polaris"]["moons"]["web"]; t["sirius"]["features"] = ["too few"]
        with open(f"{self.w}/flavors/i18n/es.json", "w", encoding="utf-8") as f: json.dump(t, f)
        out = self.run_("es", "list").stdout
        self.assertIn("The Sunshine system", out)
        self.assertIn(t["polaris"]["tagline"], out)
        moons = self.run_("es", "moons", "polaris").stdout
        self.assertIn("Web application testing", moons)
        self.assertIn("Red", moons)

    def test_broken_language_file_is_ignored(self):
        for text in ("{not json", "[]", '{"sol": 5}', '{"polaris": {"moons": {"web": 7}}}'):
            with open(f"{self.w}/flavors/i18n/fr.json", "w") as f: f.write(text)
            r = self.run_("fr", "list")
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("sol", r.stdout)
            self.assertEqual(self.run_("fr", "moons", "polaris").returncode, 0)

    def test_i18n_folder_is_not_a_flavor(self):
        self.assertNotIn("i18n", self.run_("es", "list").stdout)


if __name__ == "__main__":
    unittest.main()
