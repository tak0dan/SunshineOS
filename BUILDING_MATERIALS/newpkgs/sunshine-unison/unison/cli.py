"""Command line. Run without arguments for help."""
from __future__ import annotations

import argparse
import json
import sys

from .catalogue import UnisonError
from .engine import Engine


def show_value(v):
    return ("on" if v else "off") if isinstance(v, bool) else str(v)


def print_status(e):
    print("Stacks (the higher one wins):")
    for i, s in enumerate(e.stacks, 1):
        print(f"  {i}. {s['name']}{'' if s.get('enabled', True) else '  (off)'}   [{', '.join(s['members']) or 'no programs'}]")
        for key, value in sorted(s["settings"].items()):
            print(f"       {key:<28} {show_value(value)}")
    for c in e.conflicts():
        lost = ", ".join(f"{n} ({show_value(v)})" for n, v in c["shadowed"])
        print(f"  note: {c['member']} {c['key']} = {show_value(c['value'])} from '{c['winner']}', over {lost}")


def print_plan(e, changes, skipped, verbose=False):
    if not changes:
        print("Nothing to change.")
    for c in changes:
        print(f"  {c['member']:<9} {c['label']:<28} {c['old'] if c['old'] is not None else '(not set)'} -> {c['new']}   [{c['stack']}]")
    quiet = [s for s in skipped if verbose or "no such setting" not in s["reason"]]
    for s in quiet:
        print(f"  skipped   {s['member']} {s['key']}: {s['reason']}")


