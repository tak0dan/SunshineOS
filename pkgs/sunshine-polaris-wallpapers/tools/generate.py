#!/usr/bin/env python3
"""Generate the Polaris ASCII-art wallpapers (not shipped; run when the art changes).

Usage: python3 generate.py OUTDIR [--font /path/to/mono.ttf] [--only NAME]

Needs Pillow and numpy. Each piece is drawn as a coloured shape on a small canvas,
measured per character cell, and rendered as text (density ramp characters) in warm
colours on #1d1526. Every piece is written at 3840x2160 and 1920x1080 as palette PNGs.
The pieces are deterministic (fixed random seed).
"""
import argparse, math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BG = (0x1d, 0x15, 0x26)
ACCENT = (0xff, 0x96, 0x54)
LIGHT = (0xff, 0xe8, 0xc2)
MUTED = (0x8a, 0x7a, 0x62)
EMBER = (0xb8, 0x4a, 0x2a)
GOLD = (0xff, 0xc3, 0x5a)

COLS, ROWS = 192, 54          # 3840/192 = 20 px, 2160/54 = 40 px per cell at 4K
SS = 6                         # sub-pixels per cell horizontally; 12 vertically (cells are 1:2)
RAMP = " .'`,:;-~=+*xoO#%@"
DEFAULT_FONTS = ["/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf",
                 "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
                 "/usr/share/fonts/noto/NotoSansMono-Regular.ttf"]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def heat(t):
    """0..1 -> ember, accent, gold, light."""
    t = max(0.0, min(1.0, t))
    if t < 0.4:
        return lerp(EMBER, ACCENT, t / 0.4)
    if t < 0.75:
        return lerp(ACCENT, GOLD, (t - 0.4) / 0.35)
    return lerp(GOLD, LIGHT, (t - 0.75) / 0.25)


class Canvas:
    """RGB canvas. All coordinates are in 'units' = one character cell wide
    (x: 0..COLS, y: 0..ROWS*2, because a cell is twice as tall as wide), so shapes stay round."""
    W = COLS * SS
    H = ROWS * 2 * SS

    def __init__(self):
        self.img = Image.new("RGB", (self.W, self.H), (0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, x, y):
        return x * SS, y * SS

    def circle(self, cx, cy, r, fill=None, outline=None, width=1.0):
        x, y = self.p(cx, cy)
        self.d.ellipse([x - r * SS, y - r * SS, x + r * SS, y + r * SS], fill=fill, outline=outline,
                       width=max(1, int(width * SS)))

    def poly(self, pts, fill):
        self.d.polygon([self.p(x, y) for x, y in pts], fill=fill)

    def line(self, a, b, fill, width=1.0):
        self.d.line([self.p(*a), self.p(*b)], fill=fill, width=max(1, int(width * SS)))

    def arc(self, cx, cy, r, a0, a1, fill, width=1.0, n=10):
        pts = [(cx + math.cos(a0 + (a1 - a0) * k / n) * r, cy + math.sin(a0 + (a1 - a0) * k / n) * r) for k in range(n + 1)]
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, fill, width)

    def glow(self, cx, cy, r, t0, t1, steps=14):
        for i in range(steps):
            f = i / (steps - 1)
            self.circle(cx, cy, r * (1 - f), fill=heat(t0 + (t1 - t0) * f))


def cells(canvas):
    small = canvas.img.resize((COLS, ROWS), Image.BOX)
    return np.asarray(small, dtype=np.float32)


def stars(rng, n):
    return [(rng.randrange(COLS), rng.randrange(ROWS), rng.choice([".", ".", "'", "+", "*", "`"]), rng.random()) for _ in range(n)]


