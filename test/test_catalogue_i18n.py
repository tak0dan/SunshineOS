"""App catalogue translations (catalogue/i18n/<lang>.toml): complete for uk, es, fr; app-data carries them; English stays the fallback."""
import json
import pathlib
import subprocess
import sys
import tempfile
import tomllib
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
APPS = {a["id"]: a for a in tomllib.loads((REPO / "catalogue/apps.toml").read_text(encoding="utf-8"))["app"]}
LANGS = ("uk", "es", "fr")


def load(lang):
    return tomllib.loads((REPO / f"catalogue/i18n/{lang}.toml").read_text(encoding="utf-8"))


class Catalogue(unittest.TestCase):
    def test_every_app_has_a_description_in_every_language(self):
        for lang in LANGS:
            t = load(lang)
            self.assertEqual(set(t), set(APPS), lang)
            for ident, entry in t.items():
                self.assertTrue(entry.get("desc", "").strip(), (lang, ident))
                self.assertLessEqual(set(entry), {"name", "desc"}, (lang, ident))

    def test_descriptions_are_really_translated(self):
        for lang in LANGS:
            same = [i for i, e in load(lang).items() if e["desc"] == APPS[i]["desc"]]
            self.assertEqual(same, [], lang)

    def test_packages_and_commands_stay_in_the_text(self):
        for lang in LANGS:
            for ident, e in load(lang).items():
                for word in ("pacman", "AUR", "multilib", "ufw", "MariaDB", "CUPS", "Snapper"):
                    if word in APPS[ident]["desc"]:
                        self.assertIn(word, e["desc"], (lang, ident, word))

    def test_app_data_carries_the_translations_and_keeps_english(self):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d) / "apps.json"
            r = subprocess.run([sys.executable, "-I", str(REPO / "tools/catalogue.py"), "app-data", str(out)], capture_output=True, text=True, cwd=d)
            self.assertEqual(r.returncode, 0, r.stderr)
            apps = {a["id"]: a for a in json.loads(out.read_text(encoding="utf-8"))["apps"]}
        self.assertEqual(set(apps), set(APPS))
        for ident, app in apps.items():
            self.assertEqual(app["description"], APPS[ident]["desc"])
            self.assertEqual(set(app["i18n"]), set(LANGS))
            for lang in LANGS:
                self.assertEqual(app["i18n"][lang]["description"], load(lang)[ident]["desc"])
                self.assertEqual(app["i18n"][lang]["name"], load(lang)[ident].get("name", APPS[ident]["name"]))   # no name given: the product name stays


if __name__ == "__main__":
    unittest.main()
