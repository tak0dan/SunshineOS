"""The look of the Python Sunshine tools: the same colours, glyphs, graphs and timings as ui.sh, read from the same file (ui-style.conf).
    import sunshine_ui as ui
    ui.sec("Network"); ui.ok("the router answers"); ui.warn("slow"); ui.bad("no route"); ui.fixed("radio switched on")
    with ui.working("Refreshing package lists"): run()          # a moving graph in a terminal, one plain line otherwise
    ui.table([("Name", "State"), ("sshd", "active")]); ui.summary(ok=3, warn=1, fail=0)
Plain output (no escape codes, no animation) when stdout is not a terminal, NO_COLOR is set, TERM is dumb/linux, animation=off or
SUNSHINE_REDUCE_MOTION is set (the last two keep colour). Messages are passed through i18n.tr when the translation module is there.
Everything that prints takes its stream and environment from a Ui object, so tests can run it without a terminal."""
import contextlib
import os
import shutil
import sys
import re
import threading
import time
import unicodedata

_HERE = os.path.dirname(os.path.abspath(__file__))
STYLE_FILE = os.environ.get("SUN_UI_STYLE") or os.path.join(_HERE, "ui-style.conf")
_PLAIN = {"glyph.section": "*", "plain.section": "*", "glyph.ok": "+", "glyph.bad": "x", "glyph.warn": "!", "glyph.info": "i", "glyph.fixed": "~",
          "glyph.bullet": "-", "glyph.ellipsis": "...", "graph.bars": ". o O o", "graph.cycle": "14", "graph.width": "12", "graph.width_narrow": "6",
          "graph.narrow_below": "30", "timing.frame": "0.09", "timing.elapsed_after": "5", "layout.item_indent": "2", "layout.table_gap": "2"}


