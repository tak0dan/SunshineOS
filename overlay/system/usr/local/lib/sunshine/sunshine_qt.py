"""The look of the Sunshine GUI windows (design system v2, docs/tools-style.md sec 9): theme from the tokens, the hero with the sun motif,
the step list, the details drawer, cards, and the window all care tools share. Colours, sizes and times come from tools-style-tokens.json only.
Needs PyQt6. Words are passed in by the caller (tr), nothing here is translated."""
import json
import math
import os
import time

from PyQt6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QFontMetrics, QColor, QGuiApplication, QPainter, QPainterPath, QPen, QShortcut, QKeySequence
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QProgressBar, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

LIB = os.environ.get("SUNSHINE_LIB", "/usr/local/lib/sunshine/")
TOKEN_PATHS = (os.environ.get("SUNSHINE_TOKENS", ""), os.path.join(LIB, "tools-style-tokens.json"),
               os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools-style-tokens.json"),
               os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 6, "docs", "tools-style-tokens.json"))   # a checkout: the one source
# state -> (glyph, colour role); spec 7 and 7a. The glyph is also the accessible text, so a colour is never the only signal.
GLYPH = {"pending": ("·", "text_muted"), "running": ("◉", "accent_ui"), "succeeded": ("✔", "success_text"), "verified": ("✔", "success_text"),
         "failed": ("✘", "danger_text"), "timed-out": ("✘", "danger_text"), "skipped": ("–", "text_muted"), "cancelled": ("–", "text_muted"),
         "unverified": ("!", "warning_text"), "manual": ("!", "warning_text"), "rolled-back": ("↺", "info_text")}
HERO_ROLE = {"idle": "accent_ui", "checking": "accent_ui", "planning": "accent_ui", "working": "accent_ui", "waiting": "text_muted",
             "success": "success_text", "success-with-warnings": "success_text", "needs-reboot": "info_text", "needs-restart": "info_text",
             "needs-logout": "info_text", "needs-attention": "warning_text", "failed": "danger_text", "rolled-back": "info_text",
             "offline": "text_muted"}
MOVING = ("checking", "planning", "working")


def load_tokens():
    for path in TOKEN_PATHS:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    raise RuntimeError("tools-style-tokens.json not found")


def reduced_motion(env=None):
    """The one switch: SUNSHINE_REDUCE_MOTION, motion=reduced or animation=off in tools.conf (same rule as the terminal library)."""
    env = os.environ if env is None else env
    if env.get("SUNSHINE_REDUCE_MOTION"):
        return True
    try:
        import sunshine_ui
        return sunshine_ui._conf("motion", "full", env) == "reduced" or sunshine_ui._conf("animation", "on", env) == "off"
    except Exception:
        return False


def detect_mode(env=None):
    """dark or light: SUNSHINE_THEME, then the desktop's colour scheme; an unknown desktop keeps the dark look the tools always had."""
    env = os.environ if env is None else env
    if env.get("SUNSHINE_THEME") in ("dark", "light"):
        return env["SUNSHINE_THEME"]
    try:
        hint = QGuiApplication.styleHints().colorScheme()
        if hint == Qt.ColorScheme.Light:
            return "light"
    except Exception:
        pass
    return "dark"


