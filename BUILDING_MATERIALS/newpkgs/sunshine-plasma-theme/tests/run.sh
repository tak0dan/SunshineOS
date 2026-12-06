#!/bin/sh
# every JSON metadata file parses and the global theme names parts that exist
cd "$(dirname "$0")/.." || exit 1
python3 - <<'PY' || exit 1
import json, pathlib, re, sys
bad = 0
for f in pathlib.Path("usr").rglob("metadata.json"):
    try: json.loads(f.read_text())
    except Exception as e: print("bad json", f, e); bad += 1
lnf = pathlib.Path("usr/share/plasma/look-and-feel/com.sunshineos.sunshine/contents")
layout = (lnf / "layouts/org.kde.plasma.desktop-layout.js").read_text()
if 'bottom.addWidget("org.kde.plasma.kicker")' not in layout: print("the application menu must use native Plasma Kicker"); bad += 1
if 'bottom.addWidget("org.kde.plasma.kickoff")' in layout: print("the Windows-like Kickoff launcher remains"); bad += 1
if 'launcher.globalShortcut = "Meta"' not in layout: print("the application menu Meta shortcut is missing"); bad += 1
if 'launcher.writeConfig("icon", "sunshine-menu")' not in layout: print("the application menu Sunshine icon is missing"); bad += 1
for plugin in set(re.findall(r'"(com\.sunshineos\.[a-z]+)"', layout)):
    if not pathlib.Path("usr/share/plasma/plasmoids/" + plugin).is_dir(): print("layout names a missing widget", plugin); bad += 1
if not pathlib.Path("usr/share/plasma/desktoptheme/Sunshine").is_dir(): bad += 1
# the wallpaper plugin cannot resolve a bare package name written into a containment
m = re.search(r'var image = "file:///(usr/share/wallpapers/[^"]+)"', layout)
if not m or not pathlib.Path(m.group(1), "metadata.json").is_file(): print("layout wallpaper is not a path to a shipped wallpaper"); bad += 1
# every sunshine-* icon the layout or widgets ask for is shipped by this package
asked = set()
for f in list(pathlib.Path("usr/share/plasma").rglob("*.js")) + list(pathlib.Path("usr/share/plasma").rglob("*.qml")) + list(pathlib.Path("usr/share/plasma/plasmoids").rglob("metadata.json")):
    asked |= set(re.findall(r'(?:source:|Plasmoid\.icon:|"Icon":|writeConfig\("icon",)\s*"(sunshine-[a-z0-9-]+)"', f.read_text()))
for name in asked:
    if not list(pathlib.Path("usr/share/icons/hicolor").glob("*/apps/" + name + ".*")): print("missing icon", name); bad += 1
# widgets that sit on theme surfaces take their text colour from the theme
for w in ("updates", "graphs"):
    t = pathlib.Path("usr/share/plasma/plasmoids/com.sunshineos.%s/contents/ui/main.qml" % w).read_text()
    if re.search(r'(?<![A-Za-z])Text\s*\{[^}]*color:\s*"', t): print("hard-coded text colour in", w); bad += 1
# shell selection: HighlightedText must also read on the plain window colour (stock applets draw it on translucent tints)
import configparser
c = configparser.ConfigParser(interpolation=None, strict=False); c.read("usr/share/plasma/desktoptheme/Sunshine/colors")
def lum(sec, key):
    v = [int(x) / 255 for x in c[sec][key].split(",")]
    v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
for bg in (("Colors:Selection", "backgroundnormal"), ("Colors:Window", "backgroundnormal")):
    a, b = sorted((lum("Colors:Selection", "foregroundnormal"), lum(*bg)), reverse=True)
    if (a + .05) / (b + .05) < 4.5: print("low contrast: shell selection text on", bg[0]); bad += 1
