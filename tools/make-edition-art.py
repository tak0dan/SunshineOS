#!/usr/bin/env python3
"""make-edition-art.py: procedural edition logos and wallpaper sets for the Sunshine OS suns.

Usage:   tools/make-edition-art.py [--sun sirius|betelgeuse|capella|polaris|canopus|eirwen|eliz|priorus|all] [--out DIR] [--pack] [--only logo|wallpapers]
Default: --sun all --out branding/editions   (writes <out>/<sun>/...; see docs/EDITION-ART.md)

Needs Python with Pillow and numpy. Fully deterministic: every random number comes from a per-sun, per-picture seed.
Per sun: logo.png (512), logo-256.png, logo-mono.png and five 4K/1080p wallpapers. Fastfetch uses each edition's PNG logo;
the Sol text logo remains the generic fallback. The logo is branding/logo.png colour-graded with the sun's colour plus a motif.
"""
import argparse, colorsys, json, math, os, re, shutil, sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SUNS = ["sirius", "betelgeuse", "capella", "polaris", "canopus", "eirwen", "eliz", "priorus"]
BG = (0x1d, 0x15, 0x26)
FF_ORIG = f"{ROOT}/profile/airootfs/usr/share/sunshine/fastfetch/sunshine_os.txt"


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def sun_color(sun):
    with open(f"{ROOT}/pkgs/sunshine-starmap/flavors/{sun}.json") as f:
        return hexrgb(json.load(f)["color"])


def sun_accent(sun):
    """Second colour of a two-colour sun (Priorus: yellow on purple); None for the others."""
    with open(f"{ROOT}/pkgs/sunshine-starmap/flavors/{sun}.json") as f:
        a = json.load(f).get("accent")
    return hexrgb(a) if a else None


def mix(a, b, t):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    return a + (b - a) * t


def hsv(h, s, v):
    return tuple(255 * c for c in colorsys.hsv_to_rgb(h % 1.0, min(max(s, 0), 1), min(max(v, 0), 1)))


def ramp_for(c):
    """Four colour stops (shadow, body, sun colour, highlight) derived from the sun's colour."""
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c))
    return [hsv(h, s * 1.6 + 0.15, 0.36), hsv(h, s * 1.3 + 0.1, 0.72), c, mix(c, (255, 255, 255), 0.82)]


def gradient_map(lum, stops, pos=(0.0, 0.4, 0.72, 1.0)):
    out = np.zeros(lum.shape + (3,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(lum, pos, [s[ch] for s in stops])
    return out


# ---------------------------------------------------------------- logo

def aa_layer(size, draw_fn, ss=4):
    """Draw on a transparent supersampled layer: draw_fn(ImageDraw, scale)."""
    big = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(big), ss)
    return big.resize((size, size), Image.LANCZOS)


def glow_layer(size, cx, cy, r, color, alpha):
    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32)
    d = np.hypot(xs - cx, ys - cy) / r
    a = (np.exp(-d * d * 2.2) * alpha).astype(np.float32)
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = np.clip(a * 255, 0, 255)
    return Image.fromarray(arr, "RGBA")


def star4(d, ss, cx, cy, r, color, thin=0.14):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * thin
        pts.append(((cx + rr * math.cos(a)) * ss, (cy + rr * math.sin(a)) * ss))
    d.polygon(pts, fill=color)


SUN_C = (265, 372)  # the little sun in the arch of branding/logo.png