class Theme:
    def __init__(self, sun=None, mode=None, tokens=None):
        self.tokens = tokens or load_tokens()
        suns = self.tokens["suns"]
        self.sun = sun or os.environ.get("SUNSHINE_SUN") or "sol"
        if self.sun not in suns:
            self.sun = "sol"
        self.mode = mode or detect_mode()
        self.c = suns[self.sun][self.mode]
        self.reduced = reduced_motion()

    def type(self, n):
        return self.tokens["type"][str(n)]["size"]

    def space(self, n):
        return self.tokens["space"][str(n)]

    def radius(self, n):
        return self.tokens["radius"][str(n)]

    def ms(self, travel=4):
        """Duration of an animation of `travel` px (token); 0 under reduced motion."""
        return 0 if self.reduced else self.tokens["motion"][str(travel)]

    def qss(self):
        c, t, sp, ra = self.c, self.type, self.space, self.radius
        h = self.tokens["control"]["height"]
        return f"""
QWidget {{ background: {c['surface']}; color: {c['text']}; font-size: {t(0)}px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: {t(4)}px; font-weight: 600; }}
QLabel#muted, QLabel#caption {{ color: {c['text_muted']}; }}
QLabel#caption {{ font-size: {t(-1)}px; }}
QLabel#heading {{ color: {c['text_muted']}; font-size: {t(-1)}px; font-weight: 600; }}
QLabel[state="succeeded"], QLabel[state="verified"] {{ color: {c['success_text']}; }}
QLabel[state="failed"], QLabel[state="timed-out"] {{ color: {c['danger_text']}; }}
QLabel[state="unverified"], QLabel[state="manual"] {{ color: {c['warning_text']}; }}
QLabel[state="rolled-back"] {{ color: {c['info_text']}; }}
QLabel[state="running"] {{ color: {c['text']}; font-weight: 600; }}   /* accent_ui is a 3:1 shape colour, not a text colour: the active row shows it as its left edge */
QLabel[state="pending"], QLabel[state="skipped"], QLabel[state="cancelled"] {{ color: {c['text_muted']}; }}
QFrame#row {{ background: transparent; border-left: {sp(-3)}px solid transparent; border-radius: {ra(-2)}px; min-height: {h}px; }}
QFrame#row[active="true"] {{ background: {c['surface_raised']}; border-left-color: {c['accent_ui']}; }}
QFrame#row:focus {{ border: 2px solid {c['accent_ui']}; }}
QFrame#card {{ background: {c['surface_raised']}; border-radius: {ra(1)}px; }}
QFrame#card[kind="restart"] {{ border-left: {sp(-3)}px solid {c['info_text']}; }}
QFrame#card[kind="restore"] {{ border-left: {sp(-3)}px solid {c['success_text']}; }}
QFrame#card[kind="warn"] {{ border-left: {sp(-3)}px solid {c['warning_text']}; }}
QFrame#drawer {{ background: {c['surface_raised']}; border-radius: {ra(1)}px; }}
QPlainTextEdit#well {{ font-family: monospace; font-size: {t(-1)}px; background: {c['surface_inset']}; border: none; border-radius: {ra(-2)}px; padding: {sp(-2)}px; }}
QPushButton {{ background: transparent; color: {c['text']}; border: 1px solid {c['ui']}; border-radius: {ra(-1)}px; padding: 0 {sp(0)}px; min-height: {h}px; }}
QPushButton:hover {{ background: {c['surface_overlay']}; }}
QPushButton:pressed {{ background: {c['surface_inset']}; }}
QPushButton:focus {{ border: 2px solid {c['accent_ui']}; }}
QPushButton:disabled {{ color: {c['text_muted']}; border-color: {c['surface_overlay']}; }}
QPushButton#primary {{ background: {c['accent']}; color: {c['on_accent']}; border: 1px solid {c['accent']}; font-weight: 600; }}
QPushButton#primary:hover {{ border-color: {c['text']}; }}
QPushButton#primary:focus {{ border: 2px solid {c['text']}; }}
QPushButton#tile {{ text-align: left; background: {c['surface_raised']}; border: 1px solid transparent; border-radius: {ra(1)}px; padding: {sp(-1)}px {sp(0)}px; min-height: {sp(3)}px; }}
QPushButton#tile:hover {{ background: {c['surface_overlay']}; border-color: {c['accent_ui']}; }}
QPushButton#tile:focus {{ border: 2px solid {c['accent_ui']}; }}
QProgressBar {{ border: none; background: {c['surface_inset']}; border-radius: {ra(-3)}px; max-height: {sp(-2)}px; min-height: {sp(-2)}px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {c['accent_ui']}; border-radius: {ra(-3)}px; }}
QPushButton#primary QLabel {{ color: {c['on_accent']}; background: {c['accent']}; }}
QLabel#sub {{ color: {c['text_muted']}; }}
QFrame#line {{ background: {c['surface_overlay']}; max-height: 1px; }}
QToolTip {{ background: {c['surface_overlay']}; color: {c['text']}; border: 1px solid {c['ui']}; }}
"""


