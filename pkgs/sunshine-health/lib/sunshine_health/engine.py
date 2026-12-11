# SPDX-License-Identifier: GPL-3.0-or-later
# Derived from garuda-health, Copyright (C) the Garuda Linux developers. See NOTICE.
"""Run checks, apply fixes until nothing changes any more, and say exactly what is left."""
import json
import sys
import time

from .checks import CHECKS, FixError, Issue, NotApplicable, Severity, STATE

MAX_ROUNDS = 8


def selected(ctx):
    only = set(filter(None, (ctx.opts.only or "").split(",")))
    skip = set(filter(None, (ctx.opts.skip or "").split(",")))
    unknown = (only | skip) - {c.name for c in CHECKS}
    if unknown:
        raise SystemExit(f"sunshine-health: unknown check: {', '.join(sorted(unknown))} (see --list-checks)")
    for c in CHECKS:
        if (only and c.name not in only) or c.name in skip or (c.optin and not getattr(ctx.opts, c.optin)):
            continue
        yield c


def run_check(ctx, c):
    """(issues, not_applicable_reason, error)"""
    if c.sunshine and not ctx.sunshine:
        return [], "only on Sunshine OS", None
    try:
        return c.func(ctx), None, None
    except NotApplicable as e:
        return [], str(e), None
    except Exception as e:           # a check that cannot answer is a finding of its own, never silence
        return [], None, f"{type(e).__name__}: {e}"


class Report:
    def __init__(self):
        self.issues = []             # (check name, Issue)
        self.skipped = []            # (check name, reason)
        self.unverified = []         # (check name, error)
        self.run = 0
        self.seconds = 0.0

    @property
    def problems(self):
        return [(n, i) for n, i in self.issues if i.severity > Severity.INFO]

    def exit_code(self):
        return 1 if self.problems else 3 if self.unverified else 0


def check_all(ctx):
    report = Report()
    start = time.time()
    ctx.sunshine = ctx.sys.is_sunshine()
    for c in selected(ctx):
        t = time.time()
        issues, na, error = run_check(ctx, c)
        if ctx.opts.debug:
            print(f"{c.name}: {time.time() - t:.2f}s {error or na or len(issues)}", file=sys.stderr)
        if error:
            report.unverified.append((c.name, error))
        elif na:
            report.skipped.append((c.name, na))
        else:
            report.run += 1
            report.issues += [(c.name, i) for i in issues]
    if not ctx.sunshine and not ctx.opts.only:
        name = ctx.sys.os_release().get("PRETTY_NAME", "unknown system")
        report.issues.append(("distribution", Issue(
            Severity.HIGH, f"This is not Sunshine OS ({name}); sunshine-health --transform converts it", None,
            key="distribution")))
    report.seconds = time.time() - start
    return report


# ---------------------------------------------------------------- output
COLOURS = {"CRITICAL": "\033[91m", "HIGH": "\033[31m", "LOW": "\033[33m", "INFO": "\033[34m",
           "RESET": "\033[0m", "GREEN": "\033[32m"}


def colour(ctx, name):
    return COLOURS[name] if ctx.opts.forcetty or sys.stdout.isatty() else ""


def print_report(ctx, report, hint=True):
    c = lambda n: colour(ctx, n)
    total = report.run + len(report.skipped) + len(report.unverified)
    print(f"{c('INFO')}--- System Health Check Report ---{c('RESET')}")
    print(f"{c('GREEN')}{report.run}/{total} checks run in {report.seconds:.2f} seconds "
          f"({len(report.skipped)} not applicable){c('RESET')}")
    print(f"{c('GREEN')}sunshine-health, derived from garuda-health{c('RESET')}")
    for severity in sorted(Severity, reverse=True):
        found = [i for _, i in report.issues if i.severity == severity]
        if found:
            print(f"\n{c(severity.name)}--- {severity.name} ---{c('RESET')}")
            for i in found:
                print(f" - {i.description}{' (fix available)' if i.fix else ''}")
    if report.unverified:
        print(f"\n{c('HIGH')}--- COULD NOT BE VERIFIED ---{c('RESET')}")
        for name, error in report.unverified:
            print(f" - {name}: {error}")
    if ctx.opts.debug:
        for name, reason in report.skipped:
            print(f"   skipped {name}: {reason}")
    if report.exit_code() == 0:
        print("\nSystem health check passed. No issues found.")
    if hint and any(i.fix for _, i in report.issues):
        print(f"{c('INFO')}Run sunshine-health --fix to apply fixes.{c('RESET')}")


def as_json(report):
    out = {}
    for severity in sorted(Severity, reverse=True):
        found = [{"description": i.description, "fix_available": i.fix is not None}
                 for _, i in report.issues if i.severity == severity]
        if found:
            out[severity.name] = found
    if report.unverified:
        out["UNVERIFIED"] = [{"description": f"{n}: {e}", "fix_available": False} for n, e in report.unverified]
    return json.dumps(out, indent=2)


