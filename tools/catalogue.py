#!/usr/bin/env python3
"""Tools for catalogue/apps.toml.
  tools/catalogue.py check              every `pacman` name must exist in core/extra/multilib, every `aur` name in the AUR (needs network for the AUR)
  tools/catalogue.py netinstall FILE    the Arch installer's checkbox list (Calamares netinstall YAML).
  tools/catalogue.py selection FILE     JSON app selection from a Sun/Moon for a native package backend.
                                        Add --sun SUN --moons moon,moon --platform arch|nixos|gentoo.
                                        Sun/Moon apps start selected; dependency packages are marked locked.
  tools/catalogue.py app-data FILE      generate the app metadata consumed by Calamares' native Apps page.
  tools/catalogue.py packages DIR       the small Sunshine-specific packages apps with no upstream package need (a web-app launcher, a repository setup):
                                        DIR/<name>/PKGBUILD for every `sunshine` package named sunshine-webapp-* / sunshine-*-repo / sunshine-*-setup. Nothing wraps upstream packages
usage: python3 tools/catalogue.py check|netinstall|selection|app-data|packages ..."""
import json, subprocess, sys, tomllib, urllib.request, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
apps = tomllib.loads((root / "catalogue/apps.toml").read_text())["app"]

def official():
    names = set()
    for repo in ("core", "extra", "multilib"):
        out = subprocess.run(["pacman", "-Sl", repo], capture_output=True, text=True).stdout
        names |= {l.split()[1] for l in out.splitlines() if len(l.split()) > 1}
    return names

def aur(names):
    found = set()
    names = sorted(names)
    for i in range(0, len(names), 100):
        url = "https://aur.archlinux.org/rpc/v5/info?" + "&".join("arg[]=" + n for n in names[i:i + 100])
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sunshineos-catalogue-check"}), timeout=30) as r:
            found |= {x["Name"] for x in json.load(r)["results"]}
    return found

def check():
    ids = [a["id"] for a in apps]
    bad = False
    dup = {i for i in ids if ids.count(i) > 1}
    if dup: print("duplicate ids:", ", ".join(sorted(dup))); bad = True
    for a in apps:
        for k in ("id", "name", "group", "desc"):
            if k not in a: print(f"{a.get('id','?')}: missing '{k}'"); bad = True
        if not any(k in a for k in ("pacman", "aur", "webapp", "setup")): print(f"{a['id']}: installs nothing"); bad = True
    off = official(); want = {p for a in apps for p in a.get("pacman", [])}
    missing = sorted(want - off)
    print(f"official packages: {len(want)} wanted, {len(missing)} not found in core/extra/multilib")
    for m in missing: print("   not official:", m, "(used by:", ", ".join(a["id"] for a in apps if m in a.get("pacman", [])) + ")")
    wa = {p for a in apps for p in a.get("aur", [])}
    try:
        have = aur(wa); amiss = sorted(wa - have)
        print(f"AUR packages: {len(wa)} wanted, {len(amiss)} not found in the AUR")
        for m in amiss: print("   not in the AUR:", m, "(used by:", ", ".join(a["id"] for a in apps if m in a.get("aur", [])) + ")")
        bad |= bool(amiss)
    except Exception as e:
        print("AUR check skipped (no network?):", e)
    return 1 if (bad or missing) else 0

GROUP_TEXT = {
    "Desktops": "Optional desktops and window managers; Sunshine styling can be restored later",
    "Everyday": "Browser, office, viewers",
    "Internet": "Browsers, chat, remote access, web apps",
    "Media and games": "Players, game launchers, Windows compatibility",
    "Development": "Editors, IDEs, databases, Git tools, terminals",
    "System": "Kernels, virtual machines, printing, extra repositories",
    "Notes and AI": "Notes, Claude, launchers and package manager",
}
ORDER = ["Desktops"] + [g for g in GROUP_TEXT if g != "Desktops"]
INSTALL_DESKTOPS = {a["id"] for a in apps if a["group"] == "Desktops"}

def q(s): return json.dumps(s, ensure_ascii=False)

