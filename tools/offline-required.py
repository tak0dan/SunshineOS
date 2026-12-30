#!/usr/bin/env python3
"""The packages an OFFLINE installation of every Arch-based sun needs on the live image, derived from the data (nothing is listed by hand).

Builds the deferred first-update package catalogue. The ISO carries SunshineOS/Sun tools, full XFCE,
full KDE and Hyprland, and the offline setup essentials. Other optional apps and desktop packages are installed
by Calamares when online, or by sunshine-apps first-update when offline.
  tools/offline-required.py            one package per line
  tools/offline-required.py --why      package, then why
  tools/offline-required.py --write    regenerate /usr/share/sunshine/offline-payload.txt (names and reasons)
The flavors' own "sunshine" lists (sunshine-edition-*, art) are not "required" here (they are in the image and listed in the payload map by ecosystem()): an edition package carries the identity of ONE sun, is applied by
sunshine-flavor and pruned from a target whose Sun does not use it.
"""
import glob
import json
import pathlib
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def pkgs(app):
    # an app with a setup script (BlackArch) needs the internet for it anyway; its Sunshine package is not preinstalled
    return app.get("pacman", []) + ([] if app.get("setup") else app.get("sunshine", []))


def required(root=ROOT):
    cat = {a["id"]: a for a in tomllib.loads((root / "catalogue/apps.toml").read_text())["app"]}
    offline = {s for s, m in json.loads((root / "pkgs/sunshine-starmap/install-methods.json").read_text())["suns"].items() if "offline" in m}
    need = {}

    def add(names, why):
        for n in names:
            need.setdefault(n, set()).add(why)

    for ident, app in cat.items():
        if app.get("group") == "Desktops" or app.get("selected"):
            add(pkgs(app), ident)
    for path in sorted(glob.glob(str(root / "pkgs/sunshine-starmap/flavors/*.json"))):
        sun = json.loads(pathlib.Path(path).read_text())
        if sun["id"] not in offline or not sun.get("available", True):
            continue
        add(sun.get("packages", []), sun["id"])
        ds = sun.get("desktop_selection", {})
        for ident in [ds.get("primary"), *ds.get("additional", [])] + sun.get("apps", []):
            add(pkgs(cat.get(ident, {})), f"{sun['id']}:{ident}")
    return need


MARKER = "# --- Deferred first-update package catalogue"
PACKAGES = ROOT / "profile/packages.x86_64"
PAYLOAD = ROOT / "profile/airootfs/usr/share/sunshine/offline-payload.txt"


def base_names(root=ROOT):
    """Names of the live image list above the generated offline section."""
    text = (root / "profile/packages.x86_64").read_text().split(MARKER)[0]
    return {l.split("#")[0].strip() for l in text.splitlines() if l.split("#")[0].strip()}


def extras(root=ROOT):
    base = base_names(root)
    return {n: w for n, w in required(root).items() if n not in base}


def ecosystem(root=ROOT):
    """The Suns' own packages (editions, Gentoo tools): in the image, and pruned from a target whose Sun does not use them. Art packages stay (any Sun can wear them)."""
    out = {}
    for path in sorted(glob.glob(str(root / "pkgs/sunshine-starmap/flavors/*.json"))):
        sun = json.loads(pathlib.Path(path).read_text())
        for n in sun.get("sunshine", []):
            if not n.startswith("sunshine-art-"):
                out.setdefault(n, set()).add(sun["id"])
    return out


def payload_map(root=ROOT):
    """What offline-payload.txt holds: the deferred extras plus the Suns' own packages (pruned from a target whose Sun does not use them)."""
    ex = extras(root)
    for n, w in ecosystem(root).items():
        ex.setdefault(n, set()).update(w)
    return ex


def write(root=ROOT):
    # These are offers for first update and package-selection metadata, never live-image packages.
    PAYLOAD.write_text("".join(f"{n} {','.join(sorted(w))}\n" for n, w in sorted(payload_map(root).items())))


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
        sys.exit(0)
    for name, why in sorted(required().items()):
        print(name + (" " + " ".join(sorted(why)) if "--why" in sys.argv else ""))
