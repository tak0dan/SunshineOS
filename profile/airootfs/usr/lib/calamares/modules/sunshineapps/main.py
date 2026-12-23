#!/usr/bin/env python3
"""Calamares job: write the verified Apps-page selection into the new system.

Without a network the packages module skips every chosen app. This record lets `sunshine-apps first-update` install exactly what
was ticked, and keeps unticked apps (also the ones offered at the first update by default) off the system.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import tomllib

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

CATALOGUE = "/usr/share/sunshine/catalogue.toml"
LIVE_APP_SELECTION = "/run/sunshine-installer/apps.json"
VISUALS = "/usr/share/sunshine/visuals/profiles"
HYPRLAND_PAYLOAD = "/usr/share/sunshine/hyprland/root"
PLASMA_LOOK = "plasma-look"
PLASMA_LOOK_FOR = {"gnome", "xfce", "cosmic"}
PAYLOAD = "/usr/share/sunshine/offline-payload.txt"
FLAVORS = "/usr/share/sunshine/flavors"
CHOICE = "/run/sunshine-flavor"
RECORD = "var/lib/sunshine/installer-apps.json"
BACKEND_RECORD = "var/lib/sunshine/installer-backend"
# Written by the "Database password" page: only a password hash, root-only, on the live system's memory file system
LIVE_SECRET = "/run/sunshine-installer/db-auth"
SECRET = "var/lib/sunshine/secrets/mariadb-user"
DATABASE_APPS = {"mysql-workbench"}


def warn(text):
    if libcalamares:
        libcalamares.utils.warning(text)


def pretty_name():
    return "Noting your apps"


def app_packages(app):
    """Every package an app brings under its upstream name: official, Sunshine repository and AUR."""
    return list(app.get("netinstall_packages") or [*app.get("pacman", []), *app.get("sunshine", []), *app.get("aur", [])])


def load_apps(catalogue=None):
    try:
        with open(catalogue or CATALOGUE, "rb") as f:
            return tomllib.load(f)["app"]
    except (OSError, tomllib.TOMLDecodeError, KeyError):
        return []


def chosen(operations, apps=None):
    """App ids behind Calamares' packageOperations. There are no wrapper packages: an app counts as ticked when ALL of its packages are in the
    operations (entries are plain names or {"package": name, ...} / {"name": name, ...}; an AUR-only app lists its AUR name, which Calamares
    only try-installs)."""
    names = set()
    for op in operations or []:
        for key in ("install", "try_install"):
            for item in op.get(key) or []:
                name = item if isinstance(item, str) else (item.get("package") or item.get("name") or "")
                if name:
                    names.add(name)
    ids = []
    for app in load_apps() if apps is None else apps:
        pk = app_packages(app)
        if pk and set(pk) <= names and app["id"] not in ids:
            ids.append(app["id"])
    return ids


def record(root, operations):
    path = os.path.join(root, RECORD)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump({"selected": chosen(operations)}, f)
        f.write("\n")
    return path


def read_app_selection(operations, path=LIVE_APP_SELECTION, choice_path="/run/sunshine-flavor"):
    """Read and validate the root-owned selection made by sunshineappsview."""
    info = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError("app selection must be a root-owned mode-0600 regular file")
    with open(path, encoding="utf-8") as source:
        data = json.load(source)
    platform = data.get("platform")
    if platform not in {"arch", "nixos"}:
        raise ValueError(f"unsupported Calamares app package backend: {platform}")
    if not isinstance(data.get("selected"), list) or not all(isinstance(item, str) for item in data["selected"]):
        raise ValueError("app selection has an invalid selected ID list")
    if len(data["selected"]) != len(set(data["selected"])):
        raise ValueError("app selection contains duplicate IDs")
    with open(choice_path, encoding="utf-8") as source:
        lines = source.read().splitlines()
    sun = lines[0].strip() if lines else ""
    moons = set(lines[1].replace(",", " ").split()) if len(lines) > 1 else set()
    if data.get("sun") != sun or set(data.get("moons", [])) != moons:
        raise ValueError("app selection does not match the selected Sun and Moons")
    ids = data["selected"]
    selected_ids = set(ids)
    if platform == "arch" and selected_ids != set(chosen(operations)):
        raise ValueError("app selection IDs do not match Calamares package operations")
    if platform == "nixos" and chosen(operations):
        raise ValueError("Nix app attributes must not be sent through Calamares Arch package operations")
    by_id = {app["id"]: app for app in load_apps()}
    primary_desktop = data.get("primary_desktop", "")
    selected_desktops = {ident for ident in selected_ids
                         if ident in by_id and by_id[ident].get("group") == "Desktops"}
    if platform == "arch" and (len(selected_desktops) < 1 or primary_desktop not in selected_desktops):
        raise ValueError("app selection must include exactly one selected primary desktop")
    expected_packages = set()
    for app_id in ids:
        if app_id not in by_id:
            raise ValueError(f"app selection contains unknown ID: {app_id}")
        packages = by_id[app_id].get("nix", []) if platform == "nixos" else app_packages(by_id[app_id])
        if not packages:
            raise ValueError(f"selected app {app_id} has no {platform} package mapping")
        expected_packages.update(packages)
        for dependency in by_id[app_id].get("depends_on", []):
            if dependency not in selected_ids:
                raise ValueError(f"selected app {app_id} is missing required app {dependency}")
    saved_packages = data.get("packages")
    if not isinstance(saved_packages, list) or set(saved_packages) != expected_packages or len(saved_packages) != len(expected_packages):
        raise ValueError("saved packages do not match selected app IDs")
    return {"platform": platform, "sun": sun, "moons": sorted(moons), "selected": ids,
            "packages": sorted(expected_packages), "primary_desktop": primary_desktop}


def record_selection(root, selection):
    path = os.path.join(root, RECORD)
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(selection, out)
        out.write("\n")
    return path


def record_backend(root, selection):
    """Leave the verified package backend available to later target-chroot jobs."""
    path = os.path.join(root, BACKEND_RECORD)
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(selection["platform"] + "\n")
    return path


def installed(root):
    pacman = ["pacman", "--root", root, "--dbpath", os.path.join(root, "var/lib/pacman"), "--config", os.path.join(root, "etc/pacman.conf")]
    return pacman, set(subprocess.run([*pacman, "-Qq"], capture_output=True, text=True).stdout.split())


def remove_packages(pacman, remove, what):
    """--unneeded leaves whatever the rest of the system still depends on. Pruning only saves space, so nothing here may fail the installation."""
    if not remove:
        return
    if subprocess.run([*pacman, "-Rnsu", "--noconfirm", *remove], capture_output=True, text=True).returncode == 0:
        return
    kept = [p for p in remove if subprocess.run([*pacman, "-Rnsu", "--noconfirm", p], capture_output=True, text=True).returncode != 0]
    if kept:
        warn(f"sunshineapps: kept {what} packages that could not be removed: " + " ".join(kept))


def prune_unselected_desktops(root, ids, online=True):
    """Remove unselected DE/WM package bundles from the installed target, offline too.

    Every desktop of the catalogue is on the image, so a chosen desktop is already installed here; online the packages step then brings the
    current versions. Only a desktop the image does not carry at all keeps Plasma as the fallback session, and only OFFLINE (online it arrives)."""
    if not os.path.isfile(CATALOGUE):
        return
    with open(CATALOGUE, "rb") as f:
        apps = tomllib.load(f)["app"]
    bundles = {a["id"]: a.get("pacman", []) for a in apps if a.get("group") == "Desktops"}
    keep_ids = set(bundles)
    if not bundles:
        return
    selected = set(ids) & keep_ids
    pacman, have = installed(root)
    missing = [i for i in selected if bundles[i] and not have.intersection(bundles[i])]
    if missing and not online:
        selected.add("desktop-plasma")
        warn("sunshineapps: no internet and the image does not carry " + ", ".join(missing) + ": Plasma stays as the session until the first update")
    keep = {p for ident in selected for p in bundles.get(ident, [])}
    remove_packages(pacman, sorted(({p for pkgs in bundles.values() for p in pkgs} - keep) & have), "desktop")


def prune_unselected_sun_payload(root, ids, payload=PAYLOAD, flavors=FLAVORS, choice=CHOICE):
    """The image carries what every Arch sun needs to install offline (offline-payload.txt, generated by tools/offline-required.py). A package that
    only suns need (every reason is a sun) leaves the target of the others, unless the chosen sun, its moons or a ticked app wants it."""
    try:
        with open(payload, encoding="utf-8") as f:
            rows = [line.split() for line in f if line.strip()]
        with open(choice, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return
    sun = lines[0].strip() if lines else ""
    moons = set(lines[1].replace(",", " ").split()) if len(lines) > 1 else set()
    suns = {}
    for path in os.listdir(flavors) if os.path.isdir(flavors) else []:
        try:
            with open(os.path.join(flavors, path), encoding="utf-8") as f:
                data = json.load(f)
            suns[data["id"]] = data
        except (OSError, ValueError, KeyError):
            continue
    if sun not in suns:
        return
    catalogue = {a["id"]: a for a in load_apps()}
    keep = {name for name, reasons in ((r[0], r[1].split(",")) for r in rows if len(r) == 2) if any(x.split(":")[0] == sun for x in reasons)}
    for part in [suns[sun]] + [m for m in suns[sun].get("moons", []) if m.get("id") in moons]:
        keep.update(part.get("packages", []) + part.get("sunshine", []))
        for ident in part.get("apps", []):
            keep.update(app_packages(catalogue.get(ident, {})))
    for ident in ids:
        keep.update(app_packages(catalogue.get(ident, {})))
    only_suns = {r[0] for r in rows if len(r) == 2 and all(x.split(":")[0] in suns for x in r[1].split(","))}
    pacman, have = installed(root)
    remove_packages(pacman, sorted((only_suns - keep) & have), "sun")


def configure_desktops(root, ids, primary_desktop=""):
    """Seed new users and SDDM from the selected desktop profiles shipped in the ISO."""
    profiles = {"desktop-plasma": "plasma", "desktop-gnome": "gnome", "desktop-xfce": "xfce", "desktop-cosmic": "cosmic", "desktop-sway": "sway", "desktop-niri": "niri"}
    desktops = {"desktop-plasma", "desktop-gnome", "desktop-xfce", "desktop-cinnamon", "desktop-mate", "desktop-lxqt", "desktop-i3", "desktop-sway", "desktop-niri", "desktop-cosmic", "desktop-hyprland"}
    selected = set(ids) & desktops
    # Seed the primary profile only. Secondary desktops keep their upstream
    # defaults so their shared files cannot replace the selected main desktop.
    primary = primary_desktop if primary_desktop in selected else (next(iter(selected)) if len(selected) == 1 else "")
    if not primary:
        return
    profile = os.path.join(VISUALS, profiles[primary]) if primary in profiles else ""
    if profile:
        layers = [os.path.join(VISUALS, PLASMA_LOOK)] if profiles[primary] in PLASMA_LOOK_FOR else []
        for layer in layers + [profile]:
            for kind, dest in (("config", "etc/skel/.config"), ("share", "etc/skel/.local/share")):
                source = os.path.join(layer, kind)
                if os.path.isdir(source):
                    target = os.path.join(root, dest)
                    os.makedirs(target, exist_ok=True)
                    shutil.copytree(source, target, dirs_exist_ok=True)
        if primary == "desktop-gnome":
            dconf = os.path.join(profile, "dconf.ini")
            if os.path.isfile(dconf):
                db = os.path.join(root, "etc/dconf/db/local.d")
                os.makedirs(db, exist_ok=True)
                shutil.copy2(dconf, os.path.join(db, "00-sunshine-gnome"))
                user_profile = os.path.join(root, "etc/dconf/profile/user")
                os.makedirs(os.path.dirname(user_profile), exist_ok=True)
                if not os.path.exists(user_profile):
                    with open(user_profile, "w") as f:
                        f.write("user-db:user\nsystem-db:local\n")
                subprocess.run(["chroot", root, "dconf", "update"], capture_output=True, check=False)
    elif primary == "desktop-hyprland":
        source = os.path.join(HYPRLAND_PAYLOAD, "etc/skel")
        target = os.path.join(root, "etc/skel")
        if os.path.isdir(source):
            os.makedirs(target, exist_ok=True)
            shutil.copytree(source, target, dirs_exist_ok=True)
    sessions = {
        "desktop-plasma": ("/usr/share/wayland-sessions/plasma.desktop", "/usr/share/xsessions/plasma.desktop"),
        "desktop-gnome": ("/usr/share/wayland-sessions/gnome.desktop", "/usr/share/wayland-sessions/gnome-wayland.desktop", "/usr/share/xsessions/gnome.desktop"),
        "desktop-xfce": ("/usr/share/xsessions/xfce.desktop",),
        "desktop-cinnamon": ("/usr/share/xsessions/cinnamon.desktop",),
        "desktop-mate": ("/usr/share/xsessions/mate.desktop",),
        "desktop-lxqt": ("/usr/share/xsessions/lxqt.desktop",),
        "desktop-i3": ("/usr/share/xsessions/i3.desktop",),
        "desktop-cosmic": ("/usr/share/wayland-sessions/cosmic.desktop",),
        "desktop-sway": ("/usr/share/wayland-sessions/sway.desktop",),
        "desktop-niri": ("/usr/share/wayland-sessions/niri.desktop",),
        "desktop-hyprland": ("/usr/share/wayland-sessions/hyprland.desktop",),
    }
    session = next((p for p in sessions.get(primary, ()) if os.path.isfile(os.path.join(root, p.lstrip("/")))), None)
    if session:
        state = os.path.join(root, "var/lib/sddm/state.conf")
        os.makedirs(os.path.dirname(state), exist_ok=True)
        with open(state, "w") as f:
            f.write("[Last]\nSession=" + session + "\n")


def is_yoga():
    """A Lenovo Yoga (the convertible line) as the firmware describes it: auto-rotate is switched on there without asking."""
    def field(name):
        try:
            with open(f"/sys/class/dmi/id/{name}") as f:
                return f.read().strip()
        except OSError:
            return ""
    return "lenovo" in field("sys_vendor").lower() and any(re.search(r"\byoga\b", field(f), re.I) for f in ("product_family", "product_version", "product_name"))


def enable_autorotate(root, ids, yoga=None):
    """Auto-rotation is opt-in (the daemon needs ~/.config/autorotate/enabled): on for a Yoga, or when the user ticked it; otherwise off."""
    if not (is_yoga() if yoga is None else yoga) and "autorotate" not in ids:
        return False
    marker = os.path.join(root, "etc/skel/.config/autorotate/enabled")
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    open(marker, "w").close()
    return True


def hand_over_secret(root, ids, live=LIVE_SECRET):
    """Moves the database password hash into the new system (only when a database app is ticked). The live copy always goes."""
    try:
        with open(live) as f:
            value = f.read(100).strip()
    except FileNotFoundError:
        return False
    os.unlink(live)
    if not DATABASE_APPS.intersection(ids) or not re.fullmatch(r"\*[0-9A-F]{40}", value):
        return False
    path = os.path.join(root, SECRET)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    os.chmod(os.path.dirname(path), 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(value + "\n")
    return True


def run():
    store = libcalamares.globalstorage
    root = store.value("rootMountPoint")
    if not root:
        return ("No target system", "rootMountPoint is not set")
    operations = None
    try:
        operations = store.value("packageOperations")
    except (AttributeError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: the app choice was not read: {e}")     # never stops the installation
    try:
        selection = read_app_selection(operations)
        if selection["platform"] == "nixos":
            # Later target-chroot jobs need the verified backend, but Nix
            # attributes must never enter Calamares' Arch package operations.
            record_backend(root, selection)
            return None
        record_selection(root, selection)
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as e:
        return ("App selection could not be verified", str(e))
    if operations is not None:
        try:
            online = bool(store.value("hasInternet"))      # sunshinenetprobe has already tested it for real
            prune_unselected_desktops(root, chosen(operations), online)
            prune_unselected_sun_payload(root, chosen(operations))
            configure_desktops(root, chosen(operations), selection.get("primary_desktop", ""))
        except (OSError, RuntimeError, TypeError) as e:
            return ("Selected desktops could not be configured", str(e))
    try:
        enable_autorotate(root, chosen(operations))           # also when the list could not be read: a Yoga still gets it
    except (OSError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: auto-rotation was not set up: {e}")     # never stops the installation
    try:
        # Even a failed record must not leave the password hash on the live system's memory file system.
        hand_over_secret(root, chosen(operations))
    except (OSError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: the database password was not handed over: {e}")
    return None
