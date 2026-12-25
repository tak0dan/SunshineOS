"""ui.sh animations in a real pseudo-terminal: plain when it must be, narrow terminals, status and Ctrl+C kept."""
import fcntl, os, pty, re, select, signal, struct, subprocess, termios, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "overlay/system/usr/local/lib/sunshine/ui.sh"
PLAYER = ROOT / "profile/airootfs/usr/share/sunshine/logo-anim"
BASE = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "LANG": "C.UTF-8", "TERM": "xterm-256color"}
CSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
LONG = "Ranking the Arch mirrors with rate-mirrors and a very long label"


def in_pty(script, cols=80, rows=24, env=None, interrupt_after=None, player=PLAYER):
    pid, fd = pty.fork()
    if pid == 0:
        time.sleep(0.1)  # until the size is set
        os.execvpe("bash", ["bash", "-c", f". '{UI}'; SUN_LOGO_DIR='{player}'; {script}"], {**BASE, **(env or {})})
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    out, start, sent, hidden = b"", time.time(), False, None
    while time.time() - start < 20:
        if interrupt_after and hidden is None and b"\x1b[?25l" in out:
            hidden = time.time()        # timed from the animation, not from process start: a loaded machine starts slowly
        if hidden and not sent and time.time() - hidden > interrupt_after:
            os.write(fd, b"\x03"); sent = True
        if select.select([fd], [], [], 0.02)[0]:
            try: data = os.read(fd, 4096)
            except OSError: break
            if not data: break
            out += data
    else:
        os.kill(pid, signal.SIGKILL)
    status = os.waitpid(pid, 0)[1]
    return os.waitstatus_to_exitcode(status), out.decode().replace("\r\n", "\n")


class Plain(unittest.TestCase):
    def test_pipe_gets_no_escape_codes_and_keeps_the_status(self):
        p = subprocess.run(["bash", "-c", f". '{UI}'; sun_run step sh -c 'echo why; exit 7'; r=$?; sun_success_anim hi; sun_wait x /dev/null false; echo $r $?"],
                           capture_output=True, text=True, env=BASE)
        self.assertNotIn("\x1b", p.stdout)
        self.assertIn("step ...", p.stdout)
        self.assertIn("why", p.stdout)               # the error output is shown
        self.assertTrue(p.stdout.endswith("7 1\n"), p.stdout)

    def test_no_color_dumb_and_console_are_plain(self):
        for env in ({"NO_COLOR": "1"}, {"TERM": "dumb"}, {"TERM": "linux"}):
            rc, out = in_pty("sun_run step sleep 0.3; sun_success_anim done-now", env=env)
            self.assertEqual(rc, 0)
            self.assertNotIn("\x1b[?25l", out, env)
            self.assertNotRegex(out, "[⠀-⣿▁▂▃]")
            self.assertIn("done-now", out)
            if "NO_COLOR" in env: self.assertNotIn("\x1b", out)


class Animated(unittest.TestCase):
    def test_every_graph_frame_has_the_asked_width(self):
        p = subprocess.run(["bash", "-c", f". '{UI}'; for m in bars wave eq pulse; do for i in 0 5 13; do _sun_graph_frame $i 12 $m; echo; done; done"],
                           capture_output=True, text=True, env=BASE)
        self.assertEqual({len(l) for l in p.stdout.splitlines()}, {12}, p.stdout)

    def test_graph_never_wraps(self):
        for cols in (80, 40, 20, 8):
            rc, out = in_pty(f"sun_wait '{LONG}' /dev/null sleep 1; exit 3", cols=cols)
            self.assertEqual(rc, 3)
            frames = [CSI.sub("", f) for f in out.split("\r") if f]
            self.assertTrue(frames)
            if cols >= 20:
                self.assertLess(max(len(f) for f in frames), cols, frames)
            self.assertTrue(out.endswith("\x1b[?25h"), repr(out[-40:]))

    def test_logo_stays_whole_and_later_output_goes_below(self):
        for cols, rows, name in ((40, 24, "S Y S T E M   U P D A T E D"), (120, 45, None)):
            rc, out = in_pty("echo BEFORE; sun_success_anim 'System updated'; echo AFTER", cols=cols, rows=rows)
            self.assertEqual(rc, 0)
            self.assertNotRegex(out, r"\x1b\[\d*;\d*H|\x1b\[2J")       # nothing absolute: earlier output cannot be overwritten
            ups = re.findall(r"\x1b\[(\d+)A", out)
            self.assertEqual(len(set(ups)), 1)
            height = int(ups[0])
            self.assertLess(height, rows)
            self.assertIn("\n" * height + f"\x1b[{height}A", out)            # room is made first, then only that room is redrawn
            last = out.rsplit(f"\x1b[{height}A", 1)[1]
            drawn, after = last.split("\x1b[?7h")
            self.assertEqual(drawn.count("\n"), height)                      # the cursor ends under the whole picture
            self.assertEqual([l.strip() for l in CSI.sub("", after).split("\n") if l.strip()], ["AFTER"])
            self.assertLess(out.index("BEFORE"), out.index("\x1b[?25l"))
            self.assertLessEqual(max(len(CSI.sub("", l).replace("\r", "")) for l in out.split("\n")), cols)
            if name:
                self.assertIn(name, CSI.sub("", out))

    def test_small_terminal_or_missing_player_gets_one_line(self):
        for kw in ({"cols": 20}, {"rows": 10}, {"player": "/nonexistent"}):
            rc, out = in_pty("sun_success_anim ok-then", **kw)
            self.assertEqual(rc, 0)
            self.assertNotRegex(out, "[▀▄█]", kw)
            self.assertIn("ok-then", out)

    def test_ctrl_c_restores_the_cursor_and_stops_the_step(self):
        for script in ("sun_run step sleep 8.217; echo NOT-REACHED", "sun_success_anim x; echo NOT-REACHED"):
            rc, out = in_pty(script, interrupt_after=0.5)
            self.assertIn(rc, (130, -signal.SIGINT), out)
            self.assertNotIn("NOT-REACHED", out)
            self.assertGreater(out.rfind("\x1b[?25h"), out.rfind("\x1b[?25l"))
        time.sleep(0.2)
        self.assertEqual(subprocess.run(["pgrep", "-xf", "sleep 8.217"], capture_output=True).returncode, 1)

    def test_strict_mode_callers(self):
        rc, out = in_pty("set -euo pipefail; sun_run s true; sun_success_anim x; sun_run t false || echo failed-ok; echo END", rows=10)
        self.assertEqual(rc, 0, out)
        self.assertIn("failed-ok", out); self.assertIn("END", out)

    def test_callers_traps_survive(self):
        rc, out = in_pty("trap 'echo MINE' INT; sun_wait s /dev/null true; sun_success_anim x; trap -p INT", rows=10)
        self.assertIn("echo MINE", out.split("\x1b[?25h")[-1])


