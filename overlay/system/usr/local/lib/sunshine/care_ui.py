"""Presentation of the Sunshine Care framework (docs/FRAMEWORK-SPEC.md sections 2 and 7): turns the engine's final document and NDJSON events into
the first-aid timeline - what is wrong, why, what was tried, what worked, what to do by hand - the restart words, and a report without personal data.
Used by `sunshine-care` (the engine's CLI) and by `sunshine-care-show`. Only the public sunshine_ui API is used; every text goes through tr()
(en/uk/es/fr). Producers send i18n keys (care.<area>.<id>) plus args and may add an English `text`; unknown keys fall back to that text."""
import json
import os
import re
import socket

try:
    import i18n
    tr = i18n.tr
except Exception:       # no word list: English is the message
    def tr(text):
        return text

BAD = ("high", "critical")
OKS = ("succeeded", "verified")
MARK = {"succeeded": "✔", "verified": "✔", "failed": "✘", "timed-out": "✘", "unverified": "✘", "running": "↺", "pending": "·", "skipped": "·",
        "manual": "!", "rolled-back": "↺", "cancelled": "·"}
COLOR = {"succeeded": "ok", "verified": "ok", "failed": "bad", "timed-out": "bad", "unverified": "bad", "running": "title", "manual": "title"}
# state word shown after a rung; tr() literals so the translation test sees them
WORD = {"succeeded": lambda: tr("worked"), "verified": lambda: tr("worked and checked"), "failed": lambda: tr("failed"),
        "timed-out": lambda: tr("took too long"), "unverified": lambda: tr("ran, but the problem is still there"),
        "skipped": lambda: tr("not needed"), "manual": lambda: tr("needs you"), "rolled-back": lambda: tr("undone"), "cancelled": lambda: tr("cancelled")}
SKIP_WHY = {"needs-yes": lambda: tr("needs your confirmation"), "no-tty": lambda: tr("needs a terminal"), "not-applicable": lambda: tr("does not apply here"),
            "dry-run": lambda: tr("dry run, nothing changed"), "policy": lambda: tr("not allowed by your settings"),
            "earlier-strategy-worked": lambda: tr("not needed")}
# hero line per run status (section 2) in plain words
HERO = {"idle": lambda: tr("Nothing is happening."), "success": lambda: tr("Everything looks healthy."),
        "success-with-warnings": lambda: tr("All done, with a few things worth a look."),
        "needs-reboot": lambda: tr("Restart the computer to finish. Parts of the new system are not in use yet."),
        "needs-restart": lambda: tr("Some programs still use old files. Restart them, or log out and back in."),
        "needs-logout": lambda: tr("Log out and back in to finish."), "needs-attention": lambda: tr("One thing needs you. The steps are below."),
        "failed": lambda: tr("Some things are still broken."), "rolled-back": lambda: tr("The change did not work and was undone."),
        "offline": lambda: tr("No network. Only what works offline was done.")}


def _p(ui, line):
    ui._print(line)


def _dim(ui, text):
    return ui.paint("dim", text)


def text_of(item, key="text_key"):
    """The user text of an event or document part: the key translated, else the producer's English text, else the key itself."""
    t = tr(item[key]) if item.get(key) else ""
    if (not t or t == item.get(key)) and item.get("text"):
        t = tr(item["text"])
    t = t or item.get(key) or ""
    try:
        return t % tuple(item["args"]) if isinstance(item.get("args"), list) else t.format(**item["args"]) if item.get("args") else t
    except (KeyError, IndexError, TypeError, ValueError):
        return t


def rung_line(ui, n, r):
    st = r.get("state", "pending")
    tail = " - " + WORD[st]() if st in WORD else ""
    if st == "skipped" and r.get("skipped_why") in SKIP_WHY:
        tail = " - " + SKIP_WHY[r["skipped_why"]]()
    if st in ("failed", "timed-out") and (r.get("error") or r.get("stderr_tail")):
        tail = " - " + str(r.get("error") or r.get("stderr_tail")).strip().splitlines()[-1][:80]
    secs = " (%.1fs)" % r["seconds"] if r.get("seconds") else ""
    return "      %s %s %s%s%s" % (ui.paint(COLOR.get(st, "dim"), MARK.get(st, "·")), "%d." % n if n else "·", r.get("label") or r.get("strategy", "?"), tail, _dim(ui, secs))


def ladder(ui, rungs):
    """The fallback ladder, honest: every strategy with its own result and, when it failed, the reason."""
    for n, r in enumerate(rungs, 1):
        _p(ui, rung_line(ui, n, r))


def manual_steps(ui, steps):
    _p(ui, "    " + ui.paint("title", tr("What you can do yourself:")))
    for s in steps:
        cmd = s if isinstance(s, str) else s.get("command")
        if not isinstance(s, str) and (s.get("text_key") or s.get("text")):
            _p(ui, "      " + text_of(s))
        if cmd:
            _p(ui, "      $ " + cmd)
        if not isinstance(s, str) and s.get("why"):
            _p(ui, "        " + _dim(ui, s["why"]))


