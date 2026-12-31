# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""sunshine-health: look at the system, explain every check, and repair what can be repaired safely.

  sunshine-health                  full report: every check, what it examined, the evidence, the reasoning (same as --check)
  sunshine-health list             all checks (id, category, name); --json for machines
  sunshine-health run ID...        run only those checks (a deep check named here runs even without --deep)
  sunshine-health explain ID       what a check examines, why, when it applies, how it is repaired
  sunshine-health --fix            repair what has a repair (restore point first; EVERY repair shows a card -- problem, commands, risks, fallback,
                                   how to examine, how to roll back -- and asks [y/N]; with no terminal and no --yes nothing is applied); --dry-run shows the commands only
  sunshine-health todo FILE        the to-solve list of a saved --json report
  sunshine-health compare B A      before/after of two saved --json reports
  sunshine-health doctor-json FILE the issues of a saved report in the severity groups sunshine-doctor --json merges
  sunshine-health ladders [--json]  every check's ordered repair rungs; export-fixes DIR writes them as fixes.d TOML for sunshine-care
The --fix executor here is the LEGACY path (the engine of sunshine-care replaces it); it prints the registry fix id it runs for each issue.
Exit status: 0 healthy, 1 problems remain, 2 wrong usage or refused, 3 something could not be verified, 130 interrupted.
"""
import argparse
import fcntl
import json
import os
import signal
import sys

from . import __version__
from .core import REGISTRY, Ctx
from .fixes import DOMAINS, FIX_IDS, describe, export_toml, ladder
from .engine import STATE, apply_fixes, compare, load_checks, render_compare, run, select, verify
from .followup import ask as prompt, offer as follow_up
from .render import render, strip_ansi

SEV_LEVEL = {"critical": "bad", "high": "bad", "medium": "warn", "low": "warn", "info": "note"}


def parser():
    p = argparse.ArgumentParser(prog="sunshine-health", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", nargs="?", default="check", choices=["check", "run", "list", "explain", "todo", "compare", "doctor-lines", "doctor-json", "fix", "ladders", "export-fixes", "followup"])
    p.add_argument("args", nargs="*")
    p.add_argument("--check", action="store_true", help="look only (default)")
    p.add_argument("--fix", action="store_true", help="repair what has a repair, verify each, report what is still open")
    p.add_argument("--dry-run", action="store_true", help="with --fix: show the exact commands, change nothing")
    p.add_argument("--yes", action="store_true", help="explicit consent to every repair: no question is asked, the confirmation card of each is printed and logged")
    p.add_argument("--ask", action="store_true", help="ask before every repair step")
    p.add_argument("--non-interactive", action="store_true", help="never prompt on stdin: without --yes nothing is applied")
    p.add_argument("--confirm", metavar="TEXT", help="the typed confirmation some repairs need (e.g. 'repair /dev/sdb2')")
    p.add_argument("--json", action="store_true", help="machine-readable output (same content)")
    p.add_argument("--brief", action="store_true", help="one line per check")
    p.add_argument("--issues", action="store_true", help="show only checks with issues or that could not run")
    p.add_argument("--deep", action="store_true", help="also the deep filesystem checks (they read a lot; a Btrfs scrub is started in the background)")
    p.add_argument("--category", help="comma separated categories")
    p.add_argument("--domain", help="a repair domain of the first-aid ladder: " + ", ".join(DOMAINS) + " (checks of that domain only)")
    p.add_argument("--only", help="comma separated check ids")
    p.add_argument("--skip", help="comma separated check ids")
    p.add_argument("--list-checks", action="store_true", help="same as the list command")
    p.add_argument("--forcetty", action="store_true", help="colour even when not on a terminal")
    p.add_argument("--ignore-live", action="store_true", help="accepted for old callers: the live medium is reported per check")
    p.add_argument("--fixes-file", help="compare: the repair outcomes written by --fix (default: the state file)")
    p.add_argument("--version", action="version", version=f"sunshine-health {__version__}")
    return p


def interactive(o):
    """True when a person can be asked: input and output are a terminal and the caller did not forbid prompts"""
    return sys.stdin.isatty() and sys.stdout.isatty() and not o.json and not o.non_interactive


def offer_repairs(o, cmd, rep):
    """A plain `sunshine-health` in a terminal, as root, that found something it can repair: offer to go through the repairs (y/N). Never with --check, --json,
    --brief, --issues, a command other than the report, or without a terminal; each repair then shows its own card and asks again."""
    from .core import ISSUE
    from .fixes import fixable
    if cmd != "check" or o.check or o.fix or o.brief or o.issues or not interactive(o) or not is_root():
        return False
    todo = [c.id for c in rep.checks if rep.results[c.id].status == ISSUE and fixable(c, rep.results[c.id])]
    if not todo:
        return False
    print()
    got = prompt(f"{len(todo)} problem(s) can be repaired ({', '.join(todo[:6])}{', ...' if len(todo) > 6 else ''}). Go through the repairs now? Each one is explained first and asked [y/N]:")
    return got.strip().lower() in ("y", "yes")


def csv(v):
    return [x for x in (v or "").split(",") if x]


def is_root():
    return os.geteuid() == 0 or bool(os.environ.get("SUNSHINE_HEALTH_ROOT"))


def lock(ctx):
    path = ctx.p("/run/sunshine-health.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    h = open(path, "w")
    try:
        fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("sunshine-health: another repair is running")
    return h


def save(ctx, outcomes, a, cmp_):
    """the state other tools read: the repair outcomes and the health summary"""
    p = ctx.p(f"{STATE}/last-fix.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(outcomes))
    ctx.p(f"{STATE.rsplit('/', 1)[0]}/health.json").write_text(json.dumps({"problems": cmp_["remaining_problems"], "warnings": len(a and [c for c in a["checks"] if c["status"] == "issue" and c["severity"] == "info"]),
                                                           "first": ";".join(c["reason"] for c in a["checks"] if c["status"] == "issue")[:200], "checked": a["created"]}) + "\n")


def merged(old, new):
    return list({**{o["id"]: o for o in old}, **{o["id"]: o for o in new}}.values())


def followup(o):
    """sunshine-health followup REPORT: for sunshine-doctor, after its second run. Exit 10 when something was retried."""
    if not (interactive(o) and is_root()) or o.yes or o.dry_run:
        return 0
    ctx = Ctx(os.environ.get("SUNSHINE_HEALTH_ROOT", "/"), deep=o.deep)
    with open(o.args[0]) as fh:
        rep = json.load(fh)
    try:
        old = json.loads(ctx.p(f"{STATE}/last-fix.json").read_text())
    except (OSError, ValueError):
        old = []
    items = compare(rep, rep, old)["still_open"]
    if not items:
        return 0
    load_checks()
    handle = lock(ctx)
    try:
        retried = follow_up(ctx, items, print, prompt)
        if not retried:
            return 0
        after = run(ctx, select([c["id"] for c in rep["checks"]])).to_json()
        outcomes = merged(old, retried)
        save(ctx, outcomes, after, compare(rep, after, outcomes))
        return 10
    except KeyboardInterrupt:
        print()
        return 130
    finally:
        handle.close()


def todo_lines(rep):
    order = ("critical", "high", "medium", "low", "info")
    rows = sorted([c for c in rep["checks"] if c["status"] == "issue"], key=lambda c: order.index(c["severity"]))
    return [f"  {i}. [{c['severity']}] {c['id']}: {c['reason']}\n       fix: {c['fix']} ({'automatic with --fix' if c['auto_fixable'] else 'needs you'})" for i, c in enumerate(rows, 1)]


def main(argv=None):
    p = parser()
    o = p.parse_args(argv)
    cmd = "list" if o.list_checks else o.command
    color = (sys.stdout.isatty() and not os.environ.get("NO_COLOR")) or o.forcetty
    if cmd == "fix":
        o.fix, cmd = True, "check"
    if o.fix and o.check:
        p.error("--check changes nothing: it cannot be combined with --fix")
    if o.dry_run and not o.fix:
        p.error("--dry-run goes with --fix")
    if cmd == "list":
        load_checks()
        rows = select(category=csv(o.category))
        if o.json:
            print(json.dumps([{"id": c.id, "name": c.name, "category": c.category, "deep_only": c.deep, "budget_seconds": c.budget} for c in rows], indent=1))
        else:
            for c in rows:
                print(f"{c.id:<22} {c.category:<12} {c.name}{'  (only with --deep)' if c.deep else ''}")
            print(f"{len(rows)} checks")
        return 0
    if cmd in ("ladders", "export-fixes"):
        load_checks()
        from .core import Result
        rows = {c.id: describe(c, Result("issue", "", severity="low", fix="see the report")) for c in select(category=csv(o.category))}
        if cmd == "export-fixes":
            out = o.args[0] if o.args else "fixes.d"
            os.makedirs(out, exist_ok=True)
            for c in select():
                with open(os.path.join(out, f"{FIX_IDS.get(c.id, c.id)}.toml"), "w") as fh:
                    fh.write(export_toml(c, rows[c.id]))
            print(f"{len(rows)} fix files written to {out}")
        elif o.json:
            print(json.dumps({"schema": 1, "domains": DOMAINS, "ladders": rows}, indent=1))
        else:
            for cid, rungs in rows.items():
                print(f"{cid}: " + " -> ".join(f"{r['id']}" for r in rungs))
        return 0
    if cmd == "followup":
        if not o.args:
            p.error("followup needs a report file")
        return followup(o)
    if cmd in ("todo", "compare", "doctor-lines", "doctor-json"):
        if not o.args:
            p.error(f"{cmd} needs a report file")
        rep = json.load(open(o.args[0]))
        if cmd == "todo":
            lines = todo_lines(rep)
            print("\n".join(lines) if lines else "  nothing to solve")
            return 0
        if cmd == "doctor-json":      # the shape sunshine-doctor --json merges: {"CRITICAL": [{description, fix_available}], "HIGH": ..., "LOW": ..., "INFO": ...}
            level = {"critical": "CRITICAL", "high": "HIGH", "medium": "LOW", "low": "LOW", "info": "INFO"}
            out = {}
            for c in rep["checks"]:
                if c["status"] == "issue":
                    out.setdefault(level[c["severity"]], []).append({"description": f"{c['id']}: {c['reason']}", "fix_available": c["auto_fixable"]})
                elif c["status"] == "could-not-run":
                    out.setdefault("LOW", []).append({"description": f"{c['id']} could not run: {c['reason']}", "fix_available": False})
            print(json.dumps(out))
            return 0
        if cmd == "doctor-lines":
            order = ("critical", "high", "medium", "low", "info")
            for c in sorted([c for c in rep["checks"] if c["status"] == "issue"], key=lambda c: order.index(c["severity"])):
                print(f"{SEV_LEVEL[c['severity']]}\t{c['id']}: {c['reason']}")
            s = rep["summary"]
            print(f"ok\t{s['ok']} of {s['total']} checks passed, {s['not-applicable']} not applicable, {s['could-not-run']} could not run ({rep['seconds']:.1f} s)")
            for c in [c for c in rep["checks"] if c["status"] == "could-not-run"]:
                print(f"warn\t{c['id']} could not run: {c['reason']}")
            return rep["exit_code"]
        if len(o.args) < 2:
            p.error("compare needs two report files: BEFORE AFTER")
        fx = o.fixes_file or f"{os.environ.get('SUNSHINE_HEALTH_ROOT', '')}{STATE}/last-fix.json"
        fixes = json.load(open(fx)) if os.path.exists(fx) else []
        cmp_ = compare(json.load(open(o.args[0])), json.load(open(o.args[1])), fixes)
        print(json.dumps(cmp_, indent=1) if o.json else render_compare(cmp_, color))
        return cmp_["exit_code"]

    ctx = Ctx(os.environ.get("SUNSHINE_HEALTH_ROOT", "/"), deep=o.deep)
    if cmd == "explain":
        load_checks()
        for cid in o.args or p.error("explain needs a check id"):
            c = select(only=[cid])[0]
            why_not = c.applies(ctx) if c.applies else None
            print(f"{c.id}  {c.name}  [{c.category}]\n  examines: {c.what}\n  why it matters: {c.why}\n  applies when: {c.explain_applicability()}"
                  f"\n  here: {'does not apply: ' + why_not if why_not else 'applies'}\n  time budget: {c.budget:g} s{'; deep only (needs --deep)' if c.deep else ''}"
                  f"\n  repair: {'yes, listed by --fix' if c.plan else 'none: the report says what to do'}")
            from .core import Result
            print("  ladder: " + " -> ".join(f"{r['id']} ({r['kind']})" for r in describe(c, Result("issue", "", severity="low", fix="see the report"))))
        return 0
    ids = csv(o.only) + (o.args if cmd == "run" else [])
    if o.domain:
        if o.domain not in DOMAINS:
            p.error(f"--domain: one of {', '.join(DOMAINS)}")
        load_checks()
        have = {c.id for c in REGISTRY}
        ids = [i for i in (ids or DOMAINS[o.domain]) if i in have]
    if cmd == "run" and not ids:
        p.error("run needs at least one check id")
    checks = select(ids, csv(o.skip), csv(o.category))
    if cmd == "run":
        ctx.deep = True
    if o.fix and not is_root():
        print("sunshine-health: repairs need root (sudo)", file=sys.stderr)
        return 2

    def interrupted(_s, _f):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    handle = lock(ctx) if o.fix and not o.dry_run else None
    try:
        rep = run(ctx, checks)
        before = rep.to_json()
        shown = False
        if not o.fix:
            print(json.dumps(before, indent=1) if o.json else render(before, color, o.brief, o.issues))
            if not offer_repairs(o, cmd, rep):
                return rep.exit_code()
            o.fix, shown, handle = True, True, lock(ctx)       # the person said yes to walking through the repairs: each one still shows its card and asks
        say = (lambda *_: None) if o.json else print
        if not o.json and not shown:
            print(render(before, color, True, True))
        ask = prompt if interactive(o) else None     # no terminal, or --non-interactive/--json: nothing is applied without --yes
        outcomes = apply_fixes(ctx, rep, {"dry_run": o.dry_run, "yes": o.yes, "ask": o.ask}, say, ask, o.confirm)
        if o.dry_run:
            return rep.exit_code()
        outcomes = verify(ctx, rep, outcomes)
        after = run(ctx, checks)
        a = after.to_json()
        cmp_ = compare(before, a, outcomes)
        save(ctx, outcomes, a, cmp_)
        if o.json:
            print(json.dumps({"before": before, "after": a, "repairs": outcomes, "comparison": cmp_}, indent=1))
        else:
            print(render_compare(cmp_, color))
        # a person at the terminal gets a say on what is left; sunshine-doctor asks after its own second run instead
        if ask and not o.yes and not os.environ.get("SUNSHINE_HEALTH_CALLER"):
            retried = follow_up(ctx, cmp_["still_open"] + cmp_["new"], print, ask)
            if retried:
                a = run(ctx, checks).to_json()
                outcomes = merged(outcomes, retried)
                cmp_ = compare(before, a, outcomes)
                save(ctx, outcomes, a, cmp_)
                print(render_compare(cmp_, color))
        return cmp_["exit_code"]
    except KeyboardInterrupt:
        print("\nInterrupted. Run the same command again to continue.", file=sys.stderr)
        return 130
    finally:
        if handle:
            handle.close()
