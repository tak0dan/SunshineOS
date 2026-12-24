#!/usr/bin/env python3
"""Build docs/tools-style-preview.html: tokens per sun/mode with computed contrast, plus every capture in docs/img/tools-style/."""
import json, os, sys, html, glob
sys.path.insert(0, os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math")))
import designmath as d
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
o = json.load(open(R + "/docs/tools-style-tokens.json"))
h = ['<!doctype html><meta charset=utf-8><title>Sunshine tools: style preview</title><style>body{font:16px/28px system-ui;margin:32px;background:#fff7ed;color:#4b3b26}'
     'h2{margin-top:44px}.row{display:flex;flex-wrap:wrap;gap:16px}.card{border-radius:24px;padding:24px;min-width:300px;box-shadow:0 4px 8px #1309002f}'
     '.sw{display:inline-block;padding:4px 12px;margin:4px;border-radius:8px;font:12px/24px monospace}img{max-width:100%;border-radius:12px;margin:8px 0}code{font-size:12px}</style>',
     "<h1>Design system v2: side-by-side preview</h1><p>Generated from docs/tools-style-tokens.json (design-math). Numbers are computed contrast ratios. QA matrix: <a href=tools-style-qa.html>tools-style-qa.html</a>.</p>",
     "<h2>Type, space, radius</h2><div class=row><div class=card>"]
for n, t in o["type"].items():
    h.append(f'<div style="font-size:{t["size"]}px;line-height:{t["line"]}px">Step {n}: {t["size"]}/{t["line"]} Update ready</div>')
h.append("</div><div class=card>" + "".join(f'<div><span style="display:inline-block;width:{v}px;height:12px;background:#bd8524"></span> space {n} = {v}px</div>' for n, v in o["space"].items()))
h.append("</div><div class=card>" + "".join(f'<div style="display:inline-block;width:64px;height:64px;margin:4px;border-radius:{v}px;background:#ffc46b;font:11px/64px monospace;text-align:center">{v}</div>' for v in o["radius"].values()) + "</div></div>")
h.append("<h2>Colour roles per sun</h2>")
def sw(fg, bg, name):
    return f'<span class=sw style="color:{fg};background:{bg}">{name} {d.contrast(fg, bg):.1f}</span>'
for sun, s in o["suns"].items():
    h.append(f"<h3>{sun} <code>{s['seed']}</code></h3><div class=row>")
    for mode in ("light", "dark"):
        p = s[mode]
        body = sw(p["text"], p["surface"], "text") + sw(p["text_muted"], p["surface"], "muted") + sw(p["accent_ui"], p["surface"], "accent_ui") + sw(p["on_accent"], p["accent"], "on_accent") + "<br>"
        body += "".join(sw(p[n + "_text"], p["surface_raised"], n + "_text") + sw(p["on_" + n], p[n], "fill") for n in ("success", "warning", "danger", "info"))
        h.append(f'<div class=card style="background:{p["surface"]};color:{p["text"]}"><b>{mode}</b><br>{body}</div>')
    h.append("</div>")
h.append("<h2>Captures (docs/img/tools-style/)</h2>")
for f in sorted(glob.glob(R + "/docs/img/tools-style/*.png")):
    n = html.escape(os.path.basename(f)); h.append(f'<div><code>{n}</code><br><img src="img/tools-style/{n}" alt="{n}"></div>')
open(R + "/docs/tools-style-preview.html", "w").write("\n".join(h)); print("ok")
