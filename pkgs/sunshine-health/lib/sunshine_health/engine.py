# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Selecting and running checks, the report structure, repairs, and the before/after comparison."""
import json
import os
import sys
import time

from . import __version__
from .core import ERROR, ISSUE, NA, OK, REGISTRY, SEVERITIES, Ctx, run_checks

WORKERS = 8
STATE = "/var/lib/sunshine/health"
RESCUE_ONLY = {"fs-offline-check"}
REBOOT = {"running-kernel", "initramfs"}


def load_checks():
    from . import checks_pkg, checks_sun, checks_sys, fs  # noqa: F401  (registering is the import's job)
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
                         "severity": r.severity, "cause": r.cause, "fix": r.fix, "auto_fixable": bool(r.auto and r.status == ISSUE and ch.plan),
                         "seconds": r.seconds})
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


def apply_fixes(ctx, report, opts, say, ask=None, typed=None):
    """Run the repair steps of the issues found. Returns [{id, steps:[{argv, rc, note}], result: fixed|failed|skipped|manual, why}]."""
    if ctx.fake and not ctx.stubbed:       # a fake root with the real PATH would run repairs on the real system
        raise SystemExit("sunshine-health: refusing to run repairs on a fake root without SUNSHINE_HEALTH_PATH (command stubs)")
    todo = []
    for ch in report.checks:
        r = report.results[ch.id]
        if r.status == ISSUE and ch.plan and r.auto:
            steps = ch.plan(ctx, r)
            if steps:
                todo.append((ch, r, steps))
    out = []
    manual = [ch for ch in report.checks if report.results[ch.id].status == ISSUE and not (ch.plan and report.results[ch.id].auto)]
    for ch in manual:
        out.append({"id": ch.id, "result": "manual", "why": "no automatic fix: " + report.results[ch.id].fix, "steps": []})
    if not todo:
        return out
    say("To repair:")
    for ch, r, steps in todo:
        say(f"  {ch.id} ({r.severity})")
        for s in steps:
            say(f"      {' '.join(map(str, s.argv))}   # {s.why}{'  [needs confirmation]' if s.risky or s.typed else ''}")
    if opts.get("dry_run"):
        say("(dry run: nothing was changed)")
        return out + [{"id": ch.id, "result": "dry-run", "why": "", "steps": [{"argv": [str(a) for a in s.argv], "rc": None, "note": "not run"} for s in steps]} for ch, r, steps in todo]
    if ctx.have("sunshine-snapshot") and not ctx.fake:
        rc = ctx.run(["sunshine-snapshot", "create", "sunshine-health: before repairs"], 120)
        say("restore point made" if rc.rc == 0 else "no restore point could be made (continuing with repairs that do not remove anything)")
        log(ctx, f"restore point rc={rc.rc}")
    for ch, r, steps in todo:
        rec = {"id": ch.id, "steps": [], "result": "fixed", "why": ""}
        for s in steps:
            argv = [str(a) for a in s.argv]
            note = ""
            if s.device and is_mounted(ctx, s.device):
                note = f"refused: {s.device} is mounted; this repair only runs on an unmounted device (sunshine-rescue from the live medium)"
            elif s.typed:
                got = (typed or "").strip() if typed else (ask(f"type '{s.typed}' to run it") if ask else "")
                if got != s.typed:
                    note = f"skipped: the confirmation text '{s.typed}' was not typed"
            elif s.risky and not opts.get("yes") and not (ask and ask(f"run {' '.join(argv)}? [y/N]").lower() == "y"):
                note = "skipped: needs confirmation (run in a terminal, or add --yes)"
            elif opts.get("ask") and ask and ask(f"run {' '.join(argv)}? [y/N]").lower() != "y":
                note = "skipped: declined"
            if note:
                rec["steps"].append({"argv": argv, "rc": None, "note": note})
                rec["result"], rec["why"] = "skipped", note
                log(ctx, f"{ch.id} {' '.join(argv)}: {note}")
                break
            c = ctx.run(argv, 900)
            if c.rc == 0:
                record_schedule(ctx, s)
            rec["steps"].append({"argv": argv, "rc": c.rc, "note": (c.err or c.out).strip()[:200]})
            log(ctx, f"{ch.id} {' '.join(argv)} rc={c.rc} {(c.err or c.out).strip()[:200]!r}")
            if c.rc != 0:
                rec["result"], rec["why"] = "failed", f"{' '.join(argv)} exited {c.rc}: {(c.err or c.out).strip()[:150]}"
                break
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