def motif_logo(sun, c, size=512):
    """Returns the motif layers (below, above) as RGBA images for one sun."""
    light = tuple(int(x) for x in mix(c, (255, 255, 255), 0.8))
    mid = tuple(int(x) for x in c)
    cx, cy = SUN_C
    below = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if sun == "sirius":
        below = glow_layer(size, cx, cy, 190, mid, 0.34)

        def f(d, ss):
            star4(d, ss, 338, 262, 30, light + (255,), 0.12)  # the small second spark (Sirius B)
            d.ellipse([(338 - 4) * ss, (262 - 4) * ss, (338 + 4) * ss, (262 + 4) * ss], fill=(255, 255, 255, 255))
            star4(d, ss, 196, 296, 11, light + (200,), 0.18)
        above = aa_layer(size, f)
        above = Image.alpha_composite(glow_layer(size, 338, 262, 40, light, 0.55), above)
    elif sun == "betelgeuse":
        below = glow_layer(size, cx, cy, 170, (255, 70, 30), 0.28)

        def f(d, ss):
            box = [(cx - 118) * ss, (cy - 118) * ss, (cx + 118) * ss, (cy + 118) * ss]
            d.ellipse(box, outline=light + (130,), width=int(2.5 * ss))
            for ang, r, col in ((-50, 11, (255, 226, 196)), (200, 8, (255, 190, 150)), (-120, 6, (255, 160, 120))):
                x, y = cx + 118 * math.cos(math.radians(ang)), cy + 118 * math.sin(math.radians(ang))
                d.ellipse([(x - r) * ss, (y - r) * ss, (x + r) * ss, (y + r) * ss], fill=col + (255,))
        above = aa_layer(size, f)
    elif sun == "capella":
        below = glow_layer(size, cx, cy, 150, mid, 0.22)

        def f(d, ss):
            w = int(9 * ss)
            for sgn in (-1, 1):  # the < > bracket hint, made of two rays each
                x0 = cx + sgn * 118
                d.line([(x0 * ss, (cy - 26) * ss), ((x0 + sgn * 22) * ss, cy * ss), (x0 * ss, (cy + 26) * ss)], fill=light + (255,), width=w, joint="curve")
                for p in ((x0, cy - 26), (x0, cy + 26), (x0 + sgn * 22, cy)):
                    d.ellipse([(p[0] - 4.5) * ss, (p[1] - 4.5) * ss, (p[0] + 4.5) * ss, (p[1] + 4.5) * ss], fill=light + (255,))
            # the second (smaller) golden star of the pair
            d.ellipse([(322 - 15) * ss, (252 - 15) * ss, (322 + 15) * ss, (252 + 15) * ss], fill=mid + (255,))
            d.ellipse([(322 - 8) * ss, (252 - 8) * ss, (322 + 8) * ss, (252 + 8) * ss], fill=light + (255,))
        above = aa_layer(size, f)
    elif sun == "polaris":
        below = glow_layer(size, 256, 60, 120, light, 0.5)

        def f(d, ss):
            box = [(cx - 96) * ss, (cy - 96) * ss, (cx + 96) * ss, (cy + 96) * ss]
            d.ellipse(box, outline=light + (190,), width=int(3 * ss))
            for k in range(36):  # compass ticks
                a = math.radians(k * 10)
                r1 = 96 - (14 if k % 9 == 0 else 7 if k % 3 == 0 else 3)
                d.line([((cx + r1 * math.cos(a)) * ss, (cy + r1 * math.sin(a)) * ss), ((cx + 96 * math.cos(a)) * ss, (cy + 96 * math.sin(a)) * ss)], fill=light + (190,), width=int(2 * ss))
            star4(d, ss, 256, 58, 34, (255, 255, 255, 255), 0.13)  # the pole star above the arch
        above = aa_layer(size, f)
    elif sun == "priorus":  # purple glow, a yellow companion star and a thin orbit ring: two bodies, one system
        acc = sun_accent(sun)
        below = glow_layer(size, cx, cy, 190, mid, 0.40)

        def f(d, ss):
            d.ellipse([(cx - 120) * ss, (cy - 120) * ss, (cx + 120) * ss, (cy + 120) * ss], outline=mid + (170,), width=2 * ss)
            star4(d, ss, 340, 250, 30, acc + (255,), 0.12)
            d.ellipse([(340 - 6) * ss, (250 - 6) * ss, (340 + 6) * ss, (250 + 6) * ss], fill=(255, 250, 220, 255))
        above = Image.alpha_composite(glow_layer(size, 340, 250, 46, acc, 0.6), aa_layer(size, f))
    elif sun == "eirwen":
        below = glow_layer(size, cx, cy, 190, (235, 252, 255), 0.48)
        def f(d, ss):
            # A crystalline halo and a northern-star diamond around the Sunshine arch.
            pts = []
            for k, r in enumerate((118, 94, 118, 94, 118, 94, 118, 94)):
                a = math.radians(-90 + 45 * k)
                pts.append(((cx + r * math.cos(a)) * ss, (cy + r * math.sin(a)) * ss))
            d.line(pts + [pts[0]], fill=(229, 250, 255, 190), width=2 * ss, joint="curve")
            star4(d, ss, 338, 254, 24, (255, 255, 255, 255), 0.12)
        above = aa_layer(size, f)
    elif sun == "eliz":
        gold = (255, 221, 100)
        below = Image.alpha_composite(glow_layer(size, cx, cy, 185, mid, 0.30), glow_layer(size, 338, 250, 85, gold, 0.42))
        def f(d, ss):
            d.ellipse([140 * ss, 176 * ss, 372 * ss, 408 * ss], outline=gold + (165,), width=2 * ss)
            star4(d, ss, 338, 250, 26, gold + (255,), 0.15)
            star4(d, ss, 179, 300, 10, (255, 240, 205, 235), 0.16)
        above = aa_layer(size, f)
    else:  # canopus
        below = glow_layer(size, cx, cy, 150, mid, 0.25)

        def f(d, ss):
            r_in, r_out = 100, 112
            for k in range(14):  # gear teeth
                a0 = math.radians(k * 360 / 14)
                pts = []
                for da, r in ((-7, r_in), (-5, r_out), (5, r_out), (7, r_in)):
                    a = a0 + math.radians(da)
                    pts.append(((cx + r * math.cos(a)) * ss, (cy + r * math.sin(a)) * ss))
                d.polygon(pts, fill=light + (235,))
            d.ellipse([(cx - r_in) * ss, (cy - r_in) * ss, (cx + r_in) * ss, (cy + r_in) * ss], outline=light + (235,), width=int(5 * ss))
            d.ellipse([(cx - 92) * ss, (cy - 92) * ss, (cx + 92) * ss, (cy + 92) * ss], outline=mid + (120,), width=int(2 * ss))
            star4(d, ss, cx, cy - 138, 16, (255, 255, 255, 255), 0.15)  # navigation mark
        above = aa_layer(size, f)
    return below, above


