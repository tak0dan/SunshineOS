#!/usr/bin/env python3
"""Clear Calamares' temporary Arch root while keeping mounted installer interfaces."""
import pathlib
import re
import sys


def _unescape_mount_path(value):
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), value)


def mountpoints_under(root, mountinfo=None):
    root = pathlib.Path(root)
    if mountinfo is None:
        mountinfo = pathlib.Path("/proc/self/mountinfo").read_text(encoding="utf-8")
    mounts = {root}
    for line in mountinfo.splitlines():
        fields = line.split(" - ", 1)[0].split()
        if len(fields) < 5:
            continue
        mount = pathlib.Path(_unescape_mount_path(fields[4]))
        if mount == root or root in mount.parents:
            mounts.add(mount)
    return mounts


def clear_target(root, mounts, protected):
    """Remove all files in an installed target, never traversing protected live mounts or symlinks."""
    root = pathlib.Path(root)
    if root == pathlib.Path("/") or root.is_symlink() or not root.is_dir() or root not in mounts:
        raise ValueError(f"refusing to clear an unmounted or unsafe Eirwen target: {root}")
    mounts = {pathlib.Path(path) for path in mounts}
    protected = {pathlib.Path(path) for path in protected}

    def clear(directory):
        for child in directory.iterdir():
            if child in protected:
                continue
            if child.is_dir() and not child.is_symlink():
                clear(child)
                if child not in mounts:
                    try:
                        child.rmdir()
                    except OSError:
                        pass  # An intentionally retained mountpoint may be below this directory.
            else:
                child.unlink()

    clear(root)


def main(argv):
    if len(argv) != 2 or argv[1] != "--clear":
        raise SystemExit("usage: eirwen_target.py TARGET_ROOT --clear")
    root = pathlib.Path(argv[0]).absolute()
    mounts = mountpoints_under(root)
    protected = {root / name for name in ("dev", "proc", "sys", "run")} & mounts
    clear_target(root, mounts, protected)


if __name__ == "__main__":
    main(sys.argv[1:])