def load_style(path=None):
    """{key: value} of the style file; a missing file gives the plain fallback (the same as ui.sh)."""
    style = {}
    try:
        with open(path or STYLE_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    style[k] = v
    except OSError:
        return dict(_PLAIN)
    return style


def _conf(name, default, env):
    """tools.conf value (user file over system file), like sun_conf in ui.sh."""
    val = default
    user = env.get("SUNSHINE_USER_CONF") or os.path.join(env.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "sunshine", "tools.conf")
    for path in (env.get("SUNSHINE_SYSTEM_CONF", "/etc/sunshine/tools.conf"), user):
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.startswith(name + "=") and line.split("=", 1)[1].strip():
                        val = line.split("=", 1)[1].strip()
        except OSError:
            pass
    return val


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def vlen(text):
    """Display width of text in terminal cells: escape codes and combining marks count 0, wide (CJK, emoji) characters 2."""
    n = 0
    for ch in _ANSI.sub("", text):
        if unicodedata.combining(ch) or unicodedata.category(ch) in ("Cf", "Mn") or ch == "\ufe0f":
            continue
        n += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return n


def clip(text, n, ell="…"):
    """text cut to at most n cells, ending in ell when something was cut (plain text only: no escape codes)."""
    if vlen(text) <= n:
        return text
    out, w = "", 0
    for ch in text:
        cw = vlen(ch)
        if w + cw > n - vlen(ell):
            break
        out, w = out + ch, w + cw
    return out + ell if n >= vlen(ell) else ""


def _utf8(env):
    loc = env.get("LC_ALL") or env.get("LC_CTYPE") or env.get("LANG") or ""
    return not loc or bool(re.search(r"utf-?8", loc, re.I))      # unset = unknown = keep the glyphs (v1 behaviour)


def fmt_dur(t):
    """A duration the way v1 shows elapsed time: '4s', then '1m 05s', '1h 02m'."""
    t = int(t)
    return "%ds" % t if t < 60 else "%dm %02ds" % (t // 60, t % 60) if t < 3600 else "%dh %02dm" % (t // 3600, t // 60 % 60)


def fmt_eta(secs, tr=lambda x: x):
    """A range, never a countdown: 'about 40 s', 'about 2 min', 'about 1 h 10 min'."""
    if secs < 45:
        return "%s %d s" % (tr("about"), max(5, int(round(secs / 5.0)) * 5))
    if secs < 5400:
        return "%s %d min" % (tr("about"), int(round(secs / 60.0)))
    return "%s %d h %d min" % (tr("about"), secs // 3600, int(round(secs % 3600 / 60.0)))


def _tr(text):
    try:
        import i18n
        return i18n.tr(text)
    except Exception:       # no word list or no module: the English text is the message
        return text


class LadderResult:
    """What ladder_run found: ok, the name of the rung that worked, its return value and every attempt (dicts as ladder() takes them)."""
    def __init__(self, ok, name, value, attempts):
        self.ok, self.name, self.value, self.attempts = ok, name, value, attempts

    def __bool__(self):
        return self.ok


class Progress:
    """A determinate progress bar: label  ▕█████░░░░░▏ 42%  about 2 min. Progress never lies: it only moves forward, shows 100% only after
    finish(), and the ETA is a rounded range that appears after eta_samples distinct samples."""
    def __init__(self, ui, label, total=100):
        self.ui, self.label, self.total = ui, ui.tr(label), max(total, 1)
        self.n, self.t0, self.samples, self.last, self.last_draw, self.printed, self.closed = 0, time.time(), [], "", 0.0, -1, False

    def eta(self):
        need = int(self.ui.s.get("progress.eta_samples", 3))
        pts = [x for i, x in enumerate(self.samples) if not i or x[1] != self.samples[i - 1][1]][-8:]
        if len(pts) < need or pts[-1][0] - pts[0][0] < 2 or pts[-1][1] <= pts[0][1]:
            return None
        rate = (pts[-1][1] - pts[0][1]) / (pts[-1][0] - pts[0][0])
        return (self.total - self.n) / rate

    def line(self, final=False):
        u, w = self.ui, self.ui.width() - 1
        pct = 100 if final else min(99, int(100 * self.n / self.total))
        eta = None if final else self.eta()
        right = "%d%%" % pct + ("  " + fmt_eta(eta, u.tr) if eta is not None else "")
        if u.plain:
            return "%s: %d %s%s" % (self.label, pct, u.tr("percent"), (", " + fmt_eta(eta, u.tr)) if eta is not None else "")
        ends = vlen(u.s.get("bar.left", "")) + vlen(u.s.get("bar.right", ""))
        room = w - vlen(self.label) - 2 - vlen(right) - 1 - ends
        if room >= int(u.s.get("bar.min", 6)):
            bar = u.bar(pct / 100.0, min(room, int(u.s.get("bar.max", 40))))
            return "%s  %s %s" % (self.label, bar, right)
        return clip(self.label, max(w - vlen(right) - 2, 1), u.s.get("glyph.ellipsis", "…")) + "  " + right

    def update(self, n, label=None):
        if self.closed:
            return
        self.n = max(self.n, min(n, self.total))
        if label:
            self.label = self.ui.tr(label)
        now = time.time()
        self.samples.append((now, self.n))
        u = self.ui
        if u.animated:
            ln = self.line()
            if ln != self.last and now - self.last_draw >= float(u.s.get("timing.frame", 0.09)):
                u.out.write("\r%s\033[K" % self._paint(ln))
                u.out.flush()
                self.last, self.last_draw = ln, now
        elif u.mode != "compact":
            step = int(u.s.get("progress.plain_step", 10))
            if self.n * 100 // self.total // step > self.printed and self.n < self.total:
                self.printed = self.n * 100 // self.total // step
                u._print(self.line())

    def _paint(self, ln):
        return ln

    def finish(self, label=None):
        if self.closed:
            return
        self.closed = True
        if label:
            self.label = self.ui.tr(label)
        u = self.ui
        if u.animated:
            u.out.write("\r\033[K")
        u._print(self.line(final=True))

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is None:
            self.finish()
        elif self.ui.animated and not self.closed:
            self.ui.out.write("\r\033[K")
            self.closed = True
        return False


class Timeline:
    """The live step timeline: '[2/5] Title' rows with a mark per state and the duration right-aligned. Redrawn as ONE write per frame (cursor up,
    each row rewritten and cleared to its end) so it never flickers; without animation each row is printed once, when the step ends."""
    STATES = ("pending", "running", "done", "verified", "failed", "skipped")

    def __init__(self, ui, steps):
        self.ui, self.keys = ui, list(steps)
        self.names = [ui.tr(x) for x in self.keys]
        n = len(self.keys)
        self.state, self.note, self.t0, self.dur = ["pending"] * n, [""] * n, [None] * n, [None] * n
        self.lock, self.stop, self.th, self.height, self.frame = threading.RLock(), threading.Event(), None, 0, 0

    def _i(self, name):
        return self.keys.index(name) if name in self.keys else self.names.index(name)

    def _mark(self, i):
        u, st = self.ui, self.state[i]
        if st == "running":
            fr = u.s.get("spinner.frames", "| / - \\").split()
            return u.paint("iris" if u.night else "title", fr[self.frame % len(fr)])
        return {"pending": u.paint("dim", u.s.get("glyph.pending", ".")), "done": u.paint("pine" if u.night else "ok", u.s["glyph.ok"]),
                "verified": u.paint("pine" if u.night else "ok", u.s["glyph.ok"]), "failed": u.paint("bad", u.s["glyph.bad"]),
                "skipped": u.paint("dim", u.s.get("glyph.skipped", "-"))}[st]

    def _right(self, i):
        st = self.state[i]
        if st == "running" and self.t0[i] is not None:
            e = time.time() - self.t0[i]
            return fmt_dur(e) if e >= float(self.ui.s.get("timing.elapsed_after", 5)) else ""
        if st in ("done", "verified") and self.dur[i] is not None:
            return (self.ui.tr("verified") + " " if st == "verified" else "") + fmt_dur(self.dur[i])
        return self.note[i] if st in ("failed", "skipped") else ""

    def lines(self, width=None):
        """The rows as they are now (pure: tests call it). Every row is at most width-1 cells."""
        u, W, n = self.ui, (width or self.ui.width()) - 1, len(self.keys)
        ell, out = u.s.get("glyph.ellipsis", "…"), []
        for i in range(n):
            tag = "[%d/%d]" % (i + 1, n)
            right = self._right(i) if W + 1 >= int(u.s.get("layout.narrow_below", 60)) else ""
            right = clip(right, max(W // 3, 8), ell)
            head = "  X %s " % tag                                  # X stands for the one-cell mark
            room = W - vlen(head) - (vlen(right) + 2 if right else 0)
            name = clip(self.names[i], max(room, 1), ell)
            pad = max(W - vlen(head) - vlen(name) - vlen(right), 2) if right else 0
            muted = self.state[i] in ("pending", "skipped")
            text = u.paint("dim", tag) + " " + (u.paint("dim", name) if muted else name)
            if right:
                text += " " * pad + u.paint("bad" if self.state[i] == "failed" else "dim", right)
            m = self._mark(i)
            out.append("  " + m + " " + text)
        return out

    def _plain_line(self, i, ending):
        u = self.ui
        return "%s %d %s %d: %s: %s" % (u.tr("Step"), i + 1, u.tr("of"), len(self.keys), self.names[i], ending)

    # -- state changes
    def start(self, name):
        with self.lock:
            i = self._i(name)
            self.state[i], self.t0[i] = "running", time.time()
        if not self.ui.animated and self.ui.plain:
            self.ui._print(self._plain_line(i, self.ui.tr("working")))

    def _end(self, name, state, note=""):
        with self.lock:
            i = self._i(name)
            if self.t0[i] is not None:
                self.dur[i] = time.time() - self.t0[i]
            self.state[i], self.note[i] = state, note
        if not self.ui.animated:
            self._emit(i)

    def _emit(self, i):
        u = self.ui
        st, note = self.state[i], self.note[i]
        if u.plain:
            word = {"done": u.tr("done"), "verified": u.tr("verified"), "failed": "%s%s" % (u.tr("FAILED"), ": " + note if note else ""),
                    "skipped": "%s%s" % (u.tr("skipped"), ": " + note if note else "")}[st]
            return u._print(self._plain_line(i, word))
        if u.mode == "compact" and st in ("done", "verified"):
            return
        row = self.lines()[i]
        u._print(row)
        if note and self.ui.width() - 1 < int(u.s.get("layout.narrow_below", 60)):
            u._print("      " + u.paint("dim", clip(note, u.width() - 8, u.s.get("glyph.ellipsis", "…"))))

    def done(self, name, verified=False):
        self._end(name, "verified" if verified else "done")

    def fail(self, name, why=""):
        self._end(name, "failed", why)

    def skip(self, name, why=""):
        self._end(name, "skipped", why)

    @contextlib.contextmanager
    def step(self, name):
        self.start(name)
        try:
            yield
        except BaseException as e:
            self.fail(name, (str(e).splitlines() or [type(e).__name__])[0][:200])
            raise
        else:
            if self.state[self._i(name)] == "running":
                self.done(name)

    # -- the live block
    def _draw(self, first=False):
        with self.lock:
            rows = self.lines()
            if not self.ui.animated:
                return
            maxh = max(shutil.get_terminal_size((80, 24)).lines - 2, 3)
            if len(rows) > maxh:                                       # a long list scrolls with the running step near the bottom
                run = next((i for i, s in enumerate(self.state) if s == "running"), len(rows) - 1)
                a = min(max(0, run - maxh + 2), len(rows) - maxh)
                rows = rows[a:a + maxh]
            buf = "" if first or not self.height else "\033[%dA" % self.height
            buf += "".join("\r%s\033[K\n" % r for r in rows)
            self.height = len(rows)
            self.ui.out.write(buf)
            self.ui.out.flush()

    def __enter__(self):
        if self.ui.animated:
            self.ui.out.write("\033[?25l")
            self._draw(first=True)

            def spin():
                while not self.stop.wait(float(self.ui.s.get("timing.frame", 0.09))):
                    self.frame += 1
                    self._draw()
            self.th = threading.Thread(target=spin, daemon=True)
            self.th.start()
        return self

    def __exit__(self, et, ev, tb):
        if self.th:
            self.stop.set()
            self.th.join()
            with self.lock:
                for i, st in enumerate(self.state):
                    if st == "running":
                        self.state[i], self.note[i] = "failed", self.note[i] or ("interrupted" if et else "")
                self._draw()
            self.ui.out.write("\033[?25h")
            self.ui.out.flush()
        return False


class _V2:
    """The v2 primitives (docs/tools-style.md sec 8). Added, never replacing: every v1 name keeps its behaviour."""

    def _w(self):
        return min(self.width(), int(self.s.get("layout.max_width", 100)))

    def _rule(self, n, color="dim"):
        return self.paint(color, self.s.get("box.h", "-") * n)

    def detail(self, text):
        """A dim line shown only in verbose mode (evidence, the command tried)."""
        if self.mode == "verbose":
            self._print("    %s" % (self.tr("Detail:") + " " + text if self.plain else self.paint("dim", text)))

    def header(self, tool, version=None, sun=None):
        """Brand block: '☀ Sunshine <tool>' bold accent, dim 'sun · version' on the right, one rule, one blank row."""
        W = self._w() - 1
        right = (" %s " % self.s.get("glyph.sep", "-")).join(x for x in (sun, version) if x)
        if self.plain:
            return self._print("Sunshine %s%s" % (self.tr(tool), (", " + right) if right else ""))
        left = "%s Sunshine %s" % (self.s["glyph.section"] if self.cozy else self.s["plain.section"], self.tr(tool))
        ell = self.s.get("glyph.ellipsis", "…")
        if right and W - vlen(left) - 2 >= vlen(right):
            line = self.paint("accent", self.sgr("bold") + left) + " " * (W - vlen(left) - vlen(right)) + self.paint("dim", right)
        else:                                                          # narrow: the right part drops under the label
            line = self.paint("accent", self.sgr("bold") + clip(left, W, ell)) + ("\n  " + self.paint("dim", clip(right, W - 2, ell)) if right else "")
        self._print(line)
        if self.mode != "compact":
            self._print(self._rule(W))
            self._print("")

    def bar(self, frac, width):
        """The bar cells for a fraction 0..1 in width cells (eighths of a cell when the style has them), no label."""
        s, width = self.s, max(int(width), 1)
        full_ch, empty_ch = s.get("bar.full", "#"), s.get("bar.empty", "-")
        eighths = s.get("bar.eighths", "").split()
        frac = min(max(frac, 0.0), 1.0)
        cells = int(frac * width + 1e-9)
        part = ""
        if cells < width and eighths:
            e = int((frac * width - cells) * 8 + 1e-9)
            part = eighths[e - 1] if e >= 1 else ""
        body = self.paint("title" if not self.night else "iris", full_ch * cells + part) + self.paint("dim", empty_ch * (width - cells - (1 if part else 0)))
        return s.get("bar.left", "") + body + s.get("bar.right", "")

    def progress(self, label, total=100):
        return Progress(self, label, total)

    def timeline(self, steps):
        return Timeline(self, steps)

    def ladder(self, rungs):
        """The fallback ladder, one row per strategy. rungs: dicts {strategy, kind, state, error, seconds};
        state: failed | timed-out | ok (worked) | verified | skipped | pending (not reached)."""
        u, W, n = self, self._w() - 1, len(rungs)
        ell = self.s.get("glyph.ellipsis", "…")
        for i, r in enumerate(rungs, 1):
            st, name = r.get("state", "pending"), self.tr(r.get("strategy", ""))
            err, secs = r.get("error") or "", r.get("seconds")
            tail = ""
            if st in ("ok", "verified"):
                tail = (self.tr("verified") + ", " if st == "verified" else "") + self.tr("fixed in") + " " + fmt_dur(secs) if secs is not None else self.tr("worked")
            elif st == "timed-out":
                tail = self.tr("timed out") + (": " + err if err else "")
            elif st == "failed":
                tail = self.tr(err) if err else self.tr("failed")
            elif st == "skipped":
                tail = self.tr(err) if err else ""
            if self.plain:
                word = {"ok": "WORKED", "verified": "VERIFIED", "failed": "FAILED", "timed-out": "FAILED", "skipped": "skipped", "pending": "not reached"}.get(st, st)
                self._print("%s %d %s %d: %s: %s%s" % (self.tr("Attempt"), i, self.tr("of"), n, name, self.tr(word), (" (" + tail + ")") if tail else ""))
                continue
            kind = r.get("kind")
            mark = {"ok": ("ok", "glyph.ok"), "verified": ("ok", "glyph.ok"), "failed": ("bad", "glyph.bad"), "timed-out": ("bad", "glyph.bad"),
                    "skipped": ("dim", "glyph.skipped"), "pending": ("dim", "glyph.skipped")}.get(st, ("dim", "glyph.skipped"))
            col = "pine" if (self.night and mark[0] == "ok") else mark[0]
            head = "  %s %d  " % ("X", i)
            tag = " " + self.tr(kind) if kind else ""
            room = W - vlen(head)
            narrow = W + 1 < int(self.s.get("layout.narrow_below", 60))
            name_c = clip(name, max(room - (0 if narrow else (min(vlen(tail), room // 2) + 2 if tail else 0)) - vlen(tag), 1), ell)
            row = "  %s %d  %s%s" % (self.paint(col, self.s.get(mark[1], "?")), i, (self.sgr("bold") if st in ("ok", "verified") else "") + name_c + self.reset,
                                   self.paint("dim", tag) if vlen(name_c) + vlen(tag) < room else "")
            if tail and not narrow:
                space = room - vlen(name_c) - (vlen(tag) if vlen(name_c) + vlen(tag) < room else 0)
                t = clip(tail, max(space - 2, 1), ell)
                row += " " * max(space - vlen(t), 2) + self.paint("dim" if st not in ("ok", "verified") else "ok", t)
            self._print(row)
            if tail and narrow:
                self._print("      " + self.paint("dim", clip(tail, W - 6, ell)))

    def ladder_run(self, label, rungs):
        """Try each (name, callable[, kind]) in turn behind the graph until one returns without raising; print the ladder; return a LadderResult."""
        attempts, value, found = [], None, None
        for rung in rungs:
            name, fn = rung[0], rung[1]
            kind = rung[2] if len(rung) > 2 else None
            if found is not None:
                attempts.append({"strategy": name, "kind": kind, "state": "pending"})
                continue
            t0 = time.time()
            try:
                step_label = "%s: %s" % (self.tr(label), self.tr(name))        # already translated
                with self.working(step_label):
                    value = fn()
                found = name
                attempts.append({"strategy": name, "kind": kind, "state": "ok", "seconds": time.time() - t0})
            except Exception as e:
                msg = (str(e).splitlines() or [type(e).__name__])[0][:120]
                attempts.append({"strategy": name, "kind": kind, "state": "timed-out" if isinstance(e, TimeoutError) else "failed", "error": msg, "seconds": time.time() - t0})
                self.detail("%s: %s" % (name, e))
        self.ladder(attempts)
        return LadderResult(found is not None, found, value, attempts)

    def _card_rows(self, rows):
        out, kw = [], max([vlen(str(r[0])) for r in rows if not isinstance(r, str)] or [0])
        for r in rows:
            out.append((None, r) if isinstance(r, str) else (str(r[0]), str(r[1]) if len(r) < 3 else r[1:]))
        return out, min(kw, 16)

    def card(self, title, rows, kind="info"):
        """A summary card: rule, bold title, 'key  value' rows (strings are plain lines), rule. kind: ok | warn | bad | info."""
        col = {"ok": "pine" if self.night else "ok", "warn": "title", "bad": "bad"}.get(kind, "dim")
        W, ell = min(self._w() - 1, int(self.s.get("layout.card_max", 72))), self.s.get("glyph.ellipsis", "…")
        rws, kw = self._card_rows(rows)
        if self.plain:
            self._print("%s%s" % (self._nl(), self.tr(title)))
            for k, v in rws:
                self._print("  %s" % (v if k is None else "%s: %s" % (self.tr(k), v)))
            return
        self._print("")
        self._print(self._rule(W, col))
        self._print(self.paint(col, self.sgr("bold") + clip(self.tr(title), W, ell)))
        for k, v in rws:
            if k is None:
                self._print("  " + clip(self.tr(v), W - 2, ell))
            else:
                k = clip(self.tr(k), kw, ell)
                self._print("  %s%s%s %s" % (self.sgr("dim"), k + " " * (kw - vlen(k)), self.reset, clip(v if not isinstance(v, list) else " ".join(map(str, v)), W - kw - 3, ell)))
        self._print(self._rule(W, col))

    def before_after(self, title, rows, kind="ok"):
        """rows: (label, before, after). Changed rows read 'before → after'; unchanged ones show the value dim."""
        arrow, out = self.s.get("glyph.arrow", "->"), []
        for label, b, a in rows:
            b, a = str(b), str(a)
            if self.plain:
                out.append((label, "%s %s %s" % (b, self.tr("now"), a) if b != a else a))
            elif b == a:
                out.append((label, self.paint("dim", a)))
            else:
                out.append((label, "%s %s %s" % (self.paint("dim", b), arrow, self.paint("ok" if not self.night else "pine", a))))
        # values carry colour codes: clip works on display width, so a long pair is cut at the card width
        self.card(title, out, kind)

    def grid(self, rows, title=None):
        """A calm table: bold header, one rule under it, columns shrunk (widest first) to the terminal, 'record' form when it cannot fit."""
        rows = [tuple(str(c) for c in r) for r in rows]
        if not rows:
            return
        W, gap, ell = self._w() - 1, int(self.s.get("layout.table_gap", 2)), self.s.get("glyph.ellipsis", "…")
        rows[0] = tuple(self.tr(c) for c in rows[0])        # the header is words; the cells are data
        cols = max(len(r) for r in rows)
        w = [max(vlen(r[i]) if i < len(r) else 0 for r in rows) for i in range(cols)]
        pad, lo = int(self.s.get("layout.item_indent", 2)), 6
        total = lambda: pad + sum(w) + gap * (cols - 1)
        while total() > W and max(w) > lo:
            w[w.index(max(w))] -= 1
        if title:
            self._print("%s%s" % (self._nl(), self.paint("bold", clip(self.tr(title), W, ell))))
        if self.plain or total() > W or W + 1 < 40:
            head = rows[0]
            for n, r in enumerate(rows[1:], 1):
                if self.plain:
                    self._print("%s %d: %s" % (self.tr("Row"), n, "; ".join("%s: %s" % (head[i], r[i]) for i in range(min(len(head), len(r))))))
                else:
                    self._print("")
                    for i in range(min(len(head), len(r))):
                        self._print("  %s%s%s %s" % (self.sgr("dim"), clip(head[i], 12, ell), self.reset, clip(r[i], W - 15, ell)))
            return
        for n, r in enumerate(rows):
            cells = [clip(c, w[i], ell) for i, c in enumerate(r)]
            line = (" " * gap).join(c + " " * (w[i] - vlen(c)) for i, c in enumerate(cells)).rstrip()
            self._print(" " * pad + (self.paint("bold", line) if n == 0 else line))
            if n == 0:
                self._print(" " * pad + self._rule(min(total() - pad, W - pad)))


class Ui(_V2):
    def __init__(self, stream=None, env=None, style=None, night=None, tr=_tr):
        self.out = stream if stream is not None else sys.stdout
        self.env = os.environ if env is None else env
        self.s = style if style is not None else load_style()
        self.tr = tr
        tty = hasattr(self.out, "isatty") and self.out.isatty()
        e = self.env
        self.dumb = e.get("TERM", "dumb") in ("dumb", "linux", "")        # linux: the console font lacks the graph characters (colour is fine there)
        self.color = tty and not e.get("NO_COLOR") and e.get("TERM") != "dumb"
        self.cozy = _conf("cozy", "on", e) == "on"
        self.reduced = bool(e.get("SUNSHINE_REDUCE_MOTION")) or _conf("motion", "full", e) == "reduced"
        self.animated = self.color and not self.dumb and not self.reduced and _conf("animation", "on", e) == "on"
        if night is None:
            mode = _conf("night", "auto", e)
            night = mode == "on" or (mode == "auto" and (time.localtime().tm_hour >= 22 or time.localtime().tm_hour < 8))
        self.night = night
        # v2 modes. plain = screen reader: words not glyphs, no redraw, no animation, no box drawing.
        self.plain = bool(e.get("SUNSHINE_PLAIN")) or _conf("a11y", "off", e) == "screenreader"
        self.ascii = bool(e.get("SUNSHINE_ASCII")) or _conf("ascii", "off", e) == "on" or e.get("TERM") in ("linux", "dumb") or not _utf8(e) or self.plain
        self.mode = e.get("SUNSHINE_UI_MODE") or _conf("ui_mode", "normal", e)       # normal | compact | verbose
        if self.plain:
            self.animated = self.color = False
        theme = e.get("SUNSHINE_THEME") or _conf("theme", "auto", e)
        bg = (e.get("COLORFGBG") or ";").rsplit(";", 1)[-1]
        self.light = theme == "light" or (theme == "auto" and bg.isdigit() and (int(bg) == 7 or 9 <= int(bg) <= 15))
        self.sun = (e.get("SUNSHINE_SUN") or _conf("sun", "", e)).lower()
        self.depth = 0 if not self.color else 24 if e.get("COLORTERM") in ("truecolor", "24bit") else 256 if "256" in e.get("TERM", "") else 16
        if self.ascii:
            self.s = dict(self.s)
            for k in [k for k in self.s if k.startswith("ascii.")]:
                self.s[k[6:]] = self.s[k]

    # -- colours and glyphs
    def sgr(self, name):
        mode = "light" if self.light else "dark"
        if self.depth == 16:                       # basic colours only: the colour16 keys, else the v1 colour (basic codes)
            code = self.s.get(("light." if self.light and "light.color16." + name in self.s else "") + "color16." + name) or self.s.get("color." + name)
        else:
            code = self.s.get(mode + ".color." + name) or self.s.get("color." + name)
            if name == "accent":
                code = self.s.get("sun.%s.%s.accent" % (self.sun, mode)) or code
        return "\033[%sm" % code if self.color and code else ""

    @property
    def reset(self):
        return "\033[0m" if self.color else ""

    def paint(self, name, text):
        return self.sgr(name) + text + self.reset if self.color else text

    def width(self):
        return shutil.get_terminal_size((80, 24)).columns if self.out.isatty() else 80

    def _print(self, line):
        print(line, file=self.out, flush=True)

    # -- lead lines (same as sec/ok/bad in ui.sh)
    def _nl(self):
        return "" if self.mode == "compact" else "\n"

    def sec(self, title):
        if self.plain:
            return self._print("%s%s" % (self._nl(), self.tr(title)))
        glyph = self.s["glyph.section"] if self.cozy else self.s["plain.section"]
        self._print("%s%s%s%s %s%s" % (self._nl(), self.sgr("title"), self.sgr("bold"), glyph, self.tr(title), self.reset))

    def step(self, n, total, title):
        if self.plain:
            return self._print("%s%s %s/%s: %s" % (self._nl(), self.tr("Step"), n, total, self.tr(title)))
        glyph = self.s["glyph.section"] if self.cozy else self.s["plain.section"]
        self._print("%s%s%s%s %s%s  %s(%s/%s)%s" % (self._nl(), self.sgr("title"), self.sgr("bold"), glyph, self.tr(title), self.reset, self.sgr("dim"), n, total, self.reset))

    def _lead(self, color, mark, text):
        self._wrapped(self.sgr(color) + mark + " ", 2, text, self.sgr(color), self.reset)

    def lead_ok(self, text):
        if self.plain:
            return self._print("%s: %s" % (self.tr("OK"), self.tr(text)))
        mark = "%s %s" % (self.s["glyph.ok"], self.s.get("cozy.ok", "")) if self.cozy else self.s.get("plain.ok", self.s["glyph.ok"])
        self._lead("pine" if self.night else "ok", mark, self.tr(text))

    def lead_bad(self, text):
        if self.plain:
            return self._print("%s: %s" % (self.tr("FAILED"), self.tr(text)))
        self._lead("bad", "%s %s" % (self.s["glyph.bad"], self.s.get("cozy.bad_night" if self.night else "cozy.bad", "")), self.tr(text))

    # -- indented status lines under a section (the shape sunshine-health-scan reads: "  ✘ text", "  ! text")
    def item(self, kind, text):
        pad = " " * int(self.s.get("layout.item_indent", 2))
        if self.plain:
            word = {"ok": "OK", "bad": "FAILED", "warn": "Warning", "fixed": "Fixed"}.get(kind, "Note")
            return self._print("%s%s: %s" % (pad, self.tr(word), self.tr(text)))
        color = {"ok": "pine" if self.night else "ok", "bad": "bad", "warn": "title", "fixed": "ok"}.get(kind, "dim")
        mark = {"ok": "glyph.ok", "bad": "glyph.bad", "warn": "glyph.warn", "fixed": "glyph.fixed"}.get(kind, "glyph.info")
        mark = self.s[mark] + (" " + self.tr("fixed:") if kind == "fixed" else "")
        self._wrapped("%s%s%s%s " % (pad, self.sgr(color), mark, self.reset), vlen(pad) + vlen(mark) + 1, self.tr(text))

    def _wrapped(self, head, hang, text, color="", tail=""):
        """head + text; on a terminal a line wider than the screen wraps at spaces with a hanging indent (never cut, never wrapped by the terminal)."""
        room = self.width() - 1 - hang
        if not self.out.isatty() or room < 10 or vlen(text) <= room:
            return self._print(head + text + tail)
        import textwrap
        extra = max(vlen(head) - hang, 0)                        # a head wider than the hang (emoji marks) takes room from the first line
        lines = textwrap.wrap(text, room, initial_indent=" " * extra, break_long_words=True) or [""]
        lines[0] = lines[0][extra:]
        self._print(head + lines[0] + tail)
        for ln in lines[1:]:
            self._print(" " * hang + color + ln + tail)

    def ok(self, text): self.item("ok", text)
    def warn(self, text): self.item("warn", text)
    def bad(self, text): self.item("bad", text)
    def info(self, text): self.item("info", text)
    def fixed(self, text): self.item("fixed", text)

    def bullet(self, text):
        pad = " " * int(self.s.get("layout.item_indent", 2))
        self._wrapped("%s%s " % (pad, self.s.get("glyph.bullet", "-")), len(pad) + 2, self.tr(text))

    def kv(self, key, value, key_width=14):
        key = self.tr(key)
        self._wrapped("  %s%s%s " % (self.sgr("dim"), key + " " * max(key_width - vlen(key), 0), self.reset), 3 + max(key_width, vlen(key)), str(value))

    def table(self, rows):
        """rows: list of tuples, the first is the header. Columns are padded to the widest cell; a line is clipped to the terminal, never wrapped."""
        rows = [tuple(str(c) for c in r) for r in rows]
        if not rows:
            return
        rows[0] = tuple(self.tr(c) for c in rows[0])        # the header is words; the cells are data
        cols = max(len(r) for r in rows)
        w = [max(vlen(r[i]) if i < len(r) else 0 for r in rows) for i in range(cols)]
        gap, ell = " " * int(self.s.get("layout.table_gap", 2)), self.s.get("glyph.ellipsis", "...")
        pad = " " * int(self.s.get("layout.item_indent", 2))
        limit = self.width() - 1 - len(pad)
        for n, r in enumerate(rows):
            line = gap.join(c + " " * (w[i] - vlen(c)) for i, c in enumerate(r)).rstrip()
            if vlen(line) > limit:
                line = clip(line, limit, ell)
            self._print(pad + (self.paint("bold", line) if n == 0 else line))

    def summary(self, ok=0, warn=0, fail=0, fixed=0):
        t = self.tr
        msg = "%d %s, %d %s, %d %s" % (ok, t("ok"), warn, t("warnings"), fail, t("problems")) + (", %d %s" % (fixed, t("fixed")) if fixed else "")
        self._print("\n%s%s%s%s" % (self.sgr("bad" if fail else "ok"), self.sgr("bold"), msg, self.reset))

    def confirm(self, question, default=False):
        """One key; without a terminal (stdin or stdout) the answer is the default."""
        if not (sys.stdin.isatty() and self.out.isatty()):
            return default
        self.out.write("%s [%s] " % (self.tr(question), "Y/n" if default else "y/N"))
        self.out.flush()
        try:
            import termios, tty
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            try:
                tty.setcbreak(fd)
                key = sys.stdin.read(1)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except Exception:
            key = sys.stdin.readline()[:1]
        self._print("")
        return default if key in ("", "\n", "\r") else key.lower() == "y"

    # -- progress
    def graph_frame(self, i, width=12, mode="auto"):
        if mode == "auto":
            mode = ("bars", "wave", "eq", "pulse")[(i // int(self.s.get("graph.cycle", 14))) % 4]
        frames = self.s.get("graph." + mode, self.s["graph.bars"]).split()
        return "".join(frames[(i + k * 3 + (k % 4) * 2) % len(frames)] for k in range(width))

    @contextlib.contextmanager
    def working(self, label):
        """A step in progress: a moving graph in a terminal; otherwise one 'label ...' line. Prints no result: the caller prints ok/bad."""
        label = self.tr(label)
        if not self.animated:
            self._print("%s ..." % label)
            yield
            return
        stop, t0 = threading.Event(), time.time()

        def spin():
            i = 0
            while not stop.is_set():
                cols = self.width()
                w = int(self.s["graph.width"]) if cols >= int(self.s["graph.narrow_below"]) else int(self.s["graph.width_narrow"])
                secs = "  %ds" % (time.time() - t0) if time.time() - t0 >= float(self.s["timing.elapsed_after"]) else ""
                room, shown = cols - 3 - w - len(secs), label
                shown = "" if room < 2 else shown if len(shown) <= room else shown[:room - 1] + self.s["glyph.ellipsis"]
                self.out.write("\r%s%s  %s%s%s\033[K" % (self.sgr("iris" if self.night else "title"), self.graph_frame(i, w), shown, secs, self.reset))
                self.out.flush()
                i += 1
                stop.wait(float(self.s["timing.frame"]))

        self.out.write("\033[?25l")
        th = threading.Thread(target=spin, daemon=True)
        th.start()
        try:
            yield
        finally:
            stop.set()
            th.join()
            self.out.write("\r\033[K\033[?25h")
            self.out.flush()

    def run(self, label, func, *args, **kw):
        """Like sun_run: the step behind the graph, then an ok or a bad line; the exception is raised again."""
        try:
            with self.working(label):
                result = func(*args, **kw)
        except Exception:
            self.lead_bad(label)
            raise
        self.lead_ok(label)
        return result

    def done(self, text=None):
        if self.cozy:
            night = self.night
            self._print(self.paint("iris" if night else "title", self.tr(text or ("You really should rest now. Take a good care of your health 🌙💤" if night else "All done. Have a warm cup of tea and enjoy the sunshine ☀️🍵"))))


_default = None


def default():
    global _default
    if _default is None:
        _default = Ui()
    return _default


def _bind(name):
    def f(*a, **k):
        return getattr(default(), name)(*a, **k)
    f.__name__ = name
    return f


for _n in ("header", "bar", "progress", "timeline", "ladder", "ladder_run", "card", "before_after", "grid", "detail", "sec", "step", "lead_ok", "lead_bad", "item", "bullet", "ok", "warn", "bad", "info", "fixed", "kv", "table", "summary", "confirm", "working", "run", "done"):
    globals()[_n] = _bind(_n)