BACKENDS = {
    "arch": ("pacman", "sunshine", "aur"),
    "nixos": ("nix",),
    "gentoo": ("gentoo",),
}

def app_packages(a, platform="arch"):
    """Every package of an app under its upstream name (what the installer lists); Calamares only try-installs them, so an AUR name that no repository carries yet is skipped."""
    out = []
    if platform not in BACKENDS:
        raise ValueError(f"unknown package platform: {platform}")
    keys = BACKENDS[platform]
    source = a.get("netinstall_packages") if platform == "arch" and a.get("netinstall_packages") else sum((a.get(k, []) for k in keys), [])
    for p in source:
        if p not in out: out.append(p)
    return out

def compatible_apps(platform="arch"):
    """Apps with an explicit install mapping for a package manager/platform."""
    if platform not in BACKENDS:
        raise ValueError(f"unknown package platform: {platform}")
    return [a for a in apps if app_packages(a, platform)]

def _flavors():
    return {p.stem: json.loads(p.read_text()) for p in sorted((root / "pkgs/sunshine-starmap/flavors").glob("*.json"))}

def desktop_defaults(sun, moon_ids=(), platform="arch"):
    """Return and validate the primary and optional desktop IDs for a Sun/Moon set."""
    if platform != "arch":
        return None, []
    flavors = _flavors()
    if sun not in flavors:
        raise ValueError(f"unknown Sun: {sun}")
    flavor = flavors[sun]
    choices = flavor.get("desktop_selection", {})
    primary = choices.get("primary")
    additional = choices.get("additional", [])
    desktops = {a["id"] for a in compatible_apps(platform) if a["group"] == "Desktops"}
    if primary not in desktops or not isinstance(additional, list) or any(i not in desktops for i in additional):
        raise ValueError(f"invalid desktop selection defaults for {sun}")
    if primary in additional or len(additional) != len(set(additional)):
        raise ValueError(f"duplicate desktop selection defaults for {sun}")
    moon_map = {m["id"]: m for m in flavor.get("moons", [])}
    for moon_id in moon_ids:
        moon = moon_map.get(moon_id)
        if moon is None:
            raise ValueError(f"unknown Moon for {sun}: {moon_id}")
        moon_desktops = moon.get("desktop_selection", {})
        if not isinstance(moon_desktops, dict):
            raise ValueError(f"invalid desktop selection defaults for {sun}/{moon_id}")
        requested = moon_desktops.get("additional", [])
        if not isinstance(requested, list) or any(i not in desktops for i in requested):
            raise ValueError(f"invalid desktop selection defaults for {sun}/{moon_id}")
        additional.extend(requested)
    if primary in additional:
        additional.remove(primary)
    return primary, list(dict.fromkeys(additional))

def sun_defaults(sun, moon_ids=(), platform="arch"):
    """Collect a Sun and selected Moons' app defaults, then close dependencies.

    Unknown flavor/moon/app IDs and incompatible requested apps fail closed so a
    stale Starmap selection cannot silently install a different bundle.
    """
    flavors = _flavors()
    if sun not in flavors:
        raise ValueError(f"unknown Sun: {sun}")
    flavor = flavors[sun]
    if not flavor.get("available", True):
        raise ValueError(f"Sun is not available: {sun}")
    requested = [a["id"] for a in apps if platform == "arch" and (a.get("selected") or a.get("first_update"))]
    requested.extend(flavor.get("apps", []))
    primary, additional = desktop_defaults(sun, moon_ids, platform)
    if primary:
        requested.append(primary)
    requested.extend(additional)
    moon_map = {m["id"]: m for m in flavor.get("moons", [])}
    for moon_id in moon_ids:
        if moon_id not in moon_map:
            raise ValueError(f"unknown Moon for {sun}: {moon_id}")
        requested.extend(moon_map[moon_id].get("apps", []))
    return resolve_selection(requested, platform)

