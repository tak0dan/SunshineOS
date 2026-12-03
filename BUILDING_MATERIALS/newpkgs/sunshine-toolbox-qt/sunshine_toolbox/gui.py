"""The window: pages on the left, actions in the middle, the queue on the right; a run view with live progress."""
from __future__ import annotations

import getpass
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import tomllib
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, Qt, pyqtSignal
from PyQt6.QtGui import QFont, QFontDatabase, QIcon, QTextCursor
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                             QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                             QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import catalogue, cli, runner

HISTORY = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "sunshine-toolbox" / "history.json"
APP_CATALOGUES = [os.environ.get("SUNSHINE_APP_CATALOGUE", ""), "/usr/share/sunshine/catalogue.toml"]
QUICK = ["update.preflight", "pacman.keys", "mirrors.arch", "update.system", "clean.cache", "doctor.check"]

# one dark palette for the whole window (the same as the installer); nothing is left to the desktop theme's translucency
STYLE = """
QWidget { background: #1d1526; color: #f6ead6; font-size: 14px; }
QLabel { background: transparent; }
QListWidget#nav { background: #17101f; border: 0; padding: 6px; font-size: 15px; outline: 0; }
QListWidget#nav::item { padding: 10px 12px; border-radius: 8px; }
QListWidget#nav::item:selected { background: #ffb86b; color: #2a1a0e; }
QLabel#h1 { font-size: 24px; font-weight: bold; color: #ffb86b; }
QLabel#section { font-size: 16px; font-weight: bold; color: #ff9654; padding-top: 12px; }
QLabel#muted { color: #b9a995; }
QLabel#good { color: #9fdc8a; } QLabel#bad { color: #ff8a7a; }
QFrame#card { background: #271c31; border: 1px solid #3a2a47; border-radius: 10px; }
QFrame#card QLabel { background: transparent; }
QFrame#side { background: #17101f; border: 0; }
QFrame#side QLabel { background: transparent; }
QPushButton { background: #3a2a47; border: 1px solid #6a4f74; border-radius: 6px; padding: 6px 14px; }
QPushButton:hover { background: #4a3659; border-color: #ffb86b; }
QPushButton:disabled { background: #2a2033; color: #8b7a8f; border-color: #3d2f48; }
QPushButton#primary { background: #ffb86b; color: #2a1a0e; border: 0; font-weight: bold; padding: 9px 16px; }
QPushButton#primary:disabled { background: #5a4a3a; color: #b9a995; }
QLineEdit, QPlainTextEdit, QTableWidget, QTreeWidget, QListWidget { background: #271c31; border: 1px solid #3a2a47; border-radius: 6px; selection-background-color: #ffb86b; selection-color: #2a1a0e; }
QHeaderView::section { background: #3a2a47; color: #f6ead6; border: 0; padding: 6px; }
QProgressBar { background: #271c31; border: 1px solid #3a2a47; border-radius: 6px; text-align: center; }
QProgressBar::chunk { background: #ffb86b; border-radius: 5px; }
QScrollArea { border: 0; }
QScrollBar:vertical { background: #1d1526; width: 11px; } QScrollBar::handle:vertical { background: #5a4262; border-radius: 5px; min-height: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QCheckBox::indicator, QTreeWidget::indicator { width: 15px; height: 15px; border: 1px solid #6a4f74; border-radius: 3px; background: #1d1526; }
QCheckBox::indicator:checked, QTreeWidget::indicator:checked { background: #ffb86b; }
QMessageBox, QInputDialog, QDialog { background: #1d1526; }
"""


def label(text, name=None, wrap=True):
    w = QLabel(text)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        w.setObjectName(name)
    return w


def output(cmd, timeout=20):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


class Bridge(QObject):
    """Carries results from background threads to the window's thread."""
    done = pyqtSignal(object, object)


