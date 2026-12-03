#!/usr/bin/env python3
"""Draws the battery-panel and tray pictures: our own flat line drawings of generic earbuds, cases and headphones, replacing
upstream's product renders (not ours to redistribute). GPL-3.0-or-later. usage: make-art.py [outdir]   (needs rsvg-convert)"""
import pathlib
import subprocess
import sys

# neutral ramp of the panel's colDim #8d8d8d (design-math ramp(): OKLCH steps); online green is the panel's colOnline
BODY, SHADE, LINE, DETAIL, ON = "#e6e6e6", "#cacaca", "#5f5f5f", "#313131", "#6fdc6f"
S = f'stroke="{LINE}" stroke-width="3" stroke-linejoin="round"'


def rect(x, y, w, h, r, fill=BODY):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {S}/>'


def bud(stem, tip):
    """A left bud on a 60x92 canvas: stem length, and whether it has a silicone tip."""
    head = f'<circle cx="27" cy="26" r="21" fill="{BODY}" {S}/>'
    ear = f'<ellipse cx="46" cy="30" rx="11" ry="15" fill="{SHADE}" {S}/>' if tip else ""
    return (rect(18, 30, 17, stem, 8.5) + ear + head +
            f'<rect x="14" y="14" width="9" height="18" rx="4.5" fill="{DETAIL}" transform="rotate(-35 18.5 23)"/>' +
            f'<rect x="22" y="{30 + stem - 8}" width="9" height="3" rx="1.5" fill="{DETAIL}"/>')


def case(w, h, r):
    """A closed charging case centred on a 92x92 canvas."""
    x, y = (92 - w) / 2, (92 - h) / 2
    return (rect(x, y, w, h, r) + f'<path d="M{x} {y + h * .36}H{x + w}" stroke="{LINE}" stroke-width="3"/>' +
            f'<circle cx="46" cy="{y + h * .58}" r="3" fill="{ON}"/>')


def headphones():
    band = "M17 52V40C17 20 30 8 46 8s29 12 29 32v12"
    return (f'<path d="{band}" fill="none" stroke="{LINE}" stroke-width="10" stroke-linecap="round"/>'
            f'<path d="{band}" fill="none" stroke="{BODY}" stroke-width="4" stroke-linecap="round"/>' +
            rect(7, 44, 24, 42, 11) + rect(61, 44, 24, 42, 11) + rect(25, 50, 8, 30, 4, SHADE) + rect(59, 50, 8, 30, 4, SHADE))


def pair():
    b = bud(52, True)
    return f'<g transform="translate(49.5 7) scale(-.85 .85)">{b}</g><g transform="translate(42.5 7) scale(.85)">{b}</g>'   # tips outward


# name: (view width, view height, pixel width, pixel height, drawing); sizes are those of the files being replaced
ART = {
    "pod": (60, 92, 60, 92, bud(54, False)),
    "pod3": (60, 92, 60, 92, bud(40, False)),
    "podpro": (60, 92, 60, 92, bud(40, True)),
    "pod_case": (92, 92, 92, 92, case(60, 80, 22)),
    "pod3_case": (92, 92, 92, 92, case(80, 70, 28)),
    "pod4_case": (92, 92, 92, 92, case(74, 72, 32)),
    "podpro_case": (92, 92, 92, 92, case(84, 66, 24)),
    "podmax": (92, 92, 92, 92, headphones()),
    "airpods": (92, 92, 512, 512, pair()),   # tray icon
}

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / "daemon/assets")
for name, (vw, vh, w, h, body) in ART.items():
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {vw} {vh}">{body}</svg>'
    subprocess.run(["rsvg-convert", "-o", str(out / f"{name}.png")], input=svg.encode(), check=True)
