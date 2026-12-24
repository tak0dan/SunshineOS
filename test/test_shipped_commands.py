"""A shipped script, hook or health fix may only name a sunshine-* command that a shipped package provides.
Third instance of one bug: `sunshine-health --fix` told the owner 'sunshine-boot-rebuild: command not found' because the tool's package was in no list."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCAN = ["overlay/system/usr/local", "overlay/system/usr/share/libalpm", "overlay/system/usr/share/sunshine/i18n", "profile/airootfs/usr/local/bin",
        "pkgs/sunshine-health/lib", "pkgs/sunshine-health/bin", "pkgs/sunshine-update/sunshine-update", "pkgs/sunshine-update/engine/src"]


def provided_by():
    """command name -> package, from the PKGBUILDs of this repository that install a /usr/bin program"""
    out = {}
    for pk in (ROOT / "pkgs").glob("*/PKGBUILD"):
        for name in re.findall(r"usr/bin/(sunshine-[\w-]+)", pk.read_text(errors="ignore")):
            out[name] = pk.parent.name
    return out


def shipped():
    names = set((ROOT / "profile/packages.x86_64").read_text().split())
    for pb in ("sunshine-base", "sunshine-health", "sunshine-update"):
        text = (ROOT / "pkgs" / pb / "PKGBUILD").read_text()
        for block in re.findall(r"^(?:depends|optdepends)=\(([^)]*)\)", text, re.M | re.S):
            names |= set(re.findall(r"['\"]([\w.+-]+)", block))
    for fl in (ROOT / "pkgs/sunshine-starmap/flavors").glob("*.json"):   # a Sun brings its own packages
        names |= set(re.findall(r"\"(sunshine-[\w-]+)\"", fl.read_text()))
    return names | {"sunshine-base", "sunshine-health", "sunshine-update"}


def test_every_named_sunshine_command_has_a_shipped_provider():
    prov, ship, gaps = provided_by(), shipped(), {}
    for rel in SCAN:
        base = ROOT / rel
        for f in ([base] if base.is_file() else [p for p in base.rglob("*") if p.is_file() and "tests" not in p.parts and p.suffix != ".pyc"]):
            text = f.read_text(errors="ignore")
            for name in set(re.findall(r"(?<![\w./@-])(sunshine-[a-z][\w-]*)", text)):
                if name in prov and prov[name] not in ship:
                    gaps.setdefault((name, prov[name]), []).append(f.name)
    assert not gaps, "named but its package is in no shipped list (add it to sunshine-base depends): " + repr({k: v[:3] for k, v in gaps.items()})


# the programs the health fixes run, and the package each comes from: the ladders' own table (pkgs/sunshine-health/lib/sunshine_health/fixes.py PROVIDERS)
IN_BASE = {"pacman", "systemd", "util-linux", "coreutils", "e2fsprogs", "python", "findutils", "sed"}
# a fix whose check only applies when the tool is there (dkms, snapper, btrfs and xfs checks) or that the rung installs first
OPTIONAL = {"dkms", "snapper", "xfsprogs", "pacman-contrib", "dosfstools", "btrfs-progs", "grub", "mkinitcpio"}


def providers():
    import sys
    sys.path.insert(0, str(ROOT / "pkgs/sunshine-health/lib"))
    from sunshine_health.fixes import PROVIDERS
    return PROVIDERS


def test_programs_run_by_health_fixes_are_in_the_image():
    ship, prov = shipped(), providers()
    used = set()
    for f in (ROOT / "pkgs/sunshine-health/lib/sunshine_health").glob("*.py"):
        used |= set(re.findall(r'Step\(\[\s*"([^"/]+)"', f.read_text()))
    unknown = {u for u in used if u not in prov}
    assert not unknown, f"a health fix runs {sorted(unknown)}: say which package ships it (PROVIDERS in fixes.py)"
    missing = {u: p for u, p in prov.items() if p not in ship and p not in IN_BASE and p not in OPTIONAL and not p.startswith("sunshine-")}
    assert not missing, f"a health fix needs a package the image does not ship: {missing}"
    missing = {u: p for u, p in prov.items() if p.startswith("sunshine-") and p not in ship}
    assert not missing, f"a health fix runs a Sunshine tool whose package is in no shipped list: {missing}"
