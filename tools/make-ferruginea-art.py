#!/usr/bin/env python3
"""Procedural art of the Sun Ferruginea: palette, logo (SVG + PNG), fastfetch logo and five wallpapers. Deterministic (fixed seeds), no stock art.

  tools/make-ferruginea-art.py OUTDIR [--only palette|logo|fastfetch|wallpapers] [--quick]   (--quick: 960x540 wallpapers for tests)

Every number comes from the design maths (DESIGNMATH=~/Projects/design-math) or from one ratio, RHO = sqrt(2), the project's scale ratio.
Hue anchors are measured, not chosen: red is the hue of sRGB red, orange of CSS orange, rust of the iron-oxide pigment #b7410e,
rusted orange is half way between rust and orange. The child Sun Sangvinius overrides ANCHORS (and the paint functions' tone, not their code).
Needs Pillow, numpy and rsvg-convert."""
import importlib.util, json, math, os, subprocess, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math")))
import designmath as d

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RHO = math.sqrt(2)
RUST_PIGMENT = "#b7410e"
HUE = {"red": d.parse("#ff0000")[2], "orange": d.parse("#ffa500")[2], "rust": d.parse(RUST_PIGMENT)[2]}
HUE["rusted_orange"] = (HUE["rust"] + HUE["orange"]) / 2
CHROMA = d.parse(RUST_PIGMENT)[1]
GRAY_CHROMA = min(CHROMA * 0.15, 0.02)       # the surface-chroma rule of tokens.py: grays keep a trace of the rust hue
ANCHORS = {"hues": {k: round(v, 2) for k, v in HUE.items()}, "chroma": round(CHROMA, 4), "gray_chroma": round(GRAY_CHROMA, 4)}
STEPS = (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950)


def ramps(anchors=ANCHORS):
    """One tonal ramp (designmath.ramp, L 0.97 -> 0.18) per identity colour."""
    h, c, g = anchors["hues"], anchors["chroma"], anchors["gray_chroma"]
    return {"red": d.ramp(d.oklch(0.6, c, h["red"])), "rust": d.ramp(d.oklch(0.6, c, h["rust"])),
            "rusted_orange": d.ramp(d.oklch(0.6, c, h["rusted_orange"])), "orange": d.ramp(d.oklch(0.6, c, h["orange"])),
            "gray": d.ramp(d.oklch(0.6, g, h["rust"]))}   # gray's ramp chroma bell peaks at g


def identity(rm):
    """star colour = rusted orange 500, accent = gray 400 (the neutral of the plate), both from the ramps"""
    return {"color": rm["rusted_orange"][500], "accent": rm["gray"][400]}


# ---------- noise and colour ----------
def fbm(h, w, seed, octaves=6, base=4, persistence=0.55):
    """fractal value noise in 0..1, shape (h, w); each octave doubles the grid, amplitude falls by `persistence`"""
    rng = np.random.RandomState(seed); out = np.zeros((h, w), np.float32); amp = 1.0; total = 0.0
    for o in range(octaves):
        n = base * 2 ** o
        grid = rng.rand(max(2, round(n * h / w)) + 1, n + 1).astype(np.float32)
        out += amp * np.asarray(Image.fromarray(grid, "F").resize((w, h), Image.BICUBIC)); total += amp; amp *= persistence
    out /= total
    lo, hi = np.percentile(out, 0.5), np.percentile(out, 99.5)
    return np.clip((out - lo) / (hi - lo), 0, 1)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def lut(ramp, lo=950, hi=50, n=256):
    """colour table from dark (index 0) to light (n-1) through the ramp steps, linear in sRGB between steps"""
    pts = [np.array(d.hex_to_rgb(ramp[s])) for s in STEPS[::-1] if lo >= s >= hi]
    xs = np.linspace(0, len(pts) - 1, n); i = np.minimum(xs.astype(int), len(pts) - 2); f = (xs - i)[:, None]
    return np.array(pts)[i] * (1 - f) + np.array(pts)[i + 1] * f


