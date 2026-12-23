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
import threading
import time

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


def _tr(text):
    try:
        import i18n
        return i18n.tr(text)
    except Exception:       # no word list or no module: the English text is the message
        return text


class Ui:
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

    # -- colours and glyphs
    def sgr(self, name):
        code = self.s.get("color." + name)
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
    def sec(self, title):
        glyph = self.s["glyph.section"] if self.cozy else self.s["plain.section"]
        self._print("\n%s%s%s %s%s" % (self.sgr("title"), self.sgr("bold"), glyph, self.tr(title), self.reset))

    def step(self, n, total, title):
        glyph = self.s["glyph.section"] if self.cozy else self.s["plain.section"]
        self._print("\n%s%s%s %s%s  %s(%s/%s)%s" % (self.sgr("title"), self.sgr("bold"), glyph, self.tr(title), self.reset, self.sgr("dim"), n, total, self.reset))

    def _lead(self, color, text):
        self._print("%s%s%s" % (self.sgr(color), text, self.reset))

    def lead_ok(self, text):
        mark = "%s %s" % (self.s["glyph.ok"], self.s.get("cozy.ok", "")) if self.cozy else self.s.get("plain.ok", self.s["glyph.ok"])
        self._lead("pine" if self.night else "ok", "%s %s" % (mark, self.tr(text)))

    def lead_bad(self, text):
        self._lead("bad", "%s %s %s" % (self.s["glyph.bad"], self.s.get("cozy.bad_night" if self.night else "cozy.bad", ""), self.tr(text)))

    # -- indented status lines under a section (the shape sunshine-health-scan reads: "  ✘ text", "  ! text")
    def item(self, kind, text):
        pad = " " * int(self.s.get("layout.item_indent", 2))
        color = {"ok": "pine" if self.night else "ok", "bad": "bad", "warn": "title", "fixed": "ok"}.get(kind, "dim")
        mark = {"ok": "glyph.ok", "bad": "glyph.bad", "warn": "glyph.warn", "fixed": "glyph.fixed"}.get(kind, "glyph.info")
        mark = self.s[mark] + (" " + self.tr("fixed:") if kind == "fixed" else "")
        self._print("%s%s%s%s %s" % (pad, self.sgr(color), mark, self.reset, self.tr(text)))

    def ok(self, text): self.item("ok", text)
    def warn(self, text): self.item("warn", text)
    def bad(self, text): self.item("bad", text)
    def info(self, text): self.item("info", text)
    def fixed(self, text): self.item("fixed", text)

    def bullet(self, text):
        self._print("%s%s %s" % (" " * int(self.s.get("layout.item_indent", 2)), self.s.get("glyph.bullet", "-"), self.tr(text)))

    def kv(self, key, value, key_width=14):
        self._print("  %s%-*s%s %s" % (self.sgr("dim"), key_width, key, self.reset, value))

    def table(self, rows):
        """rows: list of tuples, the first is the header. Columns are padded to the widest cell; a line is clipped to the terminal, never wrapped."""
        rows = [tuple(str(c) for c in r) for r in rows]
        if not rows:
            return
        cols = max(len(r) for r in rows)
        w = [max(len(r[i]) if i < len(r) else 0 for r in rows) for i in range(cols)]
        gap, ell = " " * int(self.s.get("layout.table_gap", 2)), self.s.get("glyph.ellipsis", "...")
        pad = " " * int(self.s.get("layout.item_indent", 2))
        limit = self.width() - 1 - len(pad)
        for n, r in enumerate(rows):
            line = gap.join(c.ljust(w[i]) for i, c in enumerate(r)).rstrip()
            if len(line) > limit:
                line = line[:limit - len(ell)] + ell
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


for _n in ("sec", "step", "lead_ok", "lead_bad", "item", "bullet", "ok", "warn", "bad", "info", "fixed", "kv", "table", "summary", "confirm", "working", "run", "done"):
    globals()[_n] = _bind(_n)
