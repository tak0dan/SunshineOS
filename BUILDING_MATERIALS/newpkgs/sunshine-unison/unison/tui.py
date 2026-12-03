"""The terminal interface (curses). Two panes: stacks on the left, the chosen stack's settings on the right."""
from __future__ import annotations

import curses

from .catalogue import UnisonError, theme_choices

HELP = ("Tab switch pane  ↑↓ choose  J/K or mouse-drag rank stack  n new  d delete  o on/off  m programs\n"
        "Enter edit setting  space on/off  ←→ adjust  x unset  i import  p preview  a apply  u undo  q quit")


class Ui:
    def __init__(self, screen, engine):
        self.s, self.e = screen, engine
        self.pane, self.stack_i, self.row, self.top = 0, 0, 0, 0
        self.status = ""
        self.drag_from = None
        self.keys = list(engine.catalogue.settings)

    @property
    def stack(self):
        return self.e.stacks[min(self.stack_i, len(self.e.stacks) - 1)] if self.e.stacks else None

    def put(self, y, x, text, attr=0, width=None):
        h, w = self.s.getmaxyx()
        if 0 <= y < h and 0 <= x < w - 1:
            room = w - 1 - x if width is None else min(width, w - 1 - x)
            try:
                self.s.addstr(y, x, text[:room].ljust(room) if width else text[:room], attr)
            except curses.error:
                pass

    def draw(self):
        self.s.erase()
        h, w = self.s.getmaxyx()
        accent = curses.color_pair(1) | curses.A_BOLD
        self.put(0, 1, "SUNSHINE UNISON", accent)
        self.put(0, 18, "one set of settings for all your desktops", curses.A_DIM)
        left = min(38, w // 3)
        self.put(2, 1, "STACKS (top wins)", accent)
        y = 3
        self.stack_rows = {}
        for i, st in enumerate(self.e.stacks):
            mark = curses.A_REVERSE if i == self.stack_i and self.pane == 0 else (curses.A_BOLD if i == self.stack_i else 0)
            self.put(y, 1, f"{i + 1}. {st['name']}{'' if st.get('enabled', True) else ' (off)'}", mark, left - 2)
            self.put(y + 1, 4, ", ".join(st["members"]) or "no programs", curses.A_DIM, left - 5)
            self.stack_rows[y] = self.stack_rows[y + 1] = i
            y += 3
        for line in range(2, h - 3):
            self.put(line, left, "│", curses.A_DIM)
        st = self.stack
        x = left + 2
        if st:
            self.put(2, x, f"SETTINGS OF {st['name'].upper()}", accent)
            visible = max(1, h - 7)
            self.top = min(max(self.top, self.row - visible + 1), self.row)
            overrides = {}
            for c in self.e.conflicts():
                for name, _ in c["shadowed"]:
                    overrides.setdefault((name, c["key"]), c["winner"])
            for n, key in enumerate(self.keys[self.top:self.top + visible]):
                spec = self.e.catalogue.settings[key]
                value = st["settings"].get(key)
                reach = [m for m in st["members"] if self.e.catalogue.supports(m, key)]
                shown = "–" if value is None else ("on" if value is True else "off" if value is False else str(value))
                note = f"  ▲ '{overrides[st['name'], key]}' wins" if (st["name"], key) in overrides else ("" if reach else "  (no program here)")
                attr = curses.A_REVERSE if self.top + n == self.row and self.pane == 1 else (curses.color_pair(1) if value is not None else (0 if reach else curses.A_DIM))
                self.put(3 + n, x, f"{'●' if value is not None else '○'} {spec['name']:<30} {shown:<22}{note}", attr, w - x - 1)
        for i, line in enumerate(HELP.split("\n")):
            self.put(h - 3 + i, 1, line, curses.A_DIM)
        self.put(h - 1, 1, self.status, accent)
        self.s.refresh()

    def ask(self, prompt, initial=""):
        h, w = self.s.getmaxyx()
        text = initial
        curses.curs_set(1)
        try:
            while True:
                self.put(h - 1, 1, f"{prompt} {text}", curses.A_BOLD, w - 2)
                self.s.move(h - 1, min(w - 2, len(prompt) + 2 + len(text)))
                key = self.s.get_wch()
                if key in ("\n", "\r", curses.KEY_ENTER):
                    return text
                if key == "\x1b":
                    return None
                if key in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                    text = text[:-1]
                elif isinstance(key, str) and key.isprintable():
                    text += key
        finally:
            curses.curs_set(0)

    def pick(self, title, options, checked=None):
        """A list; with `checked` space toggles and Enter finishes."""
        i, top = 0, 0
        marks = set(checked or [])
        while True:
            self.s.erase()
            h, _ = self.s.getmaxyx()
            self.put(0, 1, title, curses.color_pair(1) | curses.A_BOLD)
            room = max(1, h - 3)
            top = min(max(top, i - room + 1), i)
            for n, option in enumerate(options[top:top + room]):
                box = "" if checked is None else ("[x] " if option in marks else "[ ] ")
                self.put(2 + n, 2, box + option, curses.A_REVERSE if top + n == i else 0)
            key = self.s.get_wch()
            if key in (curses.KEY_UP, "k"):
                i = max(0, i - 1)
            elif key in (curses.KEY_DOWN, "j"):
                i = min(len(options) - 1, i + 1)
            elif key == " " and checked is not None:
                marks ^= {options[i]}
            elif key in ("\n", "\r", curses.KEY_ENTER):
                return marks if checked is not None else (options[i] if options else None)
            elif key in ("\x1b", "q"):
                return None

    def page(self, title, lines, question=None):
        self.pick(title, lines or ["(nothing)"]) if question is None else None
        if question is not None:
            return self.pick(f"{title} — {question}", ["No", "Yes, apply"] + [""] + lines) == "Yes, apply"
        return None

    def edit(self, key):
        st, spec = self.stack, self.e.catalogue.settings[key]
        current = st["settings"].get(key)
        if spec["type"] == "bool":
            self.e.set(st["name"], key, not current if current is not None else spec.get("default", True))
            return
        choices = spec.get("choices") or (theme_choices(spec["from"]) if "from" in spec else [])
        if choices:
            chosen = self.pick(spec["name"], choices)
        else:
            chosen = self.ask(f"{spec['name']}:", str(current if current is not None else spec.get("default", "")))
        if chosen:
            self.e.set(st["name"], key, chosen)

    def nudge(self, key, direction):
        st, spec = self.stack, self.e.catalogue.settings[key]
        if spec["type"] not in ("int", "float"):
            return
        step = 1 if spec["type"] == "int" else 0.05
        value = st["settings"].get(key, spec.get("default", spec["min"]))
        self.e.set(st["name"], key, round(min(spec["max"], max(spec["min"], value + direction * step)), 3))

    def mouse(self):
        try:
            _, x, y, _, buttons = curses.getmouse()
        except curses.error:
            return
        row = self.stack_rows.get(y) if x < min(38, self.s.getmaxyx()[1] // 3) else None
        if buttons & curses.BUTTON1_PRESSED and row is not None:
            self.drag_from, self.stack_i, self.pane = row, row, 0
        elif buttons & curses.BUTTON1_RELEASED and self.drag_from is not None:
            target = row if row is not None else (0 if y < 3 else len(self.e.stacks) - 1)
            if target != self.drag_from:
                self.e.move_stack(self.e.stacks[self.drag_from]["name"], target)
                self.stack_i = target
                self.status = "stack moved"
            self.drag_from = None
        elif buttons & curses.BUTTON1_CLICKED:
            if row is not None:
                self.stack_i, self.pane = row, 0
            elif y >= 3 and self.top + y - 3 < len(self.keys):
                self.row, self.pane = self.top + y - 3, 1

    def handle(self, key):
        """False when the user quits."""
        st = self.stack
        self.status = ""
        if key == "q":
            return False
        if key == curses.KEY_MOUSE:
            self.mouse()
        elif key == "\t":
            self.pane ^= 1
        elif key in (curses.KEY_UP, "k"):
            self.stack_i, self.row = (max(0, self.stack_i - 1), self.row) if self.pane == 0 else (self.stack_i, max(0, self.row - 1))
        elif key in (curses.KEY_DOWN, "j"):
            self.stack_i, self.row = (min(len(self.e.stacks) - 1, self.stack_i + 1), self.row) if self.pane == 0 else (self.stack_i, min(len(self.keys) - 1, self.row + 1))
        elif key == "n":
            name = self.ask("Name of the new stack:")
            if name:
                self.e.add_stack(name)
                self.stack_i = len(self.e.stacks) - 1
        elif st is None:
            return True
        elif key in ("J", "K"):
            target = max(0, min(len(self.e.stacks) - 1, self.stack_i + (1 if key == "J" else -1)))
            self.e.move_stack(st["name"], target)
            self.stack_i = target
        elif key == "d":
            if self.pick(f"Remove '{st['name']}'?", ["No", "Yes"]) == "Yes":
                self.e.remove_stack(st["name"])
                self.stack_i = max(0, self.stack_i - 1)
        elif key == "o":
            self.e.enable_stack(st["name"], not st.get("enabled", True))
        elif key == "m":
            chosen = self.pick("Programs in this stack (space to tick, Enter to finish)", sorted(self.e.catalogue.adapters), checked=st["members"])
            if chosen is not None:
                for member in list(st["members"]):
                    if member not in chosen:
                        self.e.remove_member(st["name"], member)
                for member in sorted(chosen):
                    self.e.add_member(st["name"], member)
        elif key == "i" and st["members"]:
            member = self.pick("Copy the current settings of", st["members"])
            if member:
                self.status = f"copied {len(self.e.import_from(st['name'], member))} setting(s)"
        elif key in ("p", "a"):
            changes, skipped = self.e.plan()
            lines = [f"{c['member']:<9} {c['label']:<28} {c['old'] or '(not set)'} -> {c['new']}" for c in changes]
            lines += [f"left out: {s['member']} {s['key']}: {s['reason']}" for s in skipped if "no such setting" not in s["reason"]]
            if key == "p" or not changes:
                self.page(f"{len(changes)} change(s)", lines)
            elif self.page(f"{len(changes)} change(s)", lines, "apply them?"):
                r = self.e.apply()
                self.status = f"applied {len(r['applied'])}, failed {len(r['failed'])}; u takes it back"
        elif key == "u":
            self.status = f"restored {self.e.undo()['restored']} value(s)"
        elif self.pane == 1:
            name = self.keys[self.row]
            if key in ("\n", "\r", curses.KEY_ENTER):
                self.edit(name)
            elif key == " ":
                if name in st["settings"]:
                    self.e.unset(st["name"], name)
                else:
                    self.edit(name)
            elif key == "x":
                self.e.unset(st["name"], name)
            elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                self.nudge(name, -1 if key == curses.KEY_LEFT else 1)
        return True


def loop(screen, engine):
    curses.curs_set(0)
    curses.use_default_colors()
    curses.init_pair(1, 216 if curses.COLORS >= 256 else curses.COLOR_YELLOW, -1)
    curses.mousemask(curses.BUTTON1_PRESSED | curses.BUTTON1_RELEASED | curses.BUTTON1_CLICKED)
    curses.mouseinterval(0)
    ui = Ui(screen, engine)
    while True:
        ui.draw()
        try:
            if not ui.handle(screen.get_wch()):
                return
        except UnisonError as err:
            ui.status = str(err)
        except curses.error:
            pass


def main(engine):
    curses.wrapper(loop, engine)
    return 0