def make_app(argv, desktop_file):
    """The QApplication every care window uses: fractional HiDPI scales stay exact, the theme is applied."""
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(argv)
    app.setDesktopFileName(desktop_file)
    app.theme = Theme()
    app.setStyleSheet(app.theme.qss())
    return app


def theme_of(widget=None):
    app = QApplication.instance()
    return getattr(app, "theme", None) or Theme()


def fmt_seconds(s):
    """'7 s', '1 min 05 s'; nothing for a missing or impossible duration."""
    if s is None or s < 1:
        return ""
    s = int(round(s))
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60:02d} s"


class Hero(QWidget):
    """The sun: a disc and 8 rays in the state's colour. working = the rays turn slowly (25 fps, only while visible and moving);
    idle = a slow opacity pulse; success = a check inside the sun and one ray burst; other states are still. Reduced motion = always still."""

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme, self.state, self.phase, self.burst = theme, "idle", 0.0, 1.0
        size = theme.space(5)
        self.setFixedSize(size, size)
        self.setAccessibleName("status")
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.tick)
        self.t0 = time.monotonic()
        self.set_state("idle")

    def animated(self):
        return not self.theme.reduced and self.state in MOVING + ("idle",) and self.isVisible()

    def set_state(self, state, description=""):
        was = self.state
        self.state = state if state in HERO_ROLE else "idle"
        self.setAccessibleDescription(description or self.state)
        self.burst = 0.0 if (self.state.startswith("success") and was != self.state and not self.theme.reduced and self.isVisible()) else 1.0   # a hidden window has nobody to see the burst
        self.t0 = time.monotonic()
        self.sync()
        self.update()

    def sync(self):
        (self.timer.start if self.animated() or self.burst < 1.0 else self.timer.stop)()

    def showEvent(self, e):
        super().showEvent(e)
        self.sync()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.timer.stop()

    def tick(self):
        now = time.monotonic() - self.t0
        if self.burst < 1.0:
            self.burst = min(1.0, now * 1000 / max(1, self.theme.tokens["motion"]["16"]))
        self.phase = now
        if self.burst >= 1.0 and not self.animated():
            self.timer.stop()
        self.update()

    def color(self):
        return QColor(self.theme.c[HERO_ROLE[self.state]])

    def paintEvent(self, _):
        p = QPainter(self)
        paint_sun(p, self.width(), self.theme, self.state, self.phase, self.burst)
        p.end()