def paint(t, tables, wr, wg):
    """tone t (0..1) -> rgb float (h,w,3): rust-orange table, blended with red and gray tables where wr/wg are high"""
    ix = np.clip((t * 255).astype(int), 0, 255)
    base, red, gray = (tables[k][ix] for k in ("base", "red", "gray"))
    wr, wg = wr[..., None], wg[..., None]
    return base * (1 - wr - wg) + red * wr + gray * wg


def rust_field(h, w, seed, light=0.0):
    """the oxidation patina: tone with pitting and relief shading, plus the red and gray weight maps. Returns rgb in 0..1."""
    rm = ramps(); tables = {"base": lut({s: rm["rusted_orange"][s] for s in STEPS}), "red": lut(rm["red"]), "gray": lut(rm["gray"])}
    # the base table follows the hue ladder dark rust -> rusted orange -> orange as the tone rises
    ladder = [rm["rust"][950], rm["rust"][800], rm["rust"][600], rm["rusted_orange"][500], rm["rusted_orange"][400], rm["orange"][300], rm["orange"][200]]
    pts = np.array([d.hex_to_rgb(c) for c in ladder]); xs = np.linspace(0, len(pts) - 1, 256); i = np.minimum(xs.astype(int), len(pts) - 2)
    tables["base"] = pts[i] * (1 - (xs - i)[:, None]) + pts[i + 1] * (xs - i)[:, None]
    height = fbm(h, w, seed, 6, 3, 0.5)
    pits = fbm(h, w, seed + 1, 6, 12)
    gy, gx = np.gradient(height * 0.5 + pits * 0.5)
    shade = np.clip(0.5 + (gx + gy) * h * 0.1, 0, 1)                       # relief: light from the upper left
    t = np.clip(0.18 + 0.62 * height + 0.25 * (shade - 0.5) + light - 0.22 * smooth(pits, 0.7, 1.0), 0, 1)
    wr = smooth(fbm(h, w, seed + 2, 5, 2), 0.62, 0.9) * 0.85               # red blooms
    wg = smooth(fbm(h, w, seed + 3, 5, 3), 0.7, 0.95) * 0.9 * (1 - wr)     # bare grey steel where the rust flaked
    return paint(t, tables, wr, wg), tables


def vignette(h, w, strength=1 / RHO):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); r = np.hypot((x - w / 2) / (w / 2), (y - h / 2) / (h / 2)) / RHO
    return 1 - strength * smooth(r, 0.35, 1.0)[..., None]


def save(rgb, path, quality=90):
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=quality, optimize=True, subsampling=0)


def mix(a, b, m):
    return a * (1 - m[..., None]) + b * m[..., None]


