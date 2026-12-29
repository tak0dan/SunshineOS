"""The look of a sun: name, main colours and logo. All colours come from design-math formulas (designmath.py), none are chosen by hand.

  primary P          the user's main colour (hex, or the colour of a sun's palette)
  boot / ANSI        fit_contrast(P, black, 4.5): the boot log is drawn on black, so only the lightness moves until it is legible
  accent fill        P with its lightness moved (either way, smallest move) until black or white text on it reaches 4.5  (tokens.accent_fill)
  accent             second colour; without --accent it is P
  ramp               designmath.ramp(P): the tonal scale 50..950
  repaint            every coloured pixel of a source logo: hue h' = h + (h_P - h_ref), chroma C' = C * C_P / C_ref,
                     lightness L' = L + (L_P - L_ref) * min(C / C_ref, 1); greys stay grey, shading is kept
"""
import os
import re

from . import designmath as d

HEX = re.compile(r"#[0-9a-fA-F]{6}")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9 ._-]{0,23}")
SLUG = re.compile(r"[a-z0-9]([a-z0-9-]{0,22}[a-z0-9])?")
ON_ACCENT = 4.5
BOOT_BG = "#000000"


class LookError(ValueError):
    pass


def check_name(name, builtin=()):
    """The sun name of a custom look: it takes the place of Sol/Polaris/... in 'Sunshine OS x86_64 (<name>)'. The distro name is never replaced."""
    name = (name or "").strip()
    squashed = re.sub(r"[^a-z0-9]", "", name.lower())
    if not name:
        raise LookError("the sun name is empty")
    if not NAME.fullmatch(name):
        raise LookError("the sun name must start with a letter and use only letters, digits, space, . _ - (24 characters at most)")
    if squashed in ("sunshineos", "sunshine"):
        raise LookError("the sun name cannot be the name of the distribution (SunshineOS)")
    if squashed in {re.sub(r"[^a-z0-9]", "", b.lower()) for b in builtin}:
        raise LookError(f"{name!r} is the name of a built-in sun; choose it as a look (look <sun>) or pick another name")
    return name


MAX_LOGO = 2 << 20
LOGO_SIZES = {"grub": 150, "sddm": 128, "icon": 256, "fastfetch": 256}


def check_logo(path):
    """A logo file of the user: PNG or SVG, at most 2 MiB; an SVG may not script or reach out. Returns "png", "svg" or "txt"."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            head = fh.read(MAX_LOGO + 1)
    except OSError as e:
        raise LookError(f"--logo: cannot read {path!r}: {e}")
    if size > MAX_LOGO:
        raise LookError(f"--logo: {path!r} is larger than {MAX_LOGO >> 20} MiB")
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    txt = head[:MAX_LOGO].decode("utf-8", "replace").lower()
    if "<svg" in txt[:2048]:
        if re.search(r"<script|onload=|onclick=|href\s*=\s*[\"']\s*(https?:|file:|//)|<!entity|<foreignobject", txt):
            raise LookError("--logo: the SVG contains scripts or external references")
        return "svg"
    if path.lower().endswith((".txt", ".ans", ".ansi")) and b"\0" not in head and head[:MAX_LOGO].decode("utf-8", "replace").count("\ufffd") == 0:
        return "txt"                                   # an ASCII/ANSI art logo for the terminal
    raise LookError("--logo: only PNG, SVG and text-art logos are accepted")


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not SLUG.fullmatch(s):
        raise LookError("the sun name has no usable id")
    return s


def check_hex(value, what="colour"):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise LookError(f"{what}: {value!r} is not a #rrggbb colour")
    return value.lower()


def resolve_colour(value, palettes):
    """A colour given as #rrggbb, as the name of a sun palette ('polaris', 'sun:polaris')."""
    v = (value or "").strip()
    if v.lower().startswith("sun:"):
        v = v[4:]
    if v.lower() in palettes:
        return check_hex(palettes[v.lower()], "palette")
    return check_hex(v)


def best_on(fill):
    return "#ffffff" if d.contrast("#ffffff", fill) >= d.contrast("#000000", fill) else "#000000"


def accent_fill(seed):
    L, C, h = d.parse(seed)
    for k in range(400):
        for sign in (1, -1):
            col = d.oklch(max(0, min(1, L + sign * k * 0.0025)), C, h)
            if d.contrast(best_on(col), col) >= ON_ACCENT:
                return col
    return d.oklch(0.45, C, h)


def rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def derive(primary, accent=None):
    """Everything the look needs from one or two colours, with what had to be adjusted for legibility."""
    primary = check_hex(primary, "primary")
    accent = check_hex(accent, "accent") if accent else primary
    notes = []
    boot = d.fit_contrast(primary, BOOT_BG, 4.5)
    if boot != primary:
        notes.append(f"boot log colour moved from {primary} to {boot} (contrast on black was {d.contrast(primary, BOOT_BG):.2f}, needs 4.5)")
    fill = accent_fill(accent)
    if fill != accent:
        notes.append(f"accent fill moved from {accent} to {fill} so that text on it reaches {ON_ACCENT}")
    r, g, b = rgb(boot)
    light = d.fit_contrast(primary, "#ffffff", 4.5)     # the same colour as text on a light surface
    return {"light_text": light, "primary": primary, "accent": accent, "boot": boot, "ansi": f"38;2;{r};{g};{b}", "accent_fill": fill,
            "on_accent": best_on(fill), "ramp": d.ramp(primary), "notes": notes}


def repainter(source_colour, target_colour):
    """Function (r, g, b) -> (r, g, b) that moves the colours of a logo painted around source_colour to target_colour."""
    Ls, Cs, hs = d.parse(source_colour)
    Lt, Ct, ht = d.parse(target_colour)
    cache = {}

    def paint(c):
        if c in cache:
            return cache[c]
        L, C, h = d.parse("#%02x%02x%02x" % c)
        if C < 0.01 or Cs < 1e-6:                 # grey: nothing to repaint
            out = c
        else:
            w = min(C / Cs, 1.0)
            out = rgb(d.oklch(L + (Lt - Ls) * w, C * (Ct / Cs if Cs else 1), (h + (ht - hs)) % 360))
        cache[c] = out
        return out
    return paint


ANSI_RGB = re.compile(r"(\x1b\[(?:[0-9;]*;)?(?:38|48);2;)(\d{1,3});(\d{1,3});(\d{1,3})")


def repaint_text(text, paint):
    """Recolour the truecolor escape sequences (38;2 / 48;2) of an ANSI logo, the format of sunshine-fastfetch's text logos."""
    def one(m):
        c = tuple(min(255, int(m.group(i))) for i in (2, 3, 4))
        r, g, b = paint(c)
        return f"{m.group(1)}{r};{g};{b}"
    return ANSI_RGB.sub(one, text)


def repaint_png(src, dst, paint):
    from PIL import Image
    with Image.open(src) as im:
        im = im.convert("RGBA")
        px = im.load()
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a:
                    px[x, y] = (*paint((r, g, b)), a)
        im.save(dst)


def palette(primary, accent=None):
    """derive() plus the measured contrast of each derived pair, for the compose screens (they show the numbers and gate on `ok`)."""
    r = derive(primary, accent)
    c = {"boot_on_black": d.contrast(r["boot"], BOOT_BG), "light_text_on_white": d.contrast(r["light_text"], "#ffffff"),
         "on_accent_on_fill": d.contrast(r["on_accent"], r["accent_fill"])}
    r["contrast"] = {k: round(v, 2) for k, v in c.items()}
    r["ok"] = all(v >= ON_ACCENT for v in c.values())
    return r


def generate_mark(primary, path, size=256):
    """A plain mark for a sun without a logo: a disc with eight rays in the primary colour on transparency (Pillow)."""
    import math
    from PIL import Image, ImageDraw
    k = 4
    im = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    c, col = size * k / 2, rgb(check_hex(primary, "primary")) + (255,)
    r0, r1, w = size * k * 0.20, size * k * 0.46, size * k * 0.04
    for i in range(8):
        a = math.pi / 4 * i
        dr.line([(c + r0 * 1.35 * math.cos(a), c + r0 * 1.35 * math.sin(a)), (c + r1 * math.cos(a), c + r1 * math.sin(a))], fill=col, width=int(w))
    dr.ellipse([c - r0, c - r0, c + r0, c + r0], fill=col)
    im.resize((size, size), Image.LANCZOS).save(path)
    return path


def logo_sizes(src, out_dir, kind, rsvg=None):
    """Write logo-<use>.png at the sizes the system uses from a PNG or SVG; text art has no picture sizes. Returns {use: path}."""
    from PIL import Image
    if kind == "txt":
        return {}
    if kind == "svg":
        import subprocess, tempfile
        if not rsvg:
            raise LookError("an SVG logo needs rsvg-convert (librsvg); give a PNG instead")
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.close()
        subprocess.run([rsvg, "-w", str(LOGO_SIZES["icon"]), "-h", str(LOGO_SIZES["icon"]), "--keep-aspect-ratio", "-o", tmp.name, src], check=True, capture_output=True)
        src = tmp.name
    os.makedirs(out_dir, exist_ok=True)
    out = {}
    try:
        with Image.open(src) as im:
            im = im.convert("RGBA")
            for use, px in LOGO_SIZES.items():
                if use == "fastfetch":
                    continue
                p = os.path.join(out_dir, f"logo-{use}.png")
                im.resize((px, px), Image.LANCZOS).save(p)
                out[use] = p
    except Exception as e:
        raise LookError(f"{src}: not a picture Pillow can read ({e})")
    return out