# splash: Splash.qml loads only files that are shipped, the file names and layouts earlier releases loaded are still there (with the
# current art), and nothing of the retired five-ray / Win11 art is left anywhere in the package (recognised by content, not by name)
import hashlib
from PIL import Image
splash = lnf / "splash"
used = set(re.findall(r'"(images/[A-Za-z0-9._-]+)"', (splash / "Splash.qml").read_text()))
have = {str(f.relative_to(splash)) for f in (splash / "images").iterdir()}
if not used <= have: print("splash loads files that are not shipped:", sorted(used - have)); bad += 1
want = {"images/intro-sheet.png": (960, 1200), "images/loop-sheet.png": (960, 1360), "images/logo-sprite.png": (960, 1200),
        "images/background.jpg": (3840, 2400)}
for name, size in want.items():
    try:
        if Image.open(splash / name).size != size: print("wrong size", name); bad += 1
    except Exception as e: print("unreadable", name, e); bad += 1
for name in ("images/kde.svg", "images/rectangle.svg"):
    if name not in have: print("missing compatibility file", name); bad += 1
if 'viewBox="0 0 200 200"' not in (splash / "images/kde.svg").read_text(): print("kde.svg must stay 200x200"); bad += 1
RETIRED = {
    "0305c7e15c86ca7813d038e6ef769b8dc57425cfd41ae6e5f28a91991eba9b23": "Splash.qml.A",
    "755897b4563cd5a63a7b88ece4beebac3b5edc32980a4c639e8d7e299ffbd2ce": "Splash.qml.B",
    "a9582bffc00ad7edafb830c7b162a158f8a3c838165f6150974232c04e65c1cf": "Splash.qml.C",
    "d54262032574b15ccf541e40fa13475ffb39d8682c19383e917f3ed5e8bbca71": "background.jpg",
    "fa2541be167565f95a3058866d7b973931d9e7070d41778b531068e80926d770": "logo-sprite.png",
    "d55e7ae467c7091e0e7997e585957772100e1bc7b44dc7db7f58da3cf115cea1": "kde.svg",
    "db6fffa86cdd5aeb766b463b4b4b9bc42e301c3bdd760cdcc7f61dacb56f09ff": "splash.png"}
for f in pathlib.Path("usr").rglob("*"):
    if f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() in RETIRED: print("retired splash content:", f, RETIRED[hashlib.sha256(f.read_bytes()).hexdigest()]); bad += 1

# Sunshine OS wallpaper packages: metadata, image size against the file name, world-readable, links resolve, licence notice
import os
walls = pathlib.Path("usr/share/wallpapers")
own = sorted(walls.glob("SunshineOS-*"))
if len(own) < 19: print("expected at least 19 Sunshine OS wallpapers, found", len(own)); bad += 1
for w in own:
    try:
        meta = json.loads((w / "metadata.json").read_text())["KPlugin"]
        if meta["Id"] != w.name or not meta["Name"] or meta["License"] != "All rights reserved": print("bad metadata", w); bad += 1
        images = list((w / "contents/images").iterdir())
        if not images: print("no image", w); bad += 1
        for f in images:
            with Image.open(f) as im:
                im.load()
                if "%dx%d" % im.size != f.stem: print("size does not match name", f, im.size); bad += 1
        with Image.open(w / "contents/screenshot.png") as im: im.load()
    except Exception as e: print("broken wallpaper", w, e); bad += 1
names = [json.loads((w / "metadata.json").read_text())["KPlugin"]["Name"] for w in own]
if len(set(names)) != len(names): print("duplicate wallpaper names"); bad += 1
links = sorted(pathlib.Path("usr/share/backgrounds/sunshineos").iterdir())
if len(links) != len(own) or not all(l.is_symlink() and l.is_file() for l in links): print("background links missing or broken"); bad += 1
skel = pathlib.Path("etc/skel/Pictures/Wallpapers/SunshineOS")
if not skel.is_symlink() or os.readlink(skel) != "/usr/share/backgrounds/sunshineos": print("Hyprland picker link missing"); bad += 1
licence = pathlib.Path("usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE")
if not licence.is_file() or "All rights reserved" not in licence.read_text(): print("image licence notice missing"); bad += 1
if "file:///usr/share/wallpapers/Sunshine/" not in layout: print("the default wallpaper changed"); bad += 1