# ---------- logo ----------
def logo_svg(rm, mono=False):
    """An iron unit cell seen along its diagonal: a hexagon of three faces, a node at the near corner and at the six outer corners.
    Sizes are R * RHO**-k; no gear, no crab: not the Rust project's marks."""
    C, R = 256.0, 256.0 / RHO ** 0.5
    pt = lambda deg: (C + R * math.cos(math.radians(deg)), C - R * math.sin(math.radians(deg)))
    v = {a: pt(a) for a in (90, 30, -30, -90, -150, 150)}
    fmt = lambda p: f"{p[0]:.2f},{p[1]:.2f}"
    faces = {"top": (rm["orange"][300], [(C, C), v[150], v[90], v[30]]), "right": (rm["rusted_orange"][500], [(C, C), v[30], v[-30], v[-90]]),
             "left": (rm["red"][700], [(C, C), v[-90], v[-150], v[150]])}
    edge, gap = R / RHO ** 7, R / RHO ** 8
    node_big, node_small = R / RHO ** 4, R / RHO ** 5
    gray, dark = rm["gray"][400], rm["gray"][950]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">']
    if not mono:
        out.append('<defs><filter id="rust" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="4" seed="7" result="n"/>'
                   f'<feColorMatrix in="n" type="matrix" values="0 0 0 0 {d.hex_to_rgb(dark)[0]:.3f}  0 0 0 0 {d.hex_to_rgb(dark)[1]:.3f}  0 0 0 0 {d.hex_to_rgb(dark)[2]:.3f}  0 0 0 -1.6 1.05" result="speck"/>'
                   '<feComposite in="speck" in2="SourceGraphic" operator="in"/></filter></defs>')
    for name, (fill, poly) in faces.items():
        if mono:   # a knock-out gap between the faces: each face shrinks towards its centroid by 1 - RHO**-6
            cx_, cy_ = sum(p[0] for p in poly) / 4, sum(p[1] for p in poly) / 4; k = 1 - RHO ** -6
            poly = [(cx_ + (p[0] - cx_) * k, cy_ + (p[1] - cy_) * k) for p in poly]
        pts = " ".join(fmt(p) for p in poly)
        out.append(f'<polygon points="{pts}" fill="{"#ffffff" if mono else fill}" stroke="{"none" if mono else dark}" stroke-width="{gap:.2f}" stroke-linejoin="round"/>')
        if not mono:
            out.append(f'<polygon points="{pts}" fill="#000" filter="url(#rust)" opacity="0.55"/>')
    for p in v.values():
        out.append(f'<circle cx="{p[0]:.2f}" cy="{p[1]:.2f}" r="{node_small:.2f}" fill="{"#ffffff" if mono else gray}" stroke="{"none" if mono else dark}" stroke-width="{gap:.2f}"/>')
    if mono:
        out.append(f'<circle cx="{C}" cy="{C}" r="{node_big:.2f}" fill="none" stroke="#ffffff" stroke-width="{edge:.2f}"/>')
        out.append(f'<circle cx="{C}" cy="{C}" r="{node_big / RHO ** 2:.2f}" fill="#ffffff"/>')
    else:
        out.append(f'<circle cx="{C}" cy="{C}" r="{node_big:.2f}" fill="{rm["orange"][100]}" stroke="{dark}" stroke-width="{edge:.2f}"/>')
        out.append(f'<circle cx="{C}" cy="{C}" r="{node_big / RHO ** 2:.2f}" fill="{rm["rusted_orange"][600]}"/>')
    out.append("</svg>")
    return "\n".join(out)


def render_svg(svg_path, png_path, size):
    subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), "-o", png_path, svg_path], check=True)


def make_logo(out, rm):
    os.makedirs(out, exist_ok=True)
    for name, mono in (("logo", False), ("logo-mono", True)):
        with open(f"{out}/{name}.svg", "w") as f: f.write(logo_svg(rm, mono))
    render_svg(f"{out}/logo.svg", f"{out}/logo.png", 512)
    render_svg(f"{out}/logo.svg", f"{out}/logo-256.png", 256)
    render_svg(f"{out}/logo-mono.svg", f"{out}/logo-mono.png", 512)


