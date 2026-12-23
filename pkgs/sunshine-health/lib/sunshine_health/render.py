# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Text rendering of a report. Replaceable: it only needs the report dict from engine.Report.to_json().

shortcut: the shared TOOLS-UI visual library (docs/tools-style.md of the toolsui branch) did not exist when this was written, so the palette
below copies sunshine-doctor's (sun-yellow headings, green/red/dim marks); swap this one module for the shared renderer when it lands.
"""
import re

PALETTES = {
    True: {"sun": "\033[38;5;220m", "ok": "\033[32m", "bad": "\033[31m", "warn": "\033[38;5;220m", "dim": "\033[2m", "bold": "\033[1m", "off": "\033[0m"},
    False: {k: "" for k in ("sun", "ok", "bad", "warn", "dim", "bold", "off")},
}
MARK = {"ok": "✔", "issue": "✘", "not-applicable": "–", "could-not-run": "?"}
SEVERITY_COLOUR = {"critical": "bad", "high": "bad", "medium": "warn", "low": "warn", "info": "dim"}
LABEL = {"ok": "OK", "issue": "ISSUE", "not-applicable": "NOT APPLICABLE", "could-not-run": "COULD NOT RUN"}


def _wrap(text, indent, width=100):
    words, out, line = text.split(), [], ""
    for w in words:
        if len(line) + len(w) + 1 > width - len(indent) and line:
            out.append(indent + line)
            line = w
        else:
            line = (line + " " + w).strip()
    return out + ([indent + line] if line else [])


def render(rep, color=False, brief=False, only_issues=False, fixing=None):
    c = PALETTES[color]
    out = [f"{c['sun']}{c['bold']}Sunshine OS health report{c['off']}  {c['dim']}(sunshine-health {rep['version']}; {rep['system']['sun'] or 'no sun recorded'}; "
           f"{rep['system']['kind']}; {'deep' if rep['deep'] else 'quick'} run){c['off']}", ""]
    cats = []
    for ch in rep["checks"]:
        if ch["category"] not in cats:
            cats.append(ch["category"])
    shown = 0
    for cat in cats:
        rows = [ch for ch in rep["checks"] if ch["category"] == cat and (not only_issues or ch["status"] in ("issue", "could-not-run"))]
        if not rows:
            continue
        out.append(f"{c['sun']}{c['bold']}☀ {cat.upper()}{c['off']}")
        for ch in rows:
            shown += 1
            st = ch["status"]
            col = {"ok": "ok", "issue": SEVERITY_COLOUR.get(ch["severity"], "bad"), "not-applicable": "dim", "could-not-run": "warn"}[st]
            tag = LABEL[st] + (f" ({ch['severity']})" if st == "issue" else "")
            out.append(f"  {c[col]}{MARK[st]}{c['off']} {c['bold']}{ch['id']}{c['off']}  {ch['name']}  {c[col]}{tag}{c['off']}  {c['dim']}{ch['seconds']:.2f} s{c['off']}")
            if brief:
                out.append(f"      {ch['reason']}")
                continue
            out += _wrap("Examines: " + ch["what"], "      ")
            out += _wrap("Why it matters: " + ch["why"], "      ")
            label = {"ok": "Result", "issue": "Found", "not-applicable": "Not applicable because", "could-not-run": "Could not run because"}[st]
            out += _wrap(f"{label}: {ch['reason']}", "      ")
            for e in ch["evidence"]:
                out += _wrap("· " + e, "        ")
            if st == "issue":
                out += _wrap("Cause: " + ch["cause"], "      ")
                out += _wrap("Fix: " + ch["fix"] + ("  [sunshine-health --fix can apply it]" if ch["auto_fixable"] else "  [no automatic fix: needs you]"), "      ")
            out.append("")
    if not shown:
        out.append("  (no check matched)")
    s = rep["summary"]
    out += ["", f"{c['sun']}{c['bold']}☀ SUMMARY{c['off']}",
            f"  {s['total']} checks: {c['ok']}{s['ok']} ok{c['off']}, {c['bad'] if s['issue'] else ''}{s['issue']} with issues{c['off']}, "
            f"{s['not-applicable']} not applicable, {c['warn'] if s['could-not-run'] else ''}{s['could-not-run']} could not run{c['off']}",
            f"  time: {rep['seconds']:.2f} s ({rep['workers']} checks in parallel); slowest: " + ", ".join(f"{x['id']} {x['seconds']:.2f} s" for x in s["slowest"])]
    issues = [ch for ch in rep["checks"] if ch["status"] == "issue"]
    if issues:
        out.append("  issues found:")
        for ch in sorted(issues, key=lambda x: ("critical", "high", "medium", "low", "info").index(x["severity"])):
            out.append(f"    {c[SEVERITY_COLOUR[ch['severity']]]}{ch['severity']:<8}{c['off']} {ch['id']}: {ch['reason']}")
    nr = [ch for ch in rep["checks"] if ch["status"] == "could-not-run"]
    if nr:
        out.append("  could not be verified (not counted as healthy):")
        out += [f"    {ch['id']}: {ch['reason']}" for ch in nr]
    if rep["summary"]["not-applicable"] and not only_issues:
        out.append("  not applicable here: " + ", ".join(f"{ch['id']}" for ch in rep["checks"] if ch["status"] == "not-applicable"))
    out.append(f"  {c['bold']}{'All checks that could run passed' if not issues and not nr else str(len(issues)) + ' issue(s) to look at'}{c['off']}" + (f" (exit code {rep['exit_code']})"))
    return "\n".join(out)


def strip_ansi(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)
