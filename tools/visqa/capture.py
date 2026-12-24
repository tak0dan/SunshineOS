#!/usr/bin/env python3
"""Capture pipeline for the terminal tools. Every scene runs in a pty (never on the owner's desktop), the screen is read with pyte and
rendered to self-contained HTML (and PNG with --png through headless Chrome). The matrix varies one axis at a time around the default
(dark, 80 columns, colour, full motion, first sun, English) plus every combination listed in CROSS.
    capture.py [--out DIR] [--png] [--scene NAME ...] [--full]        needs: pyte (venv), chrome only for --png
Library use: run_cell(scene, **cell) -> Capture; matrix() -> list of cells; the tests and the preview page both use this."""
import argparse, fcntl, html, json, os, pty, select, signal, struct, subprocess, sys, tempfile, termios, time
from dataclasses import dataclass, field, asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402

# name -> (python source using `ui`, seconds to let it run before the screen is read; None = run to the end)
SCENES = {
    "idle": ("ui.sec('Health check'); ui.kv('Kernel', '7.3.9-zen1'); ui.kv('Disk', '41% used'); ui.table([('Name','State'),('Checking for updates','ok'),('Kernel and initramfs','ok')])", None),
    "working": ("import time\nui.sec('Checking for updates')\nwith ui.working('Updating system packages'): time.sleep(60)", 1.2),
    "success": ("ui.sec('Checking for updates'); ui.lead_ok('restore point made'); ui.ok('package database checked'); ui.summary(ok=4); ui.done()", None),
    "warning": ("ui.sec('Final health check'); ui.ok('kernel image present'); ui.warn('Old restore points'); ui.info('Free disk space: old downloads, unused packages, logs'); ui.summary(ok=1, warn=2)", None),
    "error": ("ui.sec('Kernel and initramfs'); ui.bad('installation failed'); ui.lead_bad('some packages failed to install'); ui.summary(ok=2, fail=1)", None),
    "fallback-ladder": ("ui.sec('Kernel and initramfs'); ui.bad('installation failed'); ui.fixed('initramfs rebuilt for every kernel'); ui.ok('kernel image present'); ui.summary(ok=1, fixed=1)", None),
    "needs-reboot": ("ui.sec('Checking for updates'); ui.ok('System packages are up to date'); ui.warn('Restart to use the NVIDIA driver.'); ui.bullet('Repair finished. Restart and remove the live medium.'); ui.summary(ok=1, warn=1)", None),
    "long-labels": ("ui.sec('Free disk space: old downloads, unused packages, logs'); ui.ok('running kernel matches installed modules'); ui.bad('installation failed; nothing was changed in the boot menu')", None),
}
# axes: each value is a dict of cell overrides
AXES = {"scheme": ["dark", "light"], "cols": [40, 80, 120], "color": ["on", "off"], "motion": ["full", "reduced"], "sun": None, "lang": ["en", "uk", "es", "fr"]}
CROSS = [dict(scheme="light", cols=40), dict(lang="uk", cols=40), dict(lang="fr", cols=40, color="off"), dict(scheme="light", motion="reduced", color="off")]


@dataclass
class Capture:
    scene: str
    cell: dict
    text: str = ""                    # the screen as plain text (trailing blanks trimmed)
    raw: str = ""                     # the byte stream as printed
    cells: list = field(default_factory=list)   # [(char, fg, bold, dim)] rows -> used for contrast of what was really drawn
    html: str = ""
    rows_used: int = 0

    def meta(self):
        return {"scene": self.scene, **self.cell}


def default_cell():
    return dict(scheme="dark", cols=80, color="on", motion="full", sun="sol" if "sol" in core.suns() else core.suns()[0], lang="en")


SUN_SCENES = ("success", "error")   # the sun axis only recolours: two scenes cover it without 11x the cost


def matrix(full=False):
    base, cells = default_cell(), []
    suns = core.suns()
    axes = dict(AXES, sun=suns)
    cells.append(dict(base))
    for ax, vals in axes.items():
        cells += [dict(base, **{ax: v}) for v in vals if v != base[ax]]
    cells += [dict(base, **c) for c in CROSS]
    if full:
        import itertools
        cells = [dict(zip(axes, p)) for p in itertools.product(*axes.values())]
    return cells


def _env(cell, tmp):
    conf = Path(tmp, "tools.conf")
    sun = cell["sun"]
    conf.write_text("cozy=on\nnight=%s\nmotion=%s\nlanguage=%s\nsun=%s\n" % ("on" if sun == "night" else "off", cell["motion"], cell["lang"], sun))
    env = {"PATH": os.environ["PATH"], "HOME": tmp, "XDG_CONFIG_HOME": tmp, "SUNSHINE_USER_CONF": str(conf), "SUNSHINE_SYSTEM_CONF": "/nonexistent",
           "SUNSHINE_I18N": str(core.I18N), "PYTHONPATH": str(core.LIB), "TERM": "xterm-256color", "LANG": "C.UTF-8", "SUNSHINE_SUN": sun, "COLORFGBG": "0;15" if cell["scheme"] == "light" else "15;0"}   # how a terminal announces its background
    if cell["color"] == "off":
        env["NO_COLOR"] = "1"
    if cell["motion"] == "reduced":
        env["SUNSHINE_REDUCE_MOTION"] = "1"
    return env