def make_logo(sun, c, out):
    base = Image.open(f"{ROOT}/branding/logo.png").convert("RGBA")
    arr = np.asarray(base).astype(np.float32)
    rgb, a = arr[..., :3], arr[..., 3]
    lum = (0.30 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]) / 255
    solid = a > 128
    lo, hi = np.percentile(lum[solid], 2), np.percentile(lum[solid], 99.5)
    lum = np.clip((lum - lo) / (hi - lo), 0, 1)
    out_arr = np.zeros_like(arr)
    out_arr[..., :3] = gradient_map(lum, ramp_for(c))
    out_arr[..., 3] = a
    graded = Image.fromarray(np.clip(out_arr, 0, 255).astype(np.uint8), "RGBA")
    below, above = motif_logo(sun, c)
    logo = Image.alpha_composite(Image.alpha_composite(below, graded), above)
    logo.save(f"{out}/logo.png", optimize=True)
    logo.resize((256, 256), Image.LANCZOS).save(f"{out}/logo-256.png", optimize=True)
    # monochrome: light shape on transparency (graded logo without the glows), keeps the arch, sun and motif readable
    flat = Image.alpha_composite(graded, above)
    ma = np.asarray(flat).copy()
    shade = np.asarray(flat.convert("L")).astype(np.float32) / 255
    ma[..., :3] = 255
    ma[..., 3] = np.where(ma[..., 3] > 0, ma[..., 3], 0)
    # carve the inner details out slightly so the sun does not melt into the arch
    ma[..., 3] = (ma[..., 3] * np.clip(0.55 + 0.45 * shade / max(shade.max(), 1e-3), 0, 1)).astype(np.uint8)
    Image.fromarray(ma, "RGBA").resize((512, 512)).save(f"{out}/logo-mono.png", optimize=True)
    return logo


# ---------------------------------------------------------------- fastfetch pixel logo

TOKEN = re.compile(r"\x1b\[([0-9;]*)m|(.)", re.S)


