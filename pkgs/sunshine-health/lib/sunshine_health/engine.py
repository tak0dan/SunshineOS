# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Selecting and running checks, the report structure, repairs, and the before/after comparison."""
import json
import os
import uuid
from dataclasses import replace
import sys
import time

from . import __version__
from .fixes import FIX_IDS, describe, fixable
from .core import ERROR, ISSUE, NA, OK, REGISTRY, SEVERITIES, Ctx, Step, run_checks

WORKERS = 8
STATE = "/var/lib/sunshine/health"
RESCUE_ONLY = {"fs-offline-check"}
REBOOT = {"running-kernel", "initramfs"}


def load_checks():
    from . import checks_pkg, checks_restart, checks_sun, checks_sys, fs  # noqa: F401  (registering is the import's job)
    return REGISTRY


def select(only=(), skip=(), category=()):
    checks = load_checks()
    ids = {c.id for c in checks}
    for name in list(only) + list(skip):
        if name not in ids:
            raise SystemExit(f"sunshine-health: unknown check '{name}' (sunshine-health list shows them)")
    return [c for c in checks if (not only or c.id in only) and c.id not in skip and (not category or c.category in category)]


class Report:
    def __init__(self, ctx, checks, results, seconds):
        self.ctx, self.checks, self.results, self.seconds = ctx, checks, results, seconds

    def counts(self):
        n = {OK: 0, ISSUE: 0, NA: 0, ERROR: 0}
        for r in self.results.values():
            n[r.status] += 1
        return n

    def exit_code(self):
        c = self.counts()
        if any(r.status == ISSUE and r.severity != "info" for r in self.results.values()):
            return 1
        return 3 if c[ERROR] else 0

    def to_json(self):
        c = self.counts()
        rows = []
        for ch in self.checks:
            r = self.results[ch.id]
            rows.append({"id": ch.id, "name": ch.name, "category": ch.category, "what": ch.what, "why": ch.why, "applies_when": ch.explain_applicability(),
                         "deep_only": ch.deep, "budget_seconds": ch.budget, "status": r.status, "reason": r.reason, "evidence": r.evidence,
                         "severity": r.severity, "cause": r.cause, "fix": r.fix, "auto_fixable": bool(r.status == ISSUE and fixable(ch, r)),
                         "fix_id": FIX_IDS.get(ch.id, ch.id), "ladder": describe(ch, r) if r.status == ISSUE else [], "seconds": r.seconds})
        slow = sorted(({"id": i, "seconds": r.seconds} for i, r in self.results.items()), key=lambda x: -x["seconds"])[:3]
        return {"schema": 1, "tool": "sunshine-health", "version": __version__, "created": int(time.time()), "seconds": round(self.seconds, 2),
                "workers": len(self.checks), "deep": self.ctx.deep,
                "system": {"sun": self.ctx.sun(), "kind": self.ctx.kind(), "root": str(self.ctx.root)},
                "summary": {"total": len(self.checks), "ok": c[OK], "issue": c[ISSUE], "not-applicable": c[NA], "could-not-run": c[ERROR], "slowest": slow,
                            "by_severity": {s: sum(1 for r in self.results.values() if r.status == ISSUE and r.severity == s) for s in SEVERITIES}},
                "exit_code": self.exit_code(), "checks": rows}


def run(ctx, checks):
    t = time.monotonic()
    results = run_checks(ctx, checks, WORKERS)
    return Report(ctx, checks, results, time.monotonic() - t)


# ------------------------------------------------------------------ repairs
def log(ctx, text):
    try:
        p = ctx.p("/var/log/sunshine-health.log")
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as f:
            f.write(f"{time.strftime('%F %T')} {text}\n")
    except OSError:
        pass


def is_mounted(ctx, dev):
    ctx._facts.pop("mounts", None)
    real = os.path.realpath(dev)
    return any(m["source"] in (dev, real) for m in ctx.mounts())


def record_schedule(ctx, step):
    """Remember the old maximum mount count of a forced boot-time check, so fs-ext-state can restore it afterwards."""
    if not step.record:
        return
    p = ctx.p(f"{STATE}/fsck-scheduled.json")
    try:
        cur = json.loads(p.read_text()) if p.exists() else {}
    except ValueError:
        cur = {}
    if step.record.get("forget"):
        cur.pop(step.record["dev"], None)
    else:
        cur[step.record["dev"]] = {"maxmount": step.record["maxmount"], "time": time.time()}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cur))


