#!/usr/bin/env python3
"""Offscreen test harness with fake SDDM objects.  Usage: harness.py <theme_dir> <screenshot_dir>"""
import os, sys, shutil, tempfile, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
os.environ.pop("QT_QPA_PLATFORMTHEME", None)
from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, Property, Signal, Slot, Qt, QUrl, QPoint,
                            qInstallMessageHandler)
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QColor
from PySide6.QtQml import QQmlPropertyMap
from PySide6.QtQuick import QQuickView, QQuickItem
from PySide6.QtTest import QTest

THEME, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
LOG, FAILS, CHECKS = [], [], [0]
qInstallMessageHandler(lambda t, c, m: LOG.append(m))
app = QGuiApplication([])
TMP = tempfile.mkdtemp(prefix="fixtures-", dir=OUT)   # removed at the end

def picture(path, w, h, a, b):
    img = QImage(w, h, QImage.Format_RGB32); img.fill(QColor(a)); p = QPainter(img)
    p.setBrush(QColor(b)); p.setPen(Qt.NoPen); p.drawEllipse(w // 4, h // 6, w // 2, w // 2); p.end()
    assert img.save(path)
    return path
FACE = picture(os.path.join(TMP, "face #1 wide.png"), 300, 200, "#2d6a7a", "#ffd9a0")
WALL = picture(os.path.join(TMP, "wall paper #2.png"), 800, 450, "#e8d8c0", "#fff4d0")   # bright: worst case for contrast

class Model(QAbstractListModel):
    def __init__(self, roles, rows):
        super().__init__(); self.roles = roles; self.rows = list(rows)
    def rowCount(self, parent=QModelIndex()): return 0 if parent.isValid() else len(self.rows)
    def roleNames(self): return {Qt.UserRole + 1 + i: n.encode() for i, n in enumerate(self.roles)}
    def data(self, idx, role):
        if idx.isValid(): return self.rows[idx.row()].get(self.roles[role - Qt.UserRole - 1])
    def reset(self, rows):
        self.beginResetModel(); self.rows = list(rows); self.endResetModel()

class Users(Model):
    def __init__(self, rows, last="", lastIndex=0, all_=True):
        super().__init__(["name", "realName", "homeDir", "icon", "needsPassword"], rows)
        self._l, self._i, self._a = last, lastIndex, all_
    lastUser = Property(str, lambda s: s._l, constant=True)
    lastIndex = Property(int, lambda s: s._i, constant=True)
    count = Property(int, lambda s: len(s.rows), constant=True)
    containsAllUsers = Property(bool, lambda s: s._a, constant=True)

class Sessions(Model):
    def __init__(self, rows, lastIndex=0):
        super().__init__(["directory", "file", "type", "name", "exec", "comment"], rows); self._i = lastIndex
    lastIndex = Property(int, lambda s: s._i, constant=True)
    count = Property(int, lambda s: len(s.rows), constant=True)

class Sddm(QObject):
    capsChanged = Signal(); loginFailed = Signal(); loginSucceeded = Signal(); informationMessage = Signal(str)
    def __init__(self, can):
        super().__init__(); self.can = can; self.calls = []
    canPowerOff = Property(bool, lambda s: s.can, notify=capsChanged)
    canReboot = Property(bool, lambda s: s.can, notify=capsChanged)
    canSuspend = Property(bool, lambda s: s.can, notify=capsChanged)
    hostName = Property(str, lambda s: "testhost", constant=True)
    @Slot(str, str, int)
    def login(self, u, p, i): self.calls.append((u, p, i))
    @Slot()
    def powerOff(self): self.calls.append("off")
    @Slot()
    def reboot(self): self.calls.append("reboot")
    @Slot()
    def suspend(self): self.calls.append("suspend")

class Layout(QObject):
    def __init__(self, s): super().__init__(); self.s = s
    shortName = Property(str, lambda x: x.s, constant=True)
    longName = Property(str, lambda x: x.s, constant=True)
class Keyboard(QObject):
    changed = Signal()
    def __init__(self, caps, layouts):
        super().__init__(); self._c = caps; self._l = [Layout(x) for x in layouts]; self._cur = 0
    capsLock = Property(bool, lambda s: s._c, notify=changed)
    layouts = Property("QVariantList", lambda s: s._l, notify=changed)
    def _set(self, v): self._cur = v; self.changed.emit()
    currentLayout = Property(int, lambda s: s._cur, _set, notify=changed)

def users(n, icon=lambda i: ""):
    names = ["Alex Rivera", "Sam", "Olena Kovalenko", "Maximiliana Wolfeschlegelsteinhausen-Bergerdorff", "<b>Eve</b>", ""]
    return [dict(name=f"user{i}", realName=names[i % len(names)], homeDir=f"/home/user{i}", icon=icon(i), needsPassword=True)
            for i in range(n)]
def sessions(*names):
    return [dict(name=n, file=f"/s/{n.lower().replace(' ', '-')}.desktop", directory="/s", type=2, exec="x", comment="") for n in names]
STD = ("Plasma", "Sunshine", "Xfce")

def pump(ms=700): QTest.qWait(ms)

class Case:
    def __init__(self, name, nusers=2, sess=STD, size=(1920, 1080), last="", slast=0, can=True, caps=False,
                 layouts=("us", "ua"), bg="/nonexistent/wallpaper.png", rows=None, all_=True, preferred="sunshine"):
        self.name = name; del LOG[:]
        self.um = Users(users(nusers) if rows is None else rows, last, 0, all_)
        self.sm = Sessions(sessions(*sess), slast)
        self.sddm = Sddm(can); self.kb = Keyboard(caps, layouts)
        self.cfg = QQmlPropertyMap()
        for k, v in dict(background=bg, font="", preferredSession=preferred).items(): self.cfg.insert(k, v)
        v = self.v = QQuickView(); v.setResizeMode(QQuickView.SizeRootObjectToView); v.resize(*size)
        for k, o in dict(userModel=self.um, sessionModel=self.sm, sddm=self.sddm, keyboard=self.kb, config=self.cfg).items():
            v.rootContext().setContextProperty(k, o)
        v.setSource(QUrl.fromLocalFile(os.path.join(THEME, "Main.qml")))
        v.show(); v.requestActivate(); pump()
        check(self, v.status() == QQuickView.Ready, "loads: " + "; ".join(e.toString() for e in v.errors()))
        self.r = v.rootObject()
    def p(self, n):
        val = self.r.property(n)
        return val.toVariant() if hasattr(val, "toVariant") else val
    def key(self, k, mod=Qt.NoModifier, n=1):
        for _ in range(n): QTest.keyClick(self.v, k, mod); QTest.qWait(15)
        pump(60)
    def type(self, text):
        for ch in text: QTest.keyClick(self.v, ch)
        pump(60)
    def focus(self):
        return self.v.activeFocusItem()
    def focus_desc(self):
        it = self.focus()
        if it is None: return "none"
        if it.objectName(): return it.objectName()
        if it.property("label") is not None: return str(it.property("label"))
        while it is not None and not it.objectName(): it = it.parentItem()
        return it.objectName() if it else "none"
    def shot(self, tag=""):
        pump(500); img = self.v.grabWindow(); img.save(os.path.join(OUT, self.name + tag + ".png"))
    def done(self, allowed=()):
        allowed = tuple(allowed) + ("Cannot open: file:///nonexistent/",)
        bad = [m for m in LOG if ("Error" in m or "TypeError" in m or ".qml:" in m or "QML" in m) and not any(a in m for a in allowed)]
        check(self, not bad, "no QML warnings: " + " | ".join(sorted(set(bad))[:4]))
        self.v.close(); self.v.setSource(QUrl()); self.v.deleteLater(); pump(50)

def check(c, ok, what):
    CHECKS[0] += 1
    if not ok: FAILS.append(f"{c.name}: {what}"); print("FAIL", c.name, what)

def eq(c, got, want, what): check(c, got == want, f"{what}: got {got!r}, want {want!r}")

# ---- user counts -----------------------------------------------------------
c = Case("users0", 0); c.shot()
eq(c, c.p("otherMode"), True, "0 users -> Other mode"); eq(c, c.focus_desc(), "name", "focus on name field")
c.type("bob"); c.key(Qt.Key_Return); eq(c, c.focus_desc(), "password", "Enter in name -> password")
c.type("pw"); c.key(Qt.Key_Return); eq(c, c.sddm.calls, [("bob", "pw", 0)], "login call"); c.done()

c = Case("users1", 1); c.shot()
eq(c, c.focus_desc(), "password", "initial focus"); c.type("secret"); c.key(Qt.Key_Enter)
eq(c, c.sddm.calls, [("user0", "secret", 0)], "keypad Enter logs in")
c.key(Qt.Key_Return); eq(c, len(c.sddm.calls), 1, "no double submit while busy")
c.sddm.loginFailed.emit(); pump(500)
eq(c, c.p("busy"), False, "not busy"); eq(c, c.focus_desc(), "password", "focus kept")
check(c, "Login failed" in c.p("message"), "failure message"); c.shot("-failed")
c.type("x"); c.key(Qt.Key_Return); eq(c, c.sddm.calls[-1], ("user0", "x", 0), "old password was cleared"); c.done()

c = Case("users2-lastuser", 2, last="user1"); c.shot()
eq(c, c.p("userName"), "user1", "last user preselected")
c.type("abc"); c.key(Qt.Key_Up); eq(c, c.focus_desc(), "users", "Up -> cards"); c.key(Qt.Key_Left)
eq(c, c.p("userName"), "user0", "Left selects"); c.key(Qt.Key_Return); eq(c, c.focus_desc(), "password", "Enter -> password")
c.key(Qt.Key_Return); eq(c, c.sddm.calls[-1], ("user0", "", 0), "password cleared on user change")
c.sddm.loginFailed.emit(); pump(100)
c.type("zz"); c.key(Qt.Key_Escape); c.key(Qt.Key_Return); eq(c, c.sddm.calls[-1], ("user0", "", 0), "Escape clears password")
c.sddm.loginFailed.emit(); pump(100)
c.key(Qt.Key_Escape); eq(c, c.focus_desc(), "users", "Escape on empty password -> cards")
c.key(Qt.Key_End); eq(c, c.p("otherMode"), True, "End -> Other"); c.shot("-other")
c.key(Qt.Key_Return); eq(c, c.focus_desc(), "name", "Other -> name field")
c.key(Qt.Key_Escape); eq(c, c.focus_desc(), "users", "Escape leaves name field")
# full Tab cycle
c.key(Qt.Key_Home); order = [c.focus_desc()]
for _ in range(9): c.key(Qt.Key_Tab); order.append(c.focus_desc())
eq(c, order, ["users", "password", "Show", "Log in", "session", "Keyboard: US", "Suspend", "Restart", "Shut down", "users"], "Tab order")
c.key(Qt.Key_Backtab, Qt.ShiftModifier); eq(c, c.focus_desc(), "Shut down", "Shift+Tab goes back")
c.key(Qt.Key_Return); c.key(Qt.Key_Backtab, Qt.ShiftModifier); c.key(Qt.Key_Space); c.key(Qt.Key_Backtab, Qt.ShiftModifier); c.key(Qt.Key_Return)
eq(c, c.sddm.calls[-3:], ["off", "reboot", "suspend"], "power buttons by keyboard")
c.key(Qt.Key_Backtab, Qt.ShiftModifier); c.key(Qt.Key_Return); eq(c, c.focus_desc(), "Keyboard: UA", "layout cycles")
c.key(Qt.Key_Backtab, Qt.ShiftModifier); c.key(Qt.Key_Return); eq(c, c.focus_desc(), "sessionlist", "session list opens"); c.shot("-sessionlist")
c.key(Qt.Key_Down); c.key(Qt.Key_Return); eq(c, c.p("sessionIndex"), 1, "pick session"); eq(c, c.focus_desc(), "session", "focus returns")
c.key(Qt.Key_Return); c.key(Qt.Key_Down); c.key(Qt.Key_Escape); eq(c, (c.p("sessionIndex"), c.focus_desc()), (1, "session"), "Escape closes list")
c.key(Qt.Key_Return); c.key(Qt.Key_Tab); eq(c, c.focus_desc(), "Keyboard: UA", "Tab from open list")
# show / hide
c.key(Qt.Key_Backtab, Qt.ShiftModifier, 3); eq(c, c.focus_desc(), "Show", "reach Show"); c.key(Qt.Key_Space)
eq(c, (c.p("showPassword"), c.focus_desc()), (True, "Hide"), "show password"); c.shot("-shown"); c.done()

c = Case("users30", 30, last="user17"); c.shot()
eq(c, c.p("userName"), "user17", "last user preselected among 30")
c.key(Qt.Key_Up); c.shot("-focus-cards"); c.key(Qt.Key_End); c.shot("-end"); eq(c, c.p("userIndex"), 30, "End")
c.key(Qt.Key_Left); eq(c, c.p("userName"), "user29", "Left from Other"); c.key(Qt.Key_Home); c.key(Qt.Key_Right, n=12)
eq(c, c.p("userName"), "user12", "Right x12"); c.shot("-scrolled"); c.done()

# ---- sessions ----------------------------------------------------------------
c = Case("sessions-empty", 2, sess=()); c.shot()
eq(c, c.p("sessionIndex"), -1, "no session"); c.type("pw"); c.key(Qt.Key_Return)
eq(c, c.sddm.calls, [], "login blocked"); check(c, "No desktop session" in c.p("message"), "says why")
c.sm.reset(sessions("Sway")); pump(); eq(c, c.p("sessionIndex"), 0, "session installed at runtime is selected"); c.done()

c = Case("sessions-shrunk", 2, slast=2); eq(c, c.p("sessionIndex"), 2, "remembered Xfce")
c.sm.reset(sessions("Plasma", "Sunshine")); pump(); eq(c, c.p("sessionIndex"), 1, "removed -> preferred")
c.shot(); c.type("pw"); c.key(Qt.Key_Return); eq(c, c.sddm.calls, [("user0", "pw", 1)], "valid index sent")
c.sddm.loginFailed.emit()
c.sm.reset(sessions("Niri", "Plasma", "Sunshine")); pump(); eq(c, c.p("sessionIndex"), 2, "selection follows file when rows move")
c.sm.reset([]); pump(); eq(c, c.p("sessionIndex"), -1, "all removed")
c.sm.reset(sessions("Niri", "Sunshine")); pump(); eq(c, c.p("sessionIndex"), 1, "restored after reappearing")
c.done()

for bad in (-1, 99):
    c = Case(f"sessions-lastindex{bad}", 2, sess=("Plasma", "Sunshine"), slast=bad)
    eq(c, c.p("sessionIndex"), 1, "invalid lastIndex -> preferred"); c.done()
c = Case("sessions-nopreferred", 2, sess=("Plasma", "Xfce"), slast=7); eq(c, c.p("sessionIndex"), 0, "first"); c.done()
c = Case("sessions-many", 2, sess=[f"Desktop number {i} with a rather long descriptive name" for i in range(25)], slast=20, size=(1366, 768))
c.key(Qt.Key_Tab, n=3); c.key(Qt.Key_Return); c.shot(); c.key(Qt.Key_End); c.key(Qt.Key_Return); eq(c, c.p("sessionIndex"), 24, "scroll to last"); c.done()

# ---- files, avatars, hardware ----------------------------------------------
c = Case("missing-files", 2, rows=users(4, lambda i: ["/nonexistent/a.png", "file:///nonexistent/b.png", "", "file:///usr/share/sddm/faces/.face.icon"][i]),
         bg="/nonexistent/bg.png")
c.shot(); c.done(allowed=("Cannot open", "QQuickImage", "QQuickCanvasItem", "nonexistent"))
corrupt = os.path.join(TMP, "corrupt.png"); open(corrupt, "wb").write(b"not a picture")
c = Case("corrupt-files", 1, rows=users(1, lambda i: corrupt), bg=corrupt); c.shot()
c.done(allowed=("QML Image", "Error decoding", "Unsupported image", "corrupt"))
def faces(i): return ["file://" + FACE, FACE, ""][i % 3]
c = Case("photos-bright-wallpaper", rows=users(3, faces), bg=WALL, caps=True); pump(500); c.shot(); c.done()
home = os.path.join(TMP, "home"); os.makedirs(home); shutil.copy(FACE, os.path.join(home, ".face.icon"))
c = Case("home-face-icon", rows=[dict(name="a", realName="A", homeDir=home, icon="file://" + home + "/.face.icon", needsPassword=True)])
def walk(i):
    yield i
    for ch in i.childItems(): yield from walk(ch)
pump(500); check(c, any(i.property("hasPhoto") is True for i in walk(c.r)), "extensionless ~/.face.icon is shown"); c.shot(); c.done()
c = Case("pam-message", 1); c.type("x"); c.key(Qt.Key_Return); c.sddm.informationMessage.emit("Account is locked."); c.sddm.loginFailed.emit(); pump(200)
eq(c, c.p("message"), "Login failed. Account is locked.", "PAM text survives failure"); c.done()
c = Case("missing-font", 1); c.cfg.insert("font", "No Such Font 123"); c.shot(); c.type("p"); c.key(Qt.Key_Return); eq(c, len(c.sddm.calls), 1, "works with missing font"); c.done()
c = Case("no-background-key", 1, bg=""); c.shot(); c.done()
c = Case("no-power-no-layouts", 1, can=False, layouts=()); c.shot()
order = []
for _ in range(5): c.key(Qt.Key_Tab); order.append(c.focus_desc())
eq(c, order, ["Show", "Log in", "session", "users", "password"], "hidden buttons skipped"); c.done()
c = Case("unlisted-network-user", 2, last="ldapuser", all_=False); eq(c, c.p("otherMode"), True, "Other")
c.type("pw"); c.key(Qt.Key_Return); eq(c, c.sddm.calls, [("ldapuser", "pw", 0)], "prefilled"); c.done()
c = Case("deleted-last-user", 2, last="gone"); eq(c, c.p("userName"), "user0", "first user"); c.done()

# ---- mouse -------------------------------------------------------------------
def find(item, pred, out=None):
    out = [] if out is None else out
    if item.isVisible():
        if pred(item): out.append(item)
        for ch in item.childItems(): find(ch, pred, out)
    return out
def click(c, item):
    pt = item.mapToScene(item.boundingRect().center()).toPoint()
    QTest.mouseClick(c.v, Qt.LeftButton, Qt.NoModifier, pt); pump(300)
def labelled(c, text):
    got = find(c.r, lambda i: i.property("label") == text or i.property("text") == text)
    assert got, text
    return got[0]
def named(c, n): return find(c.r, lambda i: i.objectName() == n)[0]

c = Case("mouse", 3)
click(c, labelled(c, "Sam")); eq(c, (c.p("userName"), c.focus_desc()), ("user1", "password"), "click card")
c.type("pw"); click(c, labelled(c, "Show")); eq(c, c.p("showPassword"), True, "click Show")
click(c, labelled(c, "Log in")); eq(c, c.sddm.calls[-1], ("user1", "pw", 0), "click Log in"); c.sddm.loginFailed.emit(); pump()
click(c, named(c, "session")); click(c, labelled(c, "Xfce")); eq(c, c.p("sessionIndex"), 2, "click session row")
click(c, named(c, "session")); check(c, find(c.r, lambda i: i.objectName() == "sessionlist"), "list open")
QTest.mouseClick(c.v, Qt.LeftButton, Qt.NoModifier, QPoint(1500, 200)); pump(300)
check(c, not find(c.r, lambda i: i.objectName() == "sessionlist"), "outside click closes list")
for t in ("Suspend", "Restart", "Shut down"): click(c, labelled(c, t))
eq(c, c.sddm.calls[-3:], ["suspend", "reboot", "off"], "click power buttons")
click(c, labelled(c, "Keyboard: US")); eq(c, c.kb.currentLayout, 1, "click layout")
from PySide6.QtGui import QWheelEvent
from PySide6.QtCore import QPointF
cards = named(c, "users"); at = cards.mapToScene(cards.boundingRect().center())
before = c.p("userIndex")
QGuiApplication.sendEvent(c.v, QWheelEvent(at, at, QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)); pump(300)
eq(c, c.p("userIndex"), before + 1, "wheel selects next"); c.done()
c = Case("mouse30", 30); click(c, labelled(c, ">")); click(c, labelled(c, ">")); eq(c, c.p("userIndex"), 2, "arrow button"); c.done()

# ---- resolutions -------------------------------------------------------------
for w, h in ((1366, 768), (1920, 1080), (2560, 1440), (3840, 2160), (1280, 1024), (1024, 768), (1080, 1920), (3440, 1440)):
    c = Case(f"size-{w}x{h}", 30 if w == 1366 else 2, size=(w, h), caps=True)
    c.key(Qt.Key_Return); c.sddm.loginFailed.emit(); c.shot()
    c.key(Qt.Key_Up); c.key(Qt.Key_End); c.shot("-other"); c.done()

shutil.rmtree(TMP)
print(f"{CHECKS[0]} checks, {len(FAILS)} failed")
sys.exit(1 if FAILS else 0)