def parse_pixels(path):
    """sunshine_os.txt (truecolor half blocks) -> list of rows of (r,g,b) or None, two pixel rows per text row."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f.read().split("\n"):
            if not line.strip():
                continue
            fg = bg = None
            top, bot = [], []
            for m in TOKEN.finditer(line):
                if m.group(2) is None:
                    p = m.group(1).split(";")
                    if p == ["0"] or p == [""]:
                        fg = bg = None
                    elif p[:2] == ["38", "2"]:
                        fg = tuple(int(x) for x in p[2:5])
                    elif p[:2] == ["48", "2"]:
                        bg = tuple(int(x) for x in p[2:5])
                    continue
                ch = m.group(2)
                if ch == "▀":
                    top.append(fg); bot.append(bg)
                elif ch == "▄":
                    top.append(bg); bot.append(fg)
                elif ch == "█":
                    top.append(fg); bot.append(fg)
                else:
                    top.append(bg); bot.append(bg)
            rows += [top, bot]
    w = max(len(r) for r in rows)
    return [r + [None] * (w - len(r)) for r in rows]


def put(grid, x, y, col):
    if 0 <= y < len(grid) and 0 <= x < len(grid[0]):
        grid[y][x] = tuple(int(max(0, min(255, v))) for v in col)


def ff_motif(sun, grid, c):
    w, h = len(grid[0]), len(grid)
    light = mix(c, (255, 255, 255), 0.8)
    dim = mix(c, (0, 0, 0), 0.35)
    if sun == "sirius":  # the second spark, top right, and a faint one bottom left
        cx, cy = w - 5, 4
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
            put(grid, cx + dx, cy + dy, (255, 255, 255) if (dx, dy) == (0, 0) else light if max(abs(dx), abs(dy)) == 1 else dim)
        put(grid, 3, h - 6, light); put(grid, 2, h - 6, dim); put(grid, 4, h - 6, dim); put(grid, 3, h - 7, dim); put(grid, 3, h - 5, dim)
    elif sun == "betelgeuse":  # three small moons around the giant
        for (x, y, big) in ((3, 4, True), (w - 4, 6, False), (w - 6, h - 4, True)):
            for dx in range(2 if big else 1):
                for dy in range(2 if big else 1):
                    put(grid, x + dx, y + dy, mix(light, c, 0.25 + 0.2 * dx))
    elif sun == "capella":  # a code bracket pair < > and a tiny second star
        for sgn, x0 in ((1, 2), (-1, w - 3)):
            for i, (dx, dy) in enumerate(((2, 0), (1, 1), (0, 2), (1, 3), (2, 4))):
                put(grid, x0 + (dx if sgn == 1 else -dx), 3 + dy, light if dy == 2 else c)
        put(grid, 3, h - 5, light); put(grid, 4, h - 5, c); put(grid, 3, h - 4, c)
    elif sun == "polaris":  # pole star top right and compass ticks
        cx, cy = w - 4, 3
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (0, 2), (0, -2), (2, 0), (-2, 0)):
            put(grid, cx + dx, cy + dy, (255, 255, 255) if (dx, dy) == (0, 0) else light if max(abs(dx), abs(dy)) == 1 else dim)
        for x, y in ((1, h // 2), (w - 2, h // 2), (w // 2, h - 1)):
            put(grid, x, y, dim)
    elif sun == "eirwen":  # crystalline blue-white star
        cx, cy = w - 5, 4
        for dx, dy in ((0, -2), (-1, -1), (0, -1), (1, -1), (-2, 0), (-1, 0), (0, 0), (1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)):
            put(grid, cx + dx, cy + dy, (255, 255, 255) if (dx, dy) == (0, 0) else light)
        put(grid, 3, h - 5, c); put(grid, 4, h - 6, light)
    elif sun == "eliz":  # pink star with a warm gold companion
        cx, cy = w - 5, 4
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
            put(grid, cx + dx, cy + dy, (255, 224, 120) if (dx, dy) == (0, 0) else light if max(abs(dx), abs(dy)) == 1 else c)
        put(grid, 3, h - 5, (255, 224, 120)); put(grid, 4, h - 5, c)
    else:  # canopus: gear teeth in the four corners
        for sx, sy in ((2, 3), (w - 3, 3), (2, h - 4), (w - 3, h - 4)):
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, -1)):
                put(grid, sx + dx * (1 if sx < w // 2 else -1), sy + dy * (1 if sy < h // 2 else -1), dim if (dx, dy) == (-1, -1) else light if dx == dy == 0 else c)


def render_ff(grid):
    lines = []
    for y in range(0, len(grid), 2):
        s = ""
        for t, b in zip(grid[y], grid[y + 1] if y + 1 < len(grid) else [None] * len(grid[y])):
            if t is None and b is None:
                s += " "
            elif b is None:
                s += "\x1b[38;2;%d;%d;%dm▀\x1b[0m" % t
            elif t is None:
                s += "\x1b[38;2;%d;%d;%dm▄\x1b[0m" % b
            else:
                s += "\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀\x1b[0m" % (t + b)
        lines.append(s)
    return "\n".join(lines) + "\n"


def make_fastfetch(sun, c, out):
    grid = parse_pixels(FF_ORIG)
    stops = ramp_for(c)
    vals = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for r in grid for p in r if p]
    lo, hi = min(vals), max(vals)
    for y, row in enumerate(grid):
        for x, p in enumerate(row):
            if p:
                l = (0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] - lo) / (hi - lo)
                row[x] = tuple(int(v) for v in gradient_map(np.float32(l), stops))
    ff_motif(sun, grid, c)
    with open(f"{out}/fastfetch.txt", "w", encoding="utf-8") as f:
        f.write(render_ff(grid))


# ---------------------------------------------------------------- wallpapers

W4, H4 = 3840, 2160


class Pal:
    def __init__(self, sun, c):
        self.c = np.array(c, np.float32) / 255
        h, s, v = colorsys.rgb_to_hsv(*self.c)
        night = {"sirius": 0.62, "betelgeuse": 0.99, "capella": 0.09, "polaris": 0.64, "canopus": 0.66,
                 "eirwen": 0.54, "eliz": 0.91, "priorus": h}[sun]
        warm = sun in ("betelgeuse", "capella", "eliz")
        hh = h if warm else night
        purple = np.array(BG, np.float32) / 255
        self.top = 0.7 * np.array(hsv(hh, 0.55, 0.07)) / 255 + 0.3 * purple * 0.45
        self.mid = 0.65 * np.array(hsv(hh, 0.6 if warm else 0.55, 0.30 if warm else 0.32)) / 255 + 0.35 * purple * 0.6
        self.low = np.array(hsv(h if warm else (h + night) / 2 if sun == "canopus" else night, 0.7, 0.55 if warm else 0.62), np.float32) / 255
        self.glow = self.c
        self.hot = mix(self.c, (1, 1, 1), 0.8)
        if sun == "eliz":
            self.hot = np.array([1.0, 0.83, 0.34], np.float32)
        self.hot = np.array(self.hot, np.float32)
        self.ice = np.array(hsv(night, 0.35, 1.0), np.float32) / 255
        if sun == "priorus":  # purple body, yellow light
            acc = np.array(sun_accent(sun), np.float32) / 255
            self.hot = mix(acc, (1, 1, 1), 0.55)
            self.ice = acc
            self.mid = 0.6 * self.mid + 0.4 * self.c * 0.45
        if sun == "eirwen":
            self.ice = np.array([0.92, 0.99, 1.0], np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Canvas:
    def __init__(self, seed, w=W4, h=H4):
        self.w, self.h = w, h
        self.rng = np.random.default_rng(seed)
        self.x = (np.arange(w, dtype=np.float32) / h)[None, :]  # units of the picture height
        self.y = (np.arange(h, dtype=np.float32) / h)[:, None]
        self.img = np.zeros((h, w, 3), np.float32)

    def noise(self, scale, octaves=5, persistence=0.5, squash=1.0):
        """fbm in [0,1]; scale = features per picture height."""
        total = np.zeros((self.h, self.w), np.float32)
        amp, norm = 1.0, 0.0
        for o in range(octaves):
            gh = max(2, int(scale * 2 ** o) + 2)
            gw = max(2, int(scale * 2 ** o * self.w / self.h * squash) + 2)
            g = self.rng.random((gh, gw)).astype(np.float32)
            im = Image.fromarray(g, "F").resize((self.w, self.h), Image.BICUBIC)
            total += np.asarray(im) * amp
            norm += amp
            amp *= persistence
        return np.clip(total / norm, 0, 1)

    def sky(self, top, mid, low, split=0.55):
        t = self.y
        a = smooth(0, split, t)[..., None]
        b = smooth(split, 1.0, t)[..., None]
        col = top * (1 - a) + mid * a
        col = col * (1 - b) + low * b
        self.img += np.broadcast_to(col, self.img.shape)

    def glow(self, cx, cy, r, color, k=1.0, p=1.0, sy=1.0):
        d = np.sqrt(((self.x - cx) / r) ** 2 + ((self.y - cy) / (r * sy)) ** 2)
        a = (np.exp(-np.power(d, 1.6) * 2.4 * p) * k).astype(np.float32)
        self.img += a[..., None] * np.asarray(color, np.float32)

    def disc(self, cx, cy, r, color, edge=1.6, hdr=3.0):
        d = np.sqrt((self.x - cx) ** 2 + (self.y - cy) ** 2) * self.h
        a = np.clip((r * self.h - d) / edge + 0.5, 0, 1)
        self.over(a, np.asarray(color, np.float32) * hdr)

    def over(self, a, color):
        color = np.asarray(color, np.float32)
        self.img = self.img * (1 - a[..., None]) + a[..., None] * color

    def ring(self, cx, cy, r, w, color, k=1.0, sx=1.0, sy=1.0):
        d = np.sqrt(((self.x - cx) / sx) ** 2 + ((self.y - cy) / sy) ** 2) * self.h
        a = np.clip(1 - (np.abs(d - r * self.h) - w / 2) / 1.4, 0, 1) * k
        self.over(a.astype(np.float32), color)

    def spikes(self, cx, cy, length, color, k=1.0, thick=0.0016):
        dx, dy = np.abs(self.x - cx), np.abs(self.y - cy)
        h = np.exp(-dx / length) * np.exp(-dy / thick)
        v = np.exp(-dy / (length * 0.6)) * np.exp(-dx / (thick * 0.9))
        self.img += ((h + v) * k)[..., None] * np.asarray(color, np.float32)

    def stars(self, n, hot, tint, bright=1.0, region=None, big=0.04, mask=None):
        layer = Image.new("RGB", (self.w, self.h))
        dr = ImageDraw.Draw(layer)
        xs = self.rng.random(n) * self.w
        ys = self.rng.random(n) * self.h
        for i in range(n):
            x, y = xs[i], ys[i]
            if region is not None and not region(x / self.w, y / self.h):
                continue
            m = self.rng.random()
            b = (0.15 + 0.85 * m ** 3) * bright
            if mask is not None:
                b *= mask[min(int(y), self.h - 1), min(int(x), self.w - 1)]
            col = mix(tint, hot, self.rng.random() * 0.8)
            r = 0.6 + 2.6 * (m ** 8) * (1 + (self.rng.random() < big))
            c = tuple(int(255 * min(1, b * v)) for v in col)
            dr.ellipse([x - r, y - r, x + r, y + r], fill=c)
        im = layer.filter(ImageFilter.GaussianBlur(0.7))
        glowim = layer.filter(ImageFilter.GaussianBlur(5)).point(lambda v: v * 0.6)
        self.img += (np.asarray(im).astype(np.float32) + np.asarray(glowim).astype(np.float32)) / 255

    def ridge(self, base, amp, scale, color, haze, seed_shift=0, rough=0.35, fade=0.0):
        """A mountain/dune silhouette filled from the ridge line downwards; haze = colour near the ridge top."""
        xs = np.arange(self.w, dtype=np.float32)
        f = np.zeros(self.w, np.float32)
        a, fr = 1.0, scale
        for o in range(6):
            pts = self.rng.random(int(fr * self.w / self.h) + 3).astype(np.float32)
            f += np.interp(xs / self.w * (len(pts) - 3) + 1, np.arange(len(pts)), pts) * a
            a *= rough * 2 if o < 2 else rough * 1.5
            fr *= 2
        f = (f - f.min()) / (f.max() - f.min() + 1e-6)
        edge = (base + amp * (f - 0.5))[None, :]
        a = np.clip((self.y - edge) * self.h + 0.5, 0, 1)
        depth = np.clip((self.y - edge) / max(1e-3, 1 - base + amp), 0, 1)
        col = np.asarray(haze, np.float32) * (1 - np.sqrt(depth)[..., None] * 1.0) + np.asarray(color, np.float32) * np.sqrt(depth)[..., None]
        self.over(a.astype(np.float32), col)
        if fade:
            self.img += (np.exp(-np.clip((self.y - edge) * self.h, 0, None) / (fade * self.h)) * (self.y > edge) * 0.0)[..., None]

    def finish(self, seed):
        img = self.img
        img = np.where(img > 0.8, 0.8 + 0.2 * np.tanh((img - 0.8) / 0.2), img)
        # vignette
        vx, vy = (self.x - self.w / self.h / 2) / (self.w / self.h / 2), (self.y - 0.5) / 0.5
        vig = 1 - 0.28 * np.clip(vx ** 2 * 0.6 + vy ** 2 * 0.5, 0, 1.5)
        img = img * vig[..., None]
        rng = np.random.default_rng(seed + 99)
        noise = (rng.random(img.shape, dtype=np.float32) + rng.random(img.shape, dtype=np.float32) - 1.0) / 255 * 1.1  # triangular dither against banding
        out = np.clip(img * 255 + noise * 255, 0, 255).round().astype(np.uint8)
        return Image.fromarray(out, "RGB")


def nebula(cv, pal, amount, scale=2.2, hot_k=0.5, bias=0.0):
    n = cv.noise(scale, 6, 0.55)
    n2 = cv.noise(scale * 1.7, 5, 0.5)
    d = np.clip((n - 0.38 + bias) * 2.2, 0, 1) ** 1.6
    d2 = np.clip((n2 - 0.45 + bias) * 2.4, 0, 1) ** 2
    cv.img += (d * amount)[..., None] * pal.mid * 1.6
    cv.img += (d2 * d * amount * hot_k)[..., None] * pal.low * 1.2


def sun_motif(sun, cv, pal, cx, cy, size, rotate=0.0, scale=1.0):
    """The sun's own small motif, placed next to the main star at (cx, cy) (units of picture height)."""
    s = size
    if sun == "sirius":  # a smaller twin spark
        x, y = cx + 0.9 * s, cy - 0.55 * s
        cv.glow(x, y, s * 0.55, pal.ice, 0.5)
        cv.spikes(x, y, s * 0.5, pal.ice, 0.8)
        cv.disc(x, y, s * 0.06, (1, 1, 1))
    elif sun == "betelgeuse":  # moons on a thin orbit
        cv.ring(cx, cy, s * 3.0, 1.6, pal.hot, 0.35, 1.0, 0.45)
        for ang, r in ((-40, 0.07), (160, 0.05), (95, 0.04)):
            x, y = cx + s * 3.0 * math.cos(math.radians(ang + rotate)), cy + s * 3.0 * 0.45 * math.sin(math.radians(ang + rotate))
            cv.glow(x, y, r * s * 2.5, pal.hot, 0.25)
            cv.disc(x, y, r * s, mix(pal.hot, pal.low, 0.35))
    elif sun == "capella":  # a golden companion and a faint pair of brackets
        x, y = cx + 1.1 * s, cy + 0.15 * s
        cv.glow(x, y, s * 0.7, pal.glow, 0.45)
        cv.disc(x, y, s * 0.09, pal.hot)
        cv.ring(cx, cy, s * 2.6, 1.6, pal.glow, 0.3, 1.0, 1.0)
    elif sun == "polaris":  # compass ring with ticks
        for k, rr in enumerate((1.6, 2.2)):
            cv.ring(cx, cy, s * rr, 1.8, pal.ice, 0.35 - 0.1 * k)
        cv.spikes(cx, cy, s * 2.6, pal.ice, 0.35, 0.0012)
    elif sun == "priorus":  # a purple orbit and a yellow companion
        cv.ring(cx, cy, s * 2.4, 1.6, pal.glow, 0.34, 1.0, 0.6)
        x, y = cx + s * 1.5, cy - s * 0.9
        cv.glow(x, y, s * 0.7, pal.ice, 0.55)
        cv.spikes(x, y, s * 0.5, pal.ice, 0.7)
        cv.disc(x, y, s * 0.07, pal.hot)
    elif sun == "eirwen":
        cv.ring(cx, cy, s * 2.7, 1.4, pal.ice, 0.32)
        cv.spikes(cx, cy, s * 2.5, pal.ice, 0.45, 0.001)
        cv.disc(cx + s * 1.8, cy - s * 1.3, s * 0.08, (1, 1, 1))
    elif sun == "eliz":
        gold = np.array([1.0, 0.82, 0.32], np.float32)
        cv.ring(cx, cy, s * 2.5, 1.7, gold, 0.38, 1.0, 0.72)
        cv.glow(cx + s * 1.7, cy - s * 1.1, s * 0.7, gold, 0.5)
        cv.disc(cx + s * 1.7, cy - s * 1.1, s * 0.075, gold)
    else:  # canopus: gear-like ring
        cv.ring(cx, cy, s * 1.8, 2.0, pal.hot, 0.35)
        cv.ring(cx, cy, s * 2.1, 1.4, pal.glow, 0.25)
        ang = np.arctan2(cv.y - cy, cv.x - cx)
        d = np.sqrt((cv.x - cx) ** 2 + (cv.y - cy) ** 2) * cv.h
        teeth = (np.cos(ang * 18) > 0.2).astype(np.float32)
        a = np.clip(1 - (np.abs(d - 1.95 * s * cv.h) - 0.1 * s * cv.h * teeth) / 1.3, 0, 1) * teeth * 0.3
        cv.over(a.astype(np.float32), pal.hot)