# ---------------------------------------------------------------- fixing
def ask(question):
    if not sys.stdin.isatty():
        return False
    try:
        return input(question + " [y/N]: ").strip().lower() == "y"
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def permitted(ctx, i, answers):
    """May this fix run? Asked once per problem."""
    k = i.key
    if k not in answers:
        o, consent = ctx.opts, i.fix.consent
        if o.ask or consent == "ask":
            answers[k] = ask(f"Fix \"{i.description}\"?")
        elif consent == "risky":
            answers[k] = o.yes or ask(f"This removes something. Fix \"{i.description}\"?")
        elif i.severity == Severity.INFO:
            answers[k] = o.optional or ask(f"Optional: fix \"{i.description}\"?")
        else:
            answers[k] = True
    return answers[k]


def recheck(ctx, name, key):
    """The issue with this key if it is still there. A check that fails now counts as still there."""
    c = next(c for c in CHECKS if c.name == name)
    ctx.sunshine = ctx.sys.is_sunshine()
    issues, na, error = run_check(ctx, c)
    if error or na:          # a check that cannot answer has not confirmed anything
        return Issue(Severity.HIGH, f"{name} could not be re-checked: {error or na}", key=key)
    return next((i for i in issues if i.key == key), None)


def fix_all(ctx, report):
    """Rounds of check and fix until a round changes nothing. Returns (final report, fixed descriptions, why-not by key)."""
    answers, reasons, fixed = {}, {}, {}
    tried = {}
    seen = set()
    for round_no in range(1, MAX_ROUNDS + 1):
        todo = [(n, i) for n, i in report.issues if i.fix and permitted(ctx, i, answers)
                and tried.get((n, i.key), 0) < len(i.fix.strategies)]
        if not todo:
            break
        todo.sort(key=lambda x: x[1].fix.priority, reverse=True)
        ctx.sys.log(f"\n--- Applying fixes (round {round_no}) ---")
        progressed = False
        for name, first in todo:
            current = recheck(ctx, name, first.key)
            if current is None:
                fixed[first.key] = first.description
                progressed = True
                continue
            if not current.fix:
                continue
            ctx.sys.log(f'Fixing "{current.description}":')
            while tried.get((name, first.key), 0) < len(current.fix.strategies):
                strategy = current.fix.strategies[tried.get((name, first.key), 0)]
                tried[(name, first.key)] = tried.get((name, first.key), 0) + 1
                try:
                    ctx.sys.log("  " + strategy(ctx, current))
                except FixError as e:
                    reasons[first.key] = str(e)
                    ctx.sys.log(f"  failed: {e}")
                except Exception as e:
                    reasons[first.key] = f"{type(e).__name__}: {e}"
                    ctx.sys.log(f"  failed with an unexpected error: {reasons[first.key]}")
                after = recheck(ctx, name, first.key)
                if after is None:
                    fixed[first.key] = first.description
                    progressed = True
                    ctx.sys.log("  verified: fixed")
                    break
                reasons.setdefault(first.key, "the fix reported success but the problem is still there")
                ctx.sys.log("  verified: still broken")
                current = after if after.fix else current
        report = check_all(ctx)
        state = (frozenset((n, i.key) for n, i in report.issues), frozenset(report.unverified))
        if state in seen:
            break
        seen.add(state)
        if progressed:
            tried = {k: v for k, v in tried.items() if k[0] in dict(report.skipped)}      # what failed may work now
    for name, i in report.issues:
        if i.fix and answers.get(i.key) is False:
            reasons[i.key] = "needs your consent (run at a terminal" + \
                             (", or with --yes)" if i.fix.consent == "risky" else
                              ", or with --optional)" if i.severity == Severity.INFO else ")")
    still = {i.key for _, i in report.issues}
    skipped = dict(report.skipped)
    for name, key in tried:      # tried, then the check stopped applying: say so instead of dropping it
        if name in skipped and key not in still and key not in fixed:
            report.unverified.append((name, f"cannot be re-checked: {skipped[name]}"))
    return report, [d for k, d in fixed.items() if k not in still], reasons


def print_outcome(ctx, report, fixed, reasons):
    print()
    print_report(ctx, report, hint=False)
    if fixed:
        print("\n--- Fixed and verified ---")
        for d in fixed:
            print(" + " + d)
    left = report.problems
    if left or report.unverified:
        print("\n--- STILL NOT SOLVED ---")
        for _name, i in left:
            why = reasons.get(i.key) or ("no automatic fix: needs you" if not i.fix else "")
            print(f" ! [{i.severity.name}] {i.description}" + (f"\n     {why}" if why else ""))
        for name, error in report.unverified:
            print(f" ? {name}: {error}")


def write_health_json(ctx, report):
    """The file the Sunshine update tray widget reads."""
    first = ";".join(i.description for _, i in report.problems[:3])
    ctx.sys.write(f"{STATE}/health.json", json.dumps({
        "problems": len(report.problems) + len(report.unverified),
        "warnings": sum(1 for _, i in report.issues if i.severity == Severity.INFO),
        "first": first, "checked": int(time.time())}) + "\n", mode=0o644)