def issue_card(ui, check, fix=None):
    """One check that found a problem, with the fix that was tried for it."""
    name = check.get("name") or check.get("id", "?")
    st = fix.get("state") if fix else None
    if check.get("result") == "could-not-run":
        ui.warn(name + " - " + tr("could not be checked"))
        if check.get("error"):
            _p(ui, "    " + _dim(ui, str(check["error"])))
        return
    if st in OKS:
        ui.fixed(name)
    elif st in ("failed", "unverified", "timed-out") or check.get("severity") in BAD:
        ui.bad(name)
    else:
        ui.warn(name)
    why = check.get("why") or check.get("cause")
    if why:
        _p(ui, "    " + _dim(ui, tr("Why it matters:")) + " " + str(why))
    for e in (check.get("evidence") or [])[:3]:
        _p(ui, "    " + _dim(ui, tr("Seen:")) + " " + str(e))
    if fix and fix.get("ladder"):
        _p(ui, "    " + _dim(ui, tr("What I tried:")))
        ladder(ui, fix["ladder"])
    if fix and fix.get("manual") and st not in OKS:
        manual_steps(ui, fix["manual"])
    elif not fix and check.get("fix_id"):
        _p(ui, "    " + _dim(ui, tr("To repair it:")) + " sunshine-care fix --id " + check["fix_id"])


def restart_notice(ui, doc):
    """Plain words: restart the computer, log out and back in, or restart some programs."""
    rb = doc.get("reboot")
    rs = doc.get("restart") or {}
    if (isinstance(rb, dict) and rb.get("needed")) or rb is True or rs.get("reboot"):
        ui.warn(HERO["needs-reboot"]())
    elif rs.get("logout"):
        ui.warn(HERO["needs-logout"]())
    names = [s.get("unit", s) if isinstance(s, dict) else s for s in rs.get("services") or []]
    if names:
        ui.info(tr("Some programs still use old files:") + " " + ", ".join(names) + ". " + tr("Restart them, or log out and back in."))


def counts(doc):
    c = doc.get("counts") or {}
    done = {f.get("fix_id") for f in doc.get("fixes", []) if f.get("state") in OKS}
    issues = [x for x in doc.get("checks", []) if x.get("result") == "issue" and x.get("fix_id") not in done]     # a fixed problem is no longer a problem
    return {"ok": c.get("ok", sum(1 for x in doc.get("checks", []) if x.get("result") == "ok")),
            "warn": sum(1 for x in issues if x.get("severity") not in BAD) if "checks" in doc else c.get("issue", 0),
            "fail": sum(1 for x in issues if x.get("severity") in BAD) + c.get("failed", 0),
            "fixed": c.get("fixed", sum(1 for f in doc.get("fixes", []) if f.get("state") in OKS))}


def render(ui, doc, title=None):
    """The whole result: heading, one card per problem, restore point, restart notice, counts and the next step. Returns the exit code."""
    verb = doc.get("verb")
    ui.sec(title or {"update": "Updating the system", "fix": "First aid", "check": "Health check"}.get(verb, "System status"))
    fixes = {f.get("fix_id"): f for f in doc.get("fixes", [])}
    shown = 0
    for c in doc.get("checks", []):
        if c.get("result") in ("issue", "could-not-run"):
            issue_card(ui, c, fixes.get(c.get("fix_id")))
            shown += 1
    have = {c.get("fix_id") for c in doc.get("checks", [])}
    for f in doc.get("fixes", []):      # a fix whose check is not in the document (e.g. `fix --id`): the card is built from the fix itself
        if f.get("fix_id") not in have:
            issue_card(ui, {"name": f.get("name") or f.get("fix_id"), "result": "issue", "severity": f.get("severity")}, f)
            shown += 1
    st = doc.get("status")
    if not shown and st in (None, "success", "idle"):
        ui.lead_ok(HERO["success"]())
    elif st in HERO and st not in ("success", "needs-reboot", "needs-logout", "needs-restart"):
        _p(ui, HERO[st]())
    tx = (doc.get("transaction") or {}).get("restore_point")
    if tx and tx.get("kind") != "none":
        ui.info(tr("Restore point made:") + " " + str(tx.get("id", "")) + " - " + tr("you can go back to it with sunshine-care rollback."))
    restart_notice(ui, doc)
    c = counts(doc)
    ui.summary(ok=c["ok"], warn=c["warn"], fail=c["fail"], fixed=c["fixed"])
    if c["fail"] or st == "failed":
        _p(ui, tr("To ask for help, share the report: sunshine-care report --share"))
    return doc.get("exit", 1 if c["fail"] else 0)


