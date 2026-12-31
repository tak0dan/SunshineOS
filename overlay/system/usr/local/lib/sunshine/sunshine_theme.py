# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""The one place that answers "what does a Sunshine window look like": theme, accent, colour roles and opacity.
Standard library only. Colours of extra themes come from Sunshine Store's engine (uni) when it is installed; the default works without it.
Settings: palette=<theme id>, opacity=40..100 and theme=dark|light|auto in /etc/sunshine/tools.conf, then ~/.config/sunshine/tools.conf
(the person's value wins). The main colour of /etc/sunshine/look (accent_fill) wins over every accent."""
import json
import os
import re
import tempfile

DEFAULT_ID = "world-sunshine-os"
DEFAULT = {"id": DEFAULT_ID, "label": "Sunshine OS", "bg": "#100b20", "surface": "#211a35", "primary": "#ffbd51", "secondary": "#f6e8ce"}
DEFAULT_OPACITY, LOWEST_OPACITY = 70, 40
SOL = "#ffc46b"
# status colours never change with the theme: the token fills as text on dark, the Sol light text roles on light
STATUS_DARK = {"success_text": "#9ae69c", "warning_text": "#f6c968", "danger_text": "#ffbcb6", "info_text": "#abd4ff"}
STATUS_LIGHT = {"success_text": "#24702c", "warning_text": "#7e5d00", "danger_text": "#8b514d", "info_text": "#40658b"}
LIGHT = {"id": "sol-light", "label": "Sol light", "bg": "#fff7ed", "surface": "#f3eade", "primary": SOL, "secondary": "#4b3b26", "muted": "#685741"}
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(rgb(a), rgb(b)))


