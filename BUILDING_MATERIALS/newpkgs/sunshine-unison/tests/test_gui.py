"""The window driven by real mouse events (offscreen, software rendering, throw-away configuration)."""
import os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
WORK = tempfile.mkdtemp()
os.environ.update(XDG_CONFIG_HOME=f"{WORK}/config", XDG_STATE_HOME=f"{WORK}/state", HOME=WORK, FAKE_STORE=f"{WORK}/store.json",
                  QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software", PATH=f"{WORK}/bin:/usr/bin:/bin")
for name in ("DBUS_SESSION_BUS_ADDRESS", "WAYLAND_DISPLAY", "DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE"):
    os.environ.pop(name, None)
os.makedirs(f"{WORK}/bin")
for name in ("kreadconfig6", "kwriteconfig6", "xfconf-query", "gsettings", "plasma-apply-colorscheme", "qdbus6", "plasmashell", "xfwm4", "Hyprland", "hyprctl", "thunar"):
    shutil.copy(f"{HERE}/fakes.py", f"{WORK}/bin/{name}")
    os.chmod(f"{WORK}/bin/{name}", 0o755)
try:
    from PyQt6.QtCore import QPoint, QPointF, Qt
    from PyQt6.QtQuick import QQuickItem
    from PyQt6.QtTest import QTest
    from unison import gui
    from unison.engine import Engine
except ImportError:
    gui = None


@unittest.skipIf(gui is None, "PyQt6 is not installed")
class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        e = Engine()
        e.add_stack("Files", ["thunar"])
        cls.app, cls.qml, cls.win, cls.bridge = gui.build(e)
        cls.e = e
        QTest.qWait(1200)

    def items(self, root=None):
        root = root or self.win.contentItem()
        for child in root.childItems():
            yield child
            yield from self.items(child)

    def find(self, name, under=None):
        for item in self.items(under):
            if item.objectName() == name and item.isVisible():
                return item
        self.fail(f"nothing called {name}")

    def card(self, stack):
        for item in self.items():
            value = item.property("stack")
            if item.property("dropTarget") is not None and value is not None:
                value = value.toVariant() if hasattr(value, "toVariant") else value
                if value.get("name") == stack:
                    return item
        self.fail(f"no card {stack}")

    def centre(self, item):
        p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        return QPoint(int(p.x()), int(p.y()))

    def click(self, item):
        QTest.mouseClick(self.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.centre(item))
        QTest.qWait(700)

    def drag(self, start, end):
        QTest.mousePress(self.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        QTest.qWait(60)
        for step in range(1, 13):
            QTest.mouseMove(self.win, QPoint(start.x() + (end.x() - start.x()) * step // 12, start.y() + (end.y() - start.y()) * step // 12))
            QTest.qWait(40)
        QTest.mouseRelease(self.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
        QTest.qWait(900)

    def shot(self, name):
        if os.environ.get("UNISON_SHOTS"):
            self.win.grabWindow().save(f"{os.environ['UNISON_SHOTS']}/{name}.png")

    def test_1_drag_a_stack_up_changes_the_hierarchy(self):
        self.assertEqual([s["name"] for s in self.e.stacks], ["Desktops", "Files"])
        start = self.centre(self.find("grip", self.card("Files")))
        top = self.centre(self.find("grip", self.card("Desktops")))
        self.drag(start, QPoint(top.x(), top.y() - 30))
        self.assertEqual([s["name"] for s in self.e.stacks], ["Files", "Desktops"])
        self.shot("after-reorder")

    def test_2_drag_programs_onto_and_between_stacks(self):
        self.drag(self.centre(self.find("palette:gtk")), self.centre(self.card("Files")))
        self.assertIn("gtk", self.e.stack("Files")["members"])
        chip = next(i for i in self.items(self.card("Desktops")) if i.property("source") == "Desktops" and (i.property("program").toVariant() if hasattr(i.property("program"), "toVariant") else i.property("program"))["id"] == "xfce")
        self.drag(self.centre(chip), self.centre(self.card("Files")))
        self.assertIn("xfce", self.e.stack("Files")["members"])
        self.assertNotIn("xfce", self.e.stack("Desktops")["members"])
        self.shot("after-chips")

    def test_3_switch_a_setting_on_review_and_apply(self):
        desktops = self.card("Desktops")
        p = desktops.mapToScene(QPointF(desktops.width() - 40, desktops.height() - 12))
        QTest.mouseClick(self.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(p.x()), int(p.y())))
        QTest.qWait(600)
        self.click(self.find("use:appearance.accent_color"))
        self.assertEqual(self.e.stack("Desktops")["settings"], {"appearance.accent_color": "#f5a97f"})
        self.shot("setting-on")
        self.click(self.find("review"))
        self.shot("review")
        self.click(self.find("confirm"))
        QTest.qWait(1500)
        self.assertTrue(self.e.history(), "nothing was applied")
        self.shot("applied")


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(gui is None, "PyQt6 is not installed")
class Themed(unittest.TestCase):
    def test_theme_follows_design_json(self):
        import json
        from unison import design, tokens
        os.makedirs(f"{WORK}/config/sunshine-unison", exist_ok=True)
        design.write_palette("#3a7bd5", 20, False, f"{WORK}/config/sunshine-unison")
        tmp = gui.themed_qml_dir(Engine())
        text = open(os.path.join(tmp.name, "Theme.qml")).read()
        t = tokens.make("#3a7bd5", 20)
        self.assertIn(f'accent: "{t["color"]["light"]["accent"]}"', text)
        self.assertIn(f"radius: {t['radius'][0]}", text)
        self.assertNotIn("#f5a97f", text)
        os.remove(f"{WORK}/config/sunshine-unison/design.json")
        tmp2 = gui.themed_qml_dir(Engine())
        text = open(os.path.join(tmp2.name, "Theme.qml")).read()
        self.assertIn(f'accent: "{tokens.make("#f5a97f", 16)["color"]["dark"]["accent"]}"', text)
