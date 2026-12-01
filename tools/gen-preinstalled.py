#!/usr/bin/env python3
"""Writes the list of preinstalled (one-time) packages from the locally built package repository.   gen-preinstalled.py REPO_DIR OUT.toml
Each entry's source is found at run time (official repository, Chaotic-AUR, AUR); packages that live only in git carry their repository."""
import os, re, sys

SOS = "https://github.com/tak0dan/SunshineOS.git"
GIT = {name: (f"https://github.com/tak0dan/{repo}.git", "") for name, repo in {
    "sunshine-snapshot": "sunshine-snapshot", "sunshine-pacman-guard": "sunshine-pacman-guard", "sunshine-preflight": "sunshine-preflight",
    "sunshine-mirrors": "sunshine-mirrors", "sunshine-handoff": "sunshine-handoff", "sunshine-toolbox": "sunshine-toolbox-qt",
    "sunshine-evolution": "sunshine-evolution", "sunshine-upgrade": "sunshine-upgrade", "sunshine-unison": "sunshine-unison", "sunshine-starmap": "sunshine-starmap", "sunshine-plasma-theme": "sunshine-plasma-theme", "uni-pkg-git": "UNI-pkg-manager"}.items()}
for name in ("illogical-impulse-quickshell-git", "illogical-impulse-microtex-git", "illogical-impulse-bibata-modern-classic-bin", "sunshine-icon-theme"):
    GIT[name] = (SOS, f"pkgs/{name}")
# debug and docs are not installed; the installer is removed from installed systems. The trust packages are never handed to
# another source: they come only from the signed [sunshine] repository (a same-named AUR package must not replace them).
SKIP = re.compile(r"(-debug|-docs)$|^calamares|^(repo-keys|sunshine-keyring)$")

repo, out = sys.argv[1:3]
names = sorted({re.sub(r"-[^-]+-[^-]+-[^-]+\.pkg\.tar\.zst$", "", f) for f in os.listdir(repo) if f.endswith(".pkg.tar.zst")})
names = [n for n in names if not SKIP.search(n)]
lines = ["# Written when the image was built. These packages are one-time copies: sunshine-sources moves each to its own source.", ""]
for n in names:
    lines += ["[[package]]", f'name = "{n}"']
    if n in GIT:
        lines.append(f'git = "{GIT[n][0]}"')
        if GIT[n][1]:
            lines.append(f'subdir = "{GIT[n][1]}"')
    lines.append("")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines))
print(f"preinstalled list: {len(names)} packages")
