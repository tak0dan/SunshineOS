# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Checks that depend on which sun (flavour) of Sunshine OS is installed."""
import glob
import re

from .core import Step, check, installed_system, issue, ok


def sun_applies(*suns):
    def pred(ctx):
        if why := installed_system(ctx):
            return why
        s = ctx.sun()
        if not s:
            return "no sun recorded (/var/lib/sunshine/flavor is missing): not an installed Sunshine OS system"
        if suns and s not in suns:
            return f"this system is the sun '{s}', these checks are for {' / '.join(suns)}"
        return None
    pred.__doc__ = "installed Sunshine system" + (f" whose sun is {' or '.join(suns)}" if suns else "")
    return pred


@check("sun-identity", "Sun identity", "sun",
       "that the sun in /var/lib/sunshine/flavor matches VARIANT_ID in os-release",
       "the identity decides logos, colours, update rules and which tools apply; a mismatch means an update overwrote it", 3, sun_applies(),
       lambda c, r: [Step(["sunshine-identity", "apply"], "rewrite os-release for this sun")])
def sun_identity(ctx):
    sun = ctx.sun()
    m = re.search(r"^VARIANT_ID=\"?([\w-]+)", ctx.read("/etc/os-release") or ctx.read("/usr/lib/os-release"), re.M)
    got = m.group(1).lower() if m else ""
    if got != sun:
        return issue("medium", f"os-release says '{got or 'nothing'}', the installation says '{sun}'", "a plain Arch update replaced os-release",
                     "run sunshine-identity apply", f"flavor={sun}", f"VARIANT_ID={got}", auto=ctx.have("sunshine-identity"))
    return ok(f"the installed sun '{sun}' matches VARIANT_ID in os-release")


@check("sun-moons", "Moons (add-on sets)", "sun",
       "that every installed sunshine-moon-* package has all its dependencies installed",
       "a moon with a missing dependency is a half-installed add-on", 10, sun_applies())
def moons(ctx):
    names = [n for n in ctx.run(["pacman", "-Qq"], 8).out.split() if n.startswith("sunshine-moon-")]
    if not names:
        return ok("no moon is installed, nothing to verify")
    bad = []
    for n in names:
        deps = re.search(r"^Depends On\s*:\s*(.+)$", ctx.run(["pacman", "-Qi", n], 5).out, re.M)
        if deps and deps.group(1).strip() != "None":
            miss = ctx.run(["pacman", "-T"] + [d for d in deps.group(1).split() if not d.startswith("None")], 5).out.split()
            if miss:
                bad.append(f"{n}: missing {', '.join(miss[:4])}")
    if bad:
        return issue("medium", f"{len(bad)} moon(s) lack dependencies", "a dependency was removed", "pacman -S <missing>", *bad)
    return ok(f"{len(names)} moon(s) installed with all dependencies: {', '.join(names)}")


@check("sirius-nix", "Nix (Sirius)", "sun",
       "that /nix exists and nix-daemon.socket is active",
       "Sirius installs its declarative setup through Nix; without the daemon sunshine-declare cannot apply anything", 6, sun_applies("sirius"))
def sirius_nix(ctx):
    probs = []
    if not ctx.p("/nix/store").is_dir():
        probs.append("/nix/store does not exist")
    if ctx.run(["systemctl", "is-active", "nix-daemon.socket"], 4).out.strip() != "active":
        probs.append("nix-daemon.socket is not active")
    if probs:
        return issue("medium", "; ".join(probs), "Nix was removed or its service disabled", "systemctl enable --now nix-daemon.socket", *probs)
    return ok("/nix/store exists and nix-daemon.socket is active")


@check("portage", "Portage (Priorus, Midra)", "sun",
       "that the Gentoo package tree exists and emerge starts",
       "these suns take packages from Portage; without the tree nothing can be installed", 8, sun_applies("priorus", "midra"))
def portage(ctx):
    tree = ctx.p("/var/db/repos/gentoo").is_dir() and any(ctx.p("/var/db/repos/gentoo").iterdir())
    r = ctx.run(["emerge", "--version"], 6)
    probs = ([] if tree else ["/var/db/repos/gentoo is missing or empty (emerge --sync needed)"]) + ([] if r.rc == 0 else [f"emerge --version failed (exit {r.rc})"])
    if probs:
        return issue("medium", "; ".join(probs), "tree not synced or portage broken", "emerge --sync", *probs)
    return ok("the Gentoo tree exists and " + r.out.strip().splitlines()[0])


@check("temple", "Temple image", "sun",
       "that a Temple disk image is present for the Temple sun",
       "the Temple sun boots a TempleOS image; without it the entry shows nothing", 4, sun_applies("temple", "asmodeus"))   # Asmodeus hosts the same kind of image
def temple(ctx):
    imgs = [p for pat in ("/var/lib/sunshine/temple/*.img", "/var/lib/sunshine/temple/*.qcow2", "/boot/temple/*.img") for p in glob.glob(str(ctx.p(pat)))]
    if not imgs:
        return issue("high", f"no {(ctx.sun() or 'Temple').capitalize()} image found", "the image was not installed", "reinstall the Temple sun's package",
                     "looked in /var/lib/sunshine/temple/ and /boot/temple/")
    return ok(f"Temple image present: {imgs[0].replace(str(ctx.root), '') if ctx.fake else imgs[0]}")
