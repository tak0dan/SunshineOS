#!/usr/bin/env python3
"""Calamares job: write the apps ticked on the "Choose your apps" page into the new system.

Without a network the packages module skips every chosen app. This record lets `sunshine-apps first-update` install exactly what
was ticked, and keeps unticked apps (also the ones offered at the first update by default) off the system.
"""
import json
import os
import re
import shutil
import subprocess
import tomllib

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

YAML = "/usr/share/sunshine/netinstall.yaml"
CATALOGUE = "/usr/share/sunshine/catalogue.toml"
VISUALS = "/usr/share/sunshine/visuals/profiles"
PLASMA_LOOK = "plasma-look"
PLASMA_LOOK_FOR = {"gnome", "xfce", "cosmic"}
RECORD = "var/lib/sunshine/installer-apps.json"
# Written by the "Database password" page: only a password hash, root-only, on the live system's memory file system
LIVE_SECRET = "/run/sunshine-installer/db-auth"
SECRET = "var/lib/sunshine/secrets/mariadb-user"
DATABASE_APPS = {"mysql-workbench"}


def pretty_name():
    return "Noting your apps"


def app_packages(app):
    """Every package an app brings under its upstream name: official, Sunshine repository and AUR."""
    return [*app.get("pacman", []), *app.get("sunshine", []), *app.get("aur", [])]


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


def prune_unselected_desktops(root, ids):
    """The ISO contains all four supported desktop stacks; remove unselected stacks from the installed target, offline too."""
    keep_ids = {"desktop-gnome", "desktop-xfce", "desktop-cosmic", "desktop-sway", "desktop-niri"}
    if not os.path.isfile(CATALOGUE):
        return
    with open(CATALOGUE, "rb") as f:
        apps = tomllib.load(f)["app"]
    bundles = {a["id"]: a.get("pacman", []) for a in apps if a.get("id") in keep_ids}
    if not bundles:
        return
    selected = set(ids) & keep_ids
    keep = {p for ident in selected for p in bundles.get(ident, [])}
    remove = sorted({p for pkgs in bundles.values() for p in pkgs} - keep)
    if not remove:
        return
    pacman = ["pacman", "--root", root, "--dbpath", os.path.join(root, "var/lib/pacman"), "--config", os.path.join(root, "etc/pacman.conf")]
    # The catalogue names more than the ISO carries, and pacman rejects a whole removal for one package that is not installed.
    have = subprocess.run([*pacman, "-Qq"], capture_output=True, text=True)
    remove = [p for p in remove if p in set(have.stdout.split())]
    if not remove:
        return
    # --unneeded leaves whatever the rest of the system still depends on
    if subprocess.run([*pacman, "-Rnsu", "--noconfirm", *remove], capture_output=True, text=True).returncode == 0:
        return
    # fallback: one at a time. Pruning only saves space, so nothing here may fail the installation.
    kept = [p for p in remove if subprocess.run([*pacman, "-Rnsu", "--noconfirm", p], capture_output=True, text=True).returncode != 0]
    if kept:
        libcalamares.utils.warning("sunshineapps: kept desktop packages that could not be removed: " + " ".join(kept))


def configure_desktops(root, ids):
    """Seed new users and SDDM from the selected desktop profiles shipped in the ISO."""
    names = {"desktop-gnome": "gnome", "desktop-xfce": "xfce", "desktop-cosmic": "cosmic", "desktop-sway": "sway", "desktop-niri": "niri"}
    selected = [ident for ident in ids if ident in names]
    for ident in selected:
        profile = os.path.join(VISUALS, names[ident])
        # GNOME, Xfce and COSMIC share one Plasma-like base look (colours, GTK/Qt theme, icons); their own profile goes on top of it
        layers = [os.path.join(VISUALS, PLASMA_LOOK)] if names[ident] in PLASMA_LOOK_FOR else []
        for layer in layers + [profile]:
            for kind, dest in (("config", "etc/skel/.config"), ("share", "etc/skel/.local/share")):
                source = os.path.join(layer, kind)
                if os.path.isdir(source):
                    target = os.path.join(root, dest)
                    os.makedirs(target, exist_ok=True)
                    shutil.copytree(source, target, dirs_exist_ok=True)
        if ident == "desktop-gnome":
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
    if len(selected) != 1:
        return
    sessions = {
        "desktop-gnome": ("/usr/share/wayland-sessions/gnome.desktop", "/usr/share/wayland-sessions/gnome-wayland.desktop", "/usr/share/xsessions/gnome.desktop"),
        "desktop-xfce": ("/usr/share/xsessions/xfce.desktop",),
        "desktop-cosmic": ("/usr/share/wayland-sessions/cosmic.desktop",),
        "desktop-sway": ("/usr/share/wayland-sessions/sway.desktop",),
        "desktop-niri": ("/usr/share/wayland-sessions/niri.desktop",),
    }
    session = next((p for p in sessions[selected[0]] if os.path.isfile(os.path.join(root, p.lstrip("/")))), None)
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
    # No list on the live system means the page could not offer anything: keep the catalogue's own defaults then.
    if not os.path.isfile(YAML) or not os.path.getsize(YAML):
        return None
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
        record(root, operations)
    except (OSError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: the app choice was not saved: {e}")     # never stops the installation
    if operations is not None:
        try:
            prune_unselected_desktops(root, chosen(operations))
            configure_desktops(root, chosen(operations))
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
