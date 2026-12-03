#!/usr/bin/env python3
"""Calamares job: write the apps ticked on the "Choose your apps" page into the new system.

Without a network the packages module skips every chosen app. This record lets `sunshine-apps first-update` install exactly what
was ticked, and keeps unticked apps (also the ones offered at the first update by default) off the system.
"""
import json
import os
import re

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

PREFIX = "sunshine-app-"
YAML = "/usr/share/sunshine/netinstall.yaml"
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
    try:
        # Even a failed record must not leave the password hash on the live system's memory file system.
        hand_over_secret(root, chosen(operations))
    except (OSError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: the database password was not handed over: {e}")
    return None
