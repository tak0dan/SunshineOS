"""sunshine-toolbox                      open the window
sunshine-toolbox --list [CATEGORY]   every action
sunshine-toolbox --run ID [name=value ...] [ID ...] [--off ID] [--dry-run] [--yes] [--keep-going]
                                     queue actions and run them in that order
sunshine-toolbox --check             validate the catalogue (used by the package tests)"""
from __future__ import annotations

import json
import os
import subprocess
import sys

from . import catalogue, runner

HELPER = "/usr/lib/sunshine-toolbox/sunshine-toolbox-helper"


def parse_queue(argv, actions):
    queue = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--off":
            i += 1
            queue.append({"id": argv[i], "off": True, "params": {}})
        elif "=" in arg and queue:
            key, value = arg.split("=", 1)
            queue[-1]["params"][key] = value.split(",") if key == "packages" else value
        else:
            queue.append({"id": arg, "params": {}})
        i += 1
    return queue


def helper_command():
    if os.geteuid() == 0:
        return [HELPER]
    return ["pkexec", HELPER]


def segments(queue, actions):
    """Splits a queue, in order, into runs of steps that need root, steps that run as the user, and terminal steps."""
    out = []
    for item in queue:
        a = actions[item["id"]]
        kind = "terminal" if a.terminal else "root" if a.root else "user"
        if out and out[-1][0] == kind and kind != "terminal":
            out[-1][1].append(item)
        else:
            out.append((kind, [item]))
    return out


def run_queue(queue, actions, dry=False, keep_going=False, out=sys.stdout):
    steps = runner.plan(queue, actions)          # the whole queue is checked before the first step runs
    ok = True
    for kind, items in segments(queue, actions):
        if dry or kind == "user" or (kind == "root" and os.geteuid() == 0 and not os.path.exists(HELPER)):
            res = runner.run_steps(runner.plan(items, actions), out=out, root=kind == "root", keep_going=keep_going, dry=dry)
            ok &= all(r["rc"] == 0 for r in res)
        elif kind == "terminal":
            res = runner.run_steps(runner.plan(items, actions), out=out, keep_going=keep_going)
            ok &= all(r["rc"] == 0 for r in res)
        else:
            proc = subprocess.run(helper_command(), input=json.dumps({"queue": items, "keep_going": keep_going}), text=True)
            ok &= proc.returncode == 0
        if not ok and not keep_going:
            break
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        categories, actions = catalogue.load()
    except (OSError, ValueError) as e:
        print(f"catalogue error: {e}", file=sys.stderr)
        return 2
    if not argv or argv[0] in ("--page",):
        from .gui import run_gui
        return run_gui(categories, actions, argv[1] if len(argv) > 1 else None)
    if argv[0] == "--check":
        print(f"{len(categories)} categories, {len(actions)} actions: catalogue is valid")
        return 0
    if argv[0] == "--list":
        want = argv[1] if len(argv) > 1 else None
        for a in actions.values():
            if want in (None, a.category):
                flags = ("root " if a.root else "") + ("terminal " if a.terminal else "") + ("switch " if a.kind == "toggle" else "")
                params = " ".join(f"{p}=…" for p in sorted(a.placeholders()))
                print(f"{a.id:<24} {a.title}  {params}  [{flags.strip()}]")
        return 0
    if argv[0] == "--run":
        flags = {"--dry-run", "--yes", "--keep-going"}
        queue = parse_queue([x for x in argv[1:] if x not in flags], actions)
        try:
            runner.plan(queue, actions)
        except catalogue.CatalogueError as e:
            print(f"refused: {e}", file=sys.stderr)
            return 2
        confirmations = [actions[q["id"]].confirm for q in queue if actions[q["id"]].confirm]
        if confirmations and "--yes" not in argv and "--dry-run" not in argv:
            for text in confirmations:
                print(text)
            if input("Run the queue? [y/N] ").strip().lower() != "y":
                return 1
        return run_queue(queue, actions, dry="--dry-run" in argv, keep_going="--keep-going" in argv)
    print(__doc__)
    return 2
