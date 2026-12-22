#!/usr/bin/env python3
"""Generate the fastfetch text logos from the PNG artwork: <sun>-ascii.txt (keyboard characters) and the
SunshineOS block logo. Also draws Temple's placeholder PNG. Run from anywhere; rewrites the files in the tree."""
import hashlib
import re
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
LOGOS = ROOT / "overlay/system/usr/share/sunshine/fastfetch/logos"
FLAVORS = ROOT / "pkgs/sunshine-starmap/flavors"
WIDTH = 34
RAMP = ".:-=+*#%@"


def art(path):
    image = Image.open(path).convert("RGBA")
    return image.crop(image.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox())


def sgr(code, color):
    return "\x1b[%d;2;%d;%d;%dm" % (code, *color[:3])


def ascii_art(path):
    image = art(path)
    height = max(1, round(WIDTH * image.height / image.width / 2))   # a cell is twice as tall as wide
    small = image.resize((WIDTH, height), Image.Resampling.BOX)
    lines = []
    for y in range(height):
        line = ""
        for x in range(WIDTH):
            r, g, b, a = small.getpixel((x, y))
            line += " " if a < 28 else sgr(38, (r, g, b)) + RAMP[min(len(RAMP) - 1, a * len(RAMP) // 256)]
        lines.append(line.rstrip() + "\x1b[0m")
    return "\n".join(lines) + "\n"


def block_art(path, width=24):   # the size every SunshineOS text logo has (scale-fastfetch-text.py)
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


def temple(path):
    """Placeholder until Temple has artwork of its own: a sun over a temple front."""
    image = Image.new("RGBA", (1024, 1024))
    draw = ImageDraw.Draw(image)
    gold, orange = (255, 214, 40, 255), (246, 110, 20, 255)
    draw.ellipse((392, 60, 632, 300), fill=gold)
    draw.polygon((512, 300, 960, 530, 64, 530), fill=orange)
    draw.rectangle((100, 560, 924, 630), fill=gold)
    for x in (140, 350, 574, 784):
        draw.rectangle((x, 660, x + 100, 870), fill=orange)
    draw.rectangle((64, 900, 960, 980), fill=gold)
    image.resize((256, 256), Image.Resampling.LANCZOS).save(path, optimize=True)


def main():
    temple(LOGOS / "temple.png")
    suns = {p.parent.name: p for p in FLAVORS.glob("*/logo.png")}
    suns.update({p.stem: p for p in LOGOS.glob("*.png")})
    for sun, png in suns.items():
        (LOGOS / f"{sun}-ascii.txt").write_text(ascii_art(png), encoding="utf-8")
    mark = block_art(ROOT / "branding/logo.png")
    for target in ("profile/airootfs/usr/share/sunshine/fastfetch/sunshine_os.txt",
                   "overlay/system/usr/share/sunshine/logos/fastfetch/sol.txt"):
        (ROOT / target).write_text(mark, encoding="utf-8")
    manifest = ROOT / "overlay/system/usr/share/sunshine/logos/MANIFEST"
    digest = hashlib.sha256(mark.encode()).hexdigest()
    manifest.write_text(re.sub(r"(?m)^[0-9a-f]{64}(?=\s+fastfetch/sol\.txt$)", digest, manifest.read_text()))


if __name__ == "__main__":
    main()