# window decoration: KSvg draws every corner at (side element width) x (top/bottom element height), so each corner must be exactly that
# size; the blur mask is laid over the whole item, so it keeps the shadow padding too; the sizes must hold the shadow padding plus the border; a bottom corner may not be rounder than the border (square client)
au = pathlib.Path("usr/share/aurorae/themes/Sunshine")
rc = configparser.ConfigParser(); rc.read(au / "Sunshinerc"); lay = {k: int(v) for k, v in rc["Layout"].items()}
svg = (au / "decoration.svg").read_text()
size = {i: (int(w), int(h)) for i, w, h in re.findall(r'<g id="([a-z-]+)"><rect x="\d+" y="\d+" width="(\d+)" height="(\d+)"', svg)}
for pre, padded in (("decoration-", 1), ("decoration-inactive-", 1), ("decoration-opaque-", 0), ("decoration-opaque-inactive-", 0), ("mask-", 1)):
    try: p = {n: size[pre + n] for n in ("topleft", "top", "topright", "left", "right", "bottomleft", "bottom", "bottomright")}
    except KeyError as e: print("decoration element missing", e); bad += 1; continue
    for c, col, row in (("topleft", "left", "top"), ("topright", "right", "top"), ("bottomleft", "left", "bottom"), ("bottomright", "right", "bottom")):
        if p[c] != (p[col][0], p[row][1]): print("decoration corner", pre + c, p[c], "does not fit its edges", (p[col][0], p[row][1])); bad += 1
    for side, key in (("left", "left"), ("right", "right")):
        if p[side][0] < padded * lay["padding" + key] + lay["border" + key]: print("decoration", pre + side, "narrower than padding + border"); bad += 1
    if p["top"][1] != padded * lay["paddingtop"] + lay["titleheight"]: print("decoration", pre + "top height is not padding + title"); bad += 1
    if p["bottom"][1] != padded * lay["paddingbottom"] + lay["borderbottom"]: print("decoration", pre + "bottom height is not padding + border"); bad += 1
    m = re.search(r'<g id="%sbottomleft">.*?<path d="[^"]*?A(\d+),' % pre, svg)
    if not m or int(m.group(1)) > lay["borderbottom"]: print("decoration", pre + "bottom corner is rounder than the border"); bad += 1
with __import__("tempfile").TemporaryDirectory() as t:
    r = __import__("subprocess").run([sys.executable, "tools/make-decoration.py", t + "/d.svg"])
    if r.returncode or pathlib.Path(t, "d.svg").read_text() != svg: print("decoration.svg is not what tools/make-decoration.py writes"); bad += 1

sys.exit(1 if bad else 0)
PY

# activationTogglesExpanded belongs to PlasmoidItem itself; as an attached Plasmoid.* property the widget fails to load.
! grep -rn 'Plasmoid\.activationTogglesExpanded' usr/share/plasma/plasmoids || { echo "start menu would not load"; exit 1; }

# what the package really installs (its package() run into a scratch directory, under a strict umask): everything world-readable
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/src" "$tmp/pkg" && ln -s "$PWD" "$tmp/src/sunshine-plasma-theme"
( umask 077; srcdir="$tmp/src" pkgdir="$tmp/pkg" bash -ec '. ./PKGBUILD; package' ) || { echo "package() failed"; exit 1; }
hidden=$(find "$tmp/pkg/usr" "$tmp/pkg/etc" \( -type f ! -perm -004 \) -o \( -type d ! -perm -005 \))
[ -z "$hidden" ] || { echo "not world-readable in the package:"; echo "$hidden" | head; exit 1; }
[ -L "$tmp/pkg/etc/skel/Pictures/Wallpapers/SunshineOS" ] || { echo "the Hyprland picker link is not packaged"; exit 1; }
for l in "$tmp"/pkg/usr/share/backgrounds/sunshineos/*; do [ -L "$l" ] && [ -f "$l" ] || { echo "broken link in the package: $l"; exit 1; }; done