if __name__ == "__main__":
    unittest.main()


class LogPipe(unittest.TestCase):
    """sunshine-install pipes stdout into tee for its log: SUN_TTY_FD keeps the animations on the terminal and out of the log."""
    PIPE = "exec 7>&1; SUN_TTY_FD=7; exec > >(tee -a {log}) 2>&1; "

    def run_it(self, script, **kw):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log"
            rc, out = in_pty(self.PIPE.format(log=log) + script + "; sleep 0.3", **kw)
            return rc, out, log.read_text()

    def test_graph_and_logo_draw_on_the_terminal_not_in_the_log(self):
        rc, out, log = self.run_it("echo BEFORE; sun_run 'Copying' sleep 1; sun_success_anim 'Installed'; echo AFTER")
        self.assertEqual(rc, 0)
        self.assertIn("\x1b[?25l", out)                    # the moving graph ran
        self.assertRegex(out, r"\x1b\[\d+A")               # and the logo player
        self.assertNotIn("\x1b[?25l", log)
        self.assertNotRegex(log, "[⠀-⣿▁▂▃▀▄█]")
        self.assertRegex(log, r"BEFORE\n(.*\n)*.*Copying.*\n(.*\n)*AFTER")

    def test_without_the_descriptor_a_pipe_stays_plain(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            rc, out = in_pty(f"exec > >(tee -a {d}/log) 2>&1; sun_run 'Copying' sleep 0.5; sleep 0.3")
            self.assertNotIn("\x1b[?25l", out)

    def test_failure_output_and_status_still_reach_the_log(self):
        rc, out, log = self.run_it("sun_run Step sh -c 'echo why-it-broke; exit 7'; echo rc=$?")
        self.assertIn("why-it-broke", log)
        self.assertIn("rc=7", log)

    def test_resize_during_a_step_is_followed(self):
        import fcntl, pty, select, struct, termios
        pid, fd = pty.fork()
        if pid == 0:
            time.sleep(0.1)
            os.execvpe("bash", ["bash", "-c", f". '{UI}'; exec 7>&1; SUN_TTY_FD=7; exec > >(cat >/dev/null) 2>&1; sun_wait '{LONG}' /dev/null sleep 3"], BASE)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
        out, start, resized = b"", time.time(), None
        while time.time() - start < 10:
            if select.select([fd], [], [], 0.05)[0]:
                try: data = os.read(fd, 4096)
                except OSError: break
                if not data: break
                out += data
                if resized is None and out.count(b"\r") > 6:
                    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 30, 0, 0)); resized = len(out)
        os.waitpid(pid, 0)
        self.assertIsNotNone(resized)
        later = [CSI.sub("", f) for f in out[resized:].decode().split("\r") if f][-5:]
        self.assertTrue(later)
        self.assertLess(max(len(f) for f in later), 30, later)      # the frames after the resize fit the new width

    def test_wide_icons_never_overflow_a_narrow_terminal(self):
        try:
            from wcwidth import wcswidth
        except ImportError:
            self.skipTest("wcwidth missing")
        text = "☀️ the sunshine installer needs a rather long sentence to fold at a narrow width 🌙💤 " * 2
        for cols in (40, 60):
            rc, out = in_pty(f"sun_item ok '{text}'; sun_bullet '{text}'", cols=cols)
            lines = [CSI.sub("", l).replace("\r", "") for l in out.split("\n") if l.strip()]
            self.assertGreater(len(lines), 2)
            for l in lines:
                self.assertLessEqual(wcswidth(l), cols - 1, l)
