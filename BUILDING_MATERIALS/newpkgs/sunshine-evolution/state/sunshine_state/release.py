"""Publisher side: build a release directory from a spec, then sign it. Runs on the publisher's machine only.

  sunshine-state-release build SPEC.json TREE OUTDIR [--now T] [--days N]
  sunshine-state-release sign OUTDIR --key FINGERPRINT [--key SECOND] [--gnupghome DIR]

SPEC is the release description without the digests: each file has "path", "class" and "source" (relative to TREE).
keys.files lists public key files (relative to TREE) to hand to clients during a rotation.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

from . import FORMAT, manifest
from .util import StateError, read_bytes, sha256_bytes, write_atomic


def build(spec: dict, tree: str, outdir: str, now: int | None = None, days: int = 60) -> bytes:
    now = int(time.time()) if now is None else now
    spec = json.loads(json.dumps(spec))
    spec.setdefault("format", FORMAT)
    spec.setdefault("min_engine", "1.1.0")
    spec.setdefault("issued", now)
    spec.setdefault("expires", spec["issued"] + days * 86400)

    def add(relative):
        full = os.path.realpath(os.path.join(tree, relative))
        if not full.startswith(os.path.realpath(tree) + os.sep):
            raise StateError(f"{relative} is outside the release tree")
        data = read_bytes(full)
        if data is None:
            raise StateError(f"{relative} does not exist in the release tree")
        digest = sha256_bytes(data)
        write_atomic(os.path.join(outdir, "payload", digest), data)
        return digest

    for f in spec.get("files", []):
        source = f.pop("source", None)
        if f.get("class") != "user":
            if not source:
                raise StateError(f"{f.get('path')}: no source file")
            f["sha256"] = add(source)
            if "validator" in f and f["validator"]:
                from .merge import validate
                problem = validate(f["validator"], read_bytes(os.path.join(tree, source)))
                if problem:
                    raise StateError(f"{source} is not valid {f['validator']}: {problem}")
    if spec.get("keys", {}).get("files"):
        spec["keys"]["files"] = [add(x) for x in spec["keys"]["files"]]
    data = (json.dumps(spec, indent=1, sort_keys=True) + "\n").encode()
    manifest.parse(data)                       # what a client would refuse is never written
    write_atomic(os.path.join(outdir, "target.json"), data)
    return data


def sign(outdir: str, keys: list[str], gnupghome: str | None = None) -> None:
    target = os.path.join(outdir, "target.json")
    cmd = ["gpg", "--yes", "--detach-sign", "-o", target + ".sig"]
    if gnupghome:
        cmd[1:1] = ["--homedir", gnupghome]
    for key in keys:
        cmd += ["--local-user", key]
    if subprocess.run(cmd + [target]).returncode:
        raise StateError("signing failed")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sunshine-state-release", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("spec"), b.add_argument("tree"), b.add_argument("outdir")
    b.add_argument("--now", type=int), b.add_argument("--days", type=int, default=60)
    s = sub.add_parser("sign")
    s.add_argument("outdir"), s.add_argument("--key", action="append", required=True), s.add_argument("--gnupghome")
    a = ap.parse_args(argv)
    try:
        if a.command == "build":
            with open(a.spec) as f:
                build(json.load(f), a.tree, a.outdir, a.now, a.days)
        else:
            sign(a.outdir, a.key, a.gnupghome)
    except (StateError, OSError, ValueError) as e:
        print(f"sunshine-state-release: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