def _needs(ctx, steps):
    return list(dict.fromkeys(str(s.argv[0]) for s in steps if not str(s.argv[0]).startswith("/")))


def prepare(ctx, strat, r, opts):
    """The steps a rung would run, or (None, why it is skipped). A missing command is installed from its package when that can work."""
    from .fixes import PROVIDERS, online
    if strat.net and not online(ctx):
        return None, "needs the internet and there is none"
    steps = strat.steps(ctx, r) if strat.steps else []
    if not steps:
        return None, "does not apply to what was found"
    pre = []
    for cmd in _needs(ctx, steps) + list(strat.needs):
        if ctx.have(cmd):
            continue
        pkg = PROVIDERS.get(cmd)
        if pkg and cmd != "pacman" and ctx.have("pacman") and online(ctx):
            pre.append(Step(["pacman", "-S", "--needed", "--noconfirm", pkg], f"install {pkg}, which provides {cmd}"))
        else:
            return None, f"{cmd} is not installed" + (f" (package {pkg})" if pkg else "") + (" and there is no internet to get it" if pkg else "")
    # a rung that is not marked safe always asks: its steps are treated as risky
    unattended = strat.safe if strat.id != "primary" else bool(r.auto)
    steps = [replace(s, risky=True) if (s.risky or not unattended) and not s.typed else s for s in pre + steps]
    return steps, ""


def run_steps(ctx, check_id, steps, opts, ask, typed):
    """Run the steps of one rung. Returns (state, records, note); state is ok | failed | skipped."""
    recs, failures = [], []
    for s in steps:
        argv = [str(a) for a in s.argv]
        note = ""
        if s.device and is_mounted(ctx, s.device):
            note = f"refused: {s.device} is mounted; this repair only runs on an unmounted device (sunshine-rescue from the live medium)"
        elif s.typed:
            got = (typed or "").strip() if typed else (ask(f"type '{s.typed}' and press Enter to run it (just Enter = no):").strip() if ask else "")
            if got != s.typed:
                note = f"skipped: the confirmation text '{s.typed}' was not typed"
        elif s.risky and not opts.get("yes") and not (ask and ask(f"run {' '.join(argv)}? [y/N]").lower() == "y"):
            note = "skipped: needs confirmation (run in a terminal, or add --yes)"
        elif opts.get("ask") and ask and ask(f"run {' '.join(argv)}? [y/N]").lower() != "y":
            note = "skipped: declined"
        if note:
            recs.append({"argv": argv, "rc": None, "note": note})
            log(ctx, f"{check_id} {' '.join(argv)}: {note}")
            return "skipped", recs, note
        c = ctx.run(argv, 900, s.stdin)
        if c.rc == 0:
            record_schedule(ctx, s)
        recs.append({"argv": argv, "rc": c.rc, "note": (c.err or c.out).strip()[:200]})
        log(ctx, f"{check_id} {' '.join(argv)} rc={c.rc} {(c.err or c.out).strip()[:200]!r}")
        if c.rc != 0:
            why = f"{' '.join(argv)} exited {c.rc}: {(c.err or c.out).strip()[:150]}"
            if not s.keep_going:
                return "failed", recs, why
            recs[-1]["failure"] = why
            failures.append(why)
    if failures:
        return "failed", recs, f"{len(failures)} of {len(steps)} failed: " + "; ".join(failures)
    return "ok", recs, ""


NO_TTY = "skipped: needs confirmation, and there is no terminal to ask on (run in a terminal, or add --yes)"


def gate(ctx, ch, r, strat, steps, rungs, opts, say, ask, restore=None):
    """The confirmation card of one rung (cards.py): shown, and always written to the log, before anything is applied.
    Returns (go, note). --yes is the explicit consent; with a terminal the answer is asked; with neither nothing is applied."""
    from . import cards
    text = cards.render(cards.build(ch, r, strat, steps, rungs, restore))
    log(ctx, f"{ch.id}: confirmation card for rung '{strat.id}'" + ("  [--yes: applied without asking]" if opts.get("yes") else "") + "\n" + text)
    if opts.get("yes"):
        say(f"  {ch.id}: rung '{strat.id}' (--yes)\n{text}")
        return True, ""
    if not ask:
        return False, NO_TTY
    say(compact(ch, r, strat, steps))
    while True:
        try:
            got = str(ask(f"Apply this fix ({ch.id}: {strat.id})? [y/N] (d = details):")).strip().lower()
        except EOFError:
            got = ""
        if got not in ("d", "details"):
            return (True, "") if got in ("y", "yes") else (False, "skipped: declined")
        say(text)


