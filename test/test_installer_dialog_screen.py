#!/usr/bin/env python3
"""The text installer's dialogs in a real pseudo-terminal, read back through a terminal emulator (pyte): after a menu is answered
no stale box stays on the screen, scrolling past the end and the start keeps the menu intact, at several sizes and on both
the xterm and the Linux console terminal types."""
import fcntl, os, pty, re, select, shutil, struct, subprocess, termios, time, unittest
from pathlib import Path

try:
    import pyte
except ImportError:
    pyte = None

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "profile/airootfs/usr/local/bin/sunshine-install"
WRAP = re.search(r"^dialog\(\) \{.*\}$", INSTALL.read_text(), re.M).group(0)
RC = INSTALL.read_text().split("<<'RC'\n")[1].split("\nRC\n")[0]
ACS = str.maketrans("jklmnqtuvwx", "┘┐┌└┼─├┤┴┬│")
SIZES = [(80, 24), (100, 30), (132, 43), (80, 16), (60, 24)]
TERMS = {"xterm-256color": (b"\x1bOB", b"\x1bOA"), "linux": (b"\x1b[B", b"\x1b[A")}


def acs(d):  # pyte does not map the line-drawing character set
    return re.sub(rb"\x1b\(0(.*?)\x1b\(B", lambda m: m.group(1).decode("latin1").translate(ACS).encode(), d, flags=re.S)


def session(script, cols, rows, term, keys, tmp):
    rc = Path(tmp) / "dialogrc"
    rc.write_text(RC + "\n")
    body = f"export DIALOGRC={rc}\nexec > >(tee -a {tmp}/log) 2>&1\n{WRAP}\n{script}\nsleep 1"
    pid, fd = pty.fork()
    if pid == 0:
        time.sleep(0.1)
        os.execvpe("bash", ["bash", "-c", body], {"PATH": os.environ["PATH"], "TERM": term, "LANG": "C.UTF-8"})
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    screen = pyte.Screen(cols, rows)
    stream = pyte.ByteStream(screen)

    def pump(t):
        end = time.time() + t
        while time.time() < end:
            if select.select([fd], [], [], 0.05)[0]:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    return
                if not data:
                    return
                stream.feed(acs(data))
    pump(0.8)
    shots = []
    for k in keys:
        os.write(fd, k)
        shot, stable = None, 0
        for _ in range(40):   # a loaded machine redraws late: read the screen once it has stopped changing
            pump(0.15)
            now = "\n".join(screen.display)
            stable = stable + 1 if now == shot else 0
            shot = now
            if stable >= 2:
                break
        shots.append(shot)
    pump(1.6)
    shots.append("\n".join(screen.display))
    try:
        os.kill(pid, 9)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
    return shots


@unittest.skipUnless(pyte and shutil.which("dialog"), "needs pyte and dialog")
class DialogScreen(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_answered_menu_leaves_nothing_behind(self):
        menu = 'r=$(dialog --stdout --title T --menu "Pick:" 12 40 5 a A b B); echo "==> got $r"'
        for term, (down, up) in TERMS.items():
            for cols, rows in SIZES:
                last = session(menu, cols, rows, term, [down, b"\n"], self.tmp)[-1]
                with self.subTest(term=term, size=(cols, rows)):
                    self.assertIn("==> got b", last)
                    self.assertNotRegex(last, "[┌┐└┘│├┤]")

    def test_scroll_past_the_end_and_the_start(self):
        items = " ".join(f"item{i} item{i}" for i in range(1, 31))
        menu = f'r=$(dialog --stdout --title T --no-tags --menu "Zone:" 20 50 12 {items}); echo "==> got $r"'
        for term, (down, up) in TERMS.items():
            for cols, rows in SIZES:
                shots = session(menu, cols, rows, term, [down * 40, up * 40, up, b"\n"], self.tmp)
                with self.subTest(term=term, size=(cols, rows)):
                    end, start = shots[0], shots[1]
                    self.assertIn("item30", end)
                    self.assertNotIn("item1 ", end + " ")
                    self.assertIn("item1", start)
                    for shot in (end, start):  # the frame stays whole: every box row has both borders
                        for line in shot.splitlines():
                            if "│" in line:
                                self.assertEqual(line.count("│") % 2, 0, line)
                    self.assertIn("==> got item1", shots[-1].replace("item10", ""))   # wrapping up from the first item lands on the last