def make_fastfetch(out):
    spec = importlib.util.spec_from_file_location("mfl", f"{ROOT}/tools/make-fastfetch-logos.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    with open(f"{out}/fastfetch.txt", "w", encoding="utf-8") as f: f.write(m.block_art(f"{out}/logo.png"))


# ---------- wallpapers ----------
def scene_patina(w, h, rm):
    rgb, _ = rust_field(h, w, 11); return rgb * vignette(h, w)


def scene_gate(w, h, rm):
    """the Gate (scene 2): a dark rusted wall, an arch opening of height H/RHO and width H/2 (ratio RHO), lit from beyond"""
    wall, tables = rust_field(h, w, 23, light=-0.2); wall = wall * 0.55
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    aw, ah = h / 2, h / RHO; cx, base = w / 2, h * (1 - 1 / RHO ** 3)
    r = aw / 2; top = base - ah
    inside = (np.abs(x - cx) <= r) & (y >= top + r) & (y <= base)
    inside |= ((x - cx) ** 2 + (y - (top + r)) ** 2 <= r * r) & (y < top + r)
    frame = r / RHO ** 2                                                    # frame thickness
    outer = (np.abs(x - cx) <= r + frame) & (y >= top - frame + r) & (y <= base)
    outer |= ((x - cx) ** 2 + (y - (top + r)) ** 2 <= (r + frame) ** 2) & (y < top + r)
    f = np.clip((y - top) / ah, 0, 1)                                       # 0 at the crown, 1 at the sill
    hex_ = lambda c: np.array(d.hex_to_rgb(c))
    light = hex_(rm["gray"][300]) * (1 - f[..., None]) + hex_(rm["rusted_orange"][300]) * f[..., None]
    light = light * (1 - smooth(f, 0.55, 1.0)[..., None]) + hex_(rm["orange"][100]) * smooth(f, 0.55, 1.0)[..., None]
    glow = np.exp(-(((x - cx) / (w / RHO ** 2)) ** 2 + ((y - base) / (h / RHO ** 2)) ** 2)).astype(np.float32)
    wall = wall + glow[..., None] * hex_(rm["rusted_orange"][500]) * 0.32
    stone, _ = rust_field(h, w, 29, light=0.05)                             # the frame is a lighter, separately weathered plate
    rgb = mix(wall, stone * 0.7, (outer & ~inside).astype(np.float32)); rgb = mix(rgb, light, inside.astype(np.float32))
    return rgb * vignette(h, w)


def scene_orbit(w, h, rm):
    """five engraved orbits, radii H/2 * RHO**-k, planets placed by the golden angle, a sun at the centre"""
    plate, _ = rust_field(h, w, 37, light=-0.12); plate = plate * 0.7
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); cx, cy = w / 2, h / 2; r = np.hypot(x - cx, y - cy)
    hex_ = lambda c: np.array(d.hex_to_rgb(c))
    line = h / RHO ** 10; rgb = plate
    for k in range(5):
        R = h / 2 * RHO ** (-k) * 0.98
        ring = np.exp(-(((r - R) / line) ** 2))                              # engraved groove: dark core, light lip
        lip = np.exp(-(((r - R - line * 1.6) / (line * 0.8)) ** 2))
        rgb = rgb * (1 - 0.65 * ring[..., None]) + lip[..., None] * hex_(rm["orange"][300]) * 0.35
        a = math.radians(137.5077640 * (k + 1)); px, py = cx + R * math.cos(a), cy + R * math.sin(a); pr = h / RHO ** (7 + k * 0.5)
        dist = np.hypot(x - px, y - py); body = smooth(pr - dist, -1.5, 1.5)
        rgb = mix(rgb, np.broadcast_to(hex_(rm["orange"][200] if k % 2 else rm["red"][600]), rgb.shape), body)
    sun = h / RHO ** 6
    rgb = rgb + np.exp(-((r / (sun * 3)) ** 2))[..., None] * hex_(rm["orange"][400]) * 0.5
    rgb = mix(rgb, np.broadcast_to(hex_(rm["orange"][100]), rgb.shape), smooth(sun - r, -1.5, 1.5))
    return rgb * vignette(h, w)


def scene_emblem(w, h, rm, tmp):
    plate, _ = rust_field(h, w, 53, light=-0.25); plate = plate * 0.5
    size = round(h / RHO)
    svg = f"{tmp}/emblem.svg"; png = f"{tmp}/emblem.png"
    with open(svg, "w") as f: f.write(logo_svg(rm))
    render_svg(svg, png, size)
    mark = np.asarray(Image.open(png).convert("RGBA"), np.float32) / 255.0
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); r = np.hypot(x - w / 2, y - h / 2)
    plate = plate + np.exp(-((r / (h / RHO)) ** 2))[..., None] * np.array(d.hex_to_rgb(rm["rusted_orange"][600])) * 0.28
    x0, y0 = (w - size) // 2, (h - size) // 2; a = mark[..., 3:4]
    plate[y0:y0 + size, x0:x0 + size] = plate[y0:y0 + size, x0:x0 + size] * (1 - a) + mark[..., :3] * a
    return plate * vignette(h, w)