def compact(ch, r, strat, steps):
    """the short form of the card shown with the question; the full one is behind 'd' and in the log"""
    from . import cards
    y, o = ("\033[1;38;5;220m", "\033[0m") if sys.stdout.isatty() and not os.environ.get("NO_COLOR") else ("", "")
    cmds = [" ".join(map(str, s.argv)) for s in steps]
    more = [f"      ... and {len(cmds) - 3} more (d shows all)"] if len(cmds) > 3 else []
    risk = (cards.meta(ch.id, strat.id) or {}).get("risks", "")
    return "\n".join(["", f"{y}  ━━━━━━━━━━ YOUR ANSWER IS NEEDED: {ch.id} ━━━━━━━━━━{o}", f"  Problem: {r.reason}", "  Will run:"]
                     + [f"      {c}" for c in cmds[:3]] + more + ([f"  Risk: {risk.split('. ')[0].rstrip('.')}."] if risk else []))


def still_issue(ctx, ch):
    from .core import _execute
    return _execute(ctx, ch).status == ISSUE


def journal(ctx, run, event):
    """one event line in /var/lib/sunshine/care/journal/<run>.jsonl (docs/FRAMEWORK-SPEC.md sec 8); a journal that cannot be written never stops a repair"""
    try:
        p = ctx.p(f"/var/lib/sunshine/care/journal/{run}.jsonl")
        p.parent.mkdir(parents=True, exist_ok=True)
        ev = {"schema": 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "run": run, **event}
        with open(p, "a") as f:
            f.write(json.dumps(ev) + "\n")
    except OSError:
        pass


