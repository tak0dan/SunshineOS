"""Translations for the Python Sunshine tools: tr("English text") returns the text in the selected language (same rules and word list as ui.sh).
Every <lang>.tsv in the i18n directory is a language; "language=xx" in tools.conf chooses one (the Welcome language button writes it)."""
import glob
import os
import re

_USER_CONF = os.environ.get("SUNSHINE_USER_CONF") or os.path.expanduser("~/.config/sunshine/tools.conf")
_CONF = ("/etc/sunshine/tools.conf", _USER_CONF)
_DIR = os.environ.get("SUNSHINE_I18N", "/usr/share/sunshine/i18n")
NAMES = {"en": "English", "uk": "Українська", "es": "Español", "de": "Deutsch", "fr": "Français"}   # shown in the language button
MACHINE_TAG = "# machine-translated"                                                                  # first line of an unreviewed word list


def _setting(name, default):
    val = default
    for path in _CONF:              # the user file wins over the system file
        try:
            for line in open(path):
                m = re.match(r"%s=(.*)" % name, line.strip())
                if m and m.group(1).strip():
                    val = m.group(1).strip()
        except OSError:
            pass
    return val


def languages():
    """[(code, name)] of English and every language that has a word list."""
    codes = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(_DIR, "*.tsv")))
    codes.sort(key=lambda c: (list(NAMES).index(c) if c in NAMES else len(NAMES), c))
    return [("en", NAMES["en"])] + [(c, NAMES.get(c, c)) for c in codes]


def unreviewed(lang):
    """True when the word list of this language is a machine translation nobody has checked."""
    try:
        with open(os.path.join(_DIR, lang + ".tsv"), encoding="utf-8") as f:
            return f.readline().startswith(MACHINE_TAG)
    except OSError:
        return False


def _language():
    have = {c for c, _ in languages()}
    lang = _setting("language", "auto")
    if lang != "auto":
        return lang
    env = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    if env[:2] in have:
        return env[:2]
    try:
        if re.search(r"^city=.*toulouse", open("/etc/sunshine/install-location").read(), re.I | re.M):
            return "uk"
    except OSError:
        pass
    return "en"


def set_language(lang):
    """Save the choice ("auto" or a language code) in the user's tools.conf, keeping its other lines."""
    if lang != "auto" and lang not in {c for c, _ in languages()}:
        raise ValueError("no word list for language " + lang)
    try:
        with open(_USER_CONF) as f:
            lines = [l for l in f.read().splitlines() if not l.startswith("language=")]
    except OSError:
        lines = []
    os.makedirs(os.path.dirname(_USER_CONF), exist_ok=True)
    with open(_USER_CONF, "w") as f:
        f.write("\n".join(lines + ["language=" + lang]) + "\n")


def _load(lang):
    table = {}
    if lang == "en":
        return table
    try:
        for line in open(os.path.join(_DIR, lang + ".tsv"), encoding="utf-8"):
            if "\t" in line and not line.startswith("#"):
                k, v = line.rstrip("\n").split("\t", 1)
                table[k.replace("\\n", "\n")] = v.replace("\\n", "\n")
    except OSError:
        pass
    return table


_T = _load(_language())


def tr(text):
    return _T.get(text, text)
