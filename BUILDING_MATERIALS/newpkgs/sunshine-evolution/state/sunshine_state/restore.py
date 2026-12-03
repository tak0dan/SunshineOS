"""Restore point: the file-system snapshot (through sunshine-snapshot), plus a copy of /boot and the EFI partition.

Snapshots usually do not contain the ESP (and often not /boot), so a rolled back system could be left with the new boot files. They are
copied here, checked after writing, and copied back only after the packages are back.
"""
from __future__ import annotations

import os
import stat
import tarfile

from .util import StateError, fsync_dir, makedirs, read_json, run, sha256_bytes, sha256_file, write_atomic, write_json

BOOT_DIRS = ("/boot", "/efi")           # /boot/efi is inside /boot and is walked with it


def boot_files(root: str) -> list[str]:
    out = []
    for top in BOOT_DIRS:
        base = os.path.join(root, top.lstrip("/"))
        if os.path.islink(base):
            continue
        for d, dirs, files in os.walk(base):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(d, name)
                if stat.S_ISREG(os.lstat(full).st_mode):
                    out.append(os.path.relpath(full, root))
    return out


def boot_size(root: str) -> int:
    return sum(os.path.getsize(os.path.join(root, p)) for p in boot_files(root))


def create_boot_copy(root: str, where: str) -> dict:
    makedirs(where, 0o700)
    files = {rel: sha256_file(os.path.join(root, rel)) for rel in boot_files(root)}
    archive = os.path.join(where, "boot.tar")
    with open(archive + ".new", "wb") as f:
        with tarfile.open(fileobj=f, mode="w") as tar:
            for rel in files:
                tar.add(os.path.join(root, rel), arcname=rel, recursive=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(archive + ".new", archive)
    fsync_dir(where)
    verify_boot_copy(where, files)
    write_json(os.path.join(where, "boot.json"), {"files": files})
    return {"count": len(files)}


def verify_boot_copy(where: str, files: dict) -> None:
    try:
        with tarfile.open(os.path.join(where, "boot.tar")) as tar:
            for rel, digest in files.items():
                member = tar.extractfile(rel)
                if member is None or sha256_bytes(member.read()) != digest:
                    raise StateError(f"the boot copy does not match the original: {rel}")
    except (OSError, KeyError, tarfile.TarError) as e:
        raise StateError(f"the copy of the boot files is unreadable: {e}") from None


def restore_boot_copy(root: str, where: str) -> list[str]:
    """Puts changed or missing boot files back. Files that appeared since are left (another system may share the ESP) and returned."""
    meta = read_json(os.path.join(where, "boot.json"))
    if meta is None:
        raise StateError("there is no copy of the boot files for this transaction")
    verify_boot_copy(where, meta["files"])           # the whole copy is proven good before the first file is written
    with tarfile.open(os.path.join(where, "boot.tar")) as tar:
        for rel, digest in meta["files"].items():
            if rel.startswith("/") or ".." in rel.split("/"):
                raise StateError("unsafe path in the boot copy")
            dest = os.path.join(root, rel)
            if os.path.isfile(dest) and sha256_file(dest) == digest:
                continue
            info = tar.getmember(rel)
            write_atomic(dest, tar.extractfile(info).read(), info.mode & 0o777)
            if sha256_file(dest) != digest:
                raise StateError(f"/{rel} could not be restored correctly")
    return sorted(set(boot_files(root)) - set(meta["files"]))


class Snapshots:
    """The file-system restore point of the configured backend (sunshine-snapshot, shrimp/t5-snapshot or newer)."""

    def __init__(self, root: str = "/"):
        self.root = root

    def available(self) -> bool:
        return self.root == "/" and run(["sunshine-snapshot", "check"], timeout=120).returncode == 0

    def create(self, label: str) -> bool:
        return run(["sunshine-snapshot", "create", label], timeout=3600).returncode == 0
