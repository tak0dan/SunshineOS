#!/usr/bin/env python3
"""Generate docs/tools-style-tokens.json (design system v2 values) from design-math, and check every contrast pair.
Usage: tools/design-tokens.py [--check]   (DESIGNMATH=/path to design-math, default ~/Projects/design-math)
Every number comes from tokens.py/designmath.py; this file only picks the seeds (the suns' own colours) and runs the checks."""
import glob, json, math, os, sys
sys.path.insert(0, os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math")))
import designmath as d, tokens as k

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "tools-style-tokens.json")
SEED = "#ffc46b"   # Sol's colour from its flavour file: the default for every tool

def ansi256(hexc):
    """nearest xterm-256 cube/grey entry by OKLab distance (computed, not tabled by hand)"""
    lv = [0, 95, 135, 175, 215, 255]
    cands = {16 + 36*r + 6*g + b: (lv[r], lv[g], lv[b]) for r in range(6) for g in range(6) for b in range(6)}
    cands.update({232 + i: (8 + 10*i,)*3 for i in range(24)})
    def lab(h):
        L, C, hh = d.parse(h); return (L, C*math.cos(math.radians(hh)), C*math.sin(math.radians(hh)))
    t = lab(hexc)
    return min(cands, key=lambda n: sum((a-b)**2 for a, b in zip(lab("#%02x%02x%02x" % cands[n]), t)))

def build():
    suns = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "pkgs/sunshine-starmap/flavors/*.json"))):
        j = json.load(open(f)); suns[j["id"]] = j["color"]
    t = k.make(SEED, pad_step=-2)
    out = {"inputs": t["inputs"], "type": t["type"], "space": t["space"], "radius": t["radius"], "control": t["control"],
           "shadow": t["shadow"], "motion": t["motion"], "suns": {}}
    for sun, c in suns.items():
        modes = {}
        for mode in ("light", "dark"):
            p = k.palette_for_mode(c, mode == "dark")
            # status text roles: each semantic hue fitted to AA 4.5 on the three text surfaces (worst case), like the text roles
            # status colours mean the same in every sun: derived from the default seed's hues (a white sun has no chroma to share)
            ref = k.palette_for_mode(SEED, mode == "dark")
            for name in k.SEMANTIC_HUES: p[name], p["on_" + name] = ref[name], ref["on_" + name]
            surf = [p["surface"], p["surface_raised"], p["surface_overlay"]]
            for name in k.SEMANTIC_HUES:
                L, C, h = d.parse(p[name]); base = d.oklch(0.5, C, h)
                worst = min(surf, key=lambda s: d.contrast("#ffffff" if mode == "dark" else "#000000", s))
                p[name + "_text"] = d.fit_contrast(base, worst, 4.5)
            p["ansi256"] = {r: ansi256(p[r]) for r in ("accent_ui", "text", "text_muted", "success_text", "warning_text", "danger_text", "info_text")}
            modes[mode] = p
        out["suns"][sun] = {"seed": c, **modes}
    return out

def check(o):
    bad = []
    for sun, s in o["suns"].items():
        for mode in ("light", "dark"):
            p = s[mode]; surfs = [p["surface"], p["surface_raised"], p["surface_overlay"]]
            need = {"text": 7, "text_muted": 4.5, "ui": 3, "accent_ui": 3, "success_text": 4.5, "warning_text": 4.5, "danger_text": 4.5, "info_text": 4.5}
            for role, n in need.items():
                for sf in surfs:
                    if role == "accent_ui" and sf != p["surface"]: continue
                    r = d.contrast(p[role], sf)
                    if r < n - 1e-6: bad.append((sun, mode, role, sf, round(r, 2), n))
            for fill in ("accent", "success", "warning", "danger", "info"):
                r = d.contrast(p["on_" + fill] if fill != "accent" else p["on_accent"], p[fill])
                if r < 4.5 - 1e-6: bad.append((sun, mode, "on_" + fill, p[fill], round(r, 2), 4.5))
    return bad

if __name__ == "__main__":
    o = build(); bad = check(o)
    n = sum(len(s["light"]) + len(s["dark"]) for s in o["suns"].values())
    if "--check" not in sys.argv:
        json.dump(o, open(OUT, "w"), indent=1, default=str); print("wrote", OUT)
    print(f"{len(o['suns'])} suns x 2 modes, {n} role values, {len(bad)} contrast failures")
    for b in bad: print("FAIL", *b)
    sys.exit(1 if bad else 0)
