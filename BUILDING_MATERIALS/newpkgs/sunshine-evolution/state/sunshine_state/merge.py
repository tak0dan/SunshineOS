"""Three-way merge of configuration files: base (what Sunshine installed last), local (what is there), new (what the release ships)."""
from __future__ import annotations

import configparser
import json
import os
import tempfile
import tomllib

from .util import StateError, run


def validate(kind: str, data: bytes) -> str:
    """'' when the content parses; otherwise why not. A merge without textual conflicts can still be broken."""
    if not kind:
        return ""
    try:
        text = data.decode()
        if kind == "json":
            json.loads(text)
        elif kind == "toml":
            tomllib.loads(text)
        elif kind == "ini":
            configparser.ConfigParser(strict=True, interpolation=None, delimiters=("=",)).read_string(text)
        elif kind == "shell":
            r = run(["bash", "-n"], input=text, timeout=30)
            if r.returncode:
                return r.stderr.strip()[:200]
        return ""
    except (ValueError, configparser.Error) as e:
        return str(e).splitlines()[0][:200]


def three_way(base: bytes, local: bytes, new: bytes, validator: str = "") -> tuple[str, bytes | None]:
    """(outcome, content). outcome: unchanged | updated | kept-local | merged | conflict (content None: leave the local file alone)."""
    if local == new:
        return "unchanged", local
    if local == base:
        return "updated", new
    if new == base:
        return "kept-local", local
    if any(b"\0" in x for x in (base, local, new)):
        return "conflict", None
    with tempfile.TemporaryDirectory(prefix="sunshine-merge-") as d:
        paths = []
        for name, data in (("local", local), ("base", base), ("new", new)):
            paths.append(os.path.join(d, name))
            with open(paths[-1], "wb") as f:
                f.write(data)
        out = os.path.join(d, "out")
        r = run(["sh", "-c", 'diff3 -m "$1" "$2" "$3" > "$4"', "sh", *paths, out], timeout=60)
        if r.returncode == 1:
            return "conflict", None
        if r.returncode != 0:
            raise StateError(f"diff3 failed: {r.stderr.strip()[:200]}")
        with open(out, "rb") as f:
            merged = f.read()
    if validate(validator, merged):
        return "conflict", None
    return "merged", merged
