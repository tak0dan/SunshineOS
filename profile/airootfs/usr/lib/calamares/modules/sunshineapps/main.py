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


def run():
    # No list on the live system means the page could not offer anything: keep the catalogue's own defaults then.
    if not os.path.isfile(YAML) or not os.path.getsize(YAML):
        return None
    store = libcalamares.globalstorage
    root = store.value("rootMountPoint")
    if not root:
        return ("No target system", "rootMountPoint is not set")
    try:
        record(root, store.value("packageOperations"))
    except (OSError, AttributeError, TypeError) as e:
        libcalamares.utils.warning(f"sunshineapps: the app choice was not saved: {e}")     # never stops the installation
    return None
