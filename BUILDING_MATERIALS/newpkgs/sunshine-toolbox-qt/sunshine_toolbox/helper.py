"""The privileged helper (run through pkexec). It reads a queue as JSON on standard input and runs ONLY catalogue actions marked root.

It does not trust the caller: the catalogue comes from the root-owned system directory, every id and parameter is checked again here,
and the whole queue is refused if any entry is wrong.
"""
from __future__ import annotations

import fcntl
import json
import os
import sys
import time

from . import catalogue, runner

SYSTEM_CATALOGUE = "/usr/share/sunshine-toolbox/catalogue"
LOG = "/var/log/sunshine/toolbox.log"
LOCK = "/run/sunshine-toolbox.lock"


def main():
    if os.geteuid() != 0:
        print("the helper must run as root (through polkit)", file=sys.stderr)
        return 126
    os.environ.pop("SUNSHINE_TOOLBOX_CATALOGUE", None)
    try:
        request = json.loads(sys.stdin.read(65536))
        _, actions = catalogue.load([SYSTEM_CATALOGUE])
        steps = runner.plan(request.get("queue"), actions)
        for action, _, _ in steps:
            if not action.root:
                raise catalogue.CatalogueError(f"{action.id} does not need root: the helper will not run it")
    except (ValueError, OSError, AttributeError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("refused: another toolbox queue is running", file=sys.stderr)
        return 4
    results = runner.run_steps(steps, root=True, keep_going=bool(request.get("keep_going")))
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "uid": os.environ.get("PKEXEC_UID"), "queue": request.get("queue"), "results": results}) + "\n")
    except OSError:
        pass
    return 0 if all(r["rc"] == 0 for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
