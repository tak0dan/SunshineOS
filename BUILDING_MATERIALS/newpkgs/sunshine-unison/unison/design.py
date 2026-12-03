"""Visual settings derived from one seed colour and a base size with the design-math formulas (unison/tokens.py, unison/designmath.py).
Nothing in here is a hand-picked colour or size: every value comes from tokens.make or designmath."""
from __future__ import annotations

import json
import os
import re
import tempfile

from . import designmath as dm
from . import tokens

ROLES = ("surface", "surface_raised", "surface_overlay", "surface_inset", "text", "text_muted", "ui", "accent", "on_accent",
         "danger", "warning", "success", "info")


def _check(seed: str, base: int) -> None:
    if not isinstance(seed, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", seed):
        raise ValueError(f"seed must be #rrggbb, got {seed!r}")
    if not isinstance(base, int) or isinstance(base, bool) or not 8 <= base <= 32:
        raise ValueError(f"base size must be 8..32, got {base!r}")


def _make(seed: str, base: int, dark: bool):
    _check(seed, base)
    t = tokens.make(seed.lower(), base)
    return t, t["color"]["dark" if dark else "light"]


def derive(seed: str, base: int = 16, dark: bool = True) -> dict:
    """The shared settings (data/settings.toml keys) that follow from the seed and the base size."""
    t, c = _make(seed, base, dark)
    clamp = lambda v, lo, hi: max(lo, min(hi, v))
    return {
        "appearance.accent_color": c["accent"],
        "appearance.color_scheme": "dark" if dark else "light",
        "appearance.font_size": clamp(round(base * 0.75), 7, 24),
        "windows.gaps": clamp(t["space"][-2], 0, 40),
        "windows.corner_radius": clamp(t["radius"][-1], 0, 30),
        "windows.border_width": max(1, t["inputs"]["grid"] // 4),
    }


def palette_css(seed: str, base: int = 16, dark: bool = True) -> str:
    _, c = _make(seed, base, dark)
    return "".join(f"@define-color sunshine_{r} {c[r]};\n" for r in ROLES)


def qml_tokens(seed: str, base: int = 16, dark: bool = True) -> dict:
    t, c = _make(seed, base, dark)
    return {
        "text": c["text"], "dim": c["text_muted"], "accent": c["accent"], "ink": c["on_accent"], "danger": c["danger"],
        "pane": c["surface_raised"], "edge": c["ui"],
        "radius": t["radius"][0], "quick": t["motion"][base], "smooth": t["motion"][base * 16], "pad": t["space"][-1],
        "typeSm": t["type"][-1]["size"], "typeBase": t["type"][0]["size"], "typeLg": t["type"][1]["size"],
    }


def _atomic(path: str, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write_palette(seed: str, base: int, dark: bool, directory: str) -> tuple[str, str]:
    os.makedirs(directory, exist_ok=True)
    css, js = os.path.join(directory, "sunshine-colors.css"), os.path.join(directory, "design.json")
    data = dict(qml_tokens(seed, base, dark), seed=seed.lower(), base=base, dark=dark)
    _atomic(css, palette_css(seed, base, dark))
    _atomic(js, json.dumps(data, indent=1, sort_keys=True) + "\n")
    return css, js


def contrast_report(seed: str, base: int = 16, dark: bool = True) -> list[tuple[str, float]]:
    _, c = _make(seed, base, dark)
    pairs = [("text/surface", c["text"], c["surface"], tokens.CONTRAST["text"]),
             ("text_muted/surface", c["text_muted"], c["surface"], tokens.CONTRAST["text_muted"]),
             ("on_accent/accent", c["on_accent"], c["accent"], tokens.CONTRAST["on_accent"])]
    return [(n, round(dm.contrast(a, b), 2)) for n, a, b, _ in pairs]


TARGETS = {"text/surface": 7.0, "text_muted/surface": 4.5, "on_accent/accent": 4.5}


def _argb(colour: str, alpha: float) -> str:
    return "#%02x%s" % (round(alpha * 255), colour.lstrip("#"))


def theme_qml(seed: str, base: int = 16, dark: bool = True) -> str:
    """The GUI's Theme singleton (unison/qml/Theme.qml), every value derived. Glass fills are the text colour at the shadow alphas of the
    scale (the formula that keeps big blurry things faint), the pane is the raised surface at 1 - the faintest of them."""
    t, c = _make(seed, base, dark)
    a = {e: t["shadow"][e]["alpha"] for e in t["shadow"]}
    accent2 = t["relations"]["analogous"][0]
    rows = [("text", c["text"]), ("dim", _argb(c["text_muted"], 1)), ("faint", _argb(c["ui"], 1)), ("accent", c["accent"]), ("accent2", accent2),
            ("ink", c["on_accent"]), ("danger", c["danger"]), ("glass", _argb(c["text"], a[2])), ("glassStrong", _argb(c["text"], a[1])),
            ("glassSoft", _argb(c["text"], a[5])), ("edge", _argb(c["text"], a[1])), ("pane", _argb(c["surface_raised"], 1 - a[5]))]
    lines = ["pragma Singleton", "import QtQuick", "", "QtObject {", f"    // derived by unison/design.py from seed {seed.lower()}, base {base}, {'dark' if dark else 'light'}"]
    lines += [f'    readonly property color {k}: "{v}"' for k, v in rows]
    lines += [f"    readonly property int radius: {t['radius'][0]}", f"    readonly property int quick: {t['motion'][base]}",
              f"    readonly property int smooth: {t['motion'][base * 16]}", f"    readonly property int pad: {t['space'][-1]}", "}", ""]
    return "\n".join(lines)
