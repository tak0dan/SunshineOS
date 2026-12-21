#!/usr/bin/env python3
"""Scale Sunshine's ANSI truecolor Fastfetch logos to a fixed, repeatable terminal-cell size."""
import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image

SGR = re.compile(r"\x1b\[([0-9;]*)m|(.)", re.S)
TARGET_WIDTH = 24
TARGET_PIXEL_HEIGHT = 21


def parse(path):
    pixels = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        fg = bg = None
        top, bottom = [], []
        for match in SGR.finditer(line):
            if match.group(2) is None:
                codes = match.group(1).split(";")
                if codes in (("0",), ("",)):
                    fg = bg = None
                elif len(codes) >= 5 and codes[:2] == ["38", "2"]:
                    fg = tuple(map(int, codes[2:5]))
                elif len(codes) >= 5 and codes[:2] == ["48", "2"]:
                    bg = tuple(map(int, codes[2:5]))
                continue
            char = match.group(2)
            if char == "▀":
                top.append(fg); bottom.append(bg)
            elif char == "▄":
                top.append(bg); bottom.append(fg)
            elif char == "█":
                top.append(fg); bottom.append(fg)
            else:
                top.append(bg); bottom.append(bg)
        if top:
            pixels.extend((top, bottom))
    if not pixels or not pixels[0]:
        raise ValueError(f"{path}: no ANSI half-block logo found")
    width = max(map(len, pixels))
    for row in pixels:
        row.extend([None] * (width - len(row)))
    return pixels


def render(rows):
    lines = []
    for y in range(0, len(rows), 2):
        line = []
        bottom = rows[y + 1] if y + 1 < len(rows) else [None] * len(rows[y])
        for top_color, bottom_color in zip(rows[y], bottom):
            if top_color is None and bottom_color is None:
                line.append(" ")
            elif bottom_color is None:
                line.append(f"\x1b[38;2;{top_color[0]};{top_color[1]};{top_color[2]}m▀\x1b[0m")
            elif top_color is None:
                line.append(f"\x1b[38;2;{bottom_color[0]};{bottom_color[1]};{bottom_color[2]}m▄\x1b[0m")
            else:
                line.append(f"\x1b[38;2;{top_color[0]};{top_color[1]};{top_color[2]}m"
                            f"\x1b[48;2;{bottom_color[0]};{bottom_color[1]};{bottom_color[2]}m▀\x1b[0m")
        lines.append("".join(line))
    return "\n".join(lines) + "\n"


def scale(file):
    rows = parse(file)
    width, height = len(rows[0]), len(rows)
    if width <= TARGET_WIDTH and height <= TARGET_PIXEL_HEIGHT + 1:
        return False
    target_width = min(width, TARGET_WIDTH)
    target_height = min(height, TARGET_PIXEL_HEIGHT)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, color in enumerate(row):
            if color is not None:
                image.putpixel((x, y), (*color, 255))
    image = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
    data = image.load()
    result = []
    for y in range(target_height):
        row = []
        for x in range(target_width):
            r, g, b, a = data[x, y]
            row.append((r, g, b) if a >= 96 else None)
        result.append(row)
    text = render(result)
    path = Path(file)
    mode = path.stat().st_mode & 0o777
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    try:
        for file in args.files:
            print(f"{'scaled' if scale(file) else 'already scaled'}: {file}")
    except (OSError, ValueError) as error:
        print(f"scale-fastfetch-text: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
