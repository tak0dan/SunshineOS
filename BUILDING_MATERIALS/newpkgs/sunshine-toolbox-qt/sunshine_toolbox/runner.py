"""Runs a queue step by step. The same code runs user steps (in the window's process) and root steps (in the helper)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

from . import catalogue

MARK = "@@SUNSHINE-STEP "
SAFE_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin"


def emit(out, **data):
    out.write(MARK + json.dumps(data) + "\n")
    out.flush()


def plan(queue, actions):
    """Validates the WHOLE queue before anything runs. queue: [{"id":..., "params":{}, "off": bool}]"""
    if not isinstance(queue, list) or not queue or len(queue) > 100:
        raise catalogue.CatalogueError("the queue must be a list of 1 to 100 steps")
    steps = []
    for item in queue:
        if not isinstance(item, dict) or set(item) - {"id", "params", "off"}:
            raise catalogue.CatalogueError("malformed queue entry")
        action = actions.get(item.get("id", ""))
        if action is None:
            raise catalogue.CatalogueError(f"unknown action: {item.get('id')!r}")
        off = bool(item.get("off"))
        if off and action.kind != "toggle":
            raise catalogue.CatalogueError(f"{action.id} is not a switch")
        steps.append((action, catalogue.build(action, item.get("params"), off), off))
    return steps


def environment(root):
    if not root:
        return dict(os.environ)
    # the root side never inherits the caller's environment
    env = {"PATH": SAFE_PATH, "HOME": "/root", "LANG": os.environ.get("LANG", "C.UTF-8"), "TERM": "dumb"}
    uid = os.environ.get("PKEXEC_UID") or os.environ.get("SUDO_UID")
    if uid and uid.isdigit():
        env["SUNSHINE_CALLER_UID"] = uid
    return env


def run_steps(steps, out=sys.stdout, root=False, keep_going=False, live=None, dry=False):
    live = os.path.isdir("/run/archiso") if live is None else live
    env = environment(root)
    results = []
    for index, (action, commands, off) in enumerate(steps, 1):
        emit(out, event="start", index=index, total=len(steps), id=action.id, off=off, title=action.title)
        started = time.monotonic()
        rc, reason = 0, ""
        if live and not action.live:
            rc, reason = 3, "not available in the live session"
        else:
            for command in commands:
                out.write("$ " + " ".join(command) + "\n")
                out.flush()
                if dry:
                    continue
                try:
                    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, text=True, errors="replace")
                    for line in proc.stdout:
                        out.write(line)
                        out.flush()
                    rc = proc.wait()
                except FileNotFoundError:
                    rc, reason = 127, f"{command[0]} is not installed"
                if rc != 0:
                    break
        seconds = round(time.monotonic() - started, 1)
        emit(out, event="end", index=index, id=action.id, rc=rc, seconds=seconds, reason=reason)
        results.append({"id": action.id, "rc": rc, "seconds": seconds, "reason": reason})
        if rc != 0 and not keep_going:
            for later, _, _ in steps[index:]:
                results.append({"id": later.id, "rc": None, "seconds": 0, "reason": "not run: an earlier step failed"})
            break
    emit(out, event="done", ok=all(r["rc"] == 0 for r in results), results=results)
    return results