def paint_sun(p, w, theme, state, phase=0.0, burst=1.0):
    """The sun motif on painter p in a w x w square: a disc and 8 rays in the state's colour, the state mark in the disc."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    mid = QPointF(w / 2, w / 2)
    col = QColor(theme.c[HERO_ROLE[state]])
    r = w * 0.22
    spin = phase * 360 / 24 if state in MOVING and not theme.reduced else 0   # one turn in 24 s: calm
    pulse = 1.0
    if state == "idle" and not theme.reduced:
        pulse = 0.75 + 0.25 * (0.5 + 0.5 * math.sin(phase * 2 * math.pi / 1.656))     # 4 x 414 ms, opacity only
    still = state in ("waiting", "offline")
    pen = QPen(col, w * 0.055, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    if not (state == "offline"):
        reach = 0.86 + 0.14 * burst
        for i in range(8):
            a = math.radians(spin + i * 45)
            dx, dy = math.cos(a), math.sin(a)
            c = QColor(col)
            c.setAlphaF((0.55 if still else pulse) * (1.0 if burst >= 1.0 else burst))
            pen.setColor(c)
            p.setPen(pen)
            p.drawLine(QPointF(mid.x() + dx * w * 0.32, mid.y() + dy * w * 0.32), QPointF(mid.x() + dx * w * 0.44 * reach, mid.y() + dy * w * 0.44 * reach))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(col)
    p.drawEllipse(mid, r * 1.25, r * 1.25)
    ink = QColor(theme.c["surface"])
    mark = QPen(ink, w * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(mark)
    p.setBrush(Qt.BrushStyle.NoBrush)
    s, m = state, mid
    u = w * 0.1
    if s.startswith("success"):
        path = QPainterPath(QPointF(m.x() - u * 0.9, m.y()))
        path.lineTo(m.x() - u * 0.2, m.y() + u * 0.7)
        path.lineTo(m.x() + u * 1.0, m.y() - u * 0.7)
        p.drawPath(path)
    elif s in ("failed", "needs-attention"):
        p.drawLine(QPointF(m.x(), m.y() - u * 0.9), QPointF(m.x(), m.y() + u * 0.15))
        p.drawPoint(QPointF(m.x(), m.y() + u * 0.8))
    elif s in ("needs-reboot", "needs-restart", "needs-logout", "rolled-back"):
        p.drawArc(QRectF(m.x() - u, m.y() - u, 2 * u, 2 * u), 40 * 16, 280 * 16)
        p.drawLine(QPointF(m.x() + u * 0.77, m.y() - u * 0.64), QPointF(m.x() + u * 1.25, m.y() - u * 0.25))
        p.drawLine(QPointF(m.x() + u * 0.77, m.y() - u * 0.64), QPointF(m.x() + u * 0.3, m.y() - u * 0.95))


class StepRow(QFrame):
    activated = pyqtSignal(int)

    def __init__(self, index, parent=None):
        super().__init__(parent)
        self.index = index
        self.setObjectName("row")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        lay = QHBoxLayout(self)
        t = theme_of()
        lay.setContentsMargins(t.space(-2), 0, t.space(-1), 0)
        self.glyph, self.title, self.time = QLabel(), QLabel(), QLabel()
        self.glyph.setFixedWidth(t.space(0))
        self.glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time.setObjectName("caption")
        lay.addWidget(self.glyph)
        lay.addWidget(self.title, 1)
        lay.addWidget(self.time)

    def set_step(self, step, words):
        st = step["state"]
        self.glyph.setText(GLYPH.get(st, GLYPH["pending"])[0])
        for w in (self.glyph, self.title):
            w.setProperty("state", st)
            w.style().unpolish(w)
            w.style().polish(w)
        tag = f"  ({words.get(step['kind'], step['kind'])})" if step.get("kind") else ""
        self.title.setText(step["title"] + tag)
        self.time.setText(fmt_seconds(step.get("seconds")))
        self.setProperty("active", st == "running")
        self.style().unpolish(self)
        self.style().polish(self)
        self.setAccessibleName(f"{step['title']}: {words.get(st, st)}")

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit(self.index)
        elif e.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.focusNextPrevChild(e.key() == Qt.Key.Key_Down)
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        self.setFocus()
        self.activated.emit(self.index)


class StepList(QWidget):
    """One row per step, 44 px high; Up/Down/Tab move, Enter/Space/click opens the drawer for that step."""
    activated = pyqtSignal(int)

    def __init__(self, words, parent=None):
        super().__init__(parent)
        self.words, self.rows = words, []
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)

    def set_steps(self, steps):
        while len(self.rows) < len(steps):
            row = StepRow(len(self.rows))
            row.activated.connect(self.activated)
            self.lay.addWidget(row)
            self.rows.append(row)
        for row in self.rows[len(steps):]:
            row.hide()
        for row, step in zip(self.rows, steps):
            row.set_step(step, self.words)
            row.show()


class Drawer(QFrame):
    """'Why / Evidence / What I tried' (+ the exact commands for a manual step, + optional log), slides open in the 16 px token time."""

    def __init__(self, labels, parent=None):
        super().__init__(parent)
        self.setObjectName("drawer")
        t = theme_of()
        self.t = t
        self.labels = labels
        lay = QVBoxLayout(self)
        lay.setContentsMargins(t.space(1), t.space(0), t.space(1), t.space(0))
        lay.setSpacing(t.space(-2))
        self.parts = {}
        for key in ("why", "evidence", "tried", "manual"):
            head, body = QLabel(labels[key]), QLabel()
            head.setObjectName("heading")
            body.setWordWrap(True)
            body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if key in ("evidence", "manual"):
                body.setStyleSheet(f"font-family: monospace; font-size: {t.type(-1)}px; background: {t.c['surface_inset']}; padding: {t.space(-2)}px; border-radius: {t.radius(-2)}px;")
            lay.addWidget(head)
            lay.addWidget(body)
            self.parts[key] = (head, body)
        self.log = QPlainTextEdit()
        self.log.setObjectName("well")
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        self.log.setMaximumHeight(160)
        self.log_head = QLabel(labels["log"])
        self.log_head.setObjectName("heading")
        lay.addWidget(self.log_head)
        lay.addWidget(self.log)
        self.copy = QPushButton(labels["copy"])
        self.copy.clicked.connect(lambda: QApplication.clipboard().setText(self.text()))
        lay.addWidget(self.copy, 0, Qt.AlignmentFlag.AlignLeft)
        self.anim = QPropertyAnimation(self, b"maximumHeight")
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setVisible(False)
        self.log_head.hide()
        self.log.hide()

    def show_step(self, step):
        """Fill from a care_model step; a section without content is hidden, so nothing says 'none' to the reader."""
        tried = "\n".join(f"{GLYPH.get(r['state'], ('·',))[0]} {r['strategy']}" + (f" ({r['kind']})" if r.get("kind") and r["kind"] != "strategy" else "")
                          + (f"  {fmt_seconds(r.get('seconds'))}" if r.get("seconds") is not None else "") + (f"  {r['error']}" if r.get("error") else "")
                          for r in step.get("tried") or [])
        for key, text in (("why", step.get("why", "")), ("evidence", "\n".join(step.get("evidence") or [])), ("tried", tried),
                          ("manual", "\n".join(step.get("manual") or []))):
            head, body = self.parts[key]
            body.setText(text)
            head.setVisible(bool(text))
            body.setVisible(bool(text))

    def text(self):
        """The copyable report of what the drawer shows. Home paths and the user name are replaced (no personal data leaves the window)."""
        out = []
        for key in ("why", "evidence", "tried", "manual"):
            body = self.parts[key][1].text()
            if body:
                out.append(f"{self.labels[key]}\n{body}")
        if self.log.isVisible():
            out.append(f"{self.labels['log']}\n{self.log.toPlainText()[-4000:]}")
        text = "\n\n".join(out)
        home, user = os.path.expanduser("~"), os.environ.get("USER") or ""
        text = text.replace(home, "~") if home not in ("", "/") else text
        return text.replace(user, "<user>") if len(user) > 2 else text

    def toggle(self, on=None):
        on = (not self.isVisible()) if on is None else on
        if on == self.isVisible():
            return
        ms = self.t.ms(16)
        self.anim.stop()
        if on:
            self.setMaximumHeight(16777215)
            self.setVisible(True)
            if ms:
                full = self.sizeHint().height()
                self.anim.setDuration(ms)
                self.anim.setStartValue(0)
                self.anim.setEndValue(full)
                self.anim.finished.connect(lambda: self.setMaximumHeight(16777215))
                self.anim.start()
        else:
            self.setVisible(False)


class Card(QFrame):
    """A restart-needed or restore-point card: a title, a sentence, the state's word as a badge line, and one primary action."""

    def __init__(self, kind, title, body, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setProperty("kind", kind)
        t = theme_of()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(t.space(1), t.space(0), t.space(1), t.space(0))
        col = QVBoxLayout()
        col.setSpacing(t.space(-3))
        self.head, self.body = QLabel(title), QLabel(body)
        self.head.setStyleSheet("font-weight: 600;")
        self.body.setObjectName("muted")
        self.body.setWordWrap(True)
        col.addWidget(self.head)
        col.addWidget(self.body)
        lay.addLayout(col, 1)
        self.actions = QHBoxLayout()
        lay.addLayout(self.actions)
        self.setAccessibleName(title)
        self.setAccessibleDescription(body)

    def add_action(self, text, fn, primary=False):
        b = QPushButton(text)
        if primary:
            b.setObjectName("primary")
        b.clicked.connect(lambda checked=False: fn())
        self.actions.addWidget(b)
        return b


class CareWindow(QWidget):
    """Hero + sentence + progress + step list + cards + drawer + button row: the one window of update, health, fix and first aid."""

    def __init__(self, title, words, labels, parent=None):
        super().__init__(parent)
        t = self.t = theme_of()
        self.words, self.cards = words, []
        self.setWindowTitle(title)
        self.setMinimumWidth(480)
        self.resize(640, 10)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(t.space(1), t.space(1), t.space(1), t.space(1))
        outer.setSpacing(t.space(0))
        top = QHBoxLayout()
        top.setSpacing(t.space(1))
        self.hero = Hero(t)
        top.addWidget(self.hero)
        txt = QVBoxLayout()
        txt.setSpacing(t.space(-3))
        self.title = QLabel(title)
        self.title.setObjectName("title")
        self.title.setWordWrap(True)
        self.verdict = QLabel("")             # the one sentence under the title
        self.verdict.setObjectName("muted")
        self.verdict.setWordWrap(True)
        txt.addStretch(1)
        txt.addWidget(self.title)
        txt.addWidget(self.verdict)
        txt.addStretch(1)
        top.addLayout(txt, 1)
        outer.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        outer.addWidget(self.bar)
        self.step = QLabel("")                # the current step, one line under the bar
        self.step.setObjectName("caption")
        self.step.setWordWrap(True)
        self.step.hide()
        outer.addWidget(self.step)
        self.steps = StepList(words)
        self.steps.activated.connect(self.open_step)
        outer.addWidget(self.steps)
        self.card_box = QVBoxLayout()
        self.card_box.setSpacing(t.space(-1))
        outer.addLayout(self.card_box)
        self.drawer = Drawer(labels)
        outer.addWidget(self.drawer)
        outer.addStretch(1)
        self.links = QHBoxLayout()            # secondary actions on their own row: a long translation never squeezes a label
        self.links.setSpacing(t.space(-2))
        outer.addLayout(self.links)
        self.buttons = QHBoxLayout()          # the closing row: the one primary action and Close
        self.buttons.setSpacing(t.space(-2))
        outer.addLayout(self.buttons)
        self.model = None
        self.labels = labels
        QShortcut(QKeySequence("Alt+D"), self, activated=self.toggle_details)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.escape)

    def button(self, text, fn, primary=False, shortcut="", link=False):
        b = QPushButton(text)
        b.setMinimumWidth(b.sizeHint().width())          # a translation is never clipped: the window grows instead
        if primary:
            b.setObjectName("primary")
        b.clicked.connect(lambda checked=False: fn())
        if shortcut:
            b.setToolTip(shortcut)
        (self.links if link else self.buttons).addWidget(b)
        return b

    def set_state(self, state, title, sentence=""):
        self.hero.set_state(state, f"{title}. {sentence}".strip())
        self.title.setText(title)
        self.verdict.setText(sentence)
        self.setAccessibleDescription(f"{title}. {sentence}")

    def say_step(self, text):
        self.step.setText(text)
        self.step.setVisible(bool(text))

    def set_progress(self, fraction):
        """A determinate bar only with a real fraction; without one the bar moves (or, in reduced motion, stays empty and the step line says what happens)."""
        if fraction is None:
            self.bar.setRange(0, 0 if not self.t.reduced else 100)
            self.bar.setValue(0)
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(int(fraction * 100))

    def show_steps(self, steps):
        self.model_steps = steps
        self.steps.set_steps(steps)

    def open_step(self, index):
        self.drawer.show_step(self.model_steps[index])
        self.drawer.toggle(True)

    def toggle_details(self):
        steps = getattr(self, "model_steps", [])
        if not self.drawer.isVisible() and steps:
            self.drawer.show_step(next((x for x in steps if x["state"] in ("failed", "manual")), steps[0]))
        self.drawer.toggle()

    def escape(self):
        if self.drawer.isVisible():
            self.drawer.toggle(False)

    def add_card(self, kind, title, body):
        c = Card(kind, title, body)
        self.card_box.addWidget(c)
        self.cards.append(c)
        return c

    def clear_cards(self):
        for c in self.cards:
            c.setParent(None)
            c.deleteLater()
        self.cards = []


