"""Visual QA core: colour maths (WCAG), SGR parsing, display width, style-file reading. Pure stdlib, no side effects.
Everything is computed from the shipped files (ui-style.conf, i18n word lists, the GUI stylesheet); nothing is eyeballed."""
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "overlay/system/usr/local/lib/sunshine"
BIN = ROOT / "overlay/system/usr/local/bin"
I18N = ROOT / "overlay/system/usr/share/sunshine/i18n"
STYLE = LIB / "ui-style.conf"
AA, AA_LARGE = 4.5, 3.0

# Terminal backgrounds we test against. A tool cannot know the user's theme, so every colour must work on both a dark and a light terminal.
SCHEMES = {"dark": {"bg": "#1e1e2e", "fg": "#cdd6f4"}, "light": {"bg": "#fdf6e3", "fg": "#2e3440"}}
# xterm default values of the 16 ANSI colours (themes differ; this is the reference every terminal starts from)
ANSI16 = ["000000", "cd0000", "00cd00", "cdcd00", "0000ee", "cd00cd", "00cdcd", "e5e5e5", "7f7f7f", "ff0000", "00ff00", "ffff00", "5c5cff", "ff00ff", "00ffff", "ffffff"]


def read_style(path=STYLE):
    d = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            d[k] = v
    return d


def suns(style=None):
    """The sun variants: the design tokens (docs/tools-style-tokens.json) when present, else `sun.<name>.*` style keys, else day/night."""
    import json
    try:
        return sorted(json.loads((ROOT / "docs/tools-style-tokens.json").read_text())["suns"])
    except (OSError, KeyError, ValueError):
        pass
    style = style or {}
    found = sorted({m.group(1) for k in style for m in [re.match(r"sun\.([a-z0-9_-]+)\.", k)] if m})
    return found or ["day", "night"]


def xterm256(n):
    if n < 16:
        return "#" + ANSI16[n]
    if n < 232:
        n -= 16
        lv = [0, 95, 135, 175, 215, 255]
        return "#%02x%02x%02x" % (lv[n // 36], lv[n // 6 % 6], lv[n % 6])
    g = 8 + (n - 232) * 10
    return "#%02x%02x%02x" % (g, g, g)


def sgr_fg(code):
    """Foreground colour (#rrggbb) of an SGR parameter string, or None when it sets none (bold, dim ...)."""
    p = [int(x) for x in code.split(";") if x.isdigit()]
    i, fg = 0, None
    while i < len(p):
        if p[i] == 38 and i + 2 < len(p) and p[i + 1] == 5:
            fg, i = xterm256(p[i + 2]), i + 3
        elif p[i] == 38 and i + 4 < len(p) and p[i + 1] == 2:
            fg, i = "#%02x%02x%02x" % tuple(p[i + 2:i + 5]), i + 5
        elif 30 <= p[i] <= 37:
            fg, i = "#" + ANSI16[p[i] - 30], i + 1
        elif 90 <= p[i] <= 97:
            fg, i = "#" + ANSI16[p[i] - 90 + 8], i + 1
        else:
            i += 1
    return fg


def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexcol):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def blend(fg, bg, alpha):
    f, b = fg.lstrip("#"), bg.lstrip("#")
    return "#" + "".join("%02x" % round(int(f[i:i + 2], 16) * alpha + int(b[i:i + 2], 16) * (1 - alpha)) for i in (0, 2, 4))


def style_contrast(style):
    """[(role, scheme, ratio)] for every colour role that sets a foreground, on every scheme background."""
    out = []
    for k, v in sorted(style.items()):
        if k.startswith("color.") and (fg := sgr_fg(v)):
            for name, s in SCHEMES.items():
                out.append((k, name, round(contrast(fg, s["bg"]), 2)))
    return out


def qss_pairs(text, default_bg=None):
    """[(selector, fg, bg)] of a Qt stylesheet where a rule sets a colour; a rule without background uses the widget default (QWidget rule or default_bg)."""
    rules = re.findall(r"([^{}]+)\{([^}]*)\}", text)
    props = lambda body, name: (m.group(1).strip() if (m := re.search(r"(?<![-\w])%s\s*:\s*(#[0-9a-fA-F]{6})" % name, body)) else None)
    base = default_bg
    for sel, body in rules:
        if sel.strip() in ("QWidget", "*") and props(body, "background(?:-color)?"):
            base = props(body, "background(?:-color)?")
    pairs = []
    for sel, body in rules:
        fg = props(body, "color")
        if fg:
            pairs.append((" ".join(sel.split()), fg, props(body, "background(?:-color)?") or base))
    return [p for p in pairs if p[2]]


def width(text):
    """Display width in terminal cells: wide and emoji characters count 2, combining marks and variation selectors 0."""
    n = 0
    for ch in text:
        if unicodedata.combining(ch) or ch in "\u200d\ufe0f\ufe0e":
            continue
        n += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return n


ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def strip_ansi(t):
    return ANSI_RE.sub("", t)


def load_tsv(lang):
    """{English: translation} of a word list."""
    d = {}
    for line in (I18N / (lang + ".tsv")).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "\t" in line:
            en, tr = line.split("\t", 1)
            d[en] = tr
    return d