def hero_star(cv, pal, cx, cy, r, k=1.0, spikes=True):
    cv.glow(cx, cy, r * 9, pal.glow, 0.55 * k)
    cv.glow(cx, cy, r * 3, pal.hot, 0.9 * k)
    if spikes:
        cv.spikes(cx, cy, r * 6, pal.hot, 0.9 * k)
    cv.disc(cx, cy, r * 0.5, (1, 1, 1))


def sc_horizon(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid, pal.low * 0.9, 0.7)
    gx = 0.5 + 0.25 * (cv.rng.random() - 0.5)
    cv.glow(gx * 1.7778, 0.74, 0.9, pal.glow, 0.45, sy=0.7)
    cv.stars(1800, pal.hot, pal.ice, region=lambda x, y: y < 0.6, bright=0.9, mask=np.broadcast_to((1 - smooth(0.2, 0.75, cv.y[:, :1])).astype(np.float32), (cv.h, cv.w)))
    cx = gx * 1.7778
    hero_star(cv, pal, cx, 0.66, 0.05, 0.9, spikes=False)
    cv.disc(cx, 0.66, 0.045, mix(pal.hot, (1, 1, 1), 0.3))
    sun_motif(sun, cv, pal, cx, 0.5, 0.06)
    for i, (base, amp, sc, depth) in enumerate(((0.74, 0.1, 2.5, 0.0), (0.8, 0.12, 3.5, 0.4), (0.88, 0.1, 5, 0.7), (0.95, 0.06, 7, 1.0))):
        haze = mix(pal.low * 0.75, pal.top * 1.2, depth * 0.8)
        col = mix(pal.top * 0.5, np.array(BG) / 255 * 0.5, 0.4 + 0.2 * depth)
        cv.ridge(base, amp, sc, col, haze)
    return cv.finish(seed)


