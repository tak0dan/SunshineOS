#!/usr/bin/env python3
"""A whole design system derived from two inputs, a seed colour and a base size. Nothing here is a hand-picked value:

  scale          s(n) = snap(base * rho**n)          one ratio rho drives spacing and radii (default sqrt(2): doubles every 2 steps);
                 type steps use sqrt(rho) (doubles every 4 steps) and never go below 0.75 * base (legibility floor)
  grid           snap(x) = round(x / u) * u          u = gcd(base, 4) px (4 when the base divides by 4, else 2 or 1): whole pixels, and the base itself is on the grid
  line height    lh(s) = ceil_grid(s * (1.2 + 0.4*base/s))     1.6 at body size, shrinking towards 1.2 as text grows
  control        h = lh(base) + 2 * pad              pad = s(pad_step); radius of its parts: r_inner = r_outer - pad (- border)
  shadow         y = snap(u * rho**e), blur = 2y, alpha = clamp(0.30 / sqrt(blur / u), 0.04, 0.30), colour = seed hue at L 0.15
  motion         t(d) = t0 * (1 + ln(1 + d/u)) ms     longer travel takes longer, logarithmically
  colour         OKLCH. surfaces: seed hue, chroma c_s = min(C_seed * 0.15, 0.02), L stepped by dL.
                 text roles: the seed hue fitted to a contrast target (7 / 4.5 / 3) on the surface under it.
                 accent fill: seed lightness moved until the better of black or white text reaches 4.5.
                 semantic colours: canonical hues (danger 25, warning 85, success 145, info 250) at the accent's L and C.
                 dark mode: same formulas with the surface L base mirrored (1 - L).
The test file checks every invariant on hundreds of random seeds. Standard library only."""
from __future__ import annotations

import json
import math
import sys

from . import designmath as d

SEMANTIC_HUES = {"danger": 25, "warning": 85, "success": 145, "info": 250}   # canonical hue angles in OKLCH
CONTRAST = {"text": 7.0, "text_muted": 4.5, "ui": 3.0, "on_accent": 4.5}

def snap(x: float, u: float) -> float:
    return round(x / u) * u

def ceil_grid(x: float, u: float) -> float:
    return math.ceil(x / u - 1e-9) * u

def scale(base: float, rho: float, u: float, lo: int, hi: int) -> dict[int, int]:
    return {n: int(max(u, snap(base * rho ** n, u))) for n in range(lo, hi + 1)}

def line_height(size: float, base: float, u: float) -> int:
    return int(ceil_grid(size * (1.2 + 0.4 * base / size), u))

def shadow(e: int, rho: float, u: float, seed_hue: float, seed_c: float) -> dict:
    y = max(u, snap(u * rho ** e, u)); blur = 2 * y
    alpha = max(0.04, min(0.30, 0.30 / math.sqrt(blur / u)))
    return {"y": int(y), "blur": int(blur), "alpha": round(alpha, 3), "color": d.oklch(0.15, min(seed_c, 0.04), seed_hue)}

def duration(distance: float, u: float, t0: float = 80.0) -> int:
    return int(round(t0 * (1 + math.log(1 + distance / u))))

def best_on(fill: str) -> str:
    return "#ffffff" if d.contrast("#ffffff", fill) >= d.contrast("#000000", fill) else "#000000"

def accent_fill(seed: str) -> str:
    """Seed hue and chroma; lightness moved (both directions, smallest move) until the better of black/white text reaches 4.5."""
    L, C, h = d.parse(seed)
    best = None
    for k in range(0, 400):
        for sign in (1, -1):
            col = d.oklch(max(0, min(1, L + sign * k * 0.0025)), C, h)
            if d.contrast(best_on(col), col) >= CONTRAST["on_accent"]:
                return col
    return best or d.oklch(0.45, C, h)

