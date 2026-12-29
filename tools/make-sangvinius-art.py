#!/usr/bin/env python3
"""Procedural art of the Sun Sangvinius, child of Ferruginea: palette, logo (SVG + PNG), fastfetch logo and five wallpapers. Deterministic, no stock art.

  tools/make-sangvinius-art.py OUTDIR [--only palette|logo|fastfetch|wallpapers] [--quick]

It reuses the machinery of tools/make-ferruginea-art.py (noise, tone tables, scenes) and overrides only what the child owns, as that file says:
the anchors (hues and chroma) and the logo; the Ferruginea ramp names are re-used for the new colours, so the scenes recolour without a copy:
  red -> crimson (CSS crimson #dc143c), rust -> velvet (the Sun's seed #8f1530), rusted_orange -> blood (half way between crimson and velvet),
  orange -> bright blood (sRGB red), gray -> black (the seed's hue with the trace chroma of the surface rule).
Needs Pillow, numpy, rsvg-convert and design-math (DESIGNMATH=...)."""
import importlib.util, json, math, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math")))
import designmath as d


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, f"{ROOT}/{rel}"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


F = load("make_ferruginea_art", "tools/make-ferruginea-art.py")
L = load("make_sangvinius_logo", "tools/make-sangvinius-logo.py")
SEED = L.SEED
_, SEED_C, SEED_H = d.parse(SEED)
H = {"crimson": d.parse("#dc143c")[2], "velvet": SEED_H, "bright": d.parse("#ff0000")[2]}
H["blood"] = (H["crimson"] + H["velvet"]) / 2
GRAY_CHROMA = min(SEED_C * 0.15, 0.02)       # the surface-chroma rule of tokens.py: the black keeps a trace of the velvet hue
ANCHORS = {"hues": {k: round(v, 2) for k, v in H.items()}, "chroma": round(SEED_C, 4), "gray_chroma": round(GRAY_CHROMA, 4)}


def ramps(anchors=ANCHORS):
    h, c, g = anchors["hues"], anchors["chroma"], anchors["gray_chroma"]
    return {"red": d.ramp(d.oklch(0.6, c, h["crimson"])), "rust": d.ramp(d.oklch(0.6, c, h["velvet"])),
            "rusted_orange": d.ramp(d.oklch(0.6, c, h["blood"])), "orange": d.ramp(d.oklch(0.6, c, h["bright"])),
            "gray": d.ramp(d.oklch(0.6, g, h["velvet"]))}


def identity(rm):
    """star colour = the seed (what the tokens check and the whole theme derive from); accent = crimson 400 from the ramp"""
    return {"color": SEED, "accent": rm["red"][400]}


def logo_svg(rm, mono=False):
    return L.svg("dark", bg_rect=False, mono=mono)


def scene_velvet(w, h, rm):
    """velvet drapery (scene 1): vertical folds, sine ridges of period W/RHO**k bent by low noise, shaded by the fold's slope"""
    hex_ = lambda c: np.array(d.hex_to_rgb(c))
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    bend = (F.fbm(h, w, 5, 4, 2) - 0.5) * w / F.RHO ** 3
    phase = np.zeros((h, w), np.float32)
    for k, a in ((3, 1.0), (4, 0.5), (5, 0.25)):
        per = w / F.RHO ** k
        phase += a * np.sin(2 * math.pi * (x + bend * (1 + 0.3 * k)) / per + k)
    fold = (phase / 1.75 + 1) / 2                                              # 0..1 ridge height
    gx = np.gradient(fold, axis=1) * w / 40
    t = np.clip(0.15 + 0.55 * fold + 0.25 * np.clip(0.5 - gx, 0, 1) * fold, 0, 1)
    ix = (t * 255).astype(int)
    ladder = [rm["gray"][950], rm["rust"][900], rm["rust"][700], rm["rusted_orange"][600], rm["red"][500], rm["orange"][400]]
    pts = np.array([hex_(c) for c in ladder]); xs = np.linspace(0, len(pts) - 1, 256); i = np.minimum(xs.astype(int), len(pts) - 2)
    table = pts[i] * (1 - (xs - i)[:, None]) + pts[i + 1] * (xs - i)[:, None]
    sheen = F.smooth(F.fbm(h, w, 9, 5, 3), 0.6, 0.95)[..., None] * 0.08                  # the nap catches light in patches
    return (table[ix] + sheen) * F.vignette(h, w)


