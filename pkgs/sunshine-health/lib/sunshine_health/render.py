# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Text rendering of a report from the report dict of engine.Report.to_json().

With the shared Sunshine UI library (sunshine_ui.py, docs/tools-style.md: the look of sunshine-update) installed, the report is drawn through it,
so headings, marks, colours, night mode, NO_COLOR and pipes behave like every other sunshine tool. Without it (a plain Arch system that only
has this package, or SUNSHINE_HEALTH_PLAIN=1) the small built-in renderer below prints the same content with the doctor's palette.
"""
import io
import os
import re
import sys

from . import texts

PALETTES = {
    True: {"sun": "\033[38;5;220m", "ok": "\033[32m", "bad": "\033[31m", "warn": "\033[38;5;220m", "dim": "\033[2m", "bold": "\033[1m", "off": "\033[0m"},
    False: {k: "" for k in ("sun", "ok", "bad", "warn", "dim", "bold", "off")},
}
MARK = {"ok": "✔", "issue": "✘", "not-applicable": "–", "could-not-run": "?"}
SEVERITY_COLOUR = {"critical": "bad", "high": "bad", "medium": "warn", "low": "warn", "info": "dim"}
LABEL = {"ok": "OK", "issue": "ISSUE", "not-applicable": "NOT APPLICABLE", "could-not-run": "COULD NOT RUN"}


WIDTH = [100]


def _wrap(text, indent, width=None):
    width = width or WIDTH[0]
    words, out, line = text.split(), [], ""
    for w in words:
        if len(line) + len(w) + 1 > width - len(indent) and line:
            out.append(indent + line)
            line = w
        else:
            line = (line + " " + w).strip()
    return out + ([indent + line] if line else [])


def load_ui():
    """the shared library's module, or None"""
    if os.environ.get("SUNSHINE_HEALTH_PLAIN"):
        return None
    for d in (os.environ.get("SUNSHINE_UI_DIR"), "/usr/lib/sunshine", "/usr/local/lib/sunshine"):
        if d and os.path.exists(os.path.join(d, "sunshine_ui.py")):
            sys.path.insert(0, d)
            try:
                import sunshine_ui
                return sunshine_ui
            except Exception:
                return None
            finally:
                sys.path.remove(d)
    return None


class _Tty(io.StringIO):
    def isatty(self):
        return True


def render(rep, color=False, brief=False, only_issues=False, fixing=None):
    rep = texts.localize(rep)
    mod = load_ui()
    return render_shared(mod, rep, color, brief, only_issues) if mod else render_plain(rep, color, brief, only_issues)


SEV_KIND = {"critical": "bad", "high": "bad", "medium": "warn", "low": "warn", "info": "info"}


def render_shared(mod, rep, color, brief, only_issues):
    """The same content as render_plain, drawn with sunshine_ui (sec, item, kv, summary)."""
    out = _Tty() if color else io.StringIO()
    env = dict(os.environ)
    if color:
        env.pop("NO_COLOR", None)
        env["TERM"] = env.get("TERM") if env.get("TERM") not in (None, "dumb") else "xterm-256color"
    ui = mod.Ui(stream=out, env=env)
    pad = "      "
    WIDTH[0] = max(50, min(100, ui.width() - 1)) if color else 100          # a terminal narrower than 100 columns gets narrower lines
    ui.sec("Sunshine OS health report")
    ui.kv("version", f"sunshine-health {rep['version']}")
    ui.kv("system", f"{rep['system']['sun'] or 'no sun recorded'}; {rep['system']['kind']}; {'deep' if rep['deep'] else 'quick'} run")
    cats = []
    for ch in rep["checks"]:
        if ch["category"] not in cats:
            cats.append(ch["category"])
    for cat in cats:
        rows = [ch for ch in rep["checks"] if ch["category"] == cat and (not only_issues or ch["status"] in ("issue", "could-not-run"))]
        if not rows:
            continue
        ui.sec(cat.upper())
        for ch in rows:
            st = ch["status"]
            kind = {"ok": "ok", "not-applicable": "info", "could-not-run": "warn"}.get(st) or SEV_KIND[ch["severity"]]
            tag = LABEL[st] + (f" ({ch['severity']})" if st == "issue" else "")
            ui.item(kind, f"{ch['id']}  {ch['name']}  {tag}  {ch['seconds']:.2f} s")
            if brief:
                ui._print(pad + ch["reason"])
                continue
            label = {"ok": "Result", "issue": "Found", "not-applicable": "Not applicable because", "could-not-run": "Could not run because"}[st]
            for l in _wrap(texts.ui("Examines: ") + ch["what"], pad) + _wrap(texts.ui("Why it matters: ") + ch["why"], pad):
                ui._print(ui.paint("dim", l))
            lines = _wrap(f"{label}: {ch['reason']}", pad)
            for e in ch["evidence"]:
                lines += _wrap("· " + e, pad + "  ")
            if st == "issue":
                lines += _wrap("Cause: " + ch["cause"], pad)
                lines += _wrap("Fix: " + ch["fix"] + ("  [sunshine-health --fix can apply it]" if ch["auto_fixable"] else "  [no automatic fix: needs you]"), pad)
            for l in lines:
                ui._print(l)
    s = rep["summary"]
    ui.sec("SUMMARY")
    ui._print(f"  {s['total']} checks: {s['ok']} ok, {s['issue']} with issues, {s['not-applicable']} not applicable, {s['could-not-run']} could not run")
    ui._print(f"  time: {rep['seconds']:.2f} s ({rep['workers']} checks in parallel); slowest: " + ", ".join(f"{x['id']} {x['seconds']:.2f} s" for x in s["slowest"]))
    issues = [ch for ch in rep["checks"] if ch["status"] == "issue"]
    if issues:
        ui._print("  issues found:")
    for ch in sorted(issues, key=lambda x: ("critical", "high", "medium", "low", "info").index(x["severity"])):
        ui.item(SEV_KIND[ch["severity"]], f"{ch['severity']:<8} {ch['id']}: {ch['reason']}")
    nr = [ch for ch in rep["checks"] if ch["status"] == "could-not-run"]
    if nr:
        ui._print("  could not be verified (not counted as healthy):")
        for ch in nr:
            ui.warn(f"{ch['id']}: {ch['reason']}")
    if s["not-applicable"] and not only_issues:
        ui._print("  not applicable here: " + ", ".join(ch["id"] for ch in rep["checks"] if ch["status"] == "not-applicable"))
    sev = lambda *k: sum(1 for ch in issues if ch["severity"] in k)
    ui.summary(ok=s["ok"], warn=sev("medium", "low", "info") + s["could-not-run"], fail=sev("critical", "high"))
    ui._print(f"  exit code {rep['exit_code']}")
    return out.getvalue().rstrip("\n")


def render_plain(rep, color=False, brief=False, only_issues=False):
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
            out += _wrap(texts.ui("Examines: ") + ch["what"], "      ")
            out += _wrap(texts.ui("Why it matters: ") + ch["why"], "      ")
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