def run_pty(argv, env, cols, rows=30, hold=None, limit=20):
    """Run argv on a pty of cols x rows; return what it printed. With hold, the program is killed after that many seconds (a screen in the middle of work)."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe(argv[0], argv, env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    out, end = b"", time.time() + (hold if hold is not None else limit)
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                d = os.read(fd, 65536)
            except OSError:
                break
            if not d:
                break
            out += d
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
    os.close(fd)
    return out.decode("utf-8", "replace")


def render(screen, scheme):
    """(html, cells) of a pyte screen; colours are the cell's own, defaults come from the scheme."""
    pal, bgd = core.SCHEMES[scheme], core.SCHEMES[scheme]
    names = {"black": "#000000", "red": "#cd0000", "green": "#00cd00", "brown": "#cdcd00", "blue": "#0000ee", "magenta": "#cd00cd", "cyan": "#00cdcd", "white": "#e5e5e5"}
    rows, cells = [], []
    for y in range(screen.lines):
        spans, crow = [], []
        for x in range(screen.columns):
            ch = screen.buffer[y][x]
            fg = None if ch.fg == "default" else names.get(ch.fg) or ("#" + ch.fg if len(ch.fg) == 6 else None)
            crow.append((ch.data, fg or pal["fg"], ch.bold, getattr(ch, "faint", False)))
            st = (f"color:{fg};" if fg else "") + ("font-weight:700;" if ch.bold else "")
            spans.append((st, html.escape(ch.data)))
        merged, i = [], 0
        while i < len(spans):
            j = i
            while j < len(spans) and spans[j][0] == spans[i][0]:
                j += 1
            merged.append('<span style="%s">%s</span>' % (spans[i][0], "".join(s[1] for s in spans[i:j])))
            i = j
        rows.append("".join(merged))
        cells.append(crow)
    while rows and not "".join(c[0] for c in cells[len(rows) - 1]).strip():
        rows.pop()
    body = "\n".join(rows)
    return '<pre class="term" style="background:%s;color:%s;width:%dch">%s</pre>' % (bgd["bg"], bgd["fg"], screen.columns, body), cells


def run_cell(scene, **over):
    import pyte
    cell = dict(default_cell(), **over)
    src, hold = SCENES[scene]
    with tempfile.TemporaryDirectory(prefix="visqa-") as tmp:
        env = _env(cell, tmp)
        pre = "import sunshine_ui as ui; ui = ui.default()\n"
        raw = run_pty([sys.executable, "-I", "-c", pre + src] if False else [sys.executable, "-c", pre + src], env, cell["cols"], hold=hold)
    screen = pyte.Screen(cell["cols"], 30)
    stream = pyte.Stream(screen)
    stream.feed(raw.replace("\r\n", "\n").replace("\n", "\r\n"))
    page, cells = render(screen, cell["scheme"])
    text = "\n".join(l.rstrip() for l in screen.display).rstrip()
    return Capture(scene, cell, text=text, raw=raw, cells=cells, html=page, rows_used=len(text.splitlines()))


def run_all(scenes=None, full=False):
    for cell in matrix(full):
        for s in scenes or SCENES:
            if cell["sun"] != default_cell()["sun"] and not full and s not in SUN_SCENES:
                continue
            yield run_cell(s, **cell)


def png(html_text, path, cols):
    page = '<html><body style="margin:0">%s</body></html>' % html_text
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(page.replace("<pre ", "<pre data-x style=\"margin:14px;font:15px/1.25 'JetBrains Mono',monospace\" ", 1) if False else page.replace("class=\"term\"", "class=\"term\" id=t").replace("<pre", "<pre", 1))
    subprocess.run(["google-chrome-stable", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={int(cols * 9.1) + 40},{30 * 19 + 40}", f"--screenshot={path}", "file://" + f.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    os.unlink(f.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(core.ROOT / "docs/img/tools-style/qa"))
    ap.add_argument("--scene", action="append")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for c in run_all(a.scene, a.full):
        name = "cli-%s-%s" % (c.scene, "-".join(str(v) for v in c.cell.values()))
        (out / (name + ".txt")).write_text(c.text + "\n", encoding="utf-8")
        (out / (name + ".html")).write_text(c.html, encoding="utf-8")
        if a.png:
            png(c.html, out / (name + ".png"), c.cell["cols"])
        index.append({"name": name, **c.meta()})
    (out / "index.json").write_text(json.dumps(index, indent=1))
    print(len(index), "captures in", out)


if __name__ == "__main__":
    main()
