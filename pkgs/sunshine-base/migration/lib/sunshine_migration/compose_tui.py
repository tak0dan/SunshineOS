"""The compose screen for a terminal (tty, SSH): the same five steps as the window, with `dialog`, or plain questions when `dialog` is not installed.
Everything it knows comes from the backend (compose_model.Backend); it changes nothing itself, apply is the same pkexec/sudo command the window runs."""
import os
import shutil
import subprocess
import sys
import tempfile

from . import compose_model as cm
from .cli import _ as tr

TITLE = "Sunshine OS: compose a Sun"


class Dialog:
    """dialog(1). Like the installer's wrapper, every box but an infobox is drawn with --clear: a box that is not cleared leaves the screen scrolled and torn."""

    def __init__(self, exe):
        self.exe = exe

    def run(self, *a):
        cmd = [self.exe] + ([] if "--infobox" in a else ["--clear"]) + ["--stdout", "--title", tr(TITLE), *a]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
        return r.returncode, r.stdout.strip()

    def checklist(self, text, items):
        rc, out = self.run("--checklist", text, "22", "78", "14", *[x for t, label, on in items for x in (t, label, "on" if on else "off")])
        return None if rc else out.replace('"', "").split()

    def menu(self, text, items):
        rc, out = self.run("--menu", text, "20", "78", "12", *[x for t, label in items for x in (t, label)])
        return None if rc else out

    def inputbox(self, text, default=""):
        rc, out = self.run("--inputbox", text, "10", "70", default)
        return None if rc else out

    def yesno(self, text):
        return self.run("--yesno", text, "20", "78")[0] == 0

    def msgbox(self, text):
        self.run("--msgbox", text, "22", "78")


class Plain:
    """No dialog installed: numbered questions on stdin/stdout."""

    def checklist(self, text, items):
        print(text)
        for i, (t, label, on) in enumerate(items, 1):
            print(f"  {i:>2}. {label}" + ("  *" if on else ""))
        sel = input(tr("numbers, comma separated (empty = keep the *)") + "> ").strip()
        if not sel:
            return [t for t, _l, on in items if on]
        return [items[int(x) - 1][0] for x in sel.split(",") if x.strip().isdigit() and 0 < int(x) <= len(items)]

    def menu(self, text, items):
        print(text)
        for i, (_t, label) in enumerate(items, 1):
            print(f"  {i:>2}. {label}")
        sel = input("> ").strip()
        return items[int(sel) - 1][0] if sel.isdigit() and 0 < int(sel) <= len(items) else None

    def inputbox(self, text, default=""):
        return input(f"{text} [{default}]> ").strip() or default

    def yesno(self, text):
        print(text)
        return input(tr("apply this? [y/N] ")).strip().lower() in ("y", "yes")

    def msgbox(self, text):
        print(text)


def make_ui():
    exe = os.environ.get("SUNSHINE_DIALOG") or shutil.which("dialog")
    return Dialog(exe) if exe else Plain()


def sources(ui, be, wiz):
    feats = [f for f in be.features() if f["kind"] in ("feature", "moon")]
    suns = {s["id"]: s["name"] for s in be.suns()}
    while True:
        items = [(f["id"], f"[{f['source_name']}] {f['name']}: {f['description']}"[:70], f["id"] in wiz.features + wiz.moons) for f in feats]
        picked = ui.checklist(tr("Pick add-ons and moons from any Sun. Each add-on is listed once, with the Sun it comes from."), items)
        if picked is None:
            return False
        kinds = {f["id"]: f["kind"] for f in feats}
        wiz.features = [p for p in picked if kinds[p] == "feature"]
        wiz.moons = [p for p in picked if kinds[p] == "moon"]
        res = be.call("compose", "--check", *wiz.source_args(dm=False))
        if res.get("errors"):
            ui.msgbox("\n".join(res["errors"]))
            continue
        if res["conflicts"]:
            c = res["conflicts"][0]
            win = ui.menu(f"{tr('These cannot be combined')}:\n{c['a']} / {c['b']}\n{c['why']}\n\n{tr('Keep which one?')}", [(c["a"], c["a"]), (c["b"], c["b"])])
            if win:
                wiz.toggle(c["b"] if win == c["a"] else c["a"], False)
            continue
        wiz.dm = None
        if res["needs_dm_choice"]:
            wiz.dm = ui.menu(tr("Two login screens are wanted; only one can be used. Which one wins?"), [(u, u) for u in res["display_managers"]])
            if not wiz.dm:
                continue
        line = cm.provenance_line(res["inherited"], suns, tr)
        if not res["order"]:
            ui.msgbox(tr("Pick at least one add-on."))
            continue
        return ui.yesno(f"{line}\n\n" + "\n".join(res["notes"]) + "\n\n" + tr("Continue?")) if line else True