def apply_fixes(ctx, report, opts, say, ask=None, typed=None):
    """LEGACY executor: sunshine-care's ladder executor replaces it (docs/FRAMEWORK-SPEC.md sec 4, migration step 4); the rungs themselves stay in fixes.py
    and the engine calls them through care_rung. Walk each issue's ladder (fixes.py): try a rung, re-run the check, stop at the first that clears it; the last rung is manual and only prints.
    Returns [{id, result: fixed|failed|skipped|manual|dry-run, strategy, tried:[{strategy, result, why}], steps, manual_steps, why}]."""
    from .fixes import automatic, fixable, ladder
    if ctx.fake and not ctx.stubbed:       # a fake root with the real PATH would run repairs on the real system
        raise SystemExit("sunshine-health: refusing to run repairs on a fake root without SUNSHINE_HEALTH_PATH (command stubs)")
    todo, out = [], []
    run_id = uuid.uuid4().hex[:12]
    for ch in report.checks:
        r = report.results[ch.id]
        if r.status != ISSUE:
            continue
        rungs = ladder(ch, r)
        if fixable(ch, r):
            todo.append((ch, r, rungs))
        else:
            out.append({"id": ch.id, "result": "manual", "why": "no automatic fix: " + r.fix, "steps": [], "manual_steps": rungs[-1].manual, "tried": []})
    if not todo:
        return out
    brief = ask is not None and not opts.get("yes") and not opts.get("dry_run")      # someone is asked: the questions must not drown
    if brief:
        say(f"{len(todo)} problem(s) can be repaired: {', '.join(ch.id for ch, _r, _g in todo)}. You are asked before each one.")
    else:
        say("To repair (each issue has an ordered ladder; the first rung that clears it wins):")
    for ch, r, rungs in [] if brief else todo:
        say(f"  {ch.id} ({r.severity})  [registry fix: {FIX_IDS.get(ch.id, ch.id)}]")
        for n, s in enumerate(rungs, 1):
            if s.manual:
                say(f"      {n}. by hand: {s.manual.splitlines()[0]}")
                continue
            steps, why = prepare(ctx, s, r, opts)
            say(f"      {n}. {s.id}: {s.why}" + ("" if steps else f"   [skipped here: {why}]"))
            for st in steps or []:
                say(f"           {' '.join(map(str, st.argv))}   # {st.why}{'  [needs confirmation]' if st.risky or st.typed else ''}")
    if opts.get("dry_run"):
        say("(dry run: nothing was changed)")
        return out + [{"id": ch.id, "result": "dry-run", "why": "", "steps": [], "tried": [], "manual_steps": rungs[-1].manual} for ch, r, rungs in todo]
    restore = opts.get("restore")      # a retry after the run reuses the restore point of the first repair
    if restore is None and ctx.have("sunshine-snapshot") and not ctx.fake and (opts.get("yes") or ask):     # nothing is changed, not even by a snapshot, before consent
        rc = ctx.run(["sunshine-snapshot", "create", "sunshine-health: before repairs"], 120)
        restore = opts["restore"] = rc.rc == 0
        say("restore point made" if restore else "no restore point could be made (continuing with repairs that do not remove anything)")
        log(ctx, f"restore point rc={rc.rc}")
    for ch, r, rungs in todo:
        rec = {"id": ch.id, "fix_id": FIX_IDS.get(ch.id, ch.id), "steps": [], "result": "failed", "why": "", "tried": [], "strategy": "", "manual_steps": rungs[-1].manual}
        journal(ctx, run_id, {"type": "fix.start", "fix_id": FIX_IDS.get(ch.id, ch.id), "check_ids": [ch.id], "strategies": [s.id for s in rungs]})
        ran = False
        for s in automatic(rungs):
            steps, why = prepare(ctx, s, r, opts)
            if steps is None:
                rec["tried"].append({"strategy": s.id, "result": "not-applicable", "why": why})
                continue
            go, note = gate(ctx, ch, r, s, steps, rungs, opts, say, ask, restore)
            if go:
                state, recs, note = run_steps(ctx, ch.id, steps, {**opts, "yes": True}, ask, typed)      # the card was approved: the steps need no second question
            else:
                state, recs = "skipped", [{"argv": [str(a) for a in st.argv], "rc": None, "note": note} for st in steps[:1]]
                log(ctx, f"{ch.id} rung '{s.id}': {note}")
            rec["steps"] += recs
            rec["tried"].append({"strategy": s.id, "result": state, "why": note})
            journal(ctx, run_id, {"type": "strategy", "fix_id": FIX_IDS.get(ch.id, ch.id), "strategy": s.id, "n": len(rec["tried"]), "of": len(rungs),
                                  "state": {"ok": "succeeded"}.get(state, state), "stderr_tail": note[-200:]})
            if state == "skipped":
                if any(t["result"] == "failed" for t in rec["tried"]):      # an earlier rung failed: that stays the answer
                    rec["why"] += f"; then rung '{s.id}' {note}"
                elif not ran:       # nothing ran yet: the issue is untouched. After a rung that ran, "not fixed" stands
                    rec["result"], rec["why"] = "skipped", note
                break
            if state == "failed":
                rec["why"] = note
                for f in [x["failure"] for x in recs if x.get("failure")]:
                    say(f"      failed: {f}")
                say(f"  {ch.id}: rung '{s.id}' failed ({note}); trying the next")
                continue
            ran = True
            cleared = not still_issue(ctx, ch)
            journal(ctx, run_id, {"type": "verify", "fix_id": FIX_IDS.get(ch.id, ch.id), "check": ch.id, "state": "verified" if cleared else "unverified"})
            if cleared:       # "fixed" is only ever said after the check itself says so
                rec["result"], rec["why"], rec["strategy"] = "fixed", "", s.id
                break
            say(f"  {ch.id}: rung '{s.id}' ran but the check still finds the problem; trying the next")
            rec["tried"][-1]["result"] = "did-not-clear"
            rec["why"] = f"rung '{s.id}' ran, but the check still finds the problem"
        else:
            if rec["result"] == "failed" and not rec["why"]:
                rec["why"] = "no rung could be used here: " + "; ".join(f"{t['strategy']}: {t['why']}" for t in rec["tried"])
        shown = " -> ".join(f"{i} {t['strategy']} {t['result']}" for i, t in enumerate(rec["tried"], 1))
        say(f"  {ch.id}: {shown or 'no rung could run'}")
        journal(ctx, run_id, {"type": "ladder", "fix_id": FIX_IDS.get(ch.id, ch.id), "outcome": [{"strategy": t["strategy"], "state": t["result"]} for t in rec["tried"]]})
        if rec["result"] == "failed":      # every rung failed: the last one is the person's, with the exact commands
            say(f"  {ch.id}: do it by hand:")
            for l in rungs[-1].manual.splitlines():
                say(f"      {l}")
            journal(ctx, run_id, {"type": "manual", "fix_id": FIX_IDS.get(ch.id, ch.id), "steps": rungs[-1].manual.splitlines()})
        out.append(rec)
    return out


