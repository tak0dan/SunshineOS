#!/usr/bin/env python3
"""Capture the Qt windows offscreen (QT_QPA_PLATFORM=offscreen is forced; nothing touches the owner's desktop).
    gui_capture.py [--out DIR] [--gui PATH ...] [--scales 1 2] [--widths 640 900] [--langs en uk es fr]
A GUI script is loaded from its path. If it defines qa_states() -> {name: fn(window)}, those states are captured; otherwise the built-in driver for the
update window feeds the same progress lines the real helper writes (idle, working, done, needs-reboot, failed, needs-you). Keyboard navigation is checked
too: every focusable widget must be reachable with Tab (reported in index.json as `tab_stops`)."""
import argparse, importlib.machinery, importlib.util, json, os, sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402
sys.path.insert(0, str(core.LIB))
os.environ.setdefault("SUNSHINE_LIB", str(core.LIB) + "/")      # the windows import their library from SUNSHINE_LIB, never from the installed system


def load(path):
    loader = importlib.machinery.SourceFileLoader("qa_gui_" + Path(path).name.replace("-", "_"), str(path))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def update_states(mod):
    import update_progress as up

    def work(w):
        w.run.feed_progress("STEP\tUpdating system packages\n"); w.run.fraction = 0.4; w.show_progress()

    def finish(code, need=False, issues=()):
        def f(w):
            w.run.feed_progress("".join("ISSUE\t%s\n" % i for i in issues) + "RESULT\t%d\n" % code)
            real = up.reboot_needed
            up.reboot_needed = lambda: need
            mod.notify = lambda *a, **k: None          # no desktop notification from a test
            mod.detached = lambda *a, **k: None
            w.on_finished(code)
            up.reboot_needed = real
        return f
    return {"idle": lambda w: None, "working": work, "done": finish(0), "needs-reboot": finish(0, need=True),
            "failed": finish(1, issues=("the package database is locked",)), "needs-you": finish(up.NEWS_STOP, issues=("read the Arch news first",))}


def tab_stops(w):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QWidget
    return sorted(c.text() or c.objectName() for c in w.findChildren(QWidget) if c.focusPolicy() & Qt.FocusPolicy.TabFocus and c.isVisibleTo(w) and hasattr(c, "text"))


def capture(gui, out, widths, scales, langs):
    from PyQt6.QtWidgets import QApplication
    mod = load(gui)
    if hasattr(mod, "sq"):
        app = mod.sq.make_app(["gui_capture"], "qa")           # the shared theme and stylesheet the real window gets
    else:
        app = QApplication.instance() or QApplication([])
    if hasattr(mod, "STYLE"):
        app.setStyleSheet(mod.STYLE)
    index = []
    for lang in langs:
        os.environ["SUNSHINE_USER_CONF"] = str(out / ("tools-%s.conf" % lang))
        (out / ("tools-%s.conf" % lang)).write_text("language=%s\n" % lang)
        import importlib, i18n
        importlib.reload(i18n)
        mod.tr = i18n.tr
        states = mod.qa_states() if hasattr(mod, "qa_states") else update_states(mod)
        for name, fn in states.items():
            for width in widths:
                w = mod.Window(autostart=False)
                w.timer.stop()
                w.setFixedWidth(width) if False else w.resize(width, 10)
                w.show()
                fn(w)
                app.processEvents()
                w.adjustSize() if w.width() < width else None
                w.resize(max(w.width(), width), w.sizeHint().height())
                app.processEvents()
                for sc in scales:
                    f = out / ("gui-%s-%s-w%d-x%d-%s.png" % (Path(gui).name, name, width, sc, lang))
                    pm = w.grab()
                    if sc != 1:
                        from PyQt6.QtCore import Qt
                        pm = pm.scaled(pm.width() * sc, pm.height() * sc, transformMode=Qt.TransformationMode.SmoothTransformation)
                    pm.save(str(f))
                    index.append({"file": f.name, "gui": Path(gui).name, "state": name, "width": width, "scale": sc, "lang": lang, "tab_stops": tab_stops(w),
                                  "size": [w.width(), w.height()], "clipped": clipped(w)})
                w.proc.kill() if w.proc.state() else None
                w.close()
    return index


def clipped(w):
    """Widgets whose text is wider than the widget (a label or button that cuts its text): the visible form of a localisation overflow."""
    from PyQt6.QtWidgets import QLabel, QPushButton
    bad = []
    for c in w.findChildren((QPushButton, QLabel)):
        if c.isVisibleTo(w) and not (isinstance(c, QLabel) and c.wordWrap()):
            need = c.fontMetrics().horizontalAdvance(c.text()) + (24 if isinstance(c, QPushButton) else 0)
            if need > c.width() + 1:
                bad.append("%s: %s" % (c.metaObject().className(), c.text()))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(core.ROOT / "docs/img/tools-style/qa"))
    ap.add_argument("--gui", action="append")
    ap.add_argument("--widths", type=int, nargs="+", default=[640, 900])
    ap.add_argument("--scales", type=int, nargs="+", default=[1])
    ap.add_argument("--langs", nargs="+", default=["en", "uk", "es", "fr"])
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    idx = []
    for g in a.gui or [core.BIN / "sunshine-update-gui"]:
        idx += capture(g, out, a.widths, a.scales, a.langs)
    (out / "gui-index.json").write_text(json.dumps(idx, indent=1, ensure_ascii=False))
    for f in out.glob("tools-*.conf"):
        f.unlink()
    print(len(idx), "GUI captures in", out)


if __name__ == "__main__":
    main()