def sc_starfield(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top * 0.8, pal.top * 1.6, pal.mid * 0.8, 0.6)
    nebula(cv, pal, 0.8)
    cx, cy = 0.45 + 1.1 * cv.rng.random() * 0.6, 0.25 + 0.4 * cv.rng.random()
    cv.stars(4200, pal.hot, pal.ice, bright=1.0)
    hero_star(cv, pal, cx, cy, 0.035)
    sun_motif(sun, cv, pal, cx, cy, 0.05)
    # a thin dust lane
    lane = cv.noise(1.5, 4)
    d = np.exp(-(((cv.y - (0.2 + 0.6 * cv.x / 1.78)) / 0.12) ** 2))
    cv.img *= (1 - 0.45 * (d * lane))[..., None]
    return cv.finish(seed)


def sc_orbits(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid * 0.9, pal.top * 1.4, 0.8)
    cx, cy = 0.62 + 0.55 * cv.rng.random(), 0.5 + 0.1 * (cv.rng.random() - 0.5)
    cv.glow(cx, cy, 0.7, pal.glow, 0.5)
    cv.stars(1500, pal.hot, pal.ice, bright=0.7)
    tilt = 0.32
    for i, r in enumerate(np.linspace(0.18, 1.5, 9)):
        cv.ring(cx, cy, r, 1.6 if i % 3 else 2.6, pal.hot if i % 3 == 0 else pal.glow, 0.5 - 0.04 * i, 1.0, tilt)
    # bodies on the orbits
    for i, r in enumerate(np.linspace(0.18, 1.5, 9)[1:8]):
        a = cv.rng.random() * 6.28
        x, y = cx + r * math.cos(a), cy + r * tilt * math.sin(a)
        rr = 0.004 + 0.01 * cv.rng.random()
        cv.glow(x, y, rr * 6, pal.glow, 0.35)
        cv.disc(x, y, rr, pal.hot)
    hero_star(cv, pal, cx, cy, 0.03, 1.0)
    sun_motif(sun, cv, pal, cx, cy, 0.045, rotate=20)
    return cv.finish(seed)


