#!/usr/bin/env python3
"""Fetch the pinned sources of the Temple conversion. Downloads are data: nothing here is run."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
CACHE = pathlib.Path(os.environ.get("TEMPLE_CACHE") or HERE.parent / "out" / "temple-sources")   # the live installer points it at the target disk


def load(path=HERE / "sources.json"):
    return json.loads(pathlib.Path(path).read_text())


def verify(path, sha256):
    with open(path, "rb") as f:
        got = hashlib.file_digest(f, "sha256").hexdigest()
    if got != sha256:
        raise ValueError(f"{path}: SHA-256 is {got}, pinned {sha256}")


def _git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def fetch(name, cache_dir=CACHE):
    entry = load()[name]
    cache = pathlib.Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    if "commit" in entry:
        dest = cache / name
        if not (dest / ".git").exists():
            _git("clone", "-q", "--no-checkout", entry["url"], str(dest))
        _git("-C", str(dest), "remote", "set-url", "origin", entry["url"])
        if subprocess.run(["git", "-C", str(dest), "cat-file", "-e", entry["commit"] + "^{commit}"],
                          capture_output=True).returncode:      # the pin moved: the old clone lacks it
            _git("-C", str(dest), "fetch", "-q", "origin")
        _git("-C", str(dest), "-c", "core.symlinks=false", "checkout", "-q", "--force", entry["commit"])
        _git("-C", str(dest), "clean", "-q", "-ffdx")           # nothing but the pinned tree may reach the CD
        if _git("-C", str(dest), "rev-parse", "HEAD") != entry["commit"]:
            raise ValueError(f"{name}: checkout is not at the pinned commit")
        return dest
    dest = cache / f"{name}.iso"
    if dest.exists():
        verify(dest, entry["sha256"])
        return dest
    part = dest.with_suffix(".iso.part")
    try:
        with urllib.request.urlopen(urllib.request.Request(entry["url"], headers={"User-Agent": "temple-fetch"}), timeout=300) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        verify(part, entry["sha256"])
        part.rename(dest)
    finally:
        part.unlink(missing_ok=True)
    return dest


if __name__ == "__main__":
    for n in (load() if sys.argv[1:] == ["--all"] else sys.argv[1:]):
        print(fetch(n))
