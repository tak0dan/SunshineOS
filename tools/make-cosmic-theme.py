#!/usr/bin/env python3
"""Builds the Sunshine OS COSMIC theme (dark, "Sunshine Dark") from COSMIC's own dark theme bundle.

COSMIC keeps the active theme as one config file per field (~/.config/cosmic/com.system76.CosmicTheme.Dark/v2/<field>), written by
cosmic-settings from a "builder". Nothing in the session derives it from builder values, so the finished theme has to be shipped. This
recolours the stock theme in Sunshine's palette and splits it into those files:
  * the teal accent family becomes the ember orange of the Plasma theme (hue 31 deg, lightness kept),
  * neutral greys take a navy tint (hue 232 deg), light text stays a warm off-white,
  * red / green / yellow keep their meaning.
Run it where `cosmic` is installed:   tools/make-cosmic-theme.py OUTDIR      (OUTDIR = the profile's config/cosmic)
"""
import colorsys
import os
import re
import sys

BUNDLE = "/usr/share/cosmic/com.system76.CosmicThemeBundle.cosmic-dark.Theme/v2/base"
NAME = "Sunshine Dark"
ACCENT_HUE, NAVY_HUE, WARM_HUE = 31 / 360, 232 / 360, 30 / 360
# exact container colours of the Sunshine Plasma scheme (SunshineDark): window, view, header
FIXED = {("background", "base"): "#151729FF", ("primary", "base"): "#1B1D33FF", ("secondary", "base"): "#23253DFF"}
HEX = re.compile(r'"#([0-9A-Fa-f]{6})([0-9A-Fa-f]{2})?"')


def recolour(m):
    r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    alpha = m.group(2) or ""
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if s > 0.25 and 150 / 360 <= h <= 215 / 360:             # the teal / blue accent family
        h, s = ACCENT_HUE, min(1.0, s * 0.95 + 0.05)
    elif s <= 0.25:                                          # neutrals
        if l > 0.75:
            h, s = WARM_HUE, min(0.18, 0.05 + (l - 0.75) * 0.3)   # text: a warm off-white
        else:
            h, s = NAVY_HUE, 0.10 + 0.26 * (1 - l) ** 2           # surfaces: navy
    else:
        return m.group(0)                                    # reds, greens, yellows, purples
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return '"#%02X%02X%02X%s"' % (round(r * 255), round(g * 255), round(b * 255), alpha)


def split_fields(text):
    """The top-level `field: value,` entries of a RON struct."""
    body = text.strip()
    assert body[0] == "(" and body[-1] == ")"
    body, out, depth, buf, quote = body[1:-1], [], 0, "", False
    for ch in body:
        if ch == '"':
            quote = not quote
        if not quote:
            depth += (ch in "([") - (ch in ")]")
            if ch == "," and depth == 0:
                out.append(buf); buf = ""
                continue
        buf += ch
    if buf.strip():
        out.append(buf)
    fields = {}
    for item in out:
        key, _, value = item.strip().partition(":")
        fields[key.strip()] = value.strip()
    return fields


def main(outdir):
    text = open(BUNDLE).read()
    text = HEX.sub(recolour, text)
    text = re.sub(r'name: "COSMIC Dark"', f'name: "{NAME}"', text, count=1)
    fields = split_fields(text)
    for (section, key), value in FIXED.items():       # exact container colours
        fields[section] = re.sub(r'(\n\s+%s: )"#[0-9A-Fa-f]{8}"' % key, r'\1"%s"' % value, fields[section], count=1)
    # the accent the settings app also stores as the builder's accent: keep the two in step
    theme = os.path.join(outdir, "com.system76.CosmicTheme.Dark", "v2")
    os.makedirs(theme, exist_ok=True)
    fields["icon_theme"] = '"breeze-dark"'               # the Plasma theme's icons (breeze-icons)
    for field, value in fields.items():
        with open(os.path.join(theme, field), "w") as f:
            f.write(value)
    print(f"wrote {len(fields)} theme fields to {theme}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