def identity(ui, be, wiz):
    while True:
        name = ui.inputbox(tr("Name of your Sun"), wiz.name)
        if name is None:
            return False
        r = be.check_name(name)
        if r.get("ok"):
            wiz.name = r["name"]
            break
        ui.msgbox(r.get("error") or (r.get("refused") or ["?"])[0])
    while True:
        col = ui.inputbox(tr("Main colour (#rrggbb or a Sun name)"), wiz.primary)
        if col is None:
            return False
        p = be.palette(col, wiz.accent or None)
        if p.get("ok") and p.get("primary"):
            wiz.primary = col
            c = p["contrast"]
            ui.msgbox(f"{tr('Text on dark')}: {p['boot']}  {c['boot_on_black']}:1\n{tr('Text on light')}: {p['light_text']}  {c['light_text_on_white']}:1\n"
                      f"{tr('Button')}: {p['accent_fill']} / {p['on_accent']}  {c['on_accent_on_fill']}:1\n" + "\n".join(p["notes"]))
            break
        ui.msgbox(tr("Not a usable colour") + ": " + ((p.get("refused") or [p.get("error", "")])[0]))
    while True:
        how = ui.menu(tr("Logo"), [("none", tr("the plain mark of the art Sun")), ("generate", tr("generate a mark in your colour")),
                                   ("repaint", tr("repaint the logo of a Sun")), ("file", tr("choose a file (PNG, SVG or text art)"))])
        if how is None:
            return False
        if how == "none":
            wiz.logo = None
        elif how == "generate":
            wiz.logo = {"generate": True}
        elif how == "repaint":
            sun = ui.menu(tr("Repaint the logo of"), [(s["id"], s["name"]) for s in be.suns() if s["offered"]])
            if not sun:
                continue
            wiz.logo = {"repaint": sun}
        else:
            path = ui.inputbox(tr("Path of the logo file"), "")
            if not path:
                continue
            r = be.logo_preview(tempfile.mkdtemp(prefix="sunshine-compose-"), file=path)
            if not r.get("ok"):
                ui.msgbox(r.get("error", "?"))
                continue
            wiz.logo = {"file": os.path.abspath(path)}
        if wiz.logo and wiz.logo.get("generate"):
            d = tempfile.mkdtemp(prefix="sunshine-compose-")
            r = be.logo_preview(d, generate=True, primary=wiz.primary)
            if not r.get("ok"):
                ui.msgbox(r.get("error", "?"))
                continue
            wiz.logo = {"file": r["source"]}
        return True


def visuals(ui, be, wiz):
    suns = [(s["id"], s["name"]) for s in be.suns() if s["offered"]]
    art = ui.menu(tr("Art of which Sun? (login screen, boot menu, wallpapers; independent of the add-ons)"), suns)
    if art is None:
        return False
    wiz.art = art
    v = be.visuals_preview(wiz)
    vis = v.get("visual", {})
    ui.msgbox(f"{tr('Preview (nothing is changed)')}\n\n{tr('Name')}: {vis.get('name')}\n{tr('Wallpapers')}: {vis.get('wallpapers')}\n{tr('Logo')}: {vis.get('logo', {}).get('mode')}\n{tr('Identity')}: {vis.get('identity')}")
    return True


def review(ui, be, wiz):
    pl = be.call(*wiz.args("--plan"))
    if "steps" not in pl:
        ui.msgbox(tr("refused") + ": " + "; ".join(pl.get("refused") or [pl.get("error", "?")]))
        return False
    if pl["packages_repo_lost"] and not wiz.keep_repo:
        lost = ", ".join(f"{x['package']} ({x['repo']})" for x in pl["packages_repo_lost"][:8])
        wiz.keep_repo = ui.yesno(tr("Packages from a repository that is no longer enabled") + f":\n{lost}\n\n" + tr("I accept that these packages stay installed and are no longer updated") + "?")
        return review(ui, be, wiz) if wiz.keep_repo else False
    lines = [f"{k}: {', '.join(v)}" for k, v in cm.plan_rows(pl, tr)]
    lines.append(f"{tr('download/size')}: {cm.human_size(pl['size_bytes'])}; {tr('network')}: {tr('needed') if pl['network'] else tr('not needed')}")
    lines.append(tr("A restore point is made first; undo with: sunshine-migration undo"))
    bad = cm.blockers(pl)
    if bad:
        ui.msgbox("\n".join(lines + ["", tr("would refuse now") + ":"] + bad))
        return False
    return ui.yesno("\n".join(lines + [""] + pl["risks"] + pl["notes"]) + "\n\n" + tr("apply this? [y/N] "))


def apply(ui, be, wiz):
    print(tr("Applying") + "…")
    p = subprocess.Popen(cm.apply_argv(be, wiz), stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True)
    res = None
    try:
        for line in p.stdout:
            ev = cm.read_event(line)
            if not ev:
                continue
            if ev.get("type") == "step":
                print(f"  [{ev.get('n', '')}/{ev.get('of', '')}] {ev['state']:<8} {ev['title']}" if ev["state"] == "running" else f"      {ev['state']}  {ev.get('error', '')}")
            elif ev.get("type") == "result":
                res = ev
    except KeyboardInterrupt:
        p.stdin.write("cancel\n")
        p.stdin.flush()
        for line in p.stdout:
            res = cm.read_event(line) or res
    p.wait()
    if not res:
        ui.msgbox(tr("The run gave no result; look at /var/log/sunshine/migration.log"))
        return 1
    if res.get("ok"):
        bad = [v for v in res.get("verify", []) if not v["ok"]]
        ui.msgbox(f"{tr('done')}. {tr('Verification')}: {len(res.get('verify', [])) - len(bad)} ok, {len(bad)} {tr('failed')}.\n" +
                  (tr("Your Sun is registered in the Starmap.") if res.get("registered") else tr("It is not registered in the Starmap.")) + "\n" + tr("Undo with") + ": sunshine-migration undo")
        return 0
    ui.msgbox(f"{res.get('message')}\n\n{tr('Nothing is registered.')}")
    return 1


def run(be, ui=None):
    ui = ui or make_ui()
    wiz = cm.Wizard()
    steps = [sources, identity, visuals, review]
    i = 0
    while i < len(steps):
        ok = steps[i](ui, be, wiz)
        if ok:
            i += 1
        elif i == 0:
            return 1
        else:
            i -= 1
    return apply(ui, be, wiz)
