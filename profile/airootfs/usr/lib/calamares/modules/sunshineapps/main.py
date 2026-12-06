#!/usr/bin/env python3
"""Calamares job: write the apps ticked on the "Choose your apps" page into the new system.

Without a network the packages module skips every chosen app. This record lets `sunshine-apps first-update` install exactly what
was ticked, and keeps unticked apps (also the ones offered at the first update by default) off the system.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import tomllib

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

PREFIX = "sunshine-app-"
YAML = "/usr/share/sunshine/netinstall.yaml"
CATALOGUE = "/usr/share/sunshine/catalogue.toml"
VISUALS = "/usr/share/sunshine/visuals/profiles"
RECORD = "var/lib/sunshine/installer-apps.json"
# Written by the "Database password" page: only a password hash, root-only, on the live system's memory file system
LIVE_SECRET = "/run/sunshine-installer/db-auth"
SECRET = "var/lib/sunshine/secrets/mariadb-user"
DATABASE_APPS = {"mysql-workbench"}


def pretty_name():
    return "Noting your apps"


def chosen(operations):
    """App ids in Calamares' packageOperations: entries are plain names or {"package": name, ...} / {"name": name, ...}."""
    ids = []
    for op in operations or []:
        for key in ("install", "try_install"):
            for item in op.get(key) or []:
                name = item if isinstance(item, str) else (item.get("package") or item.get("name") or "")
                ident = name[len(PREFIX):] if name.startswith(PREFIX) else ""
                if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", ident) and ident not in ids:
                    ids.append(ident)
    return ids


def record(root, operations):
    path = os.path.join(root, RECORD)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump({"selected": chosen(operations)}, f)
        f.write("\n")
    return path


def prune_unselected_desktops(root, ids):
    """Best-effort removal of unselected ISO desktop packages, without blocking installation."""
    keep_ids = {"desktop-gnome", "desktop-xfce", "desktop-cosmic", "desktop-sway"}
    if not os.path.isfile(CATALOGUE):
        return []
    with open(CATALOGUE, "rb") as f:
        apps = tomllib.load(f)["app"]
    bundles = {a["id"]: a.get("pacman", []) for a in apps if a.get("id") in keep_ids}
    if not bundles:
        return []
    selected = set(ids) & keep_ids
    keep = {p for ident in selected for p in bundles.get(ident, [])}
    remove = sorted({p for pkgs in bundles.values() for p in pkgs} - keep)
    if not remove:
        return []

    base = ["pacman", "--root", root, "--dbpath", os.path.join(root, "var/lib/pacman"),
            "--config", os.path.join(root, "etc/pacman.conf"), "-Rns", "--noconfirm"]
    pending = set(remove)

    def record_attempt(cmd, done):
        message = (f"sunshineapps: command: {shlex.join(cmd)}\n"
                   f"exit status: {done.returncode}\n"
                   f"stdout:\n{done.stdout or ''}\n"
                   f"stderr:\n{done.stderr or ''}\n")
        try:
            log = os.path.join(root, "var/log/sunshine-installer.log")
            os.makedirs(os.path.dirname(log), exist_ok=True)
            with open(log, "a", encoding="utf-8") as stream:
                stream.write(message)
        except OSError as error:
            if libcalamares is not None:
                libcalamares.utils.warning(f"sunshineapps: could not persist package-removal diagnostics: {error}")
        if done.returncode and libcalamares is not None:
            libcalamares.utils.warning(
                f"sunshineapps: package-removal transaction failed (status {done.returncode}); see /var/log/sunshine-installer.log")

    batch = [*base, *remove]
    done = subprocess.run(batch, capture_output=True, text=True)
    if done.returncode == 0:
        return []
    record_attempt(batch, done)

    # A bulk removal can be rejected because one package is still required by a
    # retained package. Retry one package at a time so independently removable
    # stacks are still pruned and pacman validates every resulting transaction.
    while pending:
        progress = False
        for package in sorted(pending):
            cmd = [*base, package]
            result = subprocess.run(cmd, capture_output=True, text=True)
            record_attempt(cmd, result)
            if result.returncode == 0:
                pending.remove(package)
                progress = True
        if not progress:
            break
    blocked = sorted(pending)
    if blocked and libcalamares is not None:
        libcalamares.utils.warning(
            "sunshineapps: keeping unselected desktop packages required by installed packages: " + ", ".join(blocked))
    return blocked


def configure_desktops(root, ids):
    """Seed selected desktop profiles into the skeleton and new target users."""
    names = {"desktop-gnome": "gnome", "desktop-xfce": "xfce", "desktop-cosmic": "cosmic", "desktop-sway": "sway"}
    selected = [ident for ident in ids if ident in names]

    def target_users():
        passwd = os.path.join(root, "etc/passwd")
        try:
            with open(passwd, encoding="utf-8") as source:
                lines = source.readlines()
        except FileNotFoundError:
            return []
        users = []
        for line in lines:
            fields = line.rstrip("\n").split(":")
            if len(fields) != 7:
                continue
            _, _, uid, gid, _, home, _ = fields
            if not uid.isdigit() or int(uid) < 1000 or not (home.startswith("/home/") or home.startswith("/var/home/")):
                continue
            if ".." in home.split("/"):
                continue
            users.append((os.path.join(root, home.lstrip("/")), int(uid), int(gid)))
        return users

    def chown_tree(path, uid, gid):
        for directory, dirs, files in os.walk(path, followlinks=False):
            os.lchown(directory, uid, gid)
            for name in dirs + files:
                os.lchown(os.path.join(directory, name), uid, gid)

    for ident in selected:
        profile = os.path.join(VISUALS, names[ident])
        config = os.path.join(profile, "config")
        if os.path.isdir(config):
            target = os.path.join(root, "etc/skel/.config")
            os.makedirs(target, exist_ok=True)
            shutil.copytree(config, target, dirs_exist_ok=True, symlinks=True)
            for home, uid, gid in target_users():
                user_config = os.path.join(home, ".config")
                os.makedirs(user_config, exist_ok=True)
                shutil.copytree(config, user_config, dirs_exist_ok=True, symlinks=True)
                chown_tree(user_config, uid, gid)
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
    }
    session = next((p for p in sessions[selected[0]] if os.path.isfile(os.path.join(root, p.lstrip("/")))), None)
    if session:
        state = os.path.join(root, "var/lib/sddm/state.conf")
        os.makedirs(os.path.dirname(state), exist_ok=True)
        with open(state, "w") as f:
            f.write("[Last]\nSession=" + session + "\n")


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
        # Even a failed record must not leave the password hash on the live system's memory file system.
        hand_over_secret(root, chosen(operations))
    except (OSError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: the database password was not handed over: {e}")
    return None
