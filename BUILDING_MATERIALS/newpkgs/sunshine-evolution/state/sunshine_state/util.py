"""Durable file operations and path safety. Every write that matters goes through write_atomic()."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import tempfile


class StateError(RuntimeError):
    """Something that must stop the run; the message is shown to the person."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fsync_dir(path: str) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    except OSError:
        pass                      # some file systems (vfat on old kernels) refuse; the file itself is already synced
    finally:
        os.close(fd)


def makedirs(path: str, mode: int = 0o755) -> None:
    """Like os.makedirs, but every new directory entry is durable."""
    if os.path.isdir(path):
        return
    parent = os.path.dirname(path)
    if parent and parent != path:
        makedirs(parent, mode)
    try:
        os.mkdir(path, mode)
        os.chmod(path, mode)      # not left to the umask
    except FileExistsError:
        return
    fsync_dir(parent or ".")


def write_atomic(path: str, data: bytes, mode: int = 0o644, owner: tuple[int, int] | None = None) -> None:
    parent = os.path.dirname(path) or "."
    makedirs(parent)
    fd, tmp = tempfile.mkstemp(prefix=".sunshine-", dir=parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fchmod(f.fileno(), mode)
                if owner and os.geteuid() == 0:
                    os.fchown(f.fileno(), *owner)
            except PermissionError:
                pass              # vfat has no owners or modes
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)
    fsync_dir(parent)


def remove(path: str) -> None:
    if os.path.lexists(path):
        os.unlink(path)
        fsync_dir(os.path.dirname(path) or ".")


def write_json(path: str, obj, mode: int = 0o600) -> None:
    write_atomic(path, (json.dumps(obj, indent=1, sort_keys=True) + "\n").encode(), mode)


def read_json(path: str, default=None):
    """A missing file gives `default`. A damaged file is an error: guessing an empty ledger would forget who owns what."""
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode())
    except FileNotFoundError:
        return default
    except (ValueError, UnicodeDecodeError) as e:
        raise StateError(f"{path} is damaged ({e}); not guessing its content") from None


def read_bytes(path: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def snapshot_file(path: str) -> dict:
    """What is at `path` now. Only regular files and absence are managed; anything else is refused by the caller."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return {"kind": "absent"}
    if stat.S_ISREG(st.st_mode):
        return {"kind": "file", "sha256": sha256_file(path), "mode": stat.S_IMODE(st.st_mode), "uid": st.st_uid, "gid": st.st_gid}
    return {"kind": "link" if stat.S_ISLNK(st.st_mode) else "other"}


def safe_target(root: str, path: str) -> str:
    """Absolute system path from a manifest -> path under root. Refuses traversal and symlinked parent directories."""
    if not isinstance(path, str) or not path.startswith("/") or "\0" in path or "\n" in path:
        raise StateError(f"unsafe path in the release: {path!r}")
    if os.path.normpath(path) != path or path == "/":
        raise StateError(f"path is not in normal form: {path!r}")
    base = os.path.realpath(root or "/")
    full = os.path.join(base, path.lstrip("/"))
    parent = os.path.dirname(full)
    while not os.path.exists(parent):
        parent = os.path.dirname(parent)
    if os.path.realpath(parent) != parent:
        raise StateError(f"a symbolic link leads away from {path}: not writing through it")
    return full


def run(cmd: list[str], timeout: float | None = None, **kw) -> subprocess.CompletedProcess:
    env = dict(os.environ, LC_ALL="C")
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, **kw)
    except FileNotFoundError:
        return subprocess.CompletedProcess(cmd, 127, "", f"{cmd[0]}: not found")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", f"{cmd[0]}: timed out")


def crash_point(name: str) -> None:
    """Fault injection for tests: dies like a power cut (no cleanup, no flush). Needs BOTH variables, so a stray one does nothing."""
    if os.environ.get("SUNSHINE_STATE_TESTING") == "1" and os.environ.get("SUNSHINE_STATE_CRASH") == name:
        os._exit(137)
