#!/usr/bin/env python3
"""Writes usr/share/aurorae/themes/Sunshine/decoration.svg from the geometry in Sunshinerc. usage: make-decoration.py [output]

KSvg cuts the frame in nine: every corner is drawn at (left or right element width) x (top or bottom element height). So a corner and
the edges beside it must have the same size, or the corner is squeezed and its rim lands off the side rim."""
import configparser, pathlib, sys
theme = pathlib.Path(__file__).resolve().parent.parent / "usr/share/aurorae/themes/Sunshine"
rc = configparser.ConfigParser(); rc.read(theme / "Sunshinerc"); L = rc["Layout"]
PAD, BORDER, TITLE = int(L["PaddingLeft"]), int(L["BorderLeft"]), int(L["TitleHeight"])
RT = 10                 # top corners: the title bar has nothing square under them; same radius as the Plasma theme's dialogs
RB = BORDER             # bottom corners hold a square client: inner radius = outer - border = 0
M = 24                  # stretched length of the edge elements
assert RB == int(L["BorderBottom"])
COLOURS = {"": ("#151729", "#f5a442", .75, .42), "inactive-": ("#111322", "#f4f0eb", .22, .28)}     # fill, rim, rim alpha, shadow alpha
defs, groups, cursor = [], [], [4, 4, 0]                                                            # x, y, row height

def box(x, y, w, h, colour="#000000", alpha=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}" fill-opacity="{alpha}"/>'

def path(d, colour, alpha=1):
    return f'<path d="{d}" fill="{colour}" fill-opacity="{alpha}"/>'

def place(name, w, h, draw):
    if cursor[0] + w > 600: cursor[:] = [4, cursor[1] + cursor[2] + 4, 0]
    x, y = cursor[0], cursor[1]
    groups.append(f'<g id="{name}">{box(x, y, w, h)}{draw(x, y)}</g>')
    cursor[0] += w + 4; cursor[2] = max(cursor[2], h)

def stops(a, r=0):
    pts = [((r - .5) / (r + PAD), 0)] * bool(r) + [((r + PAD * t) / (r + PAD), a * k) for t, k in ((0, 1), (.35, .4), (.7, .1), (1, 0))]
    return "".join(f'<stop offset="{o:.4f}" stop-color="#000000" stop-opacity="{v:.3f}"/>' for o, v in pts)

def linear(x, y, w, h, x1, y1, x2, y2, a):
    """shadow strip fading from (x1,y1) to (x2,y2)"""
    i = f"s{len(defs)}"
    defs.append(f'<linearGradient id="{i}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{stops(a)}</linearGradient>')
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{i})"/>'

def radial(x, y, w, h, cx, cy, r, a):
    i = f"s{len(defs)}"
    defs.append(f'<radialGradient id="{i}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{r + PAD}">{stops(a, r)}</radialGradient>')
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{i})"/>'

def frame(prefix, pad, fill, rim, ra, sa):
    side, top, bottom = pad + max(RT, BORDER), pad + TITLE, pad + BORDER
    def corner(upper, left):
        h, r = (top, RT) if upper else (bottom, RB)
        def draw(x, y):
            X = lambda v: x + (v if left else side - v)                 # u runs from the outer side edge inwards
            Y = lambda v: y + (v if upper else h - v)                   # v runs from the outer top/bottom edge inwards
            sweep = 1 if upper == left else 0
            ax, ay = X(pad + r), Y(pad + r)
            out = ""
            if pad:
                cx0, cy0 = min(X(0), ax), min(Y(0), ay)
                out += radial(cx0, cy0, pad + r, pad + r, ax, ay, r, sa)
                if h > pad + r:                                          # beside the straight part below the top arc
                    out += linear(min(X(0), X(pad)), min(ay, Y(h)), pad, h - pad - r, X(pad), 0, X(0), 0, sa)
                if side > pad + r:                                       # above or below the straight part past the arc
                    out += linear(min(ax, X(side)), min(Y(0), Y(pad)), side - pad - r, pad, 0, Y(pad), 0, Y(0), sa)
                if not upper and r > h - pad: raise SystemExit("bottom radius larger than the bottom element")
            start = f"M{X(pad)},{Y(h)} L{X(pad)},{ay} A{r},{r} 0 0 {sweep} {ax},{Y(pad)}"
            out += path(f"{start} L{X(side)},{Y(pad)} L{X(side)},{Y(h)} Z", fill)
            out += path(f"{start} L{X(side)},{Y(pad)} L{X(side)},{Y(pad + 1)} L{ax},{Y(pad + 1)} "
                        f"A{r - 1},{r - 1} 0 0 {1 - sweep} {X(pad + 1)},{ay} L{X(pad + 1)},{Y(h)} Z", rim, ra)
            return out
        return side, h, draw
    def edge_x(left):                      # left and right: shadow, then fill to the inner end (what lies under the client is not painted)
        def draw(x, y):
            X = lambda v, w=0: x + v if left else x + side - v - w
            return ((linear(X(0, pad), y, pad, M, X(pad), 0, X(0), 0, sa) if pad else "")
                    + box(X(pad, side - pad), y, side - pad, M, fill, 1) + box(X(pad, 1), y, 1, M, rim, ra))
        return side, M, draw
    def edge_y(upper):
        h = top if upper else bottom
        def draw(x, y):
            Y = lambda v, n=0: y + v if upper else y + h - v - n
            return ((linear(x, Y(0, pad), M, pad, 0, Y(pad), 0, Y(0), sa) if pad else "")
                    + box(x, Y(pad, h - pad), M, h - pad, fill, 1) + box(x, Y(pad, 1), M, 1, rim, ra))
        return M, h, draw
    for name, piece in (("topleft", corner(True, True)), ("top", edge_y(True)), ("topright", corner(True, False)),
                        ("left", edge_x(True)), ("center", (M, M, lambda x, y: box(x, y, M, M, fill, 1))), ("right", edge_x(False)),
                        ("bottomleft", corner(False, True)), ("bottom", edge_y(False)), ("bottomright", corner(False, False))):
        place(prefix + name, *piece)

for opaque, pad in (("", PAD), ("opaque-", 0)):                      # opaque: no compositing, Aurorae then adds no shadow padding
    for state, c in COLOURS.items(): frame(f"decoration-{opaque}{state}", pad, *c)
for opaque in ("", "opaque-"):
    for state, c in COLOURS.items():
        place(f"decoration-maximized-{opaque}{state}center", M, TITLE,
              lambda x, y, c=c: box(x, y, M, TITLE, c[0], 1) + box(x, y + TITLE - 1, M, 1, "#f4f0eb", .1))
# blur region: Aurorae lays the mask over the whole item, shadow padding included, so its pieces are laid out like the decoration's
frame("mask-", PAD, "#000000", "#000000", 0, 0)
place("hint-stretch-borders", 1, 1, lambda x, y: "")
H = cursor[1] + cursor[2] + 4
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else theme / "decoration.svg"
out.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sunshine window decoration. Generated by tools/make-decoration.py: edit that, not this file. License GPL-3.0-or-later. -->\n'
               f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="600" height="{H}" viewBox="0 0 600 {H}">\n<defs>' + "".join(defs) + "</defs>\n" + "\n".join(groups) + "\n</svg>\n")