def parser():
    p = argparse.ArgumentParser(prog="sunshine-unison", description="One set of settings for many desktops.")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("status", help="stacks, their settings and who wins")
    sub.add_parser("programs", help="the programs that can join a stack")
    s = sub.add_parser("settings", help="the shared settings")
    s.add_argument("program", nargs="?")
    st = sub.add_parser("stack", help="add, remove, rename, move, enable, disable")
    st.add_argument("action", choices=["add", "remove", "rename", "move", "enable", "disable"])
    st.add_argument("name")
    st.add_argument("extra", nargs="*", help="add: programs; rename: new name; move: position (1 = top)")
    m = sub.add_parser("member", help="add STACK PROGRAM | remove STACK PROGRAM | move PROGRAM FROM TO")
    m.add_argument("action", choices=["add", "remove", "move"])
    m.add_argument("args", nargs="+")
    for name, help_ in (("set", "set STACK KEY VALUE"), ("unset", "unset STACK KEY")):
        x = sub.add_parser(name, help=help_)
        x.add_argument("stack")
        x.add_argument("key")
        if name == "set":
            x.add_argument("value")
    i = sub.add_parser("import", help="copy what a program is set to now into a stack")
    i.add_argument("stack")
    i.add_argument("program")
    i.add_argument("keys", nargs="*")
    pl = sub.add_parser("plan", help="show what apply would change")
    pl.add_argument("--json", action="store_true")
    pl.add_argument("--all", action="store_true", help="also list settings a program does not have")
    a = sub.add_parser("apply", help="apply the settings")
    a.add_argument("-y", "--yes", action="store_true")
    dg = sub.add_parser("design", help="derive colours and sizes from a seed colour with the design-math formulas")
    dg.add_argument("seed", help="#rrggbb")
    dg.add_argument("--base", type=int, default=16, help="base size in px (8..32, default 16)")
    dg.add_argument("--light", action="store_true", help="light scheme (default dark)")
    dg.add_argument("--stack", help="write the derived values into this stack")
    dg.add_argument("--write-palette", metavar="DIR", help="write sunshine-colors.css (GTK @define-color) and design.json into DIR")
    dg.add_argument("--report", action="store_true", help="print the contrast ratios")
    sub.add_parser("undo", help="take back the latest apply")
    sub.add_parser("history")
    sub.add_parser("gui", help="open the window")
    sub.add_parser("tui", help="use it in the terminal")
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if args.command == "gui":
        from .gui import main as gui
        return gui()
    try:
        e = Engine()
        for problem in e.catalogue.problems:
            print(f"warning: adapter ignored: {problem}", file=sys.stderr)
        if args.command == "tui":
            from .tui import main as tui
            return tui(e)
        if args.command == "status":
            print_status(e)
        elif args.command == "programs":
            for ident, a in sorted(e.catalogue.adapters.items()):
                print(f"  {ident:<10} {a['name']:<12} {'installed' if e.catalogue.installed(ident) else 'not installed':<14} {a.get('description', '')}")
        elif args.command == "settings":
            for key, spec in e.catalogue.settings.items():
                who = [a for a in e.catalogue.adapters if e.catalogue.supports(a, key)]
                if args.program and args.program not in who:
                    continue
                extra = "|".join(spec.get("choices", [])) or (f"{spec['min']}..{spec['max']}" if "min" in spec else spec["type"])
                print(f"  {key:<28} {extra:<14} {', '.join(who)}")
        elif args.command == "stack":
            if args.action == "add":
                e.add_stack(args.name, args.extra)
            elif args.action == "remove":
                e.remove_stack(args.name)
            elif args.action == "rename":
                e.rename_stack(args.name, " ".join(args.extra))
            elif args.action == "move":
                if len(args.extra) != 1 or not args.extra[0].isdigit():
                    raise UnisonError("stack move NAME POSITION (1 = top)")
                e.move_stack(args.name, int(args.extra[0]) - 1)
            else:
                e.enable_stack(args.name, args.action == "enable")
            print_status(e)
        elif args.command == "member":
            need = 3 if args.action == "move" else 2
            if len(args.args) != need:
                raise UnisonError("member add|remove STACK PROGRAM, or member move PROGRAM FROM TO")
            {"add": e.add_member, "remove": e.remove_member, "move": e.move_member}[args.action](*args.args)
            print_status(e)
        elif args.command == "set":
            e.set(args.stack, args.key, args.value)
            print("saved; see the effect with: sunshine-unison plan")
        elif args.command == "unset":
            e.unset(args.stack, args.key)
        elif args.command == "import":
            taken = e.import_from(args.stack, args.program, args.keys)
            for key, value in taken.items():
                print(f"  {key:<28} {show_value(value)}")
            print(f"{len(taken)} setting(s) copied into '{args.stack}'")
        elif args.command == "design":
            from . import design
            try:
                values = design.derive(args.seed, args.base, not args.light)
            except ValueError as err:
                raise UnisonError(str(err))
            for key, value in values.items():
                if args.stack:
                    e.set(args.stack, key, value)
                print(f"  {key:<28} {show_value(value)}")
            if args.report:
                for pair, ratio in design.contrast_report(args.seed, args.base, not args.light):
                    print(f"  contrast {pair:<22} {ratio}  (needs {design.TARGETS[pair]})")
            if args.write_palette:
                for path in design.write_palette(args.seed, args.base, not args.light, args.write_palette):
                    print(f"  wrote {path}")
            if args.stack:
                print(f"saved into '{args.stack}'; see the effect with: sunshine-unison plan")
        elif args.command == "plan":
            changes, skipped = e.plan()
            if args.json:
                print(json.dumps({"changes": changes, "skipped": skipped}, indent=2))
            else:
                print_plan(e, changes, skipped, args.all)
        elif args.command == "apply":
            changes, skipped = e.plan()
            print_plan(e, changes, skipped)
            if not changes:
                return 0
            if not args.yes:
                if not sys.stdin.isatty() or input("Apply these changes? [y/N] ").strip().lower() not in ("y", "yes"):
                    print("nothing was changed (use --yes to apply without asking)")
                    return 1
            result = e.apply()
            for f in result["failed"]:
                print(f"  failed    {f['member']} {f['key']}: {f['reason']}")
            print(f"applied {len(result['applied'])} change(s); take them back with: sunshine-unison undo")
            return 1 if result["failed"] else 0
        elif args.command == "undo":
            result = e.undo()
            for f in result["failed"]:
                print("  failed", f)
            print(f"restored {result['restored']} value(s)")
            return 1 if result["failed"] else 0
        elif args.command == "history":
            print("\n".join(e.history()) or "nothing applied yet")
        else:
            p.print_help()
            return 2
        return 0
    except (UnisonError, OSError) as err:
        print(f"sunshine-unison: {err}", file=sys.stderr)
        return 1
