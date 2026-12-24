#!/usr/bin/env python3
"""Headless captures of the Qt care windows (offscreen platform, no display touched): tools/gui-shot.py OUTDIR [dark|light] [scale].
Every state of the update window, the health window, first aid and the Welcome tiles are built with synthetic data and grabbed to PNG."""
import json, os, pathlib, runpy, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "overlay/system/usr/local/bin"
LIB = ROOT / "overlay/system/usr/local/lib/sunshine"
WELCOME = ROOT / "profile/airootfs/usr/local/bin/sunshine-welcome"


def child(out, mode, scale):
    sys.path.insert(0, str(LIB))
    os.environ.update(SUNSHINE_LIB=str(LIB), SUNSHINE_THEME=mode, QT_QPA_PLATFORM="offscreen")
    if scale != "1":
        os.environ["QT_SCALE_FACTOR"] = scale
    import sunshine_qt as sq
    import update_progress as up
    app = sq.make_app(sys.argv, "shot")
    suffix = f"{mode}" + ("" if scale == "1" else f"@{scale}x")
    n = [0]

    def shot(w, name, width=640):
        w.resize(width, 10)
        w.show()
        w.hero.timer.stop() if hasattr(w, "hero") else None
        app.processEvents()
        if hasattr(w, "drawer"):
            w.drawer.anim.stop(); w.drawer.setMaximumHeight(16777215)
        w.resize(width, w.sizeHint().height())
        app.processEvents()
        w.grab().save(str(out / f"gui-{name}-{suffix}.png"))
        w.close()

    ug = runpy.run_path(str(BIN / "sunshine-update-gui"), run_name="gui")
    ug["detached"] = lambda cmd: None
    t = [0.0]

    def update(final, log="", reboot=False, restore=True):
        w = ug["Window"](autostart=False)
        w.run.clock = lambda: t[0]
        t[0] = 0
        w.run.feed_progress("STEP\tChecking the system\n"); t[0] = 4
        w.run.feed_progress("STEP\tMaking a restore point\n"); t[0] = 9
        if restore:
            w.run.feed_log("Restore point made\n")
        w.run.feed_progress("STEP\tUpdating packages\n"); t[0] = 20
        w.run.feed_log("(18/40) upgrading mesa\n")
        if final == "failed":
            w.run.feed_progress("ISSUE\tCould not download linux-zen: the mirror stopped answering\n")
        w.log.appendPlainText("(18/40) upgrading mesa\n:: Running post-transaction hooks")
        if final is None:
            w.show_progress()
            return w
        ug["up"].reboot_needed = lambda: reboot
        if final == "failed":
            t[0] = 31
        w.run.feed_progress("RESULT\t%d\n" % {"done": 0, "failed": 1, "needs": 3}.get(final, 1)) if final != "done" else w.run.feed_progress("STEP\tTidying up\nRESULT\t0\n")
        t[0] = 40
        w.on_finished(0 if final == "done" else 1)
        return w

    shot(update(None), "update-working")
    shot(update("done", restore=False), "update-success")
    shot(update("done", reboot=True), "update-restart")
    shot(update("failed"), "update-failed")
    shot(update("needs"), "update-needs-you")

    hg = runpy.run_path(str(BIN / "sunshine-health-gui"), run_name="gui")
    doc = json.load(open(ROOT / "test/fixtures/health-report.json"))
    for name, first, fixture in (("health", False, doc), ("first-aid", True, doc), ("health-clean", False, dict(doc, checks=[c for c in doc["checks"] if c["status"] == "ok"]))):
        w = hg["Window"](first_aid=first, autostart=False)
        w.out = json.dumps(fixture).encode()
        w.on_finished(0)
        if name == "health":
            w.open_step(0)
        shot(w, name)

    os.environ["HOME"] = tempfile.mkdtemp()
    wl = runpy.run_path(str(WELCOME), run_name="welcome")
    w = wl["Welcome"]()
    w.show(); app.processEvents()
    w.resize(w.width(), w.sizeHint().height()); app.processEvents()
    w.grab().save(str(out / f"gui-welcome-{suffix}.png"))


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    mode, scale = (sys.argv[2:3] or ["dark"])[0], (sys.argv[3:4] or ["1"])[0]
    if os.environ.get("GUI_SHOT_CHILD"):
        child(out, mode, scale)
    else:
        sys.exit(subprocess.run([sys.executable, "-I", __file__, *sys.argv[1:]], env={**os.environ, "GUI_SHOT_CHILD": "1"}).returncode)
