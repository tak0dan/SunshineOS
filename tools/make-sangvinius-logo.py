#!/usr/bin/env python3
"""Procedural Sangvinius mark (SVG, no stock art): a blood drop over a velvet fold. Every length derives from the golden ratio phi;
every colour comes from design-math's palette of the Sun's seed (tools/design-tokens.py). Usage: make-sangvinius-logo.py OUTDIR"""
import math, os, sys
sys.path.insert(0, os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math")))
import designmath as d, tokens as k

SEED = "#8f1530"
PHI = (1 + 5 ** .5) / 2
U = 256                                  # canvas
R = U / (2 * PHI ** 2)                   # drop body radius (canvas / 2 phi^2)
CX, CY = U / 2, U / 2 + R / PHI          # body centre: the drop sits optically centred
TIP = (CX, CY - R * PHI ** 1.5)          # apex height: body radius * phi^(3/2)

def drop():
    # tangents from the apex to the circle: tangent point at angle a from the vertical, cos a = R / dist
    dist = CY - TIP[1]; a = math.acos(R / dist)
    px, py = CX + R * math.sin(a), CY - R * math.cos(a)
    my = (py + TIP[1]) / 2                               # the side's control point: on the tangent at p, halfway up to the apex
    cx_ = px - (py - my) / math.sin(a) * math.cos(a)
    qx = 2 * CX - px
    return (f"M{TIP[0]:.2f},{TIP[1]:.2f} Q{cx_:.2f},{my:.2f} {px:.2f},{py:.2f} "
            f"A{R:.2f},{R:.2f} 0 1 1 {qx:.2f},{py:.2f} Q{2 * CX - cx_:.2f},{my:.2f} {TIP[0]:.2f},{TIP[1]:.2f}Z")

def fold_arc(bg, op):
    rr = R * (1 - 1 / PHI ** 3)                          # the velvet fold: one arc concentric with the body, inside its edge
    pts = [(CX + rr * math.cos(t), CY + rr * math.sin(t)) for t in (math.radians(15), math.radians(100))]
    return (f'<path d="M{pts[0][0]:.2f},{pts[0][1]:.2f} A{rr:.2f},{rr:.2f} 0 0 1 {pts[1][0]:.2f},{pts[1][1]:.2f}" fill="none" '
            f'stroke="{bg}" stroke-opacity="{op:.3f}" stroke-width="{R / PHI ** 4:.2f}" stroke-linecap="round"/>')

def svg(mode, bg_rect=True, mono=False):
    p = k.palette_for_mode(SEED, mode == "dark")
    fill, bg, fold = p["accent"], p["surface"], p["accent_ui"]
    if mono:   # one flat white shape with the fold knocked out: the mono mark of the other Suns
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {U} {U}" width="{U}" height="{U}"><title>Sangvinius</title>'
                f'<mask id="m"><rect width="{U}" height="{U}" fill="#000"/><path d="{drop()}" fill="#fff"/>{fold_arc(bg="#000", op=1)}</mask>'
                f'<rect width="{U}" height="{U}" fill="#fff" mask="url(#m)"/></svg>\n')
    arc = fold_arc(bg, 1 / PHI)
    hx, hy = CX - R / PHI ** 1.5, CY - R / PHI ** 1.5
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {U} {U}" width="{U}" height="{U}"><title>Sangvinius</title>'
            f'{f"""<rect width="{U}" height="{U}" rx="{U / PHI ** 4:.2f}" fill="{bg}"/>""" if bg_rect else ""}<path d="{drop()}" fill="{fill}"/>{arc}'
            f'<ellipse cx="{hx:.2f}" cy="{hy:.2f}" rx="{R / PHI ** 3:.2f}" ry="{R / PHI ** 2:.2f}" transform="rotate(30 {hx:.2f} {hy:.2f})" '
            f'fill="{fold}" fill-opacity="{1 / PHI:.3f}"/></svg>\n')

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for m in ("dark", "light"):
        open(os.path.join(out, f"logo-{m}.svg"), "w").write(svg(m))
    print("wrote", out)
