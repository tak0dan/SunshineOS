#!/usr/bin/env python3
"""Draws the Sunshine OS "Voyage" wallpapers: original artwork, procedural, reproducible.

Five ideas, each in Sunshine's own language (deep navy night, gold and ember light, sun motifs, four-point sparkles, the flame emblem):
  Dunes    flowing layered curves with a low sun         (a calm abstract wallpaper)
  Ringed   a ringed planet lit from the sun's side       (space, quiet)
  Ascent   a small craft climbing a ribbon of sunlight   (journey)
  Orbit    a dark world with a golden rim and its moon   (eclipse)
  Nebula   a warm cloud of gas with stars                (deep sky)

usage: tools/make-wallpapers.py OUTDIR [name ...]     writes OUTDIR/<Name>/contents/images/{3840x2160,1920x1080}.png (KDE wallpaper layout)
Needs python3, numpy, Pillow. Images are covered by the SunshineOS Image License (metadata says "All rights reserved", like the other Sunshine wallpapers).
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 3840, 2160
HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(HERE, "..", "profile", "airootfs", "usr", "share", "sunshine", "logo.png")

NAVY0, NAVY1, NAVY2 = (7, 9, 20), (14, 17, 36), (24, 27, 52)
VIOLET, ROSE = (74, 58, 120), (240, 128, 134)
EMBER, ORANGE, GOLD, CREAM = (214, 96, 52), (245, 164, 66), (255, 210, 122), (255, 240, 214)


def rng(seed):
    return np.random.default_rng(seed)


def lerp(a, b, t):
    return a + (b - a) * t


def ramp(t, stops):
    """Colour ramp: t in [0,1] (array) -> RGB float array; stops = [(pos, (r,g,b)), ...]."""
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, [p for p, _ in stops], [col[c] for _, col in stops])
    return out


def to_img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def noise(seed, scale, w=W, h=H, octaves=5):
    """Smooth fractal value noise in [0,1], `scale` = size of the biggest features in pixels."""
    r = rng(seed)
    acc = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(scale / (2 ** o)))
        gw, gh = w // s + 3, h // s + 3
        g = r.random((gh, gw)).astype(np.float32)
        im = Image.fromarray(g, "F").resize((gw * s, gh * s), Image.BICUBIC)
        acc += amp * np.asarray(im, np.float32)[:h, :w]
        total += amp
        amp *= 0.5
    return acc / total


def glow(img_mask, radius, strength=1.0):
    m = img_mask.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(m, np.float32)[..., None] / 255 * strength


def add_light(base, mask, color, radius, strength=1.0):
    """Adds a blurred coloured glow of a greyscale mask to `base` (float RGB)."""
    return base + glow(mask, radius, strength) * np.array(color, np.float32)


def stars(base, seed, count=1400, region=None, sparkle=14, bright=1.0):
    """Tiny stars plus a few four-point sparkles (the Sunshine motif)."""
    r = rng(seed)
    layer = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y = int(r.random() * W), int(r.random() * H)
        if region is not None and not region(x, y):
            continue
        v = int(80 + 175 * r.random() ** 2.5)
        s = 1 + int(r.random() ** 6 * 2.2)
        d.ellipse((x - s, y - s, x + s, y + s), fill=v)
    base = base + np.asarray(layer, np.float32)[..., None] / 255 * np.array(CREAM, np.float32) * bright
    spark = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(spark)
    for _ in range(sparkle):
        x, y = int(r.random() * W), int(r.random() * H)
        if region is not None and not region(x, y):
            continue
        L = int(26 + r.random() * 46)
        t = 3
        d.polygon([(x, y - L), (x + t, y - t), (x + L // 3, y), (x + t, y + t), (x, y + L), (x - t, y + t),
                   (x - L // 3, y), (x - t, y - t)], fill=255)
    base = add_light(base, spark, GOLD, 2.5, 1.0)
    return add_light(base, spark, ORANGE, 14, 0.8)


def vignette(base, power=1.2, amount=0.55):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    return base * (1 - amount * np.clip(d / 1.4, 0, 1) ** power)[..., None]


def grain(base, seed, amount=3.0):
    return base + rng(seed).normal(0, amount, (H, W, 1)).astype(np.float32)


def emblem(img, cx, cy, size):
    """The flame emblem with a soft glow, as in the other Sunshine wallpapers."""
    if not os.path.exists(LOGO):
        return img
    logo = Image.open(LOGO).convert("RGBA")
    logo = logo.resize((size, int(size * logo.height / logo.width)), Image.LANCZOS)
    base = img.convert("RGBA")
    halo = Image.new("L", base.size, 0)
    halo.paste(logo.split()[3].point(lambda v: int(v * 0.8)), (cx - logo.width // 2, cy - logo.height // 2))
    glowed = np.asarray(base, np.float32)[..., :3] + glow(halo, size * 0.22, 0.9) * np.array(ORANGE, np.float32)
    base = to_img(glowed).convert("RGBA")
    base.alpha_composite(logo, (cx - logo.width // 2, cy - logo.height // 2))
    return base.convert("RGB")


def ss_draw(draw_fn, ss=2):
    """Anti-aliased greyscale mask: draw at `ss` x size, scale down."""
    im = Image.new("L", (W * ss, H * ss), 0)
    draw_fn(ImageDraw.Draw(im), ss)
    return im.resize((W, H), Image.LANCZOS)


# --------------------------------------------------------------------------------------------------------- Dunes
def dunes():
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
    sky = ramp(yy * 0.95 + (1 - xx) * 0.12, [(0, NAVY0), (0.42, (36, 30, 82)), (0.66, (170, 72, 92)), (0.82, (246, 140, 72)), (1, (255, 190, 100))])
    base = sky.copy()
    # the sun, low at the right, behind the ridges
    sx, sy, sr = int(W * 0.72), int(H * 0.60), 250
    sun = ss_draw(lambda d, s: d.ellipse(((sx - sr) * s, (sy - sr) * s, (sx + sr) * s, (sy + sr) * s), fill=255))
    base = add_light(base, sun, GOLD, 220, 0.9)
    base = add_light(base, sun, ORANGE, 520, 0.55)
    sunk = np.clip((np.mgrid[0:H, 0:W][0].astype(np.float32) - (sy - sr)) / (2 * sr), 0, 1)[..., None]
    sun_col = lerp(np.array(CREAM, np.float32), np.array(ORANGE, np.float32), sunk * 0.9)
    base = lerp(base, sun_col, (np.asarray(sun, np.float32) / 255)[..., None] * 0.96)
    base = stars(base, 11, 900, region=lambda x, y: y < H * 0.55, sparkle=10)
    # layered ridges, far (light, hazy) to near (dark, sharp): each is a sum of sines
    r = rng(5)
    layers = [(0.60, 0.9), (0.68, 0.78), (0.76, 0.62), (0.84, 0.46), (0.93, 0.28)]
    haze_col = np.array((190, 84, 92), np.float32)
    for i, (level, bright) in enumerate(layers):
        ph = r.random(3) * 6.28
        amp = 0.045 + 0.012 * i
        curve = level + amp * (np.sin(xx * (2.2 + i * 0.5) * math.pi + ph[0]) * 0.6
                               + np.sin(xx * (5.1 + i) * math.pi + ph[1]) * 0.25
                               + np.sin(xx * (9.7 + i) * math.pi + ph[2]) * 0.08)
        mask = np.clip((yy - curve) * H / 3.0, 0, 1)         # 3px soft edge
        # ridge colour: lit edge near the sun, deep violet-navy body
        depth = np.clip((yy - curve) * 5.5, 0, 1)
        body = ramp(depth, [(0, lerp(np.array(VIOLET, np.float32), np.array(ROSE, np.float32), 0.25 * bright)),
                            (1, lerp(np.array(NAVY1, np.float32), np.array(VIOLET, np.float32), 0.5 * bright))])
        body = lerp(body, haze_col, (0.5, 0.36, 0.22, 0.1, 0.0)[i])
        near_sun = np.exp(-((xx - 0.72) / 0.18) ** 2)[..., None]
        rim = np.clip(1 - (yy - curve) * H / 26, 0, 1)[..., None] * near_sun * np.array(ORANGE, np.float32) * (0.9 - i * 0.12)
        base = base * (1 - mask[..., None]) + (body + rim) * mask[..., None]
    base = emblem(to_img(base), int(W * 0.5), int(H * 0.84), 300)
    return vignette(np.asarray(base, np.float32), amount=0.5)


# --------------------------------------------------------------------------------------------------------- Ringed
def ringed():
    base = np.zeros((H, W, 3), np.float32) + np.array(NAVY0, np.float32)
    n = noise(3, 900, octaves=6)
    haze = ramp(n, [(0, NAVY0), (0.55, NAVY1), (0.8, (52, 40, 86)), (1, (96, 60, 100))])
    base = lerp(base, haze, 0.8)
    base = stars(base, 21, 2200, sparkle=16)
    cx, cy, R = int(W * 0.30), int(H * 0.52), 760
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = (xx - cx) / R, (yy - cy) / R
    rr = np.sqrt(dx * dx + dy * dy)
    disc = np.clip((1 - rr) * R / 2.5, 0, 1)
    # lit from the right: crescent = disc minus a second, offset disc
    ox = 0.34
    rr2 = np.sqrt((dx + ox) ** 2 + dy * dy)
    lit = np.clip((rr2 - 1.0) * R / 3 + 0.5, 0, 1) * disc
    z = np.sqrt(np.clip(1 - rr * rr, 0, 1))
    bands = 0.5 + 0.5 * np.sin(dy * 26 + 2 * noise(8, 500, octaves=3) * 3)
    surf = ramp(z * 0.6 + bands * 0.25, [(0, (60, 28, 54)), (0.5, EMBER), (0.8, ORANGE), (1, GOLD)])
    night = ramp(bands * 0.4, [(0, (14, 16, 34)), (1, (30, 30, 62))])
    planet = night * (1 - lit[..., None]) + surf * lit[..., None]
    base = base * (1 - disc[..., None]) + planet * disc[..., None]
    rim = Image.fromarray((np.clip(lit * 255, 0, 255)).astype(np.uint8))
    base = add_light(base, rim, ORANGE, 60, 0.5)
    # the ring: a thin tilted ellipse in front of and behind the planet
    def ring(d, s):
        for k, (a, b, wd) in enumerate([(1.95, 0.20, 5), (1.78, 0.18, 3), (2.10, 0.22, 2), (1.62, 0.15, 7)]):
            d.ellipse(((cx - a * R) * s, (cy - b * R) * s, (cx + a * R) * s, (cy + b * R) * s), outline=255, width=wd * s)
    rm = ring and ss_draw(ring)
    rm_arr = np.asarray(rm, np.float32) / 255
    # the front half of the ring hides the planet, the back half is hidden by it
    front = (yy > cy).astype(np.float32)
    vis = rm_arr * np.where(front > 0, 1.0, 1 - disc)
    tint = np.array(GOLD, np.float32) * (0.35 + 0.65 * np.clip(0.5 + dx * 0.4, 0, 1))[..., None]
    base = base * (1 - vis[..., None] * 0.9) + tint * vis[..., None] * 0.9
    base = add_light(base, Image.fromarray((vis * 255).astype(np.uint8)), ORANGE, 8, 0.35)
    # two moons
    def moons(d, s):
        for mx, my, mr in [(int(W * 0.60), int(H * 0.30), 30), (int(W * 0.47), int(H * 0.78), 16)]:
            d.ellipse(((mx - mr) * s, (my - mr) * s, (mx + mr) * s, (my + mr) * s), fill=255)
    mm = ss_draw(moons)
    base = lerp(base, np.array(GOLD, np.float32), (np.asarray(mm, np.float32) / 255)[..., None] * 0.9)
    base = add_light(base, mm, ORANGE, 18, 0.6)
    img = emblem(to_img(base), int(W * 0.80), int(H * 0.50), 340)
    return vignette(np.asarray(img, np.float32), amount=0.5)


# --------------------------------------------------------------------------------------------------------- Ascent
def ascent():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = ramp((yy / H) * 0.8 + (1 - xx / W) * 0.1, [(0, NAVY0), (0.5, (30, 26, 70)), (0.85, (110, 56, 96)), (1, (200, 96, 70))])
    base = base + noise(4, 1100, octaves=5)[..., None] * np.array((10, 6, 14), np.float32)
    base = stars(base, 31, 1500, region=lambda x, y: y < H * 0.75, sparkle=14)
    # the craft climbs along a line from the lower-left corner; its trail is a ribbon of sunlight (gold, ember, rose)
    hx, hy = int(W * 0.60), int(H * 0.38)
    x0, y0 = -120.0, H + 120.0
    dist = math.hypot(hx - x0, hy - y0)
    ux, uy = (hx - x0) / dist, (hy - y0) / dist
    t = (xx - x0) * ux + (yy - y0) * uy            # along the line
    c = -(xx - x0) * uy + (yy - y0) * ux           # across it
    ribbon = np.zeros((H, W), np.float32)
    grow = np.clip(t / dist, 0, 1)                 # the trail widens toward the craft
    for col, off in ((GOLD, 0), (ORANGE, 1), (ROSE, 2)):
        centre = (off - 1) * (30 + 70 * grow)
        half = 16 + 26 * grow
        m = np.clip((1 - np.abs(c - centre) / half) * 5, 0, 1) * np.clip(t / 200, 0, 1) * (t < dist - 140)
        m = m * (0.25 + 0.75 * grow ** 0.8)
        ribbon = np.maximum(ribbon, m)
        base = base * (1 - m[..., None]) + np.array(col, np.float32) * m[..., None]
    rib = Image.fromarray((np.clip(ribbon, 0, 1) * 255).astype(np.uint8))
    base = add_light(base, rib, ORANGE, 40, 0.7)
    def craft(d, s):
        pts = lambda L: [((hx + u * ux - v * uy) * s, (hy + u * uy + v * ux) * s) for u, v in L]
        body = [(190, 0), (120, 34), (-110, 40), (-150, 28), (-150, -28), (-110, -40), (120, -34)]
        d.polygon(pts(body), fill=255)
        for sgn in (1, -1):
            d.polygon(pts([(-30, sgn * 38), (-140, sgn * 98), (-160, sgn * 98), (-150, sgn * 36)]), fill=255)
    cm = ss_draw(craft)
    cmask = np.asarray(cm, np.float32)[..., None] / 255
    shade = ramp(np.clip((xx - hx + 200) / 400, 0, 1) * 0.6 + 0.2, [(0, (40, 36, 84)), (1, (250, 214, 160))])
    base = base * (1 - cmask) + shade * cmask
    wx, wy = hx + 60 * ux, hy + 60 * uy
    win = ss_draw(lambda d, s: d.ellipse(((wx - 12) * s, (wy - 12) * s, (wx + 12) * s, (wy + 12) * s), fill=255))
    base = add_light(base, cm.filter(ImageFilter.MaxFilter(3)), GOLD, 26, 0.5)
    base = lerp(base, np.array(NAVY0, np.float32), (np.asarray(win, np.float32) / 255)[..., None] * 0.8)
    # far low sun glow on the horizon
    hz = ss_draw(lambda d, s: d.ellipse(((W * 0.05 - 700) * s, (H * 1.05 - 160) * s, (W * 0.05 + 700) * s, (H * 1.05 + 160) * s), fill=255))
    base = add_light(base, hz, GOLD, 200, 0.8)
    img = emblem(to_img(base), int(W * 0.84), int(H * 0.82), 300)
    return vignette(np.asarray(img, np.float32), amount=0.5)


# --------------------------------------------------------------------------------------------------------- Orbit
def orbit():
    base = np.zeros((H, W, 3), np.float32) + np.array(NAVY0, np.float32)
    n = noise(9, 1000, octaves=6)
    base = lerp(base, ramp(n, [(0, NAVY0), (0.6, NAVY1), (1, (58, 40, 84))]), 0.85)
    base = stars(base, 41, 1800, sparkle=14)
    cx, cy, R = int(W * 0.50), int(H * 0.50), 560
    # thin orbit arcs
    def arcs(d, s):
        for a, b, wd in [(1.9, 1.3, 3), (2.5, 1.7, 2), (3.1, 2.1, 2)]:
            d.arc(((cx - a * R) * s, (cy - b * R) * s, (cx + a * R) * s, (cy + b * R) * s), 200, 340, fill=255, width=wd * s)
    am = ss_draw(arcs)
    base = add_light(base, am, GOLD, 3, 0.6)
    # the dark world with a golden rim (an eclipse), and a soft corona
    world = ss_draw(lambda d, s: d.ellipse(((cx - R) * s, (cy - R) * s, (cx + R) * s, (cy + R) * s), fill=255))
    corona = world.filter(ImageFilter.MaxFilter(1))
    base = add_light(base, corona, ORANGE, 150, 0.75)
    base = add_light(base, corona, GOLD, 45, 0.7)
    wm = np.asarray(world, np.float32)[..., None] / 255
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / R
    surf = ramp(0.2 + 0.25 * noise(13, 420, octaves=4), [(0, (6, 8, 18)), (1, (34, 28, 64))])
    # the rim light: strongest at the top right, fading round
    ang = np.arctan2(yy - cy, xx - cx)
    rimk = np.clip(np.cos(ang + 0.9) * 0.5 + 0.5, 0, 1) ** 2.5
    rim = np.clip((d - 0.965) / 0.035, 0, 1) * rimk
    surf = surf + rim[..., None] * np.array(GOLD, np.float32) * 1.6
    base = base * (1 - wm) + surf * wm
    # the moon
    mx, my, mr = int(W * 0.79), int(H * 0.30), 120
    moon = ss_draw(lambda d, s: d.ellipse(((mx - mr) * s, (my - mr) * s, (mx + mr) * s, (my + mr) * s), fill=255))
    mm = np.asarray(moon, np.float32)[..., None] / 255
    md = np.sqrt((xx - mx) ** 2 + (yy - my) ** 2) / mr
    mlit = np.clip(1.0 - np.sqrt((xx - mx + 70) ** 2 + (yy - my - 40) ** 2) / (mr * 1.5), 0, 1)
    msurf = ramp(mlit, [(0, (30, 26, 56)), (0.5, EMBER), (1, GOLD)])
    base = base * (1 - mm) + msurf * mm
    base = add_light(base, moon, ORANGE, 40, 0.45)
    img = emblem(to_img(base), int(W * 0.50), int(H * 0.50 + 4), 0) if False else to_img(base)
    img = emblem(img, int(W * 0.50), int(H * 0.50), 190)
    return vignette(np.asarray(img, np.float32), amount=0.55)


# --------------------------------------------------------------------------------------------------------- Nebula
def nebula():
    n1 = noise(51, 1300, octaves=7)
    n2 = noise(52, 700, octaves=6)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # a bright ridge of gas running diagonally across the frame
    ridge = np.exp(-(((yy / H - 0.62 + 0.28 * (xx / W - 0.5)) + (n1 - 0.5) * 0.35) / 0.17) ** 2)
    dens = np.clip(ridge * (0.45 + 0.9 * n2) + (n1 - 0.55) * 0.5, 0, 1) ** 1.2
    base = ramp(dens, [(0, NAVY0), (0.25, (38, 28, 76)), (0.5, (150, 52, 100)), (0.72, (240, 120, 70)), (0.9, GOLD), (1, CREAM)]).astype(np.float32)
    dl = noise(53, 600, octaves=5)
    dark = np.clip((dl - 0.56) / 0.12, 0, 1) ** 1.5                      # dust lanes, soft edged
    base = base * (1 - 0.55 * dark[..., None] * np.clip(dens * 2, 0, 1)[..., None])
    base = base + (noise(54, 150, octaves=3) - 0.5)[..., None] * 18 * dens[..., None]
    base = stars(base, 61, 2600, sparkle=0)
    # a few bright stars with diffraction spikes
    r = rng(62)
    spk = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(spk)
    for _ in range(7):
        x, y = int(r.random() * W), int(r.random() * H)
        L = int(120 + r.random() * 260)
        d.line((x - L, y, x + L, y), fill=150, width=3)
        d.line((x, y - L, x, y + L), fill=150, width=3)
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=255)
    base = add_light(base, spk, CREAM, 2.5, 1.0)
    base = add_light(base, spk, ORANGE, 24, 0.9)
    img = emblem(to_img(base), int(W * 0.84), int(H * 0.17), 300)
    return vignette(np.asarray(img, np.float32), amount=0.5)


MAKERS = {"Dunes": dunes, "Ringed": ringed, "Ascent": ascent, "Orbit": orbit, "Nebula": nebula}
TITLES = {"Dunes": "Dunes", "Ringed": "Ringed planet", "Ascent": "Ascent", "Orbit": "Orbit", "Nebula": "Nebula"}


def write(outdir, name, arr, seed):
    img = to_img(grain(arr, seed))
    pkg = os.path.join(outdir, f"SunshineOS-Voyage-{name}")
    images = os.path.join(pkg, "contents", "images")
    os.makedirs(images, exist_ok=True)
    img.save(os.path.join(images, "3840x2160.png"), optimize=True)
    img.resize((1920, 1080), Image.LANCZOS).save(os.path.join(images, "1920x1080.png"), optimize=True)
    with open(os.path.join(pkg, "metadata.json"), "w") as f:
        json.dump({"KPackageStructure": "Wallpaper/Images",
                   "KPlugin": {"Id": f"SunshineOS-Voyage-{name}", "Name": f"Sunshine OS Voyage - {TITLES[name]}",
                               "Authors": [{"Name": "Sunshine OS"}], "License": "All rights reserved"}}, f, indent=2)
        f.write("\n")
    print("wrote", pkg)


def main(argv):
    if not argv:
        sys.exit(__doc__)
    outdir, names = argv[0], argv[1:] or list(MAKERS)
    for i, name in enumerate(names):
        if name not in MAKERS:
            sys.exit(f"unknown wallpaper {name}; known: {', '.join(MAKERS)}")
        write(outdir, name, MAKERS[name](), 100 + i)


if __name__ == "__main__":
    main(sys.argv[1:])
