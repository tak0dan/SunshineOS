#!/usr/bin/env python3
"""Draw the compatibility art for the file names earlier splash versions load, in the layout those versions expect, from the
current art (splash/images/intro-sheet.png) and the halo, strip and lettering of Splash.qml. Needs Pillow. Run after changing either.
  logo-sprite.png  960x1200, 180 frames of 80x80: the build-up with the nine rays drawn into the frames
  kde.svg          200x200: the settled logo with its nine rays and the name (centred over rectangle.svg by the first splash)
  background.jpg   3840x2400: the night colour behind it"""
import math, pathlib, re
from PIL import Image

S = pathlib.Path(__file__).resolve().parent.parent / "usr/share/plasma/look-and-feel/com.sunshineos.sunshine/contents/splash"
QML = (S / "Splash.qml").read_text()
ANGLES = [180, 157.5, 135, 112.5, 90, 67.5, 45, 22.5, 0]
NIGHT = (11, 16, 32)

def rgb(h): return tuple(int(h[i:i+2], 16) for i in (1, 3, 5))
def clamp(x): return min(1.0, max(0.0, x))

def ray_cells(i, t, cx, cy, rx, ry):
    """one ray of Splash.qml; rx, ry are the distances to its inner end (equal in the splash itself)"""
    d = abs(i - 4)
    grow = 0 if t < 4.3 else 1 - (1 - clamp((t - 4.5 - 0.16 * d) / 0.3)) ** 2.2
    if grow <= 0: return {}
    th = math.radians(ANGLES[i]); dx, dy, px, py = math.cos(th), -math.sin(th), math.sin(th), math.cos(th)
    out, s = {}, 0.0
    while s <= 7 * grow:
        hw, f = 1.05 * (1 - s / 7) + 0.3, s / 7
        col = "#ffb12e" if f < 0.35 else "#ffd25c" if f < 0.7 else "#fff2b8"
        u = -hw
        while u <= hw:
            k = (math.floor(cx + dx * (rx + s) + px * u), math.floor(cy + dy * (ry + s) + py * u))
            out.setdefault(k, rgb(col)); u += 0.5
        s += 0.5
    return out

def frame(sheet, i): return sheet.crop(((i % 12) * 80, (i // 12) * 80, (i % 12) * 80 + 80, (i // 12) * 80 + 80))

def sprite(sheet):
    """an 80x80 cell is narrower than the splash's halo, so the side rays start closer in (an ellipse); the top one stays"""
    out = Image.new("RGBA", (960, 1200), (0, 0, 0, 0))
    for i in range(180):
        halo = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        for r in range(9):
            for (x, y), c in ray_cells(r, i / 20, 40, 53, 32, 44).items():
                assert 0 <= x < 80 and 0 <= y < 80, (r, x, y)
                halo.putpixel((x, y), c + (255,))
        halo.alpha_composite(frame(sheet, i))
        out.paste(halo, ((i % 12) * 80, (i // 12) * 80))
    return out

def still_svg(sheet):
    """the settled picture, 2 units per logo cell; halo grid column 1 and row 22 are the left and top edge of the art"""
    px = {}
    for r in range(9):
        for k, c in ray_cells(r, 8.0, 51, 70, 41, 41).items(): px[k] = c
    art = frame(sheet, 160).crop((9, 3, 73, 79))
    for y in range(76):
        if 27 <= y < 37: continue                               # the strip cut through the middle
        for x in range(64):
            p = art.getpixel((x, y))
            if p[3]: px[(x + 20, y + 20)] = tuple((p[k] * p[3] + NIGHT[k] * (255 - p[3])) // 255 for k in range(3))
    def rect(x, y, w, h, c, o=1):
        return '<rect x="%g" y="%g" width="%g" height="%g" fill="#%02x%02x%02x"%s/>' % ((x, y, w, h) + c + ('' if o == 1 else ' fill-opacity="%g"' % o,))
    X, Y = (lambda x: (x - 1) * 2), (lambda y: (y - 22) * 2 + 27)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200" shape-rendering="crispEdges">']
    out += [rect(X(x), Y(y), 2, 2, c) for (x, y), c in sorted(px.items(), key=lambda v: (v[0][1], v[0][0]))]
    for y in (47, 57): out.append(rect(X(20), Y(y), 128, 1, rgb("#ffb12e"), 0.7))
    glyphs = dict(re.findall(r'^\s*([SUNHIEO]): \[(.*)\],?$', QML, re.M))
    colours = re.findall(r'"(#[0-9a-f]{6})"', re.search(r'wordColors: \[(.*)\]', QML).group(1))
    for k, ch in enumerate("SUNSHINE OS"):
        if ch == " ": continue
        for r, row in enumerate(re.findall(r'"([.#]{5})"', glyphs[ch])):
            out += [rect(X(20) - 1 + (k * 6 + c) * 2, Y(52) - 7 + r * 2, 1.7, 1.7, rgb(colours[r])) for c in range(5) if row[c] == "#"]
    return "\n".join(out + ["</svg>"]) + "\n"

sheet = Image.open(S / "images/intro-sheet.png").convert("RGBA")
sprite(sheet).save(S / "images/logo-sprite.png", optimize=True)
(S / "images/kde.svg").write_text(still_svg(sheet))
Image.new("RGB", (3840, 2400), NIGHT).save(S / "images/background.jpg", quality=95, optimize=True)