def piece_sun(rng):
    c = Canvas(); cx, cy = COLS / 2, ROWS
    for i in range(32):                                   # rays
        a = i * math.tau / 32
        long = i % 2 == 0
        r0, r1 = 27, 52 if long else 42
        w = 0.075 if long else 0.05
        c.poly([(cx + math.cos(a - w) * r0, cy + math.sin(a - w) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                (cx + math.cos(a + w) * r0, cy + math.sin(a + w) * r0)], heat(0.62 if long else 0.4))
    c.circle(cx, cy, 30, outline=heat(0.3), width=1.2)
    c.glow(cx, cy, 25, 0.45, 1.0)
    c.circle(cx, cy, 25, outline=heat(0.55), width=1.0)
    return c, [], "sun"


def piece_star(rng):
    c = Canvas(); cx, cy = 138, 34
    for r in range(12, 160, 4):                            # star trails around the pole: long concentric arcs
        for _ in range(rng.choice([1, 1, 2])):
            a0 = rng.uniform(0, math.tau); da = rng.uniform(0.7, 2.6) * (1.0 if r < 90 else 0.8)
            c.arc(cx, cy, r, a0, a0 + da, heat(rng.uniform(0.2, 0.42)), rng.uniform(0.7, 1.1), n=40)
    for ln, w, t in [(54, 1.8, 0.8), (30, 1.8, 0.8)]:      # diffraction spikes
        c.poly([(cx - ln, cy), (cx, cy - w), (cx + ln, cy), (cx, cy + w)], heat(t))
    c.poly([(cx, cy - 30), (cx + 1.8, cy), (cx, cy + 30), (cx - 1.8, cy)], heat(0.8))
    for ang in (math.pi / 4, 3 * math.pi / 4):
        dx, dy = math.cos(ang) * 22, math.sin(ang) * 22
        c.line((cx - dx, cy - dy), (cx + dx, cy + dy), heat(0.5), 0.9)
    c.glow(cx, cy, 11, 0.5, 1.0)
    # Ursa Minor: the little dipper pointing at the pole star
    pts = [(138, 34), (120, 44), (104, 50), (92, 60), (68, 54), (54, 72), (78, 80)]
    for a, b in zip(pts[:5], pts[1:5]):
        c.line(a, b, heat(0.4), 0.8)
    for a, b in [(pts[4], pts[5]), (pts[5], pts[6]), (pts[6], pts[3])]:
        c.line(a, b, heat(0.4), 0.8)
    for x, y in pts[1:]:
        c.circle(x, y, 2.4, fill=heat(0.9)); c.circle(x, y, 4.2, outline=heat(0.35), width=0.7)
    return c, [], "star"


def piece_compass(rng):
    c = Canvas(); cx, cy = COLS / 2, ROWS
    for r, t in [(48, 0.3), (41, 0.22), (28, 0.3), (12, 0.35)]:
        c.circle(cx, cy, r, outline=heat(t), width=1.0)
    for i in range(72):                                   # tick marks
        a = i * math.tau / 72
        r0, r1 = (41, 48) if i % 6 == 0 else ((41, 45) if i % 2 == 0 else (41, 43))
        c.line((cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1), heat(0.5), 0.8)

    def point(a, length, width, t):
        tip = (cx + math.cos(a) * length, cy + math.sin(a) * length)
        l = (cx + math.cos(a - math.pi / 2) * width, cy + math.sin(a - math.pi / 2) * width)
        r = (cx + math.cos(a + math.pi / 2) * width, cy + math.sin(a + math.pi / 2) * width)
        c.poly([l, tip, (cx, cy)], heat(t)); c.poly([r, tip, (cx, cy)], heat(t * 0.6))
    for k in range(4):
        point(k * math.pi / 2 - math.pi / 4, 30, 5, 0.5)
    for k in range(4):
        point(k * math.pi / 2, 46, 8, 0.95)
    c.circle(cx, cy, 4, fill=heat(1.0)); c.circle(cx, cy, 2, fill=BG)
    return c, [("N", cx, 3), ("E", COLS - 36, ROWS // 2), ("S", cx, ROWS - 3), ("W", 36, ROWS // 2)], "compass"


def piece_horizon(rng):
    c = Canvas(); cx, hy = COLS * 0.62, 72
    c.glow(cx, hy, 50, 0.03, 0.3, steps=8)
    c.glow(cx, hy, 22, 0.55, 1.0, steps=10)
    for i in range(16):                                   # rays
        a = math.pi + (i + 0.5) * math.pi / 16
        c.line((cx + math.cos(a) * 26, hy + math.sin(a) * 26), (cx + math.cos(a) * 76, hy + math.sin(a) * 76), heat(0.28), 1.0)

    def ridge(base, amp, seed, top, bottom):
        r = random.Random(seed); ph = [r.uniform(0, 6.28) for _ in range(4)]
        for x in range(COLS * SS):
            u = x / SS
            y = base - amp * (0.5 * abs(math.sin(u / 21 + ph[0])) + 0.3 * abs(math.sin(u / 8.5 + ph[1])) + 0.2 * abs(math.sin(u / 3.5 + ph[2])))
            c.d.line([(x, y * SS), (x, Canvas.H)], fill=(0, 0, 0))
            for k in range(10):                           # body: fades from the rim into the dark
                c.d.line([(x, (y + k) * SS), (x, (y + k + 1) * SS)], fill=lerp(top, (0, 0, 0), (k + 1) / 10))
    ridge(94, 26, 3, heat(0.55), None)
    ridge(100, 20, 8, heat(0.4), None)
    ridge(106, 14, 11, heat(0.28), None)
    # sun sits behind the first ridge: clear what the ridges cover (done by their BG fill)
    return c, [], "horizon"


def piece_mesh(rng):
    c = Canvas()
    r = random.Random(7)
    nodes = [(x, y) for x in range(8, COLS, 16) for y in range(5, ROWS, 8)]
    jit = {n: (n[0] + r.randrange(-3, 4), (n[1] + r.randrange(-1, 2)) * 2) for n in nodes}
    for n in nodes:
        for m in nodes:
            dx, dy = m[0] - n[0], m[1] - n[1]
            if (dx, dy) in ((16, 0), (0, 8)) and r.random() < 0.8:
                a, b = jit[n], jit[m]
                mid = (b[0], a[1]) if r.random() < 0.5 else (a[0], b[1])
                t = r.uniform(0.35, 0.75)
                c.line(a, mid, heat(t), 0.8); c.line(mid, b, heat(t), 0.8)
            if (dx, dy) == (16, 8) and r.random() < 0.3:
                c.line(jit[n], jit[m], heat(0.25), 0.8)
    for n in nodes:
        x, y = jit[n]; big = r.random() < 0.3
        c.circle(x, y, 3.0 if big else 1.6, fill=heat(1.0 if big else 0.75))
        if big:
            c.circle(x, y, 6.5, outline=heat(0.4), width=1.0)
    return c, [], "mesh"


def piece_onion(rng):
    c = Canvas(); cx = COLS / 2
    top, bot = 14, 100

    def half_width(u, R):                                 # u: 0 (tip) .. 1 (bottom)
        return R * (math.sin(math.pi * u) ** 0.62) * (0.35 + 0.65 * u)

    def outline(scale, R, t, width):
        left, right = [], []
        for k in range(61):
            u = k / 60
            y = top + (bot - top) * u
            w = half_width(u, R) * scale
            left.append((cx - w, y)); right.append((cx + w, y))
        pts = left + right[::-1]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            c.line(a, b, heat(t), width)
    R = 62
    for s, t in [(1.0, 0.45), (0.8, 0.55), (0.6, 0.7), (0.4, 0.85), (0.2, 0.98)]:
        outline(s, R, t, 1.4)
    for f in (-0.5, 0.5):                                 # layer lines
        pts = [(cx + f * half_width(k / 60, R), top + (bot - top) * k / 60) for k in range(61)]
        for a, b in zip(pts, pts[1:]):
            c.line(a, b, heat(0.3), 0.9)
    c.line((cx, top), (cx + 5, top - 10), heat(0.6), 2.0)
    for k in range(-4, 5):                                # roots
        c.line((cx + k * 3, bot - 1), (cx + k * 4.5, bot + 4 + abs(k)), heat(0.35), 0.7)
    return c, [], "onion"


PIECES = {f.__name__[6:]: f for f in (piece_sun, piece_star, piece_compass, piece_horizon, piece_mesh, piece_onion)}


def render(name, font_path):
    rng = random.Random(hash(name) & 0xffff if False else sum(map(ord, name)))
    canvas, labels, _ = PIECES[name](rng)
    arr = cells(canvas)
    lum = arr.max(axis=2) / 255.0
    grid = [[(" ", None) for _ in range(COLS)] for _ in range(ROWS)]
    for y in range(ROWS):
        for x in range(COLS):
            l = float(lum[y, x])
            if l < 0.04:
                continue
            idx = min(len(RAMP) - 1, max(1, int(l ** 0.8 * (len(RAMP) - 1) + 0.5)))
            col = arr[y, x] / max(arr[y, x].max(), 1.0)
            col = tuple(int(min(255, v * 255 * (0.55 + 0.45 * min(1.0, l * 1.5)))) for v in col)
            grid[y][x] = (RAMP[idx], col)
    # scattered stars on empty cells
    for x, y, ch, b in stars(rng, 200):
        if grid[y][x][0] == " ":
            grid[y][x] = (ch, lerp(BG, MUTED, 0.35 + 0.5 * b))
    for text, lx, ly in labels:
        grid[int(ly)][int(lx)] = (text, LIGHT)
    # signature, bottom right
    sig = "polaris // privacy-hardened"
    for i, ch in enumerate(sig):
        grid[ROWS - 2][COLS - 3 - len(sig) + i] = (ch, MUTED)

    big = Image.new("RGB", (3840, 2160), BG)
    d = ImageDraw.Draw(big)
    cw, ch_ = 3840 // COLS, 2160 // ROWS
    font = ImageFont.truetype(font_path, int(cw / 0.6))
    for y, row in enumerate(grid):
        for x, (ch, col) in enumerate(row):
            if ch != " ":
                d.text((x * cw + cw // 2, y * ch_ + ch_ // 2), ch, font=font, fill=col, anchor="mm")
    return big


def save(img, path):
    q = img.quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdir"); ap.add_argument("--font"); ap.add_argument("--only")
    a = ap.parse_args()
    font = a.font or next((f for f in DEFAULT_FONTS if os.path.exists(f)), None)
    if not font:
        sys.exit("no monospace font found; pass --font")
    os.makedirs(a.outdir, exist_ok=True)
    for name in ([a.only] if a.only else PIECES):
        big = render(name, font)
        save(big, os.path.join(a.outdir, f"polaris-{name}-3840x2160.png"))
        save(big.resize((1920, 1080), Image.LANCZOS), os.path.join(a.outdir, f"polaris-{name}-1920x1080.png"))
        print("wrote", name)


if __name__ == "__main__":
    main()
