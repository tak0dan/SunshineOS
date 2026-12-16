"""Atomic file and link changes that can be rolled back."""
import contextlib
import fcntl
import os
import pathlib
import signal
import tempfile
import time

PREFIX = ".sunshine-crypto."  # temporaries; anything left with it is from a killed run
BEGIN = "# >>> sunshine-crypto >>>"
END = "# <<< sunshine-crypto <<<"


def _replace(path, temporary):
    os.replace(temporary, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def write(path, data, mode=None):
    """Atomic replace; an existing file keeps its mode, owner and attributes."""
    old = path.stat() if path.exists() else None
    if mode is None:
        mode = old.st_mode & 0o7777 if old else 0o644
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=PREFIX, dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            if old:
                if os.geteuid() == 0:
                    os.fchown(stream.fileno(), old.st_uid, old.st_gid)
                with contextlib.suppress(OSError):  # file systems without extended attributes
                    for name in os.listxattr(path):
                        os.setxattr(stream.fileno(), name, os.getxattr(path, name))
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        _replace(path, temporary)
    finally:
        pathlib.Path(temporary).unlink(missing_ok=True)


def link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f"{PREFIX}{os.getpid()}"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    try:
        _replace(path, temporary)
    finally:
        temporary.unlink(missing_ok=True)


def sweep(directories):
    for directory in directories:
        for stale in directory.glob(PREFIX + "*"):
            stale.unlink()


def without_block(data):
    """File content with our marked block cut out; every other byte unchanged."""
    begins, ends = data.count(BEGIN.encode()), data.count(END.encode())
    if not begins:
        return data
    start, end = data.find(BEGIN.encode()), data.find(END.encode())
    if (begins, ends) != (1, 1) or end < start:
        raise ValueError("damaged sunshine-crypto marker lines; remove that block by hand")
    newline = data.find(b"\n", end)  # whatever the line ending became
    return data[:start] + (data[newline + 1:] if newline >= 0 else b"")


def set_block(path, text):
    """Append or replace our block, or remove it when text is None."""
    path = path.resolve()  # edit what a symlink points to, not the link
    if not path.exists() and text is None:
        return
    old = path.read_bytes() if path.exists() else b""
    try:
        new = without_block(old)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from None
    if text is not None:
        if new and not new.endswith(b"\n"):
            new += b"\n"
        new += f"{BEGIN}\n{text.rstrip()}\n{END}\n".encode()
    if new != old:
        write(path, new)


def _remember(path):
    if path.is_symlink():
        return "link", os.readlink(path)
    if path.is_file():
        return "file", path.read_bytes(), path.stat().st_mode & 0o7777
    return ("absent",) if not path.exists() else ("other",)


def _put_back(path, state):
    if state == _remember(path):
        return
    if state[0] == "link":
        link(path, state[1])
    elif state[0] == "file":
        if path.is_symlink():
            path.unlink()
        write(path, state[1], state[2])
    elif state[0] == "absent":
        path.unlink(missing_ok=True)


@contextlib.contextmanager
def restoring(paths):
    """Put every path back if the block fails for any reason, signals included."""
    before = [(path, _remember(path)) for path in paths]
    try:
        yield
    except BaseException:
        handlers = {s: signal.signal(s, signal.SIG_IGN) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        failures = []
        try:
            for path, state in before:  # one failure must not leave the others changed
                try:
                    _put_back(path, state)
                except OSError as error:
                    failures.append(f"{path}: {error}")
        finally:
            for number, handler in handlers.items():
                signal.signal(number, handler)
        if failures:
            raise OSError("could not restore " + "; ".join(failures))
        raise


@contextlib.contextmanager
def locked(path, timeout=120):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Private: whoever can open the file can hold the lock.
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o600)) as stream:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise OSError(f"another change holds {path}") from None
                time.sleep(0.1)
        yield
