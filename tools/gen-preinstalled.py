#!/usr/bin/env python3
"""Writes the list of preinstalled (one-time) packages from the locally built package repository.   gen-preinstalled.py REPO_DIR OUT.toml [RECIPE_DIR]
url_aliases are detected, not written by hand: when the recipe that was built (RECIPE_DIR/NAME/.SRCINFO, default: aur/ beside REPO_DIR) takes a
source from a forge project named like the package, that project is another address of the same upstream (a homepage URL vs. its repository).
The .SRCINFO is only read; no recipe is executed.
Only packages that live in git are listed, with their repository. AUR packages need no handover."""
import os, re, sys

SOS = "https://github.com/tak0dan/SunshineOS.git"
GIT = {name: (f"https://github.com/tak0dan/{repo}.git", "") for name, repo in {
    "sunshine-snapshot": "sunshine-snapshot", "sunshine-pacman-guard": "sunshine-pacman-guard", "sunshine-preflight": "sunshine-preflight",
    "sunshine-mirrors": "sunshine-mirrors", "sunshine-handoff": "sunshine-handoff", "sunshine-toolbox": "sunshine-toolbox-qt",
    "sunshine-evolution": "sunshine-evolution", "sunshine-upgrade": "sunshine-upgrade", "sunshine-unison": "sunshine-unison", "sunshine-plasma-theme": "sunshine-plasma-theme", "sunshine-sddm-sunrise": "sunshine-sddm-sunrise", "sunshine-hwdetect": "sunshine-hwdetect", "uni-pkg-git": "UNI-pkg-manager"}.items()}
GIT["sunshine-starmap"] = (SOS, "pkgs/sunshine-starmap")
for name in ("illogical-impulse-quickshell-git", "illogical-impulse-microtex-git", "illogical-impulse-bibata-modern-classic-bin"):
    GIT[name] = ("https://github.com/end-4/dots-hyprland.git", f"sdata/dist-arch/{name}")   # end-4's project, end-4's recipes
# debug and docs are not installed; the installer is removed from installed systems. The trust packages are never handed to
# another source: they come only from the signed [sunshine] repository (a same-named AUR package must not replace them).
# The icon theme exists nowhere else prebuilt: handing it over means building it from git for 15+ minutes inside the installer.
SKIP = re.compile(r"(-debug|-docs)$|^calamares|^(repo-keys|sunshine-keyring|sunshine-icon-theme|sunshine-polaris-wallpapers)$|^sunshine-(edition|moon|art)-")   # editions and moons are chosen in the installer, not preinstalled

FORGES = ("github.com", "gitlab.com", "codeberg.org", "bitbucket.org", "gitlab.archlinux.org", "gitlab.gnome.org", "gitlab.freedesktop.org", "invent.kde.org")
SUFFIX = re.compile(r"(-(bin|git|stable|appimage|nightly|beta|svn|hg|dev|devel))+$")   # variants.VARIANT_SUFFIXES of sunshine-handoff


def project(url):
    """(host, owner, repository) of a forge URL, else None."""
    m = re.match(r"(?:git\+)?https://(?:www\.)?([^/@?#]+)/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)", url)
    if not m or m[1].lower() not in FORGES:
        return None
    return m[1].lower(), m[2].lower(), m[3].lower().removesuffix(".git")


def url_aliases(name, srcinfo):
    """Forge projects among the recipe's sources whose owner or repository is named like the package. Others (vendored libraries, patches,
    packaging repositories) must not widen what counts as the same program."""
    squash = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    want, urls, found = squash(SUFFIX.sub("", name)), [], []
    own = None
    for line in srcinfo.splitlines():
        key, _, value = line.strip().partition(" = ")
        if key == "url":
            own = project(value)
        elif key == "source" or key.startswith("source_"):
            urls.append(value.split("::", 1)[-1])
    for url in urls:
        p = project(url)
        if p and p != own and p[1] != "aur" and want in (squash(p[1]), squash(p[2])):
            alias = "https://%s/%s/%s" % p
            if alias not in found:
                found.append(alias)
    return sorted(found)


repo, out = sys.argv[1:3]
recipes = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(repo)), "aur")
names = sorted({re.sub(r"-[^-]+-[^-]+-[^-]+\.pkg\.tar\.zst$", "", f) for f in os.listdir(repo) if f.endswith(".pkg.tar.zst")})
# AUR and repository packages are not handed over: they are installed under their own names and their own source updates them.
names = [n for n in names if n in GIT and not SKIP.search(n)]
lines = ["# Written when the image was built. These packages are one-time copies: sunshine-sources moves each to its own source.", ""]
for n in names:
    lines += ["[[package]]", f'name = "{n}"']
    if n in GIT:
        lines.append(f'git = "{GIT[n][0]}"')
        if GIT[n][1]:
            lines.append(f'subdir = "{GIT[n][1]}"')
    try:
        with open(os.path.join(recipes, n, ".SRCINFO"), errors="replace") as f:
            aliases = url_aliases(n, f.read())
    except OSError:
        aliases = []
    if aliases:
        lines.append("url_aliases = [" + ", ".join(f'"{a}"' for a in aliases) + "]")
    lines.append("")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines))
print(f"preinstalled list: {len(names)} packages")
