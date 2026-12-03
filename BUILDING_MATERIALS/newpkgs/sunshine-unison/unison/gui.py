"""The window: a thin Qt bridge over the engine. All behaviour lives in engine.py; the look lives in qml/."""
from __future__ import annotations

import glob
import os
import sys
import threading

from PyQt6.QtCore import QObject, QSize, Qt, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QFontDatabase, QGuiApplication, QImage, QLinearGradient, QPainter
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickImageProvider
from PyQt6.QtQuickControls2 import QQuickStyle

from .catalogue import UnisonError, theme_choices
from .engine import Engine

WALLPAPERS = ["/usr/share/wallpapers/Sunshine/contents/images/*", "/usr/share/wallpapers/sunshine*/**/*.png",
              "/usr/share/wallpapers/sunshine*/**/*.jpg", "/usr/share/backgrounds/sunshine*"]


class Backdrop(QQuickImageProvider):
    """A softly blurred wallpaper to put the glass on. Blurring by shrinking and growing costs nothing and needs no graphics card."""

    def __init__(self, engine):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.engine = engine

    def source(self):
        for s in self.engine.stacks:
            path = s["settings"].get("appearance.wallpaper", "")
            if path and os.path.isfile(path):
                return path
        for pattern in WALLPAPERS:
            for path in sorted(glob.glob(pattern, recursive=True)):
                if os.path.isfile(path):
                    return path
        return None

    def requestImage(self, _id, requested):
        image = QImage(self.source() or "")
        if image.isNull():
            image = QImage(640, 400, QImage.Format.Format_RGB32)
            painter = QPainter(image)
            gradient = QLinearGradient(0, 0, 640, 400)
            for at, colour in ((0.0, "#2b2233"), (0.45, "#7a4b4f"), (0.72, "#d98a63"), (1.0, "#2a3550")):
                gradient.setColorAt(at, QColor(colour))
            painter.fillRect(image.rect(), gradient)
            painter.end()
        smooth = Qt.TransformationMode.SmoothTransformation
        keep = Qt.AspectRatioMode.IgnoreAspectRatio
        small = image.scaled(QSize(40, 25), keep, smooth)
        for width in (80, 160, 320, 640, 1280):          # growing in steps keeps it soft instead of blocky
            small = small.scaled(QSize(width, width * 5 // 8), keep, smooth)
        return small, small.size()


class Bridge(QObject):
    changed = pyqtSignal()
    message = pyqtSignal(str, bool)
    applied = pyqtSignal()
    busyChanged = pyqtSignal()

    def __init__(self, engine):
        super().__init__()
        self.e = engine
        self._busy = False
        self._themes = {kind: theme_choices(kind) for kind in ("gtk", "icons", "cursors")}
        self._fonts = []

    # ------------------------------------------------------------ what the window shows
    @pyqtProperty("QVariant", notify=changed)
    def stacks(self):
        return [{"name": s["name"], "enabled": s.get("enabled", True), "members": list(s["members"]), "settings": dict(s["settings"])} for s in self.e.stacks]

    @pyqtProperty("QVariant", constant=True)
    def programs(self):
        return [{"id": i, "name": a["name"], "color": a.get("color", "#9aa0b5"), "description": a.get("description", ""),
                 "installed": self.e.catalogue.installed(i)} for i, a in sorted(self.e.catalogue.adapters.items())]

    @pyqtProperty("QVariant", constant=True)
    def categories(self):
        return self.e.catalogue.categories

    @pyqtProperty("QVariant", constant=True)
    def settings(self):
        out = []
        for key, spec in self.e.catalogue.settings.items():
            item = {"key": key, "category": key.split(".")[0], "name": spec["name"], "type": spec["type"], "help": spec.get("help", ""),
                    "min": spec.get("min", 0), "max": spec.get("max", 1), "fallback": spec.get("default", spec.get("choices", [""])[0]),
                    "choices": spec.get("choices") or self._themes.get(spec.get("from", ""), []),
                    "supports": [a for a in self.e.catalogue.adapters if self.e.catalogue.supports(a, key)]}
            out.append(item)
        return out

    @pyqtProperty("QVariant", notify=changed)
    def overrides(self):
        """{"stack|key": "why this stack does not get its way"}"""
        out = {}
        names = {i: a["name"] for i, a in self.e.catalogue.adapters.items()}
        for c in self.e.conflicts():
            for stack, _ in c["shadowed"]:
                out.setdefault(f"{stack}|{c['key']}", {}).setdefault(c["winner"], []).append(names.get(c["member"], c["member"]))
        return {k: "; ".join(f"‘{w}’ wins for {', '.join(m)}" for w, m in v.items()) for k, v in out.items()}

    @pyqtProperty(bool, notify=changed)
    def canUndo(self):
        return bool(self.e.history())

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @pyqtSlot(result="QVariant")
    def fonts(self):
        self._fonts = self._fonts or sorted(set(QFontDatabase.families()))
        return self._fonts

    # ------------------------------------------------------------ what the window does
    def attempt(self, work):
        try:
            work()
            ok = True
        except (UnisonError, OSError, ValueError) as err:
            self.message.emit(str(err), True)
            ok = False
        self.changed.emit()
        return ok

    @pyqtSlot(str, result=bool)
    def addStack(self, name):
        names = {s["name"] for s in self.e.stacks}
        final, n = name, 2
        while final in names:
            final, n = f"{name} {n}", n + 1
        return self.attempt(lambda: self.e.add_stack(final))

    @pyqtSlot(str)
    def removeStack(self, name):
        self.attempt(lambda: self.e.remove_stack(name))

    @pyqtSlot(str, str, result=bool)
    def renameStack(self, name, new):
        return True if name == new.strip() else self.attempt(lambda: self.e.rename_stack(name, new))

    @pyqtSlot(str, int)
    def moveStack(self, name, position):
        self.attempt(lambda: self.e.move_stack(name, position))

    @pyqtSlot(str, bool)
    def enableStack(self, name, on):
        self.attempt(lambda: self.e.enable_stack(name, on))

    @pyqtSlot(str, str, str)
    def dropMember(self, member, source, target):
        """From the palette (source empty) a program is added; from another stack it moves."""
        if source == target:
            return
        self.attempt(lambda: self.e.move_member(member, source, target) if source else self.e.add_member(target, member))

    @pyqtSlot(str, str)
    def removeMember(self, stack, member):
        self.attempt(lambda: self.e.remove_member(stack, member))

    @pyqtSlot(str, str, "QVariant", result=bool)
    def setValue(self, stack, key, value):
        if hasattr(value, "toVariant"):
            value = value.toVariant()
        if self.e.catalogue.settings.get(key, {}).get("type") == "int" and isinstance(value, float):
            value = round(value)
        return self.attempt(lambda: self.e.set(stack, key, value))

    @pyqtSlot(str, str)
    def unsetValue(self, stack, key):
        self.attempt(lambda: self.e.unset(stack, key))

    @pyqtSlot(str, str)
    def importFrom(self, stack, member):
        def work():
            taken = self.e.import_from(stack, member)
            self.message.emit(f"Copied {len(taken)} setting(s) from {self.e.catalogue.adapters[member]['name']}", False)
        self.attempt(work)

    @pyqtSlot(result="QVariant")
    def preview(self):
        try:
            changes, skipped = self.e.plan()
        except (UnisonError, OSError) as err:
            self.message.emit(str(err), True)
            return {"changes": [], "skipped": []}
        names = {i: a["name"] for i, a in self.e.catalogue.adapters.items()}
        return {"changes": [{"program": names[c["member"]], "label": c["label"], "stack": c["stack"],
                             "old": "not set" if c["old"] is None else c["old"], "new": c["new"]} for c in changes],
                "skipped": [{"program": names.get(s["member"], s["member"]), "reason": s["reason"],
                             "label": self.e.catalogue.settings.get(s["key"], {}).get("name", s["key"])}
                            for s in skipped if "no such setting" not in s["reason"]]}

    def background(self, work):
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()

        def job():
            try:
                self.message.emit(*work())
            except (UnisonError, OSError, ValueError) as err:
                self.message.emit(str(err), True)
            finally:
                self._busy = False
                self.busyChanged.emit()
                self.changed.emit()
                self.applied.emit()
        threading.Thread(target=job, daemon=True).start()

    @pyqtSlot()
    def apply(self):
        def work():
            r = self.e.apply()
            if r["failed"]:
                return f"{len(r['failed'])} change(s) failed: {r['failed'][0]['reason']}", True
            return f"Applied {len(r['applied'])} change(s). Undo takes them back.", False
        self.background(work)

    @pyqtSlot()
    def undo(self):
        def work():
            r = self.e.undo()
            return (f"{len(r['failed'])} value(s) could not be restored", True) if r["failed"] else (f"Restored {r['restored']} value(s)", False)
        self.background(work)


def themed_qml_dir(engine):
    """A copy of the qml folder whose Theme.qml is derived from the design seed (design.json under the config folder, else the accent colour
    of the catalogue); the shipped Theme.qml is the fallback if anything is wrong with the seed."""
    import json, shutil, tempfile
    from . import design
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")
    tmp = tempfile.TemporaryDirectory(prefix="unison-qml-")
    shutil.copytree(src, tmp.name, dirs_exist_ok=True)
    seed, base, dark = engine.catalogue.settings["appearance.accent_color"].get("default", "#f5a97f"), 16, True
    try:
        cfg = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "sunshine-unison", "design.json")
        with open(cfg, encoding="utf-8") as f:
            d = json.load(f)
        seed, base, dark = d["seed"], d["base"], d["dark"]
    except (OSError, ValueError, KeyError):
        pass
    try:
        text = design.theme_qml(seed, base, dark)
    except ValueError:
        return tmp
    with open(os.path.join(tmp.name, "Theme.qml"), "w", encoding="utf-8") as f:
        f.write(text)
    return tmp


def build(engine=None):
    """The application, QML engine and window; used by main() and by the tests."""
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    app.setApplicationName("Sunshine Unison")
    app.setDesktopFileName("sunshine-unison")
    QQuickStyle.setStyle("Basic")
    engine = engine or Engine()
    qml = QQmlApplicationEngine()
    bridge = Bridge(engine)
    backdrop = Backdrop(engine)
    qml.addImageProvider("backdrop", backdrop)
    qml.rootContext().setContextProperty("unison", bridge)
    qml_dir = themed_qml_dir(engine)
    qml.load(QUrl.fromLocalFile(os.path.join(qml_dir.name, "Main.qml")))
    if not qml.rootObjects():
        raise SystemExit("the window could not be built")
    qml._keep = (bridge, backdrop, qml_dir)
    return app, qml, qml.rootObjects()[0], bridge


def main():
    try:
        app, qml, window, _ = build()
    except UnisonError as err:
        print(f"sunshine-unison: {err}", file=sys.stderr)
        return 1
    code = app.exec()
    del qml
    return code