class Tile(QPushButton):
    """A Welcome tile from the label 'icon title\\nsentence': the title bold, the sentence muted, both wrap, nothing is clipped."""

    def text(self):
        return self.label          # the full label for callers and tests; the painted text is in the two labels

    def __init__(self, label, fn, parent=None):
        super().__init__(parent)
        self.label = label
        self.setObjectName("tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        title, _, sub = label.replace("&&", "&").partition("\n")      # '&&' is a button's escaped ampersand; a label shows it as it is
        t = theme_of()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(t.space(0), t.space(-1), t.space(0), t.space(-1))
        lay.setSpacing(t.space(-3))
        for text, name in ((title, ""), (sub, "caption")):
            if not text:
                continue
            lab = QLabel(text)
            lab.setObjectName(name)
            lab.setWordWrap(True)
            lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            if not name:
                lab.setStyleSheet("font-weight: 600; background: transparent;")
            lay.addWidget(lab)
        self.setAccessibleName(title)
        self.setAccessibleDescription(sub)
        # room for the title and two lines of the sentence (a layout inside a button does not do height-for-width)
        small = QFont(self.font())
        small.setPixelSize(t.type(-1))
        self.setMinimumHeight(2 * t.space(-1) + 2 * t.space(-3) + QFontMetrics(self.font()).lineSpacing() * 5 // 4 + 2 * QFontMetrics(small).lineSpacing() + t.space(-3))
        self.clicked.connect(lambda checked=False: fn())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # the estimate above ignores the style's padding and the width a sentence wraps at: ask the layout for the real height
        inner = self.contentsRect()
        need = self.layout().totalHeightForWidth(inner.width()) + self.height() - inner.height()
        if need > self.minimumHeight():
            self.setMinimumHeight(need)
            self.layout().invalidate()   # the labels were laid out at the old, shorter height
            self.layout().activate()


def notice_qss(name):
    """A warning banner (Welcome's install and rollback notices): the warning role as text and edge on the raised surface."""
    t = theme_of()
    return (f"QLabel#{name} {{ background: {t.c['surface_raised']}; color: {t.c['text']}; border-left: {t.space(-3)}px solid {t.c['warning_text']}; "
            f"border-radius: {t.radius(-1)}px; padding: {t.space(-1)}px; }}")


def sun_icon(theme, state, size=64):
    """A QIcon of the sun in a state (tray, notifications, window icon): the same drawing as the hero."""
    from PyQt6.QtGui import QIcon, QPixmap
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_sun(p, size, theme, state)
    p.end()
    return QIcon(pm)