def sc_waves(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid, pal.low, 0.62)
    gx = 0.9 + 0.5 * cv.rng.random()
    cv.glow(gx, 0.52, 0.8, pal.glow, 0.55, sy=0.8)
    cv.stars(900, pal.hot, pal.ice, region=lambda x, y: y < 0.45, bright=0.6)
    hero_star(cv, pal, gx, 0.45, 0.028, 0.8, spikes=False)
    sun_motif(sun, cv, pal, gx, 0.38, 0.04)
    n = 7
    for i in range(n):
        t = i / (n - 1)
        base = 0.58 + 0.38 * t ** 1.2
        col = mix(pal.top * 0.4, pal.mid * 0.7, 0.4 * (1 - t)) * (0.5 + 0.5 * (1 - t))
        haze = mix(pal.low * (0.85 - 0.45 * t), pal.glow * 0.5, 0.25 * (1 - t))
        cv.ridge(base, 0.1 - 0.04 * t, 1.4 + 1.2 * t, col, haze, rough=0.3)
    return cv.finish(seed)


def sc_arch(sun, pal, seed):
    """The logo's arch as a gate of light: two slanted legs and a glowing sun beneath."""
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid * 0.85, pal.low * 0.7, 0.75)
    cv.stars(2600, pal.hot, pal.ice, bright=0.9)
    nebula(cv, pal, 0.35, bias=-0.05)
    ax, base_y, top_y = 0.89 * 1.0, 0.86, 0.12
    ax = 0.5 * 1.7778
    # legs as soft slanted bands meeting at the top
    for sgn in (-1, 1):
        xl = ax + sgn * (cv.y - top_y) * 0.62
        d = (cv.x - xl) * np.cos(math.atan(0.62))
        band = np.exp(-(d / 0.045) ** 2) * smooth(top_y - 0.01, top_y + 0.05, cv.y) * smooth(base_y + 0.03, base_y - 0.05, cv.y)
        core = np.exp(-(d / 0.012) ** 2) * smooth(top_y - 0.01, top_y + 0.05, cv.y) * smooth(base_y + 0.03, base_y - 0.05, cv.y)
        cv.img += (band * 0.55)[..., None] * pal.glow * (1 - 0.5 * cv.y)[..., None]
        cv.img += (core * 0.7)[..., None] * pal.hot
    cv.glow(ax, 0.7, 0.45, pal.glow, 0.7, sy=0.9)
    hero_star(cv, pal, ax, 0.72, 0.04, 1.0, spikes=False)
    sun_motif(sun, cv, pal, ax, 0.72, 0.055)
    cv.ridge(0.88, 0.05, 3, pal.top * 0.35, pal.low * 0.6)
    cv.ridge(0.95, 0.04, 5, np.array(BG) / 255 * 0.4, pal.top * 0.6)
    return cv.finish(seed)


# ---- polaris: a "polar star" series (different from the ASCII wallpapers of sunshine-polaris-wallpapers)

def sc_polar_trails(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid * 0.8, pal.mid * 1.1, 0.7)
    px, py = 0.88 + 0.1 * cv.rng.random(), 0.34
    layer = Image.new("RGB", (cv.w, cv.h))
    dr = ImageDraw.Draw(layer)
    ppx, ppy = px * cv.h, py * cv.h
    for i in range(1300):
        r = (0.02 + 1.4 * cv.rng.random() ** 1.5) * cv.h
        a0 = cv.rng.random() * 360
        sweep = 18 + 50 * cv.rng.random()
        b = 0.15 + 0.85 * cv.rng.random() ** 2.5
        col = tuple(int(255 * min(1, b * v)) for v in mix(pal.ice, pal.hot, cv.rng.random() * 0.7))
        w = 1 if b < 0.5 else 2 if b < 0.85 else 3
        dr.arc([ppx - r, ppy - r, ppx + r, ppy + r], a0, a0 + sweep, fill=col, width=w)
    cv.img += (np.asarray(layer.filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) + 0.8 * np.asarray(layer.filter(ImageFilter.GaussianBlur(6))).astype(np.float32)) / 255
    hero_star(cv, pal, px, py, 0.03)
    sun_motif(sun, cv, pal, px, py, 0.045)
    cv.glow(0.9, 1.05, 1.3, pal.glow, 0.25, sy=0.5)
    cv.ridge(0.9, 0.08, 3, np.array(BG) / 255 * 0.4, pal.mid * 1.2)
    cv.ridge(0.97, 0.05, 6, np.array(BG) / 255 * 0.3, pal.mid * 0.6)
    return cv.finish(seed)


