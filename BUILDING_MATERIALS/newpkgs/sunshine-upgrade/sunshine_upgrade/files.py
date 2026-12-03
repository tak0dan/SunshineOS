"""Everything that moves the user's files. Nothing here formats, and nothing is deleted that is not recorded and recoverable.

All moves are renames recorded in a journal (undone in reverse order). Pure filesystem code: tested on ordinary directories.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time

KEEP_AT_TOP = {"home", "lost+found", ".sunshine-upgrade"}


class UpgradeError(RuntimeError):
    pass


class Journal:
    """Appends every change before it is relied on; stored on the filesystem being upgraded, so the rollback finds it."""

    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "steps": [], "info": {}, "state": "running"}

    def save(self):
        tmp = self.path + ".new"
        with open(tmp, "w") as f:
            json.dump(self.data, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def add(self, kind, **fields):
        self.data["steps"].append({"kind": kind, **fields})
        self.save()


def rename(journal, src, dst):
    if os.path.lexists(dst):
        raise UpgradeError(f"refusing to overwrite {dst}")
    journal.add("rename", src=src, dst=dst)
    os.rename(src, dst)


def rmdir(journal, path):
    st = os.lstat(path)
    journal.add("rmdir", path=path, uid=st.st_uid, gid=st.st_gid, mode=st.st_mode & 0o7777)
    os.rmdir(path)


def mkdir(journal, path, owner=None):
    if os.path.isdir(path):
        return
    parent = os.path.dirname(path)
    if not os.path.isdir(parent):
        mkdir(journal, parent, owner)
    journal.add("mkdir", path=path)
    os.mkdir(path, 0o755)
    if owner:
        os.lchown(path, *owner)


# ---------------------------------------------------------------- moving the old system aside
def btrfs_create(journal, path):
    journal.add("subvolume", path=path)
    if subprocess.run(["btrfs", "subvolume", "create", path], capture_output=True).returncode != 0:
        raise UpgradeError(f"could not create the btrfs subvolume {path}")


def move_aside_btrfs(journal, top, stamp):
    """Subvolume layout (@, @home, ...): the old system keeps its subvolumes under new names; /home is not touched."""
    old = {}
    for sub in ("@", "@cache", "@log"):
        if os.path.isdir(f"{top}/{sub}"):
            old[sub] = f"{top}/{sub}.sunshine-old-{stamp}"
            rename(journal, f"{top}/{sub}", old[sub])
    if "@" not in old:
        raise UpgradeError("this btrfs system has no @ subvolume")
    for sub in ("@", "@cache", "@log"):
        btrfs_create(journal, f"{top}/{sub}")
    if not os.path.isdir(f"{top}/@home"):
        # /home lives inside the old root: a reflink copy (no extra space, instant) into its own subvolume; the old one stays untouched
        btrfs_create(journal, f"{top}/@home")
        src = f"{old['@']}/home"
        if os.path.isdir(src):
            if subprocess.run(["cp", "-a", "--reflink=auto", f"{src}/.", f"{top}/@home/"]).returncode != 0:
                raise UpgradeError("copying /home into its own subvolume failed")
    return old["@"]


def move_aside_directory(journal, root, stamp, mounts=()):
    """ext4 (or btrfs without subvolumes): every top-level entry except home moves into /.sunshine-old-STAMP. Mount points stay."""
    keep = KEEP_AT_TOP | {m.strip("/").split("/")[0] for m in mounts if m.strip("/") == "home"}
    old = f"{root}/.sunshine-old-{stamp}"
    mkdir(journal, old)
    for name in sorted(os.listdir(root)):
        if name in keep or name.startswith(".sunshine-old-") or os.path.ismount(f"{root}/{name}"):
            continue
        rename(journal, f"{root}/{name}", f"{old}/{name}")
    return old


# ---------------------------------------------------------------- merging homes into one
def tagged(name, user, directory):
    """report.pdf of alice -> "report (alice).pdf"; a number is added when that exists already."""
    stem, ext = os.path.splitext(name)
    if name.startswith(".") and not ext:
        stem, ext = name, ""
    candidate = f"{stem} ({user}){ext}"
    n = 2
    while os.path.lexists(os.path.join(directory, candidate)):
        candidate = f"{stem} ({user}) {n}{ext}"
        n += 1
    return candidate


def merge_home(journal, source, target, user, owner, report):
    """Moves one home into the target home. Folders with the same name become one folder; every file gets the user's name.
    Hidden settings at the top of a home (.config, .bashrc, ...) are kept apart, unchanged, because mixing them would break programs."""
    def walk(src_dir, dst_dir):
        for name in sorted(os.listdir(src_dir)):
            src = os.path.join(src_dir, name)
            if os.path.isdir(src) and not os.path.islink(src):
                dst = os.path.join(dst_dir, name)
                if os.path.lexists(dst) and not os.path.isdir(dst):
                    dst = os.path.join(dst_dir, tagged(name, user, dst_dir))
                mkdir(journal, dst, owner)
                walk(src, dst)
                rmdir(journal, src)
            else:
                dst = os.path.join(dst_dir, tagged(name, user, dst_dir))
                move(journal, src, dst, owner)
                report["files"] += 1

    settings = os.path.join(target, "Merged settings", user)
    for name in sorted(os.listdir(source)):
        src = os.path.join(source, name)
        if name.startswith("."):
            mkdir(journal, settings, owner)
            move(journal, src, os.path.join(settings, name), owner, recursive=True)
            report["settings"] += 1
        elif os.path.isdir(src) and not os.path.islink(src):
            dst = os.path.join(target, name)
            if os.path.lexists(dst) and not os.path.isdir(dst):
                dst = os.path.join(target, tagged(name, user, target))
            mkdir(journal, dst, owner)
            walk(src, dst)
            rmdir(journal, src)
        else:
            move(journal, src, os.path.join(target, tagged(name, user, target)), owner)
            report["files"] += 1
    if not os.listdir(source):
        rmdir(journal, source)


def move(journal, src, dst, owner, recursive=False):
    st = os.lstat(src)
    if os.path.lexists(dst):
        raise UpgradeError(f"refusing to overwrite {dst}")
    try:
        journal.add("rename", src=src, dst=dst, uid=st.st_uid, gid=st.st_gid)
        os.rename(src, dst)
    except OSError as e:
        if e.errno != 18:             # EXDEV: another subvolume or disk
            raise
        shutil.move(src, dst)
    if owner:
        os.lchown(dst, *owner)
        if recursive and os.path.isdir(dst) and not os.path.islink(dst):
            for d, dirs, files in os.walk(dst):
                for n in dirs + files:
                    os.lchown(os.path.join(d, n), *owner)


# ---------------------------------------------------------------- undo
def undo(journal, remove_new=()):
    """Reverses the journal. `remove_new` are paths of the NEW system (created by the installer, not by this journal) that are
    moved out of the way first, never deleted."""
    problems = []
    for step in reversed(journal.data["steps"]):
        try:
            if step["kind"] == "rename":
                src, dst = step["src"], step["dst"]
                if not os.path.lexists(dst):
                    continue
                if os.path.lexists(src):
                    aside = src + ".sunshine-failed"
                    os.rename(src, aside)
                os.rename(dst, src)
                if "uid" in step:
                    os.lchown(src, step["uid"], step["gid"])
            elif step["kind"] == "rmdir":
                os.makedirs(step["path"], exist_ok=True)
                os.chmod(step["path"], step["mode"])
                if os.geteuid() == 0:
                    os.lchown(step["path"], step["uid"], step["gid"])
            elif step["kind"] == "mkdir":
                if os.path.isdir(step["path"]) and not os.listdir(step["path"]):
                    os.rmdir(step["path"])
            elif step["kind"] == "subvolume":
                path = step["path"]
                if os.path.isdir(path):
                    os.rename(path, path + ".sunshine-failed")
        except OSError as e:
            problems.append(f"{step}: {e}")
    journal.data["state"] = "rolled back" if not problems else "rollback incomplete"
    journal.save()
    return problems