def scene_dawn(w, h, rm):
    """a horizon at 1 - RHO**-1.5 of the height, a low sun, four rusted ridges; each ridge is darker and lower than the one behind"""
    hex_ = lambda c: np.array(d.hex_to_rgb(c))
    y = np.arange(h, dtype=np.float32)[:, None]; hz = h * (1 - RHO ** -1.5)
    s = np.clip(y / hz, 0, 1)
    stops = [hex_(rm["gray"][900]), hex_(rm["rust"][800]), hex_(rm["rusted_orange"][500]), hex_(rm["orange"][300])]
    pos = np.array([0, 0.45, 0.8, 1.0]); sky = np.zeros((h, 1, 3), np.float32)
    for c in range(3): sky[:, 0, c] = np.interp(s[:, 0], pos, [p[c] for p in stops])
    rgb = np.broadcast_to(sky, (h, w, 3)).copy()
    X, Y = np.mgrid[0:h, 0:w].astype(np.float32)[::-1]; r = np.hypot(X - w / 2, Y - hz)
    sun = h / RHO ** 3.5
    rgb += np.exp(-((r / (sun * 4)) ** 2))[..., None] * hex_(rm["orange"][300]) * 0.55
    rgb = mix(rgb, np.broadcast_to(hex_(rm["orange"][100]), rgb.shape), smooth(sun - r, -1.5, 1.5))
    for k in range(4):
        amp = h / RHO ** (3 + k); base = hz + h * (1 - RHO ** -1.5) * (k + 1) / 5 * 0.55
        profile = (fbm(1 + 2, w, 71 + k, 7, 3)[1] - 0.5) * 2 * amp            # 1-D ridge line from the 2nd row of a thin noise strip
        edge = base + profile[None, :]
        mask = smooth(y - edge, -1.5, 1.5)
        tone = hex_(rm["rust"][500 + 100 * k if k < 4 else 900]) * (1 - 0.12 * k)
        rgb = mix(rgb, np.broadcast_to(tone, rgb.shape), np.broadcast_to(mask, (h, w)))
    grain, _ = rust_field(h, w, 91); rgb = rgb * (0.9 + 0.1 * grain.mean(axis=2, keepdims=True) * 2)
    return rgb * vignette(h, w, 1 / RHO ** 2)


def make_wallpapers(out, rm, quick=False):
    os.makedirs(out, exist_ok=True)
    w, h = (960, 540) if quick else (3840, 2160)
    scenes = [lambda: scene_patina(w, h, rm), lambda: scene_gate(w, h, rm), lambda: scene_orbit(w, h, rm),
              lambda: scene_emblem(w, h, rm, out), lambda: scene_dawn(w, h, rm)]
    for n, make in enumerate(scenes, 1):
        rgb = make(); big = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
        im = Image.fromarray(big)
        if not quick: im.save(f"{out}/wallpaper-{n}-3840x2160.jpg", quality=90, optimize=True, subsampling=0)
        im.resize((1920, 1080) if not quick else (480, 270), Image.LANCZOS).save(f"{out}/wallpaper-{n}-1920x1080.jpg", quality=90, optimize=True, subsampling=0)
        print("wallpaper", n, flush=True)
    for f in ("emblem.svg", "emblem.png"):
        if os.path.exists(f"{out}/{f}"): os.remove(f"{out}/{f}")


def main(argv):
    if not argv or argv[0].startswith("--"): sys.exit(__doc__)
    out = argv[0]; only = argv[argv.index("--only") + 1] if "--only" in argv else None
    rm = ramps(); ident = identity(rm); os.makedirs(out, exist_ok=True)
    if only in (None, "palette"):
        with open(f"{out}/palette.json", "w") as f:
            json.dump({"anchors": ANCHORS, "identity": ident, "ramps": {k: {str(s): v for s, v in r.items()} for k, r in rm.items()}}, f, indent=1)
    if only in (None, "logo", "fastfetch"): make_logo(out, rm)
    if only in (None, "fastfetch"): make_fastfetch(out)
    if only in (None, "wallpapers"): make_wallpapers(out, rm, "--quick" in argv)
    print(json.dumps(ident))


if __name__ == "__main__":
    main(sys.argv[1:])