class Toolbox(QWidget):
    def __init__(self, categories, actions):
        super().__init__()
        self.categories, self.actions = categories, actions
        self.queue: list[dict] = []
        self.workers: list[threading.Thread] = []
        self.bridge = Bridge(self)
        self.bridge.done.connect(lambda then, result: then(result))
        self.running = None
        self.live = os.path.isdir("/run/archiso")
        self.setWindowTitle("Sunshine Toolbox")
        self.setObjectName("root")
        self.resize(1180, 760)
        self.setMinimumSize(960, 600)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.nav = QListWidget(objectName="nav")
        self.nav.setFixedWidth(220)
        self.pages = QStackedWidget()
        row.addWidget(self.nav)
        middle = QStackedWidget()
        middle.addWidget(self.pages)
        self.middle = middle
        row.addWidget(middle, 1)
        row.addWidget(self._queue_panel())

        self.page_keys = []
        self._add_page("home", "🏠  Home", self._home_page())
        for cat in categories:
            if cat["id"] == "services":
                continue
            self._add_page(cat["id"], f"{cat.get('icon', '•')}  {cat['title']}", self._category_page(cat))
        self.services_page = self._services_page()
        self._add_page("services", "🔌  Services", self.services_page)
        self.apps_page = self._apps_page()
        self._add_page("apps", "📦  Apps", self.apps_page)
        self._add_page("history", "🕘  History", self._history_page())
        self.nav.currentRowChanged.connect(self._show_page)
        self.nav.setCurrentRow(0)
        self.run_view = self._run_view()
        middle.addWidget(self.run_view)
        self.refresh_queue()

    # ------------------------------------------------------------ frame
    def _add_page(self, key, title, widget):
        self.page_keys.append(key)
        self.nav.addItem(title)
        self.pages.addWidget(widget)

    def show_page(self, key):
        if key in self.page_keys:
            self.nav.setCurrentRow(self.page_keys.index(key))

    def _show_page(self, index):
        self.pages.setCurrentIndex(index)
        if self.running is None:
            self.middle.setCurrentIndex(0)
        key = self.page_keys[index]
        if key == "services" and not self.service_table.rowCount():
            self.load_services()
        if key == "apps" and not self.app_tree.topLevelItemCount():
            self.load_apps()
        if key == "history":
            self.load_history()

    def _scroll(self, inner):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return area

    def _async(self, fn, then):
        """Status probes can take long (checkupdates): daemon threads, so closing the window never waits for them or crashes."""
        bridge = self.bridge

        def work():
            try:
                result = fn()
            except Exception as e:  # shown instead of crashing the window
                result = e
            try:
                bridge.done.emit(then, result)
            except RuntimeError:
                pass  # the window is already gone
        thread = threading.Thread(target=work, daemon=True)
        self.workers.append(thread)
        thread.start()

    # ------------------------------------------------------------ pages
    def _card(self, action):
        card = QFrame(objectName="card")
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 10, 14, 10)
        title = label(action.title)
        title.setStyleSheet("font-weight: bold;")
        grid.addWidget(title, 0, 0)
        grid.addWidget(label(action.description, "muted"), 1, 0)
        missing = action.missing() if action.kind != "toggle" or not action.packages else []
        blocked = ""
        if missing:
            blocked = "needs " + ", ".join(missing)
        elif self.live and not action.live:
            blocked = "not in the live session"
        if action.kind == "toggle":
            state = label("…", "muted", wrap=False)
            button = QPushButton("Switch on")
            button.setEnabled(False)
            grid.addWidget(state, 0, 1, Qt.AlignmentFlag.AlignRight)
            grid.addWidget(button, 1, 1, Qt.AlignmentFlag.AlignRight)
            if not blocked:
                def got(on, state=state, button=button, a=action):
                    on = on is True
                    state.setText("● on" if on else "○ off")
                    state.setObjectName("good" if on else "muted")
                    state.style().polish(state)
                    button.setText("Switch off" if on else "Switch on")
                    button.setEnabled(True)
                    button.setProperty("on", on)
                self._async(lambda a=action: output(a.state)[0] == 0, got)
                button.clicked.connect(lambda _=False, a=action, b=button: self.enqueue(a.id, off=bool(b.property("on"))))
        else:
            button = QPushButton("Add to queue")
            button.clicked.connect(lambda _=False, a=action: self.enqueue(a.id))
            button.setEnabled(not blocked)
            grid.addWidget(button, 0, 1, 2, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if blocked:
            grid.addWidget(label(blocked, "muted"), 2, 0)
        grid.setColumnStretch(0, 1)
        card.setProperty("search", f"{action.title} {action.description}".lower())
        return card

    def _category_page(self, cat):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(20, 16, 20, 8)
        outer.addWidget(label(cat["title"], "h1"))
        search = QLineEdit(placeholderText="Search this page…")
        outer.addWidget(search)
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 8, 0)
        section, cards, headings = None, [], []
        for a in self.actions.values():
            if a.category != cat["id"]:
                continue
            if a.section != section:
                section = a.section
                heading = label(section, "section")
                col.addWidget(heading)
                headings.append(heading)
            card = self._card(a)
            cards.append(card)
            col.addWidget(card)
        col.addStretch(1)
        def filt(text, cards=cards, headings=headings):
            for c in cards:
                c.setVisible(text.lower() in c.property("search"))
            for h in headings:
                h.setVisible(not text)
        search.textChanged.connect(filt)
        outer.addWidget(self._scroll(inner), 1)
        return page

    def _home_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 16, 20, 16)
        col.addWidget(label("Sunshine Toolbox", "h1"))
        col.addWidget(label("Add tasks to the queue on the right, check the order, then run them one after another.", "muted"))
        status = QFrame(objectName="card")
        grid = QGridLayout(status)
        grid.setContentsMargins(14, 12, 14, 12)
        self.status_labels = {}
        probes = [("kernel", "Kernel", lambda: output(["uname", "-r"])[1]),
                  ("disk", "Free space", lambda: f"{shutil.disk_usage('/').free / 1e9:.1f} GB of {shutil.disk_usage('/').total / 1e9:.0f} GB"),
                  ("updates", "Updates", self._count_updates),
                  ("snapshots", "Restore points", lambda: (output(["sunshine-snapshot", "check"])[1] or "not available").replace("ok: ", "ready: ")),
                  ("failed", "Failed services", lambda: self._failed()),
                  ("orphans", "Unused packages", lambda: str(len(output(["pacman", "-Qtdq"])[1].split())))]
        for i, (key, title, fn) in enumerate(probes):
            grid.addWidget(label(title, "muted", wrap=False), i, 0)
            value = label("checking…")
            grid.addWidget(value, i, 1)
            self.status_labels[key] = value
            self._async(fn, lambda r, v=value: v.setText(str(r)))
        grid.setColumnStretch(1, 1)
        col.addWidget(status)
        col.addWidget(label("Quick tasks", "section"))
        for aid in QUICK:
            if aid in self.actions:
                col.addWidget(self._card(self.actions[aid]))
        quick_all = QPushButton("Queue the usual maintenance: check, keys, mirrors, update, clean")
        quick_all.setObjectName("primary")
        quick_all.clicked.connect(self.queue_usual)
        col.addWidget(quick_all)
        col.addStretch(1)
        return self._scroll(page)

    def queue_usual(self):
        for aid in QUICK:
            a = self.actions.get(aid)
            if a and not a.missing() and (a.live or not self.live) and not any(q["id"] == aid for q in self.queue):
                self.enqueue(aid)

    def _count_updates(self):
        if not shutil.which("checkupdates"):
            return "unknown"
        rc, out = output(["checkupdates", "--nocolor"], timeout=90)
        return f"{len(out.splitlines())} available" if rc == 0 else ("up to date" if rc == 2 else "could not check")

    def _failed(self):
        rc, out = output(["systemctl", "--failed", "--no-legend", "--plain"])
        names = [line.split()[0] for line in out.splitlines() if line.split()]
        return "none" if not names else ", ".join(names[:4])

    # services
    def _services_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 16, 20, 12)
        col.addWidget(label("Services", "h1"))
        self.service_filter = QLineEdit(placeholderText="Filter by name…")
        self.service_filter.textChanged.connect(self._filter_services)
        col.addWidget(self.service_filter)
        self.service_table = QTableWidget(0, 3)
        self.service_table.setHorizontalHeaderLabels(["Service", "Now", "At boot"])
        self.service_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.service_table.verticalHeader().setVisible(False)
        self.service_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.service_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        col.addWidget(self.service_table, 1)
        buttons = QHBoxLayout()
        for verb, text in (("start", "Start"), ("stop", "Stop"), ("restart", "Restart"), ("enable", "Start at boot"), ("disable", "Not at boot")):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, v=verb: self.queue_services(v))
            buttons.addWidget(b)
        reload = QPushButton("Reload list")
        reload.clicked.connect(self.load_services)
        buttons.addWidget(reload)
        col.addLayout(buttons)
        return page

    def load_services(self):
        def read():
            files = output(["systemctl", "list-unit-files", "--type=service", "--no-legend", "--plain"])[1]
            active = output(["systemctl", "list-units", "--type=service", "--all", "--no-legend", "--plain"])[1]
            state = {p[0]: p[2] for p in (line.split() for line in active.splitlines()) if len(p) > 2}
            return [(p[0], state.get(p[0], "inactive"), p[1]) for p in (line.split() for line in files.splitlines()) if len(p) > 1 and "@." not in p[0]]
        def show(rows):
            rows = rows if isinstance(rows, list) else []
            self.service_table.setRowCount(len(rows))
            for r, values in enumerate(rows):
                for c, v in enumerate(values):
                    self.service_table.setItem(r, c, QTableWidgetItem(v))
            self._filter_services(self.service_filter.text())
        self._async(read, show)

    def _filter_services(self, text):
        for r in range(self.service_table.rowCount()):
            self.service_table.setRowHidden(r, text.lower() not in self.service_table.item(r, 0).text().lower())

    def queue_services(self, verb):
        for index in self.service_table.selectionModel().selectedRows():
            self.enqueue(f"service.{verb}", params={"unit": self.service_table.item(index.row(), 0).text()})

    # apps
    def _apps_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 16, 20, 12)
        col.addWidget(label("Apps", "h1"))
        col.addWidget(label("Tick apps and queue them. The list is the same one the installer and the store use.", "muted"))
        self.app_tree = QTreeWidget()
        self.app_tree.setHeaderLabels(["App", "State", "Description"])
        self.app_tree.setColumnWidth(0, 240)
        self.app_tree.setColumnWidth(1, 90)
        col.addWidget(self.app_tree, 1)
        row = QHBoxLayout()
        inst = QPushButton("Queue install")
        inst.clicked.connect(lambda: self.queue_apps("package.install"))
        rem = QPushButton("Queue removal")
        rem.clicked.connect(lambda: self.queue_apps("package.remove"))
        row.addWidget(inst)
        row.addWidget(rem)
        row.addStretch(1)
        col.addLayout(row)
        return page

    def load_apps(self):
        path = next((p for p in APP_CATALOGUES if p and os.path.exists(p)), None)
        if not path:
            QTreeWidgetItem(self.app_tree, ["The app catalogue is not installed", "", ""])
            return
        with open(path, "rb") as f:
            apps = tomllib.load(f).get("app", [])
        have = set(output(["pacman", "-Qq"], timeout=60)[1].split())
        groups = {}
        for app in apps:
            pk = app.get("pacman", [])
            if not pk:
                continue
            g = app.get("group", "Other")
            if g not in groups:
                groups[g] = QTreeWidgetItem(self.app_tree, [g, "", ""])
                groups[g].setExpanded(True)
            item = QTreeWidgetItem(groups[g], [app.get("name", app["id"]), "installed" if set(pk) <= have else "", app.get("desc", "")])
            item.setCheckState(0, Qt.CheckState.Unchecked)
            item.setData(0, Qt.ItemDataRole.UserRole, pk)

    def queue_apps(self, action_id):
        packages = []
        for g in range(self.app_tree.topLevelItemCount()):
            group = self.app_tree.topLevelItem(g)
            for i in range(group.childCount()):
                item = group.child(i)
                if item.checkState(0) == Qt.CheckState.Checked:
                    installed = item.text(1) == "installed"
                    if (action_id == "package.install") != installed:
                        packages += item.data(0, Qt.ItemDataRole.UserRole)
                    item.setCheckState(0, Qt.CheckState.Unchecked)
        if packages:
            self.enqueue(action_id, params={"packages": sorted(set(packages))})

    # history
    def _history_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 16, 20, 12)
        col.addWidget(label("History", "h1"))
        self.history_view = QPlainTextEdit(readOnly=True)
        col.addWidget(self.history_view, 1)
        return page

    def load_history(self):
        try:
            entries = json.loads(HISTORY.read_text())
        except (OSError, ValueError):
            entries = []
        lines = []
        for e in reversed(entries):
            lines.append(e["time"])
            lines += [f"   {self._mark(r['rc'])} {r['id']}  {r.get('reason', '')}" for r in e["results"]]
        self.history_view.setPlainText("\n".join(lines) or "Nothing has been run yet.")

    @staticmethod
    def _mark(rc):
        return "✓" if rc == 0 else ("–" if rc is None else "✗")

    # ------------------------------------------------------------ queue
    def _queue_panel(self):
        side = QFrame(objectName="side")
        side.setFixedWidth(300)
        col = QVBoxLayout(side)
        col.setContentsMargins(12, 16, 12, 12)
        self.queue_title = label("Queue", "section")
        col.addWidget(self.queue_title)
        self.queue_list = QListWidget()
        self.queue_list.setWordWrap(True)
        self.queue_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.queue_list.model().rowsMoved.connect(self._reordered)
        col.addWidget(self.queue_list, 1)
        row = QHBoxLayout()
        for text, fn in (("▲", lambda: self.move(-1)), ("▼", lambda: self.move(1)), ("Remove", self.remove_selected), ("Clear", self.clear_queue)):
            b = QPushButton(text)
            b.setStyleSheet("padding: 5px 8px;")
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        col.addLayout(row)
        self.keep_going = QCheckBox("Go on after a failed step")
        col.addWidget(self.keep_going)
        self.run_button = QPushButton("Run queue", objectName="primary")
        self.run_button.clicked.connect(lambda: self.start_queue())
        col.addWidget(self.run_button)
        return side

    def ask_params(self, action):
        values = {}
        for name in sorted(action.placeholders()):
            default = getpass.getuser() if name == "username" else ""
            text, ok = QInputDialog.getText(self, action.title, f"{name}:", text=default)
            if not ok:
                return None
            values[name] = text.split() if name == "packages" else text.strip()
        return values

    def enqueue(self, action_id, off=False, params=None):
        if self.running is not None:
            return False
        action = self.actions[action_id]
        if params is None:
            params = self.ask_params(action)
            if params is None:
                return False
        try:
            catalogue.build(action, params, off)
        except catalogue.CatalogueError as e:
            QMessageBox.warning(self, "Not added", str(e))
            return False
        item = {"id": action_id, "params": params, "off": off}
        if item not in self.queue:
            self.queue.append(item)
        self.refresh_queue()
        return True

    def describe(self, item):
        a = self.actions[item["id"]]
        extra = " ".join(" ".join(v) if isinstance(v, list) else v for v in item["params"].values())
        prefix = ("Switch off: " if item.get("off") else "Switch on: ") if a.kind == "toggle" else ""
        flags = " (terminal)" if a.terminal else (" (password)" if a.root else "")
        return f"{prefix}{a.title}{': ' + extra if extra else ''}{flags}"

    def refresh_queue(self, select=None):
        self.queue_list.clear()
        for n, item in enumerate(self.queue, 1):
            li = QListWidgetItem(f"{n}. {self.describe(item)}")
            li.setData(Qt.ItemDataRole.UserRole, item)
            self.queue_list.addItem(li)
        if select is not None:
            self.queue_list.setCurrentRow(select)
        self.queue_title.setText(f"Queue ({len(self.queue)})")
        self.run_button.setEnabled(bool(self.queue) and self.running is None)
        self.run_button.setText(f"Run queue ({len(self.queue)})" if self.queue else "Run queue")

    def _reordered(self, *_):
        self.queue = [self.queue_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.queue_list.count())]
        self.refresh_queue()

    def move(self, delta):
        i = self.queue_list.currentRow()
        j = i + delta
        if self.running is None and 0 <= i < len(self.queue) and 0 <= j < len(self.queue):
            self.queue[i], self.queue[j] = self.queue[j], self.queue[i]
            self.refresh_queue(select=j)

    def remove_selected(self):
        i = self.queue_list.currentRow()
        if self.running is None and 0 <= i < len(self.queue):
            del self.queue[i]
            self.refresh_queue()

    def clear_queue(self):
        if self.running is None:
            self.queue.clear()
            self.refresh_queue()

    # ------------------------------------------------------------ running
    def _run_view(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 16, 20, 12)
        self.run_title = label("Running", "h1")
        col.addWidget(self.run_title)
        self.progress = QProgressBar()
        col.addWidget(self.progress)
        self.step_list = QListWidget()
        self.step_list.setMaximumHeight(190)
        col.addWidget(self.step_list)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(5000)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        col.addWidget(self.log, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.close_run = QPushButton("Back")
        self.close_run.clicked.connect(lambda: self.middle.setCurrentIndex(0))
        row.addWidget(self.close_run)
        col.addLayout(row)
        return page

    def confirm_queue(self):
        lines = [f"{n}. {self.describe(q)}" for n, q in enumerate(self.queue, 1)]
        warnings = [f"• {self.actions[q['id']].confirm}" for q in self.queue if self.actions[q["id"]].confirm]
        box = QMessageBox(self)
        box.setWindowTitle("Run the queue?")
        box.setText("These steps run one after another:\n\n" + "\n".join(lines) + ("\n\nPlease note:\n" + "\n".join(warnings) if warnings else ""))
        box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        return box.exec() == QMessageBox.StandardButton.Ok

    def start_queue(self, confirmed=False):
        if not self.queue or self.running is not None:
            return
        try:
            runner.plan(self.queue, self.actions)
        except catalogue.CatalogueError as e:
            QMessageBox.warning(self, "The queue was refused", str(e))
            return
        if not confirmed and not self.confirm_queue():
            return
        self.running = {"queue": list(self.queue), "segments": cli.segments(self.queue, self.actions), "results": [None] * len(self.queue),
                        "done_before": 0, "keep": self.keep_going.isChecked(), "failed": False}
        self.log.clear()
        self.step_list.clear()
        for n, q in enumerate(self.queue, 1):
            self.step_list.addItem(f"…  {n}. {self.describe(q)}")
        self.progress.setMaximum(len(self.queue))
        self.progress.setValue(0)
        self.run_title.setText("Running the queue")
        self.close_run.setEnabled(False)
        self.run_button.setEnabled(False)
        self.middle.setCurrentIndex(1)
        self._next_segment()

    def _next_segment(self):
        state = self.running
        if not state["segments"] or (state["failed"] and not state["keep"]):
            return self._finish()
        kind, items = state["segments"].pop(0)
        state["segment"] = {"kind": kind, "items": items, "ended": 0, "buffer": ""}
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(lambda: self._read(proc))
        proc.finished.connect(lambda code, _status: self._segment_done(proc, code))
        proc.errorOccurred.connect(lambda err: self._segment_error(proc, err))
        state["process"] = proc
        if kind == "root":
            cmd = cli.helper_command()
            proc.start(cmd[0], cmd[1:])
            proc.write(json.dumps({"queue": items, "keep_going": state["keep"]}).encode())
            proc.closeWriteChannel()
        elif kind == "user":
            env = QProcessEnvironment.systemEnvironment()
            proc.setProcessEnvironment(env)
            args = ["--run", "--yes"] + (["--keep-going"] if state["keep"] else [])
            for q in items:
                args += ["--off", q["id"]] if q.get("off") else [q["id"]]
                args += [f"{k}={','.join(v) if isinstance(v, list) else v}" for k, v in q["params"].items()]
            proc.start(shutil.which("sunshine-toolbox") or str(Path(__file__).resolve().parent.parent / "bin/sunshine-toolbox"), args)
        else:
            self._start_terminal(proc, items[0])

    def _start_terminal(self, proc, item):
        action = self.actions[item["id"]]
        commands = catalogue.build(action, item["params"], item.get("off", False))
        fd, status = tempfile.mkstemp(prefix="sunshine-toolbox-")
        os.close(fd)
        self.running["segment"]["status_file"] = status
        self.log.appendPlainText(f"Opened a terminal for: {action.title}. This step ends when you close it.")
        self.step_list.item(self.running["done_before"]).setText(f"▶  {self.running['done_before'] + 1}. {self.describe(item)}")
        # arguments are passed as positional parameters; nothing from the queue is ever part of the script text
        script = 'status=$1; shift; "$@"; echo $? > "$status"; echo; read -rp "Press Enter to close this window." _'
        argv = [x for c in commands[:1] for x in c]
        terminal = shutil.which("konsole")
        if terminal:
            proc.start(terminal, ["--nofork", "--hide-menubar", "-p", f"tabtitle={action.title}", "-e", "bash", "-c", script, "toolbox", status, *argv])
        else:
            proc.start(shutil.which("foot") or "xterm", ["-e", "bash", "-c", script, "toolbox", status, *argv])

    def _read(self, proc):
        seg = self.running and self.running.get("segment")
        if not seg:
            return
        seg["buffer"] += bytes(proc.readAllStandardOutput()).decode(errors="replace")
        while "\n" in seg["buffer"]:
            line, seg["buffer"] = seg["buffer"].split("\n", 1)
            self._line(line)

    def _line(self, line):
        if not line.startswith(runner.MARK):
            self.log.appendPlainText(_strip_ansi(line))
            self.log.moveCursor(QTextCursor.MoveOperation.End)
            return
        try:
            data = json.loads(line[len(runner.MARK):])
        except ValueError:
            return
        state = self.running
        seg = state["segment"]
        n = state["done_before"] + seg["ended"]
        if data["event"] == "start" and n < len(state["queue"]):
            self.step_list.item(n).setText(f"▶  {n + 1}. {self.describe(state['queue'][n])}")
            self.log.appendPlainText(f"\n── {data['title']} ──")
        elif data["event"] == "end" and n < len(state["queue"]):
            self._step_result(n, data["rc"], data.get("reason", ""), data.get("seconds", 0))
            seg["ended"] += 1

    def _step_result(self, n, rc, reason, seconds=0):
        state = self.running
        state["results"][n] = {"id": state["queue"][n]["id"], "rc": rc, "reason": reason, "seconds": seconds}
        note = f"  ({seconds:.0f} s)" if rc == 0 else (f"  — {reason or f'failed with code {rc}'}" if rc is not None else f"  — {reason}")
        self.step_list.item(n).setText(f"{self._mark(rc)}  {n + 1}. {self.describe(state['queue'][n])}{note}")
        if rc not in (0, None):
            state["failed"] = True
        self.progress.setValue(sum(r is not None for r in state["results"]))

    def _segment_error(self, proc, err):
        if err == QProcess.ProcessError.FailedToStart and self.running:
            self.log.appendPlainText(f"could not start {proc.program()}")
            self._segment_done(proc, 127)

    def _segment_done(self, proc, code):
        state = self.running
        if not state or state.get("process") is not proc:
            return
        state["process"] = None
        self._read(proc)
        seg = state["segment"]
        if seg["kind"] == "terminal":
            try:
                with open(seg["status_file"]) as f:
                    text = f.read().strip()
                os.remove(seg["status_file"])
            except OSError:
                text = ""
            rc = int(text) if text.isdigit() else 130
            self._step_result(state["done_before"], rc, "" if text else "the terminal was closed before the task finished")
        else:
            # steps the process never reported (refused queue, cancelled password, crash) are failures, not silence
            if seg["ended"] < len(seg["items"]) and code != 0:
                reason = {126: "the password dialog was cancelled", 127: "not authorised or helper missing", 2: "refused by the helper", 4: "another queue is running"}.get(code, f"exit code {code}")
                first = state["done_before"] + seg["ended"]
                if not state["failed"]:
                    self._step_result(first, code, reason)
        for n in range(state["done_before"], state["done_before"] + len(seg["items"])):
            if state["results"][n] is None:
                self._step_result(n, None, "not run")
        state["done_before"] += len(seg["items"])
        self._next_segment()

    def _finish(self):
        state = self.running
        for n, r in enumerate(state["results"]):
            if r is None:
                self._step_result(n, None, "not run: an earlier step failed")
        failed = [r for r in state["results"] if r["rc"] != 0]
        self.run_title.setText("All steps finished" if not failed else f"Finished: {len(failed)} step(s) did not succeed")
        self._save_history(state["results"])
        self.queue = [] if not failed else [q for q, r in zip(state["queue"], state["results"]) if r["rc"] != 0]
        self.running = None
        self.close_run.setEnabled(True)
        self.refresh_queue()

    def _save_history(self, results):
        try:
            HISTORY.parent.mkdir(parents=True, exist_ok=True)
            try:
                entries = json.loads(HISTORY.read_text())
            except (OSError, ValueError):
                entries = []
            entries.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results})
            HISTORY.write_text(json.dumps(entries[-100:], indent=1))
        except OSError:
            pass

    def closeEvent(self, event):
        if self.running is not None:
            QMessageBox.information(self, "Still working", "A task is running. Closing now could leave the system half way; wait for it to finish.")
            event.ignore()
        else:
            event.accept()


def _strip_ansi(text):
    import re
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\r", "", text)


def run_gui(categories, actions, page=None):
    app = QApplication.instance() or QApplication(["sunshine-toolbox"])
    app.setApplicationName("Sunshine Toolbox")
    app.setDesktopFileName("sunshine-toolbox")
    app.setStyle("Fusion")        # the toolbox paints itself: no translucent desktop style can make windows overlap visually
    app.setStyleSheet(STYLE)
    window = Toolbox(categories, actions)
    window.setWindowIcon(QIcon.fromTheme("applications-system"))
    if page:
        window.show_page(page)
    window.show()
    return app.exec()
