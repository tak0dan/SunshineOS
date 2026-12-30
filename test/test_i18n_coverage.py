"""The tool messages: every text the shell and Python tools show through loc/say/ok/bad/tr exists in uk, es and fr, and the placeholders,
commands, paths and options of the English source survive in each translation."""
import glob
import pathlib
import re
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
I18N = REPO / "overlay/system/usr/share/sunshine/i18n"
LANGS = ("uk", "es", "fr")
DIRS = ("pkgs/sunshine-repack", "overlay/system/usr/local/bin", "overlay/system/usr/local/lib/sunshine", "profile/airootfs/usr/local/bin", "profile/airootfs/usr/local/lib/sunshine")
SH = re.compile(r"""\b(?:say|sec|ok|bad|loc|warn|sun_sec|sun_bullet|sun_wait|sun_run|sun_confirm)\s+(?:"([^"$`\\]+)"|'([^']+)')""")
SH2 = re.compile(r"""\bsun_item\s+\w+\s+(?:"([^"$`\\]+)"|'([^']+)')|\bsun_step\s+\S+\s+\S+\s+(?:"([^"$`\\]+)"|'([^']+)')""")
PY2 = re.compile(r"""\.(?:sec|ok|warn|bad|info|fixed|bullet|confirm|run|working|lead_ok|lead_bad)\(\s*(?:"([^"\\]+)"|'([^'\\]+)')|\.item\(\s*["']\w+["']\s*,\s*(?:"([^"\\]+)"|'([^'\\]+)')|\.step\(\s*[^,]+,\s*[^,]+,\s*(?:"([^"\\]+)"|'([^'\\]+)')""")
PY = re.compile(r"""\btr\(\s*(?:"([^"\\]+)"|'([^'\\]+)')\s*\)""")
SKIP = {"English text", "label", "slow", "no route", "radio switched on", "the router answers", "Refreshing package lists"}   # examples in comments and docstrings
TOKEN = re.compile(r"%s|\{\w+\}|<[a-z][\w -]*[a-z]>|`[^`]+`|(?<![\w/-])--?[a-z][\w-]*|/(?:etc|var|usr|boot|tmp|dev)[\w/.@-]*|\bsunshine-[a-z-]+|\b[A-Z_]{4,}=\d|\bpacman -[A-Za-z]+")


def table(lang):
    out = {}
    for line in (I18N / f"{lang}.tsv").read_text(encoding="utf-8").splitlines():
        if "\t" in line and not line.startswith("#"):
            k, v = line.split("\t", 1)
            out[k.replace("\\n", "\n")] = v.replace("\\n", "\n")
    return out


def used():
    found = {}
    for d in DIRS:
        for path in glob.glob(str(REPO / d / "*")):
            try:
                text = pathlib.Path(path).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for rx in (SH, PY, SH2, PY2):
                for m in rx.finditer(text):
                    found.setdefault(next(g for g in m.groups() if g), path)
    return {k: v for k, v in found.items() if k not in SKIP}


class Coverage(unittest.TestCase):
    def test_every_used_text_is_translated(self):
        tables = {lang: table(lang) for lang in LANGS}
        for text, path in sorted(used().items()):
            for lang in LANGS:
                t = tables[lang]
                ok = text in t or any(k.endswith("*") and text.startswith(k[:-1]) for k in t)
                self.assertTrue(ok, f"{lang}: no translation for {text!r} ({pathlib.Path(path).name})")

    def test_translations_keep_placeholders_commands_and_paths(self):
        for lang in LANGS:
            for k, v in table(lang).items():
                with self.subTest(lang=lang, key=k[:50]):
                    self.assertTrue(v.strip(), "empty translation")
                    for tok in TOKEN.findall(k):
                        self.assertIn(tok, v, f"{lang}: {tok!r} lost in {k!r}")
                    self.assertEqual(k.count("%s"), v.count("%s"))
                    self.assertEqual(k.endswith(" "), v.endswith(" "), "a trailing space of a prompt must stay")

    def test_the_three_languages_have_the_same_texts(self):
        base = set(table("uk"))
        for lang in LANGS:
            self.assertEqual(set(table(lang)), base, lang)


if __name__ == "__main__":
    unittest.main()