def event(ui, ev):
    """One live line per engine event; nothing is redrawn, so it never flickers and reads well in a log."""
    t = ev.get("type")
    if t == "check.result" and ev.get("result") in ("issue", "could-not-run"):
        (ui.bad if ev.get("severity") in BAD else ui.warn)(ev.get("name") or ev.get("id", ""))
    elif t == "fix.start":
        _p(ui, "\n  " + ui.paint("title", tr("Repairing:") + " " + ev.get("fix_id", "")))
    elif t == "strategy" and ev.get("state") != "pending":
        _p(ui, rung_line(ui, ev.get("n"), dict(ev, label=ev.get("label") or ev.get("strategy"), error=ev.get("stderr_tail"), seconds=ev.get("duration_s"))))
    elif t == "verify":
        (ui.fixed if ev.get("state") == "verified" else ui.bad)(tr("Checked again:") + " " + ev.get("check", ""))
    elif t == "manual":
        manual_steps(ui, ev.get("steps", []))
    elif t == "update.stage" and ev.get("state") in ("running", "failed", "succeeded"):
        _p(ui, "  %s %s" % (ui.paint(COLOR.get(ev["state"], "dim"), MARK.get(ev["state"], "·")), ev.get("stage", "")))
    elif t == "notice":
        {"error": ui.bad, "warn": ui.warn}.get(ev.get("level"), ui.info)(text_of(ev))
    elif t == "restart":
        restart_notice(ui, {"restart": ev, "reboot": ev.get("reboot")})
    elif t == "preflight":
        for i in ev.get("items", []):
            if i.get("action") in ("restored", "installed", "degraded"):
                msg = "%s: %s" % (i.get("need"), {"restored": tr("restored"), "installed": tr("installed"), "degraded": tr("not available, continuing without")}[i["action"]])
                ui.info(msg)


def stream(ui, lines):
    """Render NDJSON lines live; returns the final document (a line without `type`, else the run.end fields) or None."""
    doc = None
    lines = list(lines)
    try:                    # one pretty-printed document instead of NDJSON
        whole = json.loads("\n".join(lines))
        lines = [json.dumps(whole)] if isinstance(whole, dict) else lines
    except ValueError:
        pass
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("type"):
            event(ui, ev)
            if ev["type"] == "run.end":
                doc = dict(doc or {}, **{k: v for k, v in ev.items() if k in ("status", "exit", "counts", "timings")})
        else:
            doc = ev
    return doc


def adapt_health(h):
    """Fallback without the engine: the `sunshine-health --json` document (schema 1) in the shape of section 7.3."""
    checks = [{"id": c["id"], "name": c["name"], "result": c["status"], "severity": c.get("severity"), "why": c.get("why"),
               "evidence": c.get("evidence") or [], "error": c.get("reason"), "fix_id": c["id"]} for c in h.get("checks", []) if c.get("status") in ("issue", "could-not-run")]
    fixes = [{"fix_id": c["id"], "state": "manual", "ladder": [], "manual": [c["fix"]]} for c in h.get("checks", []) if c.get("status") == "issue" and c.get("fix")]
    bad = any(c["severity"] in BAD for c in checks)
    return {"schema": 1, "verb": "check", "status": "failed" if bad else "success-with-warnings" if checks else "success",
            "counts": {"ok": h.get("summary", {}).get("ok", 0)}, "checks": checks, "fixes": fixes}


def scrub(text, extra=()):
    """Remove what identifies the person or the machine: home path, user and host names, emails, IP and MAC addresses, UUIDs, serials."""
    names = {os.path.expanduser("~"), os.environ.get("USER", ""), os.environ.get("LOGNAME", ""), socket.gethostname()}
    for n in sorted((n for n in names | set(extra) if len(n) > 2 and n != "/"), key=len, reverse=True):
        text = text.replace(n, "<removed>")
    text = re.sub(r"/home/[^/\s]+", "/home/<user>", text)
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "<email>", text)
    text = re.sub(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b", "<mac>", text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "<ip>", text)
    text = re.sub(r"\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b", "<uuid>", text)
    return re.sub(r"(?i)(serial(?: number)?\s*[:=]\s*)\S+", r"\1<removed>", text)


def report(doc, version=""):
    """Plain text a person may paste into a forum or a bug report: no personal data."""
    out = ["Sunshine Care report" + (" " + version if version else ""), "status: %s" % doc.get("status", "?")]
    fixes = {f.get("fix_id"): f for f in doc.get("fixes", [])}
    for c in doc.get("checks", []):
        if c.get("result") not in ("issue", "could-not-run"):
            continue
        out.append("- %s [%s] %s" % (c.get("id"), c.get("severity") or c.get("result"), c.get("name", "")))
        out += ["    seen: %s" % e for e in c.get("evidence") or []]
        for n, r in enumerate((fixes.get(c.get("fix_id")) or {}).get("ladder") or [], 1):
            out.append("    %d. %s: %s%s" % (n, r.get("strategy"), r.get("state"), " - " + str(r["error"]) if r.get("error") else ""))
    return scrub("\n".join(out)) + "\n"
