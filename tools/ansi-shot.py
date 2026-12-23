#!/usr/bin/env python3
"""Run a command in a pty, feed its output to a terminal emulator (pyte) and render the screen to PNG with headless Chrome.
  ansi-shot.py [--cols 80 --rows 24 --at SECONDS ... --out FILE.png --txt FILE.txt] -- command args...
--at takes a snapshot that many seconds after the start (several allowed: FILE-1.png ...); without it the screen at the end is used.
Needs: python3 pyte, google-chrome-stable. Not part of the ISO: a development tool for looking at what the tools print."""
import argparse, html, os, pty, select, subprocess, sys, tempfile, time

import pyte

ap = argparse.ArgumentParser()
ap.add_argument("--cols", type=int, default=80)
ap.add_argument("--rows", type=int, default=24)
ap.add_argument("--at", type=float, action="append", default=[])
ap.add_argument("--out", default="shot.png")
ap.add_argument("--txt")
ap.add_argument("--env", action="append", default=[])
ap.add_argument("cmd", nargs=argparse.REMAINDER)
a = ap.parse_args()
cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
PAL = {"black": "#1e1e2e", "red": "#e06c75", "green": "#98c379", "brown": "#e5c07b", "blue": "#61afef", "magenta": "#c678dd", "cyan": "#56b6c2", "white": "#abb2bf", "default": None}


def css(c, bold):
    if c == "default":
        return None
    if c in PAL:
        return PAL[c]
    return "#" + c if len(c) == 6 else None


def render(screen):
    rows = []
    for y in range(screen.lines):
        row = screen.buffer[y]
        cells = []
        for x in range(screen.columns):
            ch = row[x]
            fg, bg = css(ch.fg, ch.bold), css(ch.bg, False)
            if ch.reverse:
                fg, bg = bg or "#1e1e2e", fg or "#cdd6f4"
            st = (f"color:{fg};" if fg else "") + (f"background:{bg};" if bg else "") + ("font-weight:700;" if ch.bold else "") + ("opacity:.6;" if getattr(ch, "faint", False) else "")
            cells.append((st, ch.data))
        out, i = [], 0
        while i < len(cells):
            j = i
            while j < len(cells) and cells[j][0] == cells[i][0]:
                j += 1
            out.append(f'<span style="{cells[i][0]}">{html.escape("".join(c[1] for c in cells[i:j]))}</span>')
            i = j
        rows.append("".join(out))
    return "\n".join(rows)


def shot(screen, path):
    body = render(screen)
    page = f'<html><body style="margin:0;background:#1e1e2e"><pre style="margin:14px;color:#cdd6f4;font:15px/1.25 \'JetBrains Mono\',\'Noto Color Emoji\',monospace;width:{a.cols}ch">{body}</pre></body></html>'
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(page)
    w, h = int(a.cols * 9.1) + 40, int(a.rows * 19) + 40
    subprocess.run(["google-chrome-stable", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}", f"--screenshot={path}", "file://" + f.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    os.unlink(f.name)


env = dict(os.environ, TERM="xterm-256color", COLUMNS=str(a.cols), LINES=str(a.rows))
for e in a.env:
    k, _, v = e.partition("=")
    env[k] = v
for k in [k for k in env if k == "NO_COLOR" and "NO_COLOR" not in "".join(a.env)]:
    del env[k]
screen = pyte.Screen(a.cols, a.rows)
stream = pyte.ByteStream(screen)
pid, fd = pty.fork()
if pid == 0:
    os.environ.update(env)
    os.execvp(cmd[0], cmd)
import fcntl, struct, termios
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", a.rows, a.cols, 0, 0))
t0, snaps, n = time.time(), sorted(a.at), 0
base, ext = os.path.splitext(a.out)
while True:
    r, _, _ = select.select([fd], [], [], 0.02)
    if r:
        try:
            d = os.read(fd, 65536)
        except OSError:
            break
        if not d:
            break
        stream.feed(d)
    while snaps and time.time() - t0 >= snaps[0]:
        n += 1
        snaps.pop(0)
        shot(screen, f"{base}-{n}{ext}")
os.waitpid(pid, 0)
if a.txt:
    open(a.txt, "w").write("\n".join(l.rstrip() for l in screen.display).rstrip() + "\n")
shot(screen, a.out)
