"""sunshine-state: keep an installed Sunshine OS at the published target state.

  status                       what is installed, and whether an update is unfinished
  check  [--source S]          what the next update would do (changes nothing)
  apply  [--source S]          update to the published release
  resume [--clear-stale-lock]  finish an interrupted update
  rollback [--clear-stale-lock] [--even-if-changed]   undo the unfinished, or the last, update
  conflicts                    configuration files where your changes and new defaults clash
  resolved PATH                you merged PATH.sunshine-new yourself
  history                      past updates
The source is a directory or https URL. Without --source: the last release that verified, then every line of /etc/sunshine/state/source,
then SUNSHINE_STATE_URL of /usr/share/sunshine/channels.conf; the first one whose signed release verifies is used.
Exit status: 0 done, 1 failed, 2 usage, 3 paused (act, then resume), 4 an update is unfinished (status only).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import engine, sources
from .packages import Blocked
from .util import StateError, read_bytes


def source_of(ctx, args, **kw):
    """Explicit --source, else last-known-good, /etc/sunshine/state/source (one mirror per line), channels.conf; first that verifies."""
    return sources.resolve_source(ctx, args.source, **kw)


def status(ctx):
    pending = ctx.pending_id()
    return {"installed": ctx.installed(), "pending": pending,
            "pending_state": engine.Transaction(ctx, pending).journal.state() if pending else None,
            "conflicts": sorted(p for p, e in ctx.ledger.data["files"].items() if "conflict" in e)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sunshine-state", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["status", "check", "apply", "resume", "rollback", "conflicts", "resolved", "history"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--root", default=os.environ.get("SUNSHINE_ROOT") or "/")
    ap.add_argument("--source")
    ap.add_argument("--channel")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-auto-rollback", action="store_true")
    ap.add_argument("--clear-stale-lock", action="store_true")
    ap.add_argument("--even-if-changed", action="store_true")
    ap.add_argument("--allow-expired", action="store_true", help="accept an expired release (offline media you trust)")
    args = ap.parse_args(argv)
    ctx = engine.Context(args.root)
    say = (lambda *a: print(*a, file=sys.stderr, flush=True)) if args.json else (lambda *a: print(*a, flush=True))

    def out(obj):
        if args.json:
            print(json.dumps(obj, indent=2))

    try:
        c = args.command
        if c in ("apply", "resume", "rollback", "check", "resolved") and ctx.root == "/" and os.geteuid() != 0:
            raise StateError("run as root")
        if c == "status":
            s = status(ctx)
            out(s)
            if not args.json:
                i = s["installed"]
                print(f"installed: {i['release']} (serial {i['serial']})" if i else "installed: no release recorded yet")
                if s["pending"]:
                    print(f"UNFINISHED update {s['pending']} ({s['pending_state']}): sunshine-state resume | rollback")
                if s["conflicts"]:
                    print("configuration conflicts: " + ", ".join(s["conflicts"]))
            return 4 if s["pending"] else 0
        if c in ("check", "apply"):
            kw = {"channel": args.channel, "allow_expired": args.allow_expired}
            if c == "check":
                r = engine.check(ctx, source_of(ctx, args, **kw), **kw)
                out(r)
                if not args.json:
                    print(f"release {r['release']} (serial {r['serial']}): {len(r['packages'])} package(s), "
                          f"{len(r['remove'])} to remove")
                    for path, outcome in r["files"]:
                        print(f"  {outcome:<18} {path}")
                    for w in r["warnings"]:
                        print("warning: " + w)
                    for b in r["blockers"]:
                        print("BLOCKER: " + b)
                return 1 if r["blockers"] else 0
            where = source_of(ctx, args, **kw)
            result = engine.apply(ctx, where, log=say, auto_rollback=not args.no_auto_rollback, **kw)
            sources.remember(ctx, where)                 # only after the commit verified everything
            out(result)
        elif c == "resume":
            out(engine.resume(ctx, log=say, auto_rollback=not args.no_auto_rollback, clear_stale_lock=args.clear_stale_lock))
        elif c == "rollback":
            out(engine.rollback(ctx, log=say, clear_stale_lock=args.clear_stale_lock, even_if_changed=args.even_if_changed))
            say("rolled back")
        elif c == "conflicts":
            for p in status(ctx)["conflicts"]:
                print(f"{p}   (new defaults: {p}.sunshine-new)")
        elif c == "resolved":
            if not args.path:
                ap.error("resolved needs a PATH")
            engine.resolve_conflict(ctx, args.path)
        elif c == "history":
            for txid in ctx.history():
                print(f"{txid}  {engine.Transaction(ctx, txid).journal.state()}")
        return 0
    except Blocked as e:
        print(f"sunshine-state: {e}", file=sys.stderr)
        return 3
    except (StateError, OSError) as e:
        print(f"sunshine-state: {e}", file=sys.stderr)
        return 1
