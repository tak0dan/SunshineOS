"""Shared helpers: shell stubs on PATH and a fake root for the updater's helper commands."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "overlay/system/usr/local/bin"


def put(path, text, mode=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode:
        path.chmod(mode)
    return path


def stub(tmp, name, body):
    put(Path(tmp, "bin", name), "#!/bin/sh\n" + body + "\n", 0o755)


def run(tmp, argv, env=None, **kw):
    for tool in ("sudo", "pkexec", "su"):    # a test must never reach the real ones: failed logins lock the account
        stub(tmp, tool, f"echo 'test stub: {tool} is not available' >&2; exit 126")
    base = {"PATH": f"{tmp}/bin:/usr/bin:/bin", "SUNSHINE_ROOT": str(tmp), "LANG": "C",
            "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([str(a) for a in argv], capture_output=True, text=True, timeout=60,
                          env={**base, **(env or {})}, **kw)
