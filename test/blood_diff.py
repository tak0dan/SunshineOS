"""Helpers for the Blood tools: find the toolchain, build a package once per session, run a shell original and its Blood twin on the same fixture."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from stubs import BIN, ROOT, run

PKGS = ROOT / "pkgs"
TOOLS = {"sunshine-clock": "check", "sunshine-conflicts": "", "sunshine-update-space": ""}


def toolchain():
    """Path of `blood`, or None (tests skip): $BLOOD_BIN, PATH, ~/.blood/bin."""
    for cand in (os.environ.get("BLOOD_BIN"), shutil.which("blood"), str(Path.home() / ".blood/bin/blood")):
        if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def usable():
    return bool(toolchain()) and bool(shutil.which("clang") or os.environ.get("BLOOD_CC"))


_built = {}


def build(tool):
    """Builds pkgs/<tool>-blood once; the store and cache live in a scratch directory, never in the owner's home."""
    if tool in _built:
        return _built[tool]
    ready = os.environ.get("BLOOD_PREBUILT_DIR")   # a directory with sunshine-*-blood binaries built earlier (saves minutes)
    if ready and (Path(ready) / f"{tool}-blood").exists():
        _built[tool] = Path(ready) / f"{tool}-blood"
        return _built[tool]
    scratch = Path(tempfile.mkdtemp(prefix="blood-build-"))
    out = scratch / f"{tool}-blood"
    env = {**os.environ, "BLOOD_DB": str(scratch / "db"), "XDG_CACHE_HOME": str(scratch / "cache"),
           "BLOOD_CPU": "generic"}   # as the PKGBUILDs: the default x86-64-v3 needs AVX2
    subprocess.run([toolchain(), "build", "-o", str(out)], cwd=PKGS / f"{tool}-blood", env=env, check=True,
                   capture_output=True, timeout=900)
    _built[tool] = out
    return out


def twin(tool, setup, args=(), env=None):
    """Runs the shell original and the Blood build on two identical fixtures; returns both results (rc, stdout, stderr, log)."""
    results = []
    for exe in (BIN / tool, build(tool)):
        with tempfile.TemporaryDirectory() as d:
            extra = setup(Path(d)) or {}
            r = run(d, [exe, *args], env={**(env or {}), **extra})
            log = Path(d, "calls")
            results.append((r.returncode, r.stdout, r.stderr, log.read_text() if log.exists() else ""))
    return results
