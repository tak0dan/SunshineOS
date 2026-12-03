"""Read-only: find installed Sunshine OS systems and describe what is on one."""
from __future__ import annotations

import glob
import os
import re

SUNSHINE_IDS = {"sunshineos", "sunshine"}


def read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def os_release(root):
    out = {}
    for line in (read(f"{root}/etc/os-release") or read(f"{root}/usr/lib/os-release")).splitlines():
        k, _, v = line.partition("=")
        out[k] = v.strip().strip('"')
    return out


def is_sunshine(root):
    release = os_release(root)
    return release.get("ID", "").lower() in SUNSHINE_IDS or "Sunshine OS" in release.get("NAME", "")


def users(root):
    """People (uid 1000..59999) with a login shell, with password hash and extra groups."""
    shadow = {line.split(":")[0]: line.split(":")[1] for line in read(f"{root}/etc/shadow").splitlines() if line.count(":") >= 2}
    groups, names_by_gid = [], {}
    for line in read(f"{root}/etc/group").splitlines():
        parts = line.split(":")
        if len(parts) == 4:
            groups.append((parts[0], int(parts[2]), [m for m in parts[3].split(",") if m]))
            names_by_gid[int(parts[2])] = parts[0]
    out = []
    for line in read(f"{root}/etc/passwd").splitlines():
        p = line.split(":")
        if len(p) != 7 or not p[2].isdigit():
            continue
        uid, gid, home, shell = int(p[2]), int(p[3]), p[5], p[6]
        if not 1000 <= uid < 60000 or shell.endswith(("nologin", "false")):
            continue
        out.append({"name": p[0], "uid": uid, "gid": gid, "gecos": p[4], "home": home, "shell": shell, "hash": shadow.get(p[0], "!"),
                    "group": names_by_gid.get(gid, p[0]), "groups": sorted(g for g, _, members in groups if p[0] in members)})
    return out


def packages(root):
    """{name: explicit?} from the installed system's package database."""
    out = {}
    for desc in glob.glob(f"{root}/var/lib/pacman/local/*/desc"):
        fields, key = {}, None
        for line in read(desc).splitlines():
            if line.startswith("%") and line.endswith("%"):
                key = line.strip("%")
            elif line and key:
                fields.setdefault(key, []).append(line)
        name = (fields.get("NAME") or [""])[0]
        if name:
            out[name] = (fields.get("REASON") or ["0"])[0] != "1"
    return out


def package_candidates(old_root, new_image_packages, repo_names=None):
    """Packages the user installed (explicitly) that the new system does not already bring."""
    out = []
    for name, explicit in sorted(packages(old_root).items()):
        if explicit and name not in new_image_packages:
            origin = "repository" if repo_names and name in repo_names else ("AUR or other" if repo_names else "unknown")
            out.append({"name": name, "origin": origin})
    return out


def fstab(root):
    rows = []
    for line in read(f"{root}/etc/fstab").splitlines():
        f = line.split()
        if len(f) >= 4 and not f[0].startswith("#"):
            rows.append({"source": f[0], "target": f[1], "type": f[2], "options": f[3], "line": line})
    return rows


def extra_mounts(rows):
    """fstab lines for the user's own drives: not the system's own mounts."""
    system = ("/", "/home", "/boot", "/boot/efi", "/efi", "/var", "/var/log", "/var/cache", "/var/tmp", "/tmp", "/root", "/srv", "none", "swap", "/.snapshots")
    return [r for r in rows if r["target"] not in system and r["type"] not in ("swap", "tmpfs") and r["target"].startswith("/")]


def identity(root):
    """Settings that should survive: host name, time zone, language and keyboard."""
    out = {"hostname": read(f"{root}/etc/hostname").strip()}
    try:
        link = os.readlink(f"{root}/etc/localtime")
        out["timezone"] = link.split("zoneinfo/", 1)[1] if "zoneinfo/" in link else ""
    except OSError:
        out["timezone"] = ""
    for line in read(f"{root}/etc/locale.conf").splitlines():
        if line.startswith("LANG="):
            out["locale"] = line[5:].strip()
    for line in read(f"{root}/etc/vconsole.conf").splitlines():
        if line.startswith("KEYMAP="):
            out["keymap"] = line[7:].strip()
    return out


def flavor(root):
    """The star the old system is (sol, sirius, ...). The Sirius edition image predates the flavor file: its edition file says it."""
    for rel in ("var/lib/sunshine/flavor", "etc/sunshine/edition"):
        words = read(f"{root}/{rel}").split()
        if words and re.fullmatch(r"[a-z0-9-]{1,40}", words[0].lower()):
            return words[0].lower()
    return "sol"


def describe(root):
    return {"release": os_release(root).get("PRETTY_NAME", "Sunshine OS"), "users": users(root), "fstab": fstab(root),
            "identity": identity(root), "package_count": len(packages(root)),
            "flavor": flavor(root)}