def resolve_selection(requested_ids, platform="arch"):
    """Return (selected IDs, dependency-locked IDs), adding hard dependencies."""
    by_id = {a["id"]: a for a in apps}
    compatible = {a["id"] for a in compatible_apps(platform)}
    selected, locked, visiting = set(), set(), set()
    def add(app_id, required=False):
        if app_id not in by_id:
            raise ValueError(f"unknown app dependency: {app_id}")
        if app_id not in compatible:
            raise ValueError(f"app {app_id} is incompatible with {platform}")
        if app_id in visiting:
            raise ValueError(f"app dependency cycle at: {app_id}")
        if app_id in selected:
            if required: locked.add(app_id)
            return
        visiting.add(app_id)
        for dep in by_id[app_id].get("depends_on", []): add(dep, True)
        visiting.remove(app_id)
        selected.add(app_id)
        if required: locked.add(app_id)
    for app_id in requested_ids: add(app_id)
    return selected, locked

def deselect(app_id, selected_ids, platform="arch"):
    """Remove an optional app; reject removal when another selected app needs it."""
    selected, locked = resolve_selection(selected_ids, platform)
    if app_id not in selected:
        return selected, locked
    dependents = [i for i in selected if app_id in apps_by_id[i].get("depends_on", [])]
    if dependents:
        raise ValueError(f"cannot deselect {app_id}; required by: {', '.join(sorted(dependents))}")
    selected.remove(app_id)
    return selected, locked - {app_id}

apps_by_id = {a["id"]: a for a in apps}

def netinstall(path, platform="arch", sun=None, moon_ids=()):
    if platform != "arch":
        raise ValueError(f"Calamares netinstall only installs Arch packages; {platform} selections need their native installer backend")
    defaults, locked = resolve_selection([], platform) if sun is None else sun_defaults(sun, moon_ids, platform)
    out = ["# Generated by tools/catalogue.py netinstall from catalogue/apps.toml: do not edit by hand."]
    for g in ORDER:
        items = [a for a in compatible_apps(platform) if a["group"] == g and (g != "Desktops" or a["id"] in INSTALL_DESKTOPS)]
        if not items: continue
        out += [f"- name: {q(g)}", f"  description: {q(GROUP_TEXT[g])}", "  hidden: false", "  selected: false", "  critical: false", "  expanded: false", "  subgroups:"]
        for a in items:
            where = [k for k, v in (("official repos", a.get("pacman")), ("AUR, after the first online start", a.get("aur")), ("web app", a.get("webapp"))) if v]
            out += [f"    - name: {q(a['name'])}", f"      description: {q(a['desc'] + ' (' + ', '.join(where) + ')' if where else a['desc'])}",
                    f"      selected: {'true' if a['id'] in defaults or (sun is None and (a.get('selected') or a.get('first_update'))) else 'false'}", "      packages:",
                    *[f"        - {p}" for p in app_packages(a, platform)]]
    pathlib.Path(path).write_text("\n".join(out) + "\n")
    print(f"{path}: {len(compatible_apps(platform))} {platform} apps in {len(ORDER)} groups")

def selection(path, platform="arch", sun="sol", moon_ids=()):
    """Write the app bundle selection for a native installer backend."""
    selected, locked = sun_defaults(sun, moon_ids, platform)
    by_id = {a["id"]: a for a in apps}
    payload = {
        "platform": platform,
        "sun": sun,
        "moons": list(moon_ids),
        "selected": [{"id": i, "packages": app_packages(by_id[i], platform), "locked": i in locked} for i in sorted(selected)],
        "available": [{"id": a["id"], "name": a["name"], "group": a["group"], "description": a["desc"], "packages": app_packages(a, platform)} for a in compatible_apps(platform)],
    }
    pathlib.Path(path).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print(f"{path}: {len(selected)} default {platform} apps for {sun} (+{len(moon_ids)} Moons)")

def translations():
    """{lang: {app id: {name, desc}}} from catalogue/i18n/<lang>.toml; the English text of apps.toml is the fallback for any missing id or key."""
    return {f.stem: tomllib.loads(f.read_text(encoding="utf-8")) for f in sorted((root / "catalogue/i18n").glob("*.toml"))}

