"""One differential harness for the ports of the Sunshine tools: the shell original is the oracle, the Rust and Blood ports are compared with it.
Used by test_rust_tools.py (Ferruginea); Sangvinius' Blood tests can move here from blood_diff.twin.

    twin(tool, setup, args, env, impls=("shell", "rust", "blood")) -> {impl: (rc, stdout, stderr, calls)}

`setup(dir)` builds the fixture (stubs on PATH, fake pacman db) and may return extra environment; `calls` is the file `calls` the stubs append
to (the exact commands run). Every implementation gets its own fresh, identical fixture. An implementation that is not available is left out
of the result (the tests skip it). Rust binaries: $RUST_PREBUILT_DIR (default /tmp/ferum-target/release) or built once from
pkgs/sunshine-ferum-tools with `cargo build --release --locked`."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from stubs import BIN, ROOT, run

RUST_WS = ROOT / "pkgs/sunshine-ferum-tools"
_built = {}


def rust_binary(tool):
    d = Path(os.environ.get("RUST_PREBUILT_DIR", "/tmp/ferum-target/release"))
    if (d / tool).is_file():
        return d / tool
    if "rust" not in _built and shutil.which("cargo"):
        scratch = Path(tempfile.mkdtemp(prefix="ferum-build-"))
        subprocess.run(["cargo", "build", "--release", "--locked"], cwd=RUST_WS, check=True, capture_output=True, timeout=1200,
                       env={**os.environ, "CARGO_TARGET_DIR": str(scratch)})
        _built["rust"] = scratch / "release"
    d = _built.get("rust")
    return d / tool if d and (d / tool).is_file() else None


def blood_binary(tool):
    try:
        from blood_diff import build, usable
        return build(tool) if usable() else None
    except ImportError:
        return None


def binaries(tool, impls):
    # the shell original: overlay first, then the Hyprland layer
    found = {"shell": next((d / tool for d in (BIN, ROOT / "hyprland/root/usr/local/bin") if (d / tool).exists()), BIN / tool)}
    if "rust" in impls:
        found["rust"] = rust_binary(tool)
    if "blood" in impls:
        found["blood"] = blood_binary(tool)
    return {k: v for k, v in found.items() if k in impls and v}


def twin(tool, setup, args=(), env=None, impls=("shell", "rust", "blood")):
    results = {}
    for name, exe in binaries(tool, impls).items():
        with tempfile.TemporaryDirectory() as d:
            extra = setup(Path(d)) or {}
            r = run(d, [exe, *args], env={**(env or {}), **extra})
            log = Path(d, "calls")
            results[name] = (r.returncode, r.stdout, r.stderr, log.read_text() if log.exists() else "")
    return results


def pair(tool, setup, args=(), env=None, port="rust"):
    """(shell result, port result) or None when the port is not available."""
    r = twin(tool, setup, args, env, impls=("shell", port))
    return (r["shell"], r[port]) if port in r else None
