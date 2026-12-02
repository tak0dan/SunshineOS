#!/usr/bin/env python3
"""Packs the website's logo intro into logo-site.bin for the terminal player (sunshine_anim.py).

    tools/bake-logo-anim.py PATH-TO-sunshineos-site      (needs Pillow; run only when the website's sprite changes)

Format, zlib-compressed: one JSON line {w, h, fps, frames, colors}, then frames*w*h bytes; 0 is transparent, n is colors[n-1].
Each frame is the part of the sprite cell that the website's hero shows (crop 9,3 size 64x76).
"""
import json, sys, zlib
from pathlib import Path
from PIL import Image

src = Path(sys.argv[1]) / "assets" / "logo-anim"
out = Path(__file__).resolve().parents[1] / "profile/airootfs/usr/share/sunshine/logo-anim/logo-site.bin"
meta = json.loads((src / "sprite-lite.json").read_text())
sheet = Image.open(src / meta["intro"]["file"]).convert("RGBA")
fw, fh, cols, n = meta["frame_w"], meta["frame_h"], meta["cols"], meta["intro"]["frames"]
colors, body = {}, bytearray()
for i in range(n):
    x, y = i % cols * fw + 9, i // cols * fh + 3
    cell = sheet.crop((x, y, x + 64, y + 76)).tobytes()
    for p in range(0, len(cell), 4):
        body.append(colors.setdefault(cell[p:p + 3], len(colors) + 1) if cell[p + 3] else 0)
head = {"w": 64, "h": 76, "fps": meta["fps"], "frames": n, "colors": [list(c) for c in colors]}
out.write_bytes(zlib.compress(json.dumps(head).encode() + b"\n" + bytes(body), 9))
print(out, out.stat().st_size, "bytes,", len(colors), "colours")
