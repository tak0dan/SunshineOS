#!/usr/bin/env python3
"""Release notes for one Sunshine OS image: tools/release-notes.py <rel> <channel> <date> <profile> <file> [flavors-dir]
Honest by design: VM-tested only, Secure Boot is a preview, and the per-sun stability labels come straight from the Starmap flavor files."""
import json, pathlib, sys

PROFILES = {  # name -> (title, zstd level, who it is for)
    "standard": ("Standard", 15, "the recommended image: size and speed balanced"),
    "compact": ("Compact", 22, "the smallest download"),
    "performance": ("Performance", 11, "lighter compression for quicker live boots and installs; larger download"),
    "alpha": ("Alpha", 1, "a testing image with the lightest compression (largest); not a release"),
}
ORDER = {"stable": 0, "beta": 1, "alpha": 2}

def stability_table(fdir):
    rows = []
    for f in pathlib.Path(fdir).glob("*.json"):
        d = json.loads(f.read_text())
        if d.get("available", True):
            rows.append((ORDER.get(d.get("stability", "beta"), 9), d.get("order", 99), d["name"].split(" · ")[0], d.get("stability", "beta")))
    return [f"- {n}: {s}" for _, _, n, s in sorted(rows)]

def notes(rel, channel, day, profile, fname, fdir):
    title, lvl, who = PROFILES[profile]
    return "\n".join([
        f"Sunshine OS {rel} ({channel}), released {day} · {title} (zstd {lvl}): {who}.",
        "",
        "Download it from https://tak0dan.github.io/sunshineos-site/ . The ISO is stored here in parts (GitHub's 2 GiB file limit) and served as one file "
        f"`{fname}`; to join the parts by hand: `cat {fname}.part* > {fname}` and check it with `sha256sum -c {fname}.sha256`.",
        "",
        "**Honest status**",
        "- Tested in virtual machines only (QEMU/KVM, offline installs); not yet on a broad range of real hardware.",
        "- Secure Boot support is a preview: do not rely on it for a machine whose boot chain matters.",
        "- All four images (Standard, Compact, Performance, Alpha) carry the same system; only the squashfs compression differs.",
        "",
        "**Stability of each sun (from the Starmap)**",
        *stability_table(fdir),
    ]) + "\n"

if __name__ == "__main__":
    rel, channel, day, profile, fname = sys.argv[1:6]
    fdir = sys.argv[6] if len(sys.argv) > 6 else str(pathlib.Path(__file__).resolve().parent.parent / "pkgs/sunshine-starmap/flavors")
    if profile not in PROFILES: sys.exit("unknown profile")
    sys.stdout.write(notes(rel, channel, day, profile, fname, fdir))