def sc_polar_aurora(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid * 0.7, pal.mid * 1.2, 0.8)
    cv.stars(2200, pal.hot, pal.ice, region=lambda x, y: y < 0.75, bright=0.8)
    xs = cv.x
    for j in range(3):
        n = cv.noise(2.0 + j, 4, 0.5)[0:1, :]  # one noise row: curtain wave along x
        wav = (0.28 + 0.1 * j + 0.12 * np.interp(xs[0] * cv.h, np.arange(cv.w), np.convolve(n[0], np.ones(80) / 80, "same"))).astype(np.float32)[None, :]
        wav = wav + 0.04 * np.sin(xs * (5 + 3 * j) + j)
        d = (cv.y - wav)
        curtain = np.where(d > 0, np.exp(-d / 0.16), np.exp(-(d / 0.05) ** 2)) * (0.25 + 0.75 * cv.noise(14, 3, 0.7, 0.12) ** 1.5) * smooth(0.55, 0.15, d)
        col = mix(np.array([0.35, 0.95, 0.8]), pal.ice, 0.35 + 0.2 * j) * 0.55
        cv.img += (curtain * (0.55 - 0.1 * j))[..., None] * col
    px, py = 0.55 * 1.7778, 0.18
    hero_star(cv, pal, px, py, 0.026, 0.9)
    sun_motif(sun, cv, pal, px, py, 0.04)
    cv.glow(px, 0.95, 1.0, pal.glow, 0.25, sy=0.4)
    cv.ridge(0.83, 0.06, 2.5, pal.top * 0.5, pal.mid * 1.4)
    cv.ridge(0.92, 0.07, 3.5, np.array(BG) / 255 * 0.35, pal.mid * 0.8)
    return cv.finish(seed)


def sc_polar_beam(sun, pal, seed):
    cv = Canvas(seed)
    cv.sky(pal.top, pal.mid * 0.7, pal.mid, 0.8)
    cv.stars(2000, pal.hot, pal.ice, bright=0.8)
    nebula(cv, pal, 0.3)
    px, py = 0.5 * 1.7778, 0.2
    hero_star(cv, pal, px, py, 0.03)
    # a beam from the pole star down to the horizon, widening
    t = np.clip((cv.y - py) / (1 - py), 0, 1)
    wd = 0.004 + 0.18 * t ** 1.3
    beam = np.exp(-((cv.x - px) / wd) ** 2) * (cv.y > py) * (1 - 0.5 * t) * 0.35
    cv.img += beam[..., None] * pal.glow
    sun_motif(sun, cv, pal, px, py, 0.045)
    cv.glow(px, 0.92, 0.8, pal.glow, 0.4, sy=0.3)
    cv.ridge(0.84, 0.05, 2, pal.top * 0.5, pal.mid * 1.3)
    cv.ridge(0.92, 0.05, 4, np.array(BG) / 255 * 0.35, pal.mid * 0.9)
    return cv.finish(seed)


SCENES = {
    "default": [sc_horizon, sc_starfield, sc_orbits, sc_waves, sc_arch],
    "polaris": [sc_polar_trails, sc_polar_aurora, sc_orbits, sc_polar_beam, sc_horizon],
}


def make_wallpapers(sun, c, out):
    pal = Pal(sun, c)
    seed0 = 1000 * (SUNS.index(sun) + 1)
    sizes = {}
    for n, fn in enumerate(SCENES.get(sun, SCENES["default"]), 1):
        img = fn(sun, pal, seed0 + n)
        assert img.size == (W4, H4)
        img.save(f"{out}/wallpaper-{n}-3840x2160.jpg", quality=84, subsampling="4:2:0", optimize=True, progressive=True)
        img.resize((1920, 1080), Image.LANCZOS).save(f"{out}/wallpaper-{n}-1920x1080.jpg", quality=88, subsampling="4:2:0", optimize=True, progressive=True)
        print(f"  {sun} wallpaper {n}: {fn.__name__}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sun", default="all")
    ap.add_argument("--out", default=f"{ROOT}/branding/editions")
    ap.add_argument("--pack", action="store_true", help="after generating, copy <out>/<sun> to pkgs/sunshine-art-<sun>/art")
    ap.add_argument("--only", choices=["logo", "wallpapers"])
    a = ap.parse_args()
    suns = SUNS if a.sun == "all" else [a.sun]
    for s in suns:
        if s not in SUNS:
            sys.exit(f"make-edition-art: unknown sun {s!r} (sol keeps the original art); choose from {', '.join(SUNS)}")
    for s in suns:
        out = os.path.join(a.out, s)
        os.makedirs(out, exist_ok=True)
        c = sun_color(s)
        print(s, flush=True)
        # Generate the native PNG logo and wallpaper artwork; the Sol text logo is the only Fastfetch text fallback.
        classic = os.path.join(out, "classic")
        os.makedirs(classic, exist_ok=True)
        if a.only in (None, "logo"):
            make_logo(s, c, classic)
        if a.only in (None, "wallpapers"):
            make_wallpapers(s, c, classic)
        if a.pack:
            shutil.copytree(out, f"{ROOT}/pkgs/sunshine-art-{s}/art", dirs_exist_ok=True)


if __name__ == "__main__":
    main()