def luminance(colour):
    r, g, b = (v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb(colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def over(colour, percent, backdrop):
    """the colour seen when `colour` covers `backdrop` at `percent` per cent"""
    return mix(backdrop, colour, percent / 100)


def is_dark(colour):
    return contrast(colour, "#ffffff") >= contrast(colour, "#000000")


# ------------------------------------------------------------------ settings
def conf_paths(env=None):
    env = os.environ if env is None else env
    home = env.get("XDG_CONFIG_HOME") or os.path.join(env.get("HOME") or "/root", ".config")
    return env.get("SUNSHINE_TOOLS_CONF") or "/etc/sunshine/tools.conf", os.path.join(home, "sunshine", "tools.conf")


def conf(key, default="", env=None):
    """the last key= line of the person's file, else of the system's (the same rule as sun_conf in ui.sh)"""
    for path in reversed(conf_paths(env)):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                values = [line.rstrip("\n").split("=", 1)[1] for line in f if line.startswith(key + "=")]
        except OSError:
            continue
        if values and values[-1]:
            return values[-1]
    return default


def clamp_opacity(value):
    try:
        return min(100, max(LOWEST_OPACITY, int(value)))
    except (TypeError, ValueError):
        return DEFAULT_OPACITY


def settings(env=None):
    mode = conf("theme", "auto", env)
    return {"palette": conf("palette", DEFAULT_ID, env), "opacity": clamp_opacity(conf("opacity", DEFAULT_OPACITY, env)),
            "theme": mode if mode in ("dark", "light") else "auto"}


def save(values, env=None):
    """Write keys into the person's tools.conf, keeping every other line. Returns False when it cannot be written."""
    path = os.path.realpath(conf_paths(env)[1])
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, encoding="utf-8", errors="surrogateescape") as f:
                lines = [l for l in f.read().splitlines() if l.split("=", 1)[0] not in values]
        except FileNotFoundError:
            lines = []
        lines += [f"{k}={v}" for k, v in values.items()]
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tools.conf.")
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write("\n".join(lines) + "\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ themes and colours
def themes():
    """every usable theme by id, the built-in default first; one with a colour that cannot be read is left out"""
    found = {DEFAULT_ID: DEFAULT}
    try:
        from uni.engine import themes as store, themes_extra
        extra = list(themes_extra.WORLDS) + list(store.THEMES)
    except Exception:           # the Store is optional
        extra = []
    for theme in extra:
        try:
            if all(_HEX.fullmatch(theme[k]) for k in ("bg", "surface", "primary", "secondary")):
                found.setdefault(theme["id"], theme)
        except (KeyError, TypeError):
            continue
    return found


def look_accent(env=None):
    """the main colour chosen in sunshine-visuals, or ''"""
    env = os.environ if env is None else env
    try:
        with open(env.get("SUNSHINE_LOOK") or "/etc/sunshine/look", encoding="utf-8") as f:
            value = json.load(f).get("accent_fill") or ""
    except (OSError, ValueError, AttributeError):
        return ""
    return value if isinstance(value, str) and _HEX.fullmatch(value) else ""


def readable(colour, backgrounds, want):
    """the colour, moved toward white or black just as far as needed to reach `want` on every background"""
    target = "#ffffff" if is_dark(backgrounds[0]) else "#000000"
    for step in range(21):
        candidate = mix(colour, target, step / 20)
        if all(contrast(candidate, b) >= want for b in backgrounds):
            return candidate
    return target


def roles(theme=None, sun_colour="", env=None):
    """the colour roles of the design tokens for a theme. sun_colour is used only with the default theme."""
    theme = theme or DEFAULT
    bg, raised = theme["bg"], theme["surface"]
    dark = is_dark(bg)
    surfaces = [bg, raised]
    text = theme["secondary"]
    if any(contrast(text, s) < 4.5 for s in surfaces):
        text = readable(text, surfaces, 4.5)
    muted = theme.get("muted") or ("#bdb0c9" if theme["id"] == DEFAULT_ID else mix(text, raised, 0.22))
    if contrast(muted, raised) < 4.5:
        muted = text
    base = look_accent(env) or (((sun_colour or SOL) if theme["id"] in (DEFAULT_ID, LIGHT["id"]) else theme["primary"]))
    accent = readable(base, surfaces, 4.5)
    out = {"surface": bg, "surface_raised": raised, "surface_overlay": mix(raised, text, 0.08), "surface_inset": mix(raised, text, 0.13),
           "text": text, "text_muted": muted, "ui": readable(mix(raised, text, 0.45), surfaces, 3),
           "accent": accent, "accent_ui": accent, "on_accent": max(("#000000", "#ffffff"), key=lambda c: contrast(c, accent))}
    for name, colour in (STATUS_DARK if dark else STATUS_LIGHT).items():
        out[name] = readable(colour, [raised], 4.5)
    return out


def alphas(theme, opacity):
    """per cent of the window, the rail, and cards/rows/inputs. A theme whose text would be unreadable over a white or black desktop
    at the chosen value is made just solid enough; the default theme needs no such help at 70."""
    colours = roles(theme)
    window = clamp_opacity(opacity)
    while window < 100 and min(contrast(colours["text"], over(colours["surface"], window, b)) for b in ("#ffffff", "#000000")) < 4.5:
        window += 1
    return {"window": window, "rail": min(100, window + 8), "card": min(100, max(window + 15, 85))}


def current(env=None, system_dark=True, sun_colour=""):
    """everything a window needs: {"theme", "roles", "alpha", "mode"}. system_dark is the desktop's answer for theme=auto."""
    chosen = settings(env)
    mode = chosen["theme"] if chosen["theme"] != "auto" else "dark" if system_dark else "light"
    theme = themes().get(chosen["palette"], DEFAULT)
    if mode == "light" and theme["id"] == DEFAULT_ID:      # a chosen palette keeps its own colours; only the default has a light twin
        theme = LIGHT
    return {"theme": theme, "mode": mode, "roles": roles(theme, sun_colour, env), "alpha": alphas(theme, chosen["opacity"])}