def verify(ctx, report, outcomes):
    """Run the repaired checks again; a repair counts as fixed only when its check no longer reports the issue."""
    ids = [o["id"] for o in outcomes if o["result"] in ("fixed", "failed", "skipped")]
    again = run(ctx, [c for c in report.checks if c.id in ids])
    for o in outcomes:
        if o["id"] in again.results:
            r = again.results[o["id"]]
            if r.status != ISSUE:
                o["result"], o["why"] = "fixed", ""
            elif o["result"] == "fixed":
                o["result"] = "failed"
                o["why"] = "the repair ran, but the check still finds the problem: " + r.reason
    return outcomes


# ------------------------------------------------------------------ before / after (used by sunshine-doctor)
def why_open(row, fixes):
    f = fixes.get(row["id"])
    if f and f["result"] in ("failed", "skipped"):
        return ("fix failed: " if f["result"] == "failed" else "fix not applied: ") + (f["why"] or "no reason recorded")
    if row["id"] in RESCUE_ONLY or "rescue" in row["fix"].lower() and not row["auto_fixable"]:
        return "needs the rescue system"
    if row["id"] in REBOOT or "restart" in row["fix"].lower() or "reboot" in row["fix"].lower():
        return "needs a reboot"
    if not row["auto_fixable"]:
        return "needs your decision (no automatic fix)"
    return "still reported after the repair"


def compare(before, after, fixes=None):
    fixes = {f["id"]: f for f in (fixes or [])}
    b = {c["id"]: c for c in before["checks"] if c["status"] == "issue"}
    a = {c["id"]: c for c in after["checks"] if c["status"] == "issue"}
    now = {c["id"]: c for c in after["checks"]}
    fixed = [{"id": i, "severity": b[i]["severity"], "was": b[i]["reason"]} for i in b if i not in a]
    open_ = [{"id": i, "severity": a[i]["severity"], "reason": a[i]["reason"], "why_open": why_open(a[i], fixes)} for i in b if i in a]
    new = [{"id": i, "severity": a[i]["severity"], "reason": a[i]["reason"]} for i in a if i not in b]
    unverified = [{"id": c["id"], "reason": c["reason"]} for c in after["checks"] if c["status"] == "could-not-run"]
    remaining = [x for x in open_ + new if x["severity"] != "info"]
    return {"schema": 1, "found": len(b), "fixed": fixed, "still_open": open_, "new": new, "could_not_verify": unverified,
            "seconds": {"before": before["seconds"], "after": after["seconds"]},
            "remaining_problems": len(remaining), "exit_code": 1 if remaining else 3 if unverified else 0}


def render_compare(cmp_, color=False):
    c = {"g": "\033[32m", "r": "\033[31m", "y": "\033[38;5;220m", "d": "\033[2m", "o": "\033[0m"} if color else {k: "" for k in "grydo"}
    out = [f"{c['y']}☀ Before / after{c['o']}", f"  found {cmp_['found']} issue(s) before; fixed {len(cmp_['fixed'])}; still open {len(cmp_['still_open'])}; new {len(cmp_['new'])}",
           f"  health run before: {cmp_['seconds']['before']:.2f} s, after: {cmp_['seconds']['after']:.2f} s"]
    out += [f"  {c['g']}✔ fixed{c['o']} {x['id']}: {x['was']}" for x in cmp_["fixed"]]
    out += [f"  {c['r']}✘ still open{c['o']} {x['id']} ({x['severity']}): {x['reason']}  {c['d']}→ {x['why_open']}{c['o']}" for x in cmp_["still_open"]]
    out += [f"  {c['y']}+ new{c['o']} {x['id']} ({x['severity']}): {x['reason']}" for x in cmp_["new"]]
    out += [f"  {c['y']}? could not verify{c['o']} {x['id']}: {x['reason']}" for x in cmp_["could_not_verify"]]
    return "\n".join(out)
