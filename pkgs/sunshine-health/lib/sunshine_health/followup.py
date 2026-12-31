# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Questions at the terminal, and what happens with the items a repair run left open: retry, look (read-only) or skip.
Nothing here changes the system by itself: a retry goes through the same card and the same [y/N] as the first time."""
import json
import re
import sys
import termios

from .core import ISSUE, _execute

DIFF_HIDDEN = ("shadow", "gshadow")      # password hashes are not put on the screen


def ask(question):
    """One answer from the person. What was typed before the question appeared is thrown away, so it cannot answer it."""
    sys.stdout.flush()
    try:
        termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
    except (termios.error, OSError, ValueError, AttributeError):
        pass
    try:
        return input(f"  {question} ")
    except EOFError:
        return ""


def _clean(text):
    """text of logs and files, without anything that could steer the terminal"""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text))


def _show(ctx, argv, limit=30, ok_codes=(0,)):
    out = [f"  $ {' '.join(argv)}"]
    c = ctx.run(argv, 60)
    lines = _clean(c.out).splitlines()
    if c.rc not in ok_codes:
        return out + [f"      (could not run, exit {c.rc}: {_clean(c.err).strip()[:150]})"]
    if len(lines) > limit:
        out.append(f"      ({len(lines) - limit} earlier line(s) not shown)")
    return out + [f"      {l[:200]}" for l in lines[-limit:]] if lines else out + ["      (nothing)"]


def _top(names):
    count = {}
    for n in names:
        count[n] = count.get(n, 0) + 1
    return ", ".join(f"{_clean(n)} ({k})" for n, k in sorted(count.items(), key=lambda x: -x[1])[:5])


def _journal(ctx, r):
    who = []
    for line in ctx.run(["journalctl", "-p", "3", "-b", "--no-pager", "-q", "-o", "json", "-n", "2000"], 60).out.splitlines():
        try:
            e = json.loads(line)
            who.append(str(e.get("SYSLOG_IDENTIFIER") or e.get("_COMM") or "unknown"))
        except (ValueError, AttributeError):
            continue
    out = ["  These are the error messages the system wrote since it started. Many are harmless and repeat;",
           "  what matters is which program writes most of them and whether something you use misbehaves."]
    if who:
        out.append(f"  Most messages come from: {_top(who)}")
    return out + _show(ctx, ["journalctl", "-p", "3", "-b", "--no-pager", "-q", "-n", "30"])


def _coredumps(ctx, r):
    try:
        rows = json.loads(ctx.run(["coredumpctl", "list", "--since=-7d", "--no-pager", "--json=short"], 60).out)
        who = [str(x.get("exe") or "unknown") for x in rows]
    except (ValueError, TypeError, AttributeError):
        who = []
    out = ["  A crash here means a program stopped unexpectedly and the system kept a record of it.",
           "  If one program appears again and again, update or reinstall it, or report it to its authors."]
    if who:
        out.append(f"  Crashed most often: {_top(who)}")
    return out + _show(ctx, ["coredumpctl", "list", "--since=-7d", "--no-pager"])


def _fragmentation(ctx, r):
    files = [str(ctx.p(e.rsplit(": ", 1)[0])) for e in r.evidence if " extents" in e]
    out = ["  A fragmented file is stored in many separate pieces. That slows a spinning disk; on an SSD it hardly matters,",
           "  and defragmenting costs wear and, on Btrfs, disk space. Nothing is defragmented by looking."]
    return out + (_show(ctx, ["filefrag"] + files) if files else []) + _show(ctx, ["df", "-h", "/", "/home"])


def _pacnew(ctx, r):
    out = ["  An update shipped a new version of a settings file and left yours in place. '-' is your file, '+' the new one.",
           "  To decide file by file, run: sudo sunshine-pacnew review"]
    for new in ctx.run(["find", "/etc", "-xdev", "-name", "*.pacnew"], 60).out.splitlines()[:5]:
        old = new[:-len(".pacnew")]
        if old.rsplit("/", 1)[-1] in DIFF_HIDDEN:
            out.append(f"  {old}: not shown, it holds password hashes")
        else:
            out += _show(ctx, ["diff", "-u", old, new], 40, (0, 1))
    return out


def _restart(ctx, r):
    out = ["  These programs still use a library that the update replaced; they keep the old code until restarted."]
    if r.data.get("safe"):
        out.append(f"  System services that can be restarted: {', '.join(r.data['safe'])}")
    if r.data.get("user_safe"):
        out.append(f"  Services of your session that can be restarted: {', '.join(u for _uid, u in r.data['user_safe'])}")
    if r.data.get("deferred"):
        out.append(f"  Only a restart of the computer renews: {', '.join(r.data['deferred'])}")
    return out


def _reboot(ctx, r):
    return [f"  Upgraded since the computer started: {', '.join(r.data.get('pkgs', []))}",
            "  The new versions are used after the next restart. Restart whenever it suits you; save your work first."]


DETAILS = {"journal-errors": _journal, "coredumps": _coredumps, "fs-fragmentation": _fragmentation, "pacnew": _pacnew,
           "restart-needed": _restart, "reboot-pending": _reboot,
           "failed-units": lambda ctx, r: _show(ctx, ["systemctl", "--failed", "--no-pager"]),
           "journal-size": lambda ctx, r: _show(ctx, ["journalctl", "--disk-usage"])}


def details(ctx, ch, r):
    out = [f"  Why it matters: {ch.why}", f"  Found: {r.reason}"] + [f"      {_clean(e)}" for e in r.evidence]
    out += [f"  Likely cause: {r.cause}", f"  What can be done: {r.fix}"]
    if ch.id in DETAILS:
        return "\n".join(out + DETAILS[ch.id](ctx, r))
    from .cards import meta
    m = meta(ch.id)
    return "\n".join(out + (["  To look closer (read-only):"] + [f"      {l}" for l in m["examine"].splitlines()] if m else []))


def offer(ctx, items, say, question):
    """For each item still open: retry, view or skip (the default). Returns the outcomes of the retries."""
    from .engine import Report, apply_fixes, select, verify
    from .fixes import fixable
    if not items:
        return []
    say(f"\n{len(items)} item(s) are still open. For each one you decide; Enter skips it and changes nothing.")
    retried, opts = {}, {}
    for n, item in enumerate(items, 1):
        ch = select(only=[item["id"]])[0]
        while True:
            ctx._facts.clear()      # what a repair changed must be read again
            r = _execute(ctx, ch)
            if r.status != ISSUE:
                say(f"  {ch.id}: no longer reported")
                break
            can = fixable(ch, r)
            say(f"\n  ━━━ {n} of {len(items)}: {ch.id} ({r.severity}) ━━━\n  {r.reason}")
            got = question(("[r] try the fix again, " if can else "(no automatic fix) ") + "[v] view details, [s] skip (Enter):").strip().lower()
            if got in ("v", "view"):
                say(details(ctx, ch, r))
            elif got in ("r", "retry") and can:
                report = Report(ctx, [ch], {ch.id: r}, 0)
                for o in verify(ctx, report, apply_fixes(ctx, report, opts, say, question)):
                    retried[o["id"]] = o
                    say(f"  {ch.id}: {o['result']}" + (f" ({o['why']})" if o["why"] else ""))
                if retried.get(ch.id, {}).get("result") == "fixed":
                    break
            else:
                break
    return list(retried.values())