def app_data(path):
    """Export app metadata consumed by Calamares' native Apps view module."""
    out = []
    tr = translations()
    for a in apps:
        out.append({
            "id": a["id"], "name": a["name"], "group": a["group"], "description": a["desc"],
            "i18n": {l: {"name": t[a["id"]].get("name", a["name"]), "description": t[a["id"]].get("desc", a["desc"])} for l, t in tr.items() if a["id"] in t},
            "packages": {platform: app_packages(a, platform) for platform in BACKENDS},
            "depends_on": a.get("depends_on", []),
            "needs": a.get("needs", []),
            "selected": bool(a.get("selected") or a.get("first_update")),
        })
    pathlib.Path(path).write_text(json.dumps({"apps": out}, indent=2, ensure_ascii=False) + "\n")
    print(f"{path}: {len(out)} app definitions")

def packages(dest):
    """Sunshine-specific packages for apps that have no upstream package: a web-app launcher or a one-off setup. Static files, no network at build time."""
    dest = pathlib.Path(dest); n = 0
    for a in apps:
        for name in a.get("sunshine", []):
            webapp = name.startswith("sunshine-webapp-") and a.get("webapp")
            repo = name.startswith("sunshine-") and name.endswith(("-repo", "-setup")) and a.get("setup")
            if not (webapp or repo): continue
            d = dest / name; d.mkdir(parents=True, exist_ok=True); n += 1
            head = ["# Generated by tools/catalogue.py packages from catalogue/apps.toml: do not edit by hand.", "# Maintainer: tak0dan", f"pkgname={name}", "pkgver=1.0", "pkgrel=1",
                    f"pkgdesc={json.dumps(a['name'] + ': ' + a['desc'], ensure_ascii=False)}", "arch=('any')", "license=('MIT')", "depends=('sunshine-base')"]
            if webapp:
                w = a["webapp"]; idn = a["id"]
                (d / "app").write_text(f"{w['name']}\n{w['url']}\n")
                (d / "app.desktop").write_text(f"[Desktop Entry]\nType=Application\nName={w['name']}\nComment={w['name']} (web app)\nExec=sunshine-webapp run {idn}\nIcon=web-browser\nTerminal=false\nCategories=Network;\nStartupWMClass=sunshine-webapp-{idn}\n")
                body = ["source=(app app.desktop)", "sha256sums=('SKIP' 'SKIP')", "", "package() {",
                        f"  install -Dm644 app \"$pkgdir/usr/share/sunshine/webapps/{idn}\"",
                        f"  install -Dm644 app.desktop \"$pkgdir/usr/share/applications/sunshine-webapp-{idn}.desktop\"", "}"]
                (d / f"{name}.install").unlink(missing_ok=True)
            else:
                idn = a["id"]
                (d / "README").write_text(f"{a['name']}: {a['desc']}\nInstalling this package queues the setup `{a['setup']}` for `sunshine-apps apply`.\n")
                body = [f"install={name}.install", "source=(README)", "sha256sums=('SKIP')", "", "package() {", f"  install -Dm644 README \"$pkgdir/usr/share/doc/{name}/README\"", "}"]
                (d / f"{name}.install").write_text(f"post_install() {{\n  mkdir -p /var/lib/sunshine/pending\n  : > /var/lib/sunshine/pending/{idn}\n}}\n")
            (d / "PKGBUILD").write_text("\n".join(head + body) + "\n")
    print(f"{n} Sunshine app packages in {dest}")

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "check": sys.exit(check())
    elif c in ("netinstall", "selection") and len(sys.argv) > 2:
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("command")
        parser.add_argument("path")
        parser.add_argument("--platform", choices=BACKENDS, default="arch")
        parser.add_argument("--sun")
        parser.add_argument("--moons", default="")
        args = parser.parse_args()
        moons = [m for m in args.moons.split(",") if m]
        if c == "netinstall": netinstall(args.path, args.platform, args.sun, moons)
        else: selection(args.path, args.platform, args.sun or "sol", moons)
    elif c == "app-data" and len(sys.argv) > 2: app_data(sys.argv[2])
    elif c == "packages" and len(sys.argv) > 2: packages(sys.argv[2])
    else: print(__doc__); sys.exit(2)
