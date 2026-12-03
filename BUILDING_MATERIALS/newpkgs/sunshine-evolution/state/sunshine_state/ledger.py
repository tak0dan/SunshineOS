"""Ownership ledger: for every path and package Sunshine ever set up, whose it is and what Sunshine last put there (the merge base).

  distro     Sunshine's own; always brought to the release (a local edit is saved and reported first)
  managed    shared: Sunshine ships defaults, the person may edit; updates are three-way merged
  seed-once  written one time; afterwards it is the person's, also when they delete it
  user       the person's; never written
"""
from __future__ import annotations

import os

from .util import StateError, read_bytes, read_json, sha256_bytes, write_atomic, write_json


class Ledger:
    def __init__(self, state_dir: str):
        self.path = os.path.join(state_dir, "ledger.json")
        self.blobs = os.path.join(state_dir, "base")
        self.data = read_json(self.path) or {"files": {}, "packages": {}}

    def file(self, path: str) -> dict | None:
        return self.data["files"].get(path)

    def store_base(self, content: bytes) -> str:
        digest = sha256_bytes(content)
        blob = os.path.join(self.blobs, digest)
        if read_bytes(blob) != content:
            write_atomic(blob, content, 0o600)
        return digest

    def base(self, digest: str) -> bytes:
        content = read_bytes(os.path.join(self.blobs, digest))
        if content is None or sha256_bytes(content) != digest:
            raise StateError(f"the saved merge base {digest[:12]} is missing or damaged")
        return content

    def save(self) -> None:
        write_json(self.path, self.data)


def overrides(config_dir: str) -> set[str]:
    """Paths the administrator took over: /etc/sunshine/state/user-paths, one path per line."""
    raw = read_bytes(os.path.join(config_dir, "user-paths"))
    return {line.strip() for line in (raw or b"").decode().splitlines() if line.startswith("/")}
