"""Append-only, fsynced record of one transaction. The journal says what was ATTEMPTED; only an observed postcondition says it is done.

Events per step:  prepared (undo data is on disk) -> applying -> verified          also: failed, undone, undo-failed
Events of the transaction: begin, committed, rolling-back, rolled-back, aborted
"""
from __future__ import annotations

import json
import os
import time

from .util import StateError, fsync_dir, makedirs


class Journal:
    def __init__(self, path: str):
        self.path = path
        self.records: list[dict] = []
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except FileNotFoundError:
            return
        good = 0
        lines = raw.split(b"\n")
        for i, line in enumerate(lines[:-1]):            # the last element is what follows the final newline: empty, or a torn write
            try:
                self.records.append(json.loads(line))
            except ValueError:
                raise StateError(f"the transaction journal is damaged at line {i + 1}: {path}") from None
            good += len(line) + 1
        if good != len(raw):                             # a record cut off by a power loss was never relied on: drop it
            with open(path, "r+b") as f:
                f.truncate(good)
                os.fsync(f.fileno())

    def add(self, event: str, step: str = "", **data) -> None:
        record = {"n": len(self.records), "t": int(time.time()), "event": event, "step": step, **data}
        new = not os.path.exists(self.path)
        makedirs(os.path.dirname(self.path), 0o700)
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            payload = (json.dumps(record, sort_keys=True) + "\n").encode()
            while payload:
                payload = payload[os.write(fd, payload):]
            os.fsync(fd)
        finally:
            os.close(fd)
        if new:
            fsync_dir(os.path.dirname(self.path))
        self.records.append(record)

    def last(self, step: str, *events: str) -> dict | None:
        return next((r for r in reversed(self.records) if r["step"] == step and (not events or r["event"] in events)), None)

    def status(self, step: str) -> str:
        r = self.last(step)
        return r["event"] if r else "pending"

    def has(self, event: str) -> bool:
        return any(r["event"] == event and not r["step"] for r in self.records)

    def state(self) -> str:
        for r in reversed(self.records):
            if not r["step"]:
                return {"begin": "in-progress", "committed": "committed", "rolling-back": "rolling-back", "rolled-back": "rolled-back",
                        "aborted": "aborted", "failed": "failed"}.get(r["event"], "in-progress")
        return "empty"
