#!/usr/bin/env python3
"""The picker: fills the named slots of a consumer template from a Sun's colour pool, by formula (docs/VISUALS-POOL.md).
Usage: tools/visuals/pick.py CONSUMER SUN [light|dark] [--image PALETTE.json]   (prints the rendered template)
Every colour is a pool entry (ramp step, harmony hue, role) or that entry with only its lightness moved to reach the contrast target."""
import glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math")))
import designmath as d, tokens as k


def sun_colors():
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "pkgs/sunshine-starmap/flavors/*.json"))):
        j = json.load(open(f)); out[j["id"]] = j["color"]
    return out


def build_pool(seed, dark, extra=None):
    """Every candidate colour of one Sun in one mode: {id: hex}. `extra` (an image-derived palette, id -> hex) may add or replace entries."""
    pool = {f"role:{r}": v for r, v in k.palette_for_mode(seed, dark).items() if isinstance(v, str)}
    pool.update({f"ramp:{s}": v for s, v in d.ramp(seed).items()})
    for name, hues in d.relations(seed).items():
        for i, h in enumerate(hues):
            pool[f"{name}:{i}"] = h
            pool.update({f"{name}:{i}:ramp:{s}": v for s, v in d.ramp(h, (200, 400, 600, 800)).items()})
    pool.update(extra or {})
    return pool


def hue_gap(a, b):
    g = abs(d.parse(a)[2] - d.parse(b)[2]) % 360
    return min(g, 360 - g)


def pick_slot(pool, slot, chosen, seed, dark=True):
    """One slot: candidates of the right kind that meet min_contrast on the slot it sits `on`; the best by rank; else the nearest, lightness fitted."""
    bg = chosen[slot["on"]] if slot.get("on") else None
    need = slot.get("min_contrast", 0)
    kind = slot["kind"]
    cands = sorted(pool.items())                                # a fixed order: ties resolve the same way every run
    if kind == "surface":
        cands = [(i, c) for i, c in cands if i.startswith(("role:surface", "ramp:"))]
        want = slot["lightness"] if dark else 1.15 - slot["lightness"]      # slots are written for dark; light mirrors (0.17 <-> 0.98, as tokens.py)
        rank = lambda c: abs(d.parse(c)[0] - want)
    elif kind == "text":
        cands = [(i, c) for i, c in cands if i.startswith("role:text") or i.startswith("ramp:")]
        rank = lambda c: -d.contrast(c, bg)
    elif kind == "neutral":
        cands = [(i, c) for i, c in cands if i.startswith(("role:ui", "ramp:"))]
        rank = lambda c: d.parse(c)[1] + abs(d.contrast(c, bg) - need)
    else:                                                       # accent: close to the Sun's own hue
        ref = slot.get("hue_ref", seed)
        cands = [(i, c) for i, c in cands if not i.startswith(("role:surface", "role:text", "role:ui"))]
        rank = lambda c: hue_gap(c, ref) + abs(d.parse(c)[0] - slot.get("lightness", d.parse(c)[0])) * 50
    ok = [(i, c) for i, c in cands if bg is None or d.contrast(c, bg) >= need]
    if ok:
        return min(ok, key=lambda ic: (rank(ic[1]), ic[0]))[1]
    best = min(cands, key=lambda ic: (rank(ic[1]), ic[0]))[1]
    return d.fit_contrast(best, bg, need) if bg else best


def pick(pool, slots, seed, dark=True):
    chosen = {}
    for name, slot in slots.items():                            # slots are declared in dependency order (a slot's `on` comes first)
        chosen[name] = pick_slot(pool, slot, chosen, seed, dark)
    return chosen


def render(template, values):
    missing = set(re.findall(r"\{\{(\w+)\}\}", template)) - set(values)
    if missing:
        raise KeyError(f"slots without a value: {sorted(missing)}")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def consumer(name, sun, mode="dark", extra=None):
    seed = sun_colors()[sun]
    slots = json.load(open(os.path.join(HERE, "templates", name + ".slots.json")))
    values = pick(build_pool(seed, mode == "dark", extra), slots, seed, mode == "dark")
    return render(open(os.path.join(HERE, "templates", name + ".tmpl")).read(), values), values, slots


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    extra = None
    if "--image" in sys.argv:
        extra = {f"image:{n}": v for n, v in json.load(open(sys.argv[sys.argv.index("--image") + 1])).items()}
        a = [x for x in a if x != sys.argv[sys.argv.index("--image") + 1]]
    print(consumer(a[0], a[1], a[2] if len(a) > 2 else "dark", extra)[0], end="")
