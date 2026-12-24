"""The installer slideshow: every text in show.qml has uk, es and fr in i18n.js, and an unknown text or language falls back to English."""
import json
import pathlib
import re
import unittest

B = pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares/branding/sunshine"


def table():
    return json.loads(re.search(r"var T = (.*?);\n\nfunction", (B / "i18n.js").read_text(encoding="utf-8"), re.S).group(1))


def texts():
    out = re.findall(r'I18n\.L\("((?:[^"\\]|\\.)*)"', (B / "show.qml").read_text(encoding="utf-8"))
    return [json.loads('"' + t + '"') for t in out]   # QML string escapes are JSON escapes here


class Slideshow(unittest.TestCase):
    def test_every_text_goes_through_the_table_and_is_translated(self):
        qml = (B / "show.qml").read_text(encoding="utf-8")
        self.assertNotRegex(qml, r'text: "', "a slideshow text bypasses I18n.L")
        t = table()
        found = texts()
        self.assertEqual(len(found), 9)
        for text in found:
            self.assertEqual(set(t[text]), {"uk", "es", "fr"}, text)
            for lang, v in t[text].items():
                self.assertNotEqual(v, text)
                self.assertEqual(v.count("\n"), text.count("\n"), (lang, text))

    def test_names_of_commands_in_quotes_survive(self):
        for text, row in table().items():
            for name in ("Get apps", "Update System", "Sunshine Welcome"):
                if f'"{name}"' in text or name == "Sunshine Welcome" and name in text:
                    for v in row.values():
                        self.assertIn(name, v)

    def test_function_has_the_english_fallback(self):
        src = (B / "i18n.js").read_text(encoding="utf-8")
        self.assertIn(": text;", src)
        self.assertIn(".pragma library", src)


if __name__ == "__main__":
    unittest.main()
