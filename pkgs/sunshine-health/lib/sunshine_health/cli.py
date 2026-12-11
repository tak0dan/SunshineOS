# SPDX-License-Identifier: GPL-3.0-or-later
# Derived from garuda-health, Copyright (C) the Garuda Linux developers. See NOTICE.
"""sunshine-health: check, repair, or convert an Arch based system into Sunshine OS.

Exit status: 0 healthy, 1 problems remain (listed), 2 refused or wrong usage, 3 something could not be verified,
130 interrupted.
"""
import argparse
import fcntl
import signal
import sys

from . import __version__
from .checks import CHECKS, Context
from .engine import as_json, check_all, fix_all, print_outcome, print_report, write_health_json
from .pacman import Pacman
from .system import System


def parser():
    p = argparse.ArgumentParser(prog="sunshine-health", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="only look, change nothing (default; with --transform: the plan)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--fix", action="store_true", help="repair, verify every repair, repeat until nothing changes")
    mode.add_argument("--transform", action="store_true", help="convert this Arch based system into Sunshine OS")
    mode.add_argument("--rollback", action="store_true", help="undo the last --transform")
    mode.add_argument("--status", action="store_true", help="state of the last --transform")
    mode.add_argument("--list-checks", action="store_true")
    p.add_argument("--json", action="store_true", help="output in JSON (check only)")
    p.add_argument("--debug", action="store_true", help="timing and skipped checks")
    p.add_argument("--forcetty", action="store_true", help="colour even when not on a terminal")
    p.add_argument("--ignore-live", action="store_true", help="also check a live session")
    p.add_argument("--yes", action="store_true", help="allow fixes that remove packages or snapshots, without asking")
    p.add_argument("--ask", action="store_true", help="ask before every fix")
    p.add_argument("--optional", action="store_true", help="also apply optional (INFO) fixes")
    p.add_argument("--aur", action="store_true", help="allow building missing packages from the AUR")
    p.add_argument("--deep", action="store_true", help="also verify every package file by checksum (slow)")
    p.add_argument("--cpu-temp", action="store_true", help="also check the CPU temperature (can be wrong)")
    p.add_argument("--only", help="comma separated check names")
    p.add_argument("--skip", help="comma separated check names")
    t = p.add_argument_group("--transform")
    t.add_argument("--minimal", action="store_true", help="Sunshine base and tools only, no desktop packages")
    t.add_argument("--hyprland", action="store_true", help="also the Sunshine Hyprland desktop")
    t.add_argument("--repo-url", help="address of the [sunshine] repository")
    t.add_argument("--force-derivative", action="store_true", help="allow an Arch derivative that is not on the list")
    t.add_argument("--accept-branch-switch", action="store_true", help="Manjaro: switch to the Arch repositories")
    t.add_argument("--no-rollback", action="store_true", help="leave a failed conversion as it is")
    p.add_argument("--version", action="version", version=f"sunshine-health {__version__}")
    return p


def lock(sys_):
    path = sys_.path("/run/sunshine-health.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("sunshine-health: another repair or conversion is running")
    return handle


def main(argv=None):
    p = parser()
    opts = p.parse_args(argv)
    if opts.check and (opts.fix or opts.rollback):
        p.error("--check changes nothing: it cannot be combined with --fix or --rollback")
    if opts.json and (opts.fix or opts.transform or opts.rollback):
        p.error("--json works with --check only")
    if opts.list_checks:
        for c in CHECKS:
            print(c.name + (f"  (only with --{c.optin.replace('_', '-')})" if c.optin else ""))
        return 0

    sys_ = System()
    sys_.quiet = False
    ctx = Context(sys_, Pacman(sys_), opts)
    changing = (opts.fix or opts.rollback or (opts.transform and not opts.check))
    from . import transform
    if opts.status:
        return transform.status(ctx)
    if (changing or opts.transform) and not sys_.is_root():
        print("sunshine-health: run this as root (sudo)", file=sys.stderr)
        return 2
    sys_.writable = changing

    def interrupted(_sig, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)

    handle = lock(sys_) if changing else None
    try:
        if opts.rollback:
            return transform.rollback(ctx)
        if opts.transform:
            return transform.run(ctx, plan_only=opts.check)
        if sys_.is_live() and not opts.ignore_live and not opts.json:
            print("This is a live session. Use --ignore-live to check it anyway.")
            return 2 if opts.fix else 0
        report = check_all(ctx)
        if opts.json:
            print(as_json(report))
            return report.exit_code()
        print_report(ctx, report, hint=not opts.fix)
        if not opts.fix:
            return report.exit_code()
        report, fixed, reasons = fix_all(ctx, report)
        print_outcome(ctx, report, fixed, reasons)
        write_health_json(ctx, report)
        return report.exit_code()
    except KeyboardInterrupt:
        print("\nInterrupted. Run the same command again to continue.", file=sys.stderr)
        return 130
    finally:
        if handle:
            handle.close()