def scene_moon(w, h, rm):
    """a blood moon (scene 5): a disc of diameter H/RHO at the golden section of the width, over a black sky with a faint velvet haze"""
    hex_ = lambda c: np.array(d.hex_to_rgb(c))
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy, r0 = w * (1 - 1 / ((1 + 5 ** .5) / 2)), h / 2, h / F.RHO / 2
    r = np.hypot(x - cx, y - cy)
    sky = F.fbm(h, w, 77, 5, 2)[..., None] * 0.07 * hex_(rm["rust"][500]) + hex_(rm["gray"][950]) * 0.9
    sky = sky + np.exp(-((r / (r0 * F.RHO ** 2)) ** 2))[..., None] * hex_(rm["rust"][700]) * 0.5
    disc, _ = F.rust_field(h, w, 31, light=-0.05)
    shade = np.clip(1 - ((x - cx + r0 * 0.3) ** 2 + (y - cy - r0 * 0.2) ** 2) / (2 * r0) ** 2, 0.25, 1)[..., None]
    rgb = F.mix(sky, disc * shade, F.smooth(r0 - r, -1.5, 1.5))
    return rgb * F.vignette(h, w)


GAMMA = F.RHO ** 2     # the Ferruginea tone tables are rust-light; red and black are the dark end of the same ramps: tone ** 2


def dark(scene):
    return lambda: np.clip(scene(), 0, 1) ** GAMMA


def scene_emblem(w, h, rm, tmp):
    """the Ferruginea emblem scene with the plate darkened before the drop is placed on it (the drop keeps its own colours)"""
    plate = dark(lambda: F.scene_patina(w, h, rm) * 0.5)()
    size = round(h / F.RHO); svg, png = f"{tmp}/emblem.svg", f"{tmp}/emblem.png"
    with open(svg, "w") as f: f.write(logo_svg(rm))
    F.render_svg(svg, png, size)
    mark = np.asarray(Image.open(png).convert("RGBA"), np.float32) / 255.0
    x0, y0 = (w - size) // 2, (h - size) // 2; a = mark[..., 3:4]
    plate[y0:y0 + size, x0:x0 + size] = plate[y0:y0 + size, x0:x0 + size] * (1 - a) + mark[..., :3] * a
    return plate


def make_wallpapers(out, rm, quick=False):
    os.makedirs(out, exist_ok=True)
    w, h = (960, 540) if quick else (3840, 2160)
    scenes = [dark(lambda: scene_velvet(w, h, rm)), dark(lambda: F.scene_gate(w, h, rm)), dark(lambda: F.scene_orbit(w, h, rm)),
              lambda: scene_emblem(w, h, rm, out), dark(lambda: scene_moon(w, h, rm))]
    for n, make in enumerate(scenes, 1):
        im = Image.fromarray((np.clip(make(), 0, 1) * 255 + 0.5).astype(np.uint8))
        if not quick: im.save(f"{out}/wallpaper-{n}-3840x2160.jpg", quality=90, optimize=True, subsampling=0)
        im.resize((1920, 1080) if not quick else (480, 270), Image.LANCZOS).save(f"{out}/wallpaper-{n}-1920x1080.jpg", quality=90, optimize=True, subsampling=0)
        print("wallpaper", n, flush=True)
    for f in ("emblem.svg", "emblem.png"):
        if os.path.exists(f"{out}/{f}"): os.remove(f"{out}/{f}")


# the Ferruginea scenes and field read these module-level names: point them at the child's
F.ramps = ramps
F.logo_svg = logo_svg


def main(argv):
    if not argv or argv[0].startswith("--"): sys.exit(__doc__)
    out = argv[0]; only = argv[argv.index("--only") + 1] if "--only" in argv else None
    rm = ramps(); ident = identity(rm); os.makedirs(out, exist_ok=True)
    if only in (None, "palette"):
        with open(f"{out}/palette.json", "w") as f:
            json.dump({"anchors": ANCHORS, "identity": ident, "ramps": {k: {str(s): v for s, v in r.items()} for k, r in rm.items()}}, f, indent=1)
    if only in (None, "logo", "fastfetch"): F.make_logo(out, rm)
    if only in (None, "fastfetch"): F.make_fastfetch(out)
    if only in (None, "wallpapers"): make_wallpapers(out, rm, "--quick" in argv)
    print(json.dumps(ident))


if __name__ == "__main__":
    main(sys.argv[1:])
