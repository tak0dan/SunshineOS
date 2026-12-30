"""Languages of the tools: uk, es, de, fr from <lang>.tsv; the language is chosen in tools.conf (the Welcome button writes it), and a machine translation says so."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "overlay/system/usr/local/lib/sunshine"
I18N = REPO / "overlay/system/usr/share/sunshine/i18n"
UI = LIB / "ui.sh"


def py(code, **env):
    full = {**os.environ, "SUNSHINE_I18N": str(I18N), "HOME": "/nonexistent", "LC_ALL": "C", "LANG": "C", **env}
    return subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(LIB)!r})\n" + code],
                          capture_output=True, text=True, env=full, timeout=30)


def keys(path):
    return [line.split("\t", 1)[0] for line in path.read_text(encoding="utf-8").splitlines() if "\t" in line]


class Files(unittest.TestCase):
    def test_every_language_covers_the_same_texts_as_uk(self):
        base = keys(I18N / "uk.tsv")
        for lang in ("es", "fr"):
            with self.subTest(lang=lang):
                self.assertEqual(keys(I18N / f"{lang}.tsv"), base)
        self.assertTrue(set(keys(I18N / "de.tsv")) <= set(base))   # German is older: a missing text shows in English

    def test_tables_have_no_conflict_markers_or_rows_without_a_tab(self):
        for path in sorted(I18N.glob("*.tsv")):
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertFalse(line.startswith(("<<<<<<<", "=======", ">>>>>>>")), f"{path.name}:{n} git conflict marker")
                self.assertTrue("\t" in line or not line.strip() or line.startswith("#"), f"{path.name}:{n} no tab separator")

    def test_machine_translations_are_tagged_and_really_translated(self):
        for lang in ("es", "de", "fr"):
            lines = (I18N / f"{lang}.tsv").read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[0], "# machine-translated, unreviewed (Sunshine OS)")
            pairs = [l.split("\t") for l in lines[1:]]
            self.assertTrue(all(len(p) == 2 and p[1].strip() for p in pairs), lang)
            same = sum(1 for k, v in pairs if k == v)
            self.assertLess(same, len(pairs) * 0.4, f"{lang}: too many untranslated lines")

    def test_placeholders_and_line_breaks_survive(self):
        for lang in ("es", "de", "fr"):
            for line in (I18N / f"{lang}.tsv").read_text(encoding="utf-8").splitlines()[1:]:
                k, v = line.split("\t")
                self.assertEqual(k.count("\\n"), v.count("\\n"), (lang, k))
                self.assertEqual(k.count("%s"), v.count("%s"), (lang, k))
                self.assertEqual(k.endswith("*"), v.endswith("*"), (lang, k))


class Python(unittest.TestCase):
    def test_available_languages_come_from_the_files(self):
        r = py("import i18n; print(','.join(c for c, _ in i18n.languages()))")
        self.assertEqual(r.stdout.strip(), "en,uk,es,de,fr", r.stderr)

    def test_environment_picks_the_language(self):
        for env, word in (("es_ES.UTF-8", "actualiz"), ("de_DE.UTF-8", "Updates"), ("fr_FR.UTF-8", "")):
            r = py("import i18n; print(i18n.tr('Checking for updates'))", LANG=env, LC_ALL=env)
            self.assertIn(word, r.stdout, (env, r.stdout, r.stderr))
            self.assertNotEqual(r.stdout.strip(), "Checking for updates")

    def test_the_setting_wins_and_set_language_writes_it(self):
        with tempfile.TemporaryDirectory() as d:
            conf = pathlib.Path(d) / "tools.conf"
            conf.write_text("cozy=off\nlanguage=uk\n")
            code = ("import i18n; i18n.set_language('de'); print(open(%r).read())" % str(conf))
            r = py(code, SUNSHINE_USER_CONF=str(conf))
            self.assertIn("language=de", r.stdout, r.stderr)
            self.assertIn("cozy=off", r.stdout)
            self.assertEqual(r.stdout.count("language="), 1)
            self.assertNotEqual(py("import i18n; print(i18n.tr('Checking for updates'))", SUNSHINE_USER_CONF=str(conf)).stdout.strip(),
                                "Checking for updates")

    def test_unknown_language_is_refused(self):
        r = py("import i18n\ntry: i18n.set_language('xx')\nexcept ValueError: print('refused')")
        self.assertEqual(r.stdout.strip(), "refused", r.stderr)

    def test_unreviewed_flag(self):
        r = py("import i18n; print(i18n.unreviewed('de'), i18n.unreviewed('uk'), i18n.unreviewed('en'))")
        self.assertEqual(r.stdout.split(), ["True", "False", "False"], r.stderr)


class Shell(unittest.TestCase):
    def loc(self, text, **env):
        script = f". {UI}; loc {text!r}"
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30,
                           env={**os.environ, "SUNSHINE_I18N": str(I18N), "HOME": "/nonexistent", "LC_ALL": "C", "LANG": "C", **env})
        return r.stdout

    def test_each_language_in_the_shell_tools(self):
        for env in ("es_ES.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "uk_UA.UTF-8"):
            self.assertNotEqual(self.loc("Checking for updates", LANG=env, LC_ALL=env), "Checking for updates", env)
        self.assertEqual(self.loc("Checking for updates"), "Checking for updates")

    def test_the_comment_line_is_not_a_text(self):
        self.assertEqual(self.loc("# machine-translated, unreviewed (Sunshine OS)", LANG="de_DE.UTF-8", LC_ALL="de_DE.UTF-8"),
                         "# machine-translated, unreviewed (Sunshine OS)")


if __name__ == "__main__":
    unittest.main()