def palette_for_mode(seed: str, dark: bool) -> dict[str, str]:
    L0, C0, h = d.parse(seed)
    cs = min(C0 * 0.15, 0.02)
    base_L = 0.17 if dark else 0.98
    step = 0.04 * (1 if dark else -1)          # surfaces move away from the base lightness
    surf = [d.oklch(base_L + step * i, cs, h) for i in range(4)]
    out = {"surface": surf[0], "surface_raised": surf[1], "surface_overlay": surf[2], "surface_inset": surf[3]}
    for role, target in (("text", CONTRAST["text"]), ("text_muted", CONTRAST["text_muted"]), ("ui", CONTRAST["ui"])):
        # a role must hold its contrast on EVERY surface it can sit on: fit against the worst (lowest-contrast) one
        worst = min(surf, key=lambda s: d.contrast("#ffffff" if dark else "#000000", s))
        out[role] = d.fit_contrast(d.oklch(0.5, min(C0, 0.04), h), worst, target)
    fill = accent_fill(seed)
    out["accent"] = fill
    out["on_accent"] = best_on(fill)
    # the accent also has to be visible as a shape on the surface
    out["accent_ui"] = d.fit_contrast(seed, surf[0], CONTRAST["ui"])
    aL, aC, _ = d.parse(fill)
    for name, hue in SEMANTIC_HUES.items():
        col = d.oklch(aL, aC, hue)
        out[name] = col
        out["on_" + name] = best_on(col)
    return out

def make(seed: str = "#ff9d2f", base: int = 16, rho: float = math.sqrt(2), pad_step: int = 1) -> dict:
    u = math.gcd(int(base), 4)
    L0, C0, h = d.parse(seed)
    sizes = {n: v for n, v in scale(base, rho ** 0.5, u, -1, 8).items() if v >= 0.75 * base}
    spacing = scale(base, rho, u, -3, 6)
    radii = scale(base, rho, u, -3, 4)
    pad = spacing[pad_step]
    type_ = {n: {"size": s, "line": line_height(s, base, u)} for n, s in sizes.items()}
    return {
        "inputs": {"seed": seed, "base": base, "rho": rho, "grid": u},
        "type": type_,
        "space": spacing,
        "radius": radii,
        "control": {"height": int(ceil_grid(type_[0]["line"] + 2 * pad, u)), "pad": int(pad)},
        "shadow": {e: shadow(e, rho, u, h, C0) for e in range(1, 6)},
        "motion": {dist: duration(dist, u) for dist in (u, base, base * 4, base * 16)},
        "color": {"light": palette_for_mode(seed, False), "dark": palette_for_mode(seed, True)},
        "relations": d.relations(seed),
    }

def nested(outer: int, pad: int, border: int = 0) -> int:
    return int(d.inner_radius(outer, pad, border))

def css(t: dict) -> str:
    lines = [":root {"]
    for n, v in t["type"].items(): lines += [f"  --text-{n}: {v['size']}px;", f"  --leading-{n}: {v['line']}px;"]
    for n, v in t["space"].items(): lines.append(f"  --space-{n}: {v}px;")
    for n, v in t["radius"].items(): lines.append(f"  --radius-{n}: {v}px;")
    for e, s in t["shadow"].items(): lines.append(f"  --shadow-{e}: 0 {s['y']}px {s['blur']}px {s['color']}{int(s['alpha']*255):02x};")
    for k, v in t["color"]["light"].items(): lines.append(f"  --{k.replace('_','-')}: {v};")
    lines.append("}\n@media (prefers-color-scheme: dark) {\n  :root {")
    for k, v in t["color"]["dark"].items(): lines.append(f"    --{k.replace('_','-')}: {v};")
    return "\n".join(lines + ["  }", "}"])

if __name__ == "__main__":
    seed = sys.argv[2] if len(sys.argv) > 2 else "#ff9d2f"
    t = make(seed)
    print(css(t) if sys.argv[1:2] == ["css"] else json.dumps(t, indent=1, default=str))
