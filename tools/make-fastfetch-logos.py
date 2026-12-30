#!/usr/bin/env python3
"""Fastfetch logos of the suns.
  make-fastfetch-logos.py OUTDIR   for every sun in sunshineos_suns_logos.json: <sun>-ascii.txt (keyboard characters),
                                   <sun>.png unless OUTDIR has one, and descriptions.tsv. The build runs this.
  make-fastfetch-logos.py mark     redraw the committed Sol text logo from branding/logo.png
"""
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
POINTERS = ROOT / "sunshineos_suns_logos.json"
MAX_WIDTH, MAX_HEIGHT = 49, 19
RAMP = ".:-=+*#%@"


def art(path):
    image = Image.open(path).convert("RGBA")
    return image.crop(image.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox())


def sgr(code, color):
    return "\x1b[%d;2;%d;%d;%dm" % (code, *color[:3])


def ascii_art(path):
    image = art(path)
    # as large as fastfetch accepts for a logo (smaller than 50x20); a cell is twice as tall as wide
    width = min(MAX_WIDTH, round(MAX_HEIGHT * 2 * image.width / image.height))
    height = max(1, min(MAX_HEIGHT, round(width * image.height / image.width / 2)))
    small = image.resize((width, height), Image.Resampling.BOX)
    lines = []
    for y in range(height):
        line = ""
        for x in range(width):
            r, g, b, a = small.getpixel((x, y))
            line += " " if a < 28 else sgr(38, (r, g, b)) + RAMP[min(len(RAMP) - 1, a * len(RAMP) // 256)]
        lines.append(line.rstrip() + "\x1b[0m")
    return "\n".join(lines) + "\n"


def block_art(path, width=24):   # the size of the Sol text logo (scale-fastfetch-text.py)
    image = art(path)
    height = 2 * max(1, round(width * image.height / image.width / 2))
    small = image.resize((width, height), Image.Resampling.LANCZOS)
    lines = []
    for y in range(0, height, 2):
        line = ""
        for x in range(width):
            top, bottom = small.getpixel((x, y)), small.getpixel((x, y + 1))
            top, bottom = (p if p[3] >= 96 else None for p in (top, bottom))
            if top and bottom:
                line += sgr(38, top) + sgr(48, bottom) + "▀\x1b[0m"
            elif top or bottom:
                line += sgr(38, top or bottom) + ("▀" if top else "▄") + "\x1b[0m"
            else:
                line += " "
        lines.append(line.rstrip())
    return "\n".join(lines) + "\n"


def fetch(base, name):
    """The pointed file, kept in cache/ (base is pinned to a commit, so a cached file never goes stale)."""
    url = base + name
    cached = ROOT / "cache/fastfetch-logos" / hashlib.sha256(url.encode()).hexdigest()
    if not cached.exists():
        cached.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        cached.with_suffix(".part").write_bytes(data)
        cached.with_suffix(".part").replace(cached)
    return cached


def suns(out):
    pointers = json.loads(POINTERS.read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    described = []
    for sun, entry in pointers["suns"].items():
        source = fetch(entry.get("base", pointers["base"]), entry["logo"])   # a Sun whose art has its own repository names its pinned base
        (out / f"{sun}-ascii.txt").write_text(ascii_art(source), encoding="utf-8")
        png = out / f"{sun}.png"
        if not png.exists() and not png.is_symlink():
            png.write_bytes(source.read_bytes())
        described.append(f"{sun}\t{entry['description']}\n")
    (out / "descriptions.tsv").write_text("".join(described), encoding="utf-8")


def redraw_mark():
    mark = block_art(ROOT / "branding/logo.png")
    (ROOT / "overlay/system/usr/share/sunshine/logos/fastfetch/sol.txt").write_text(mark, encoding="utf-8")
    manifest = ROOT / "overlay/system/usr/share/sunshine/logos/MANIFEST"
    digest = hashlib.sha256(mark.encode()).hexdigest()
    manifest.write_text(re.sub(r"(?m)^[0-9a-f]{64}(?=\s+fastfetch/sol\.txt$)", digest, manifest.read_text()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    redraw_mark() if sys.argv[1] == "mark" else suns(Path(sys.argv[1]))
