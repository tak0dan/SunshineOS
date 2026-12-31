"""The shared look of the tools: golden output of ui.sh and sunshine_ui.py (colour, NO_COLOR, not a terminal, TERM=dumb, narrow, reduced
motion), parity of both libraries, and a scan (generated from the tool list) that fails when a tool that uses the library prints raw ANSI."""
import fcntl, io, os, pty, re, struct, subprocess, sys, tempfile, termios, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "overlay/system/usr/local/lib/sunshine"
UI_SH, UI_PY, STYLE = LIBDIR / "ui.sh", LIBDIR / "sunshine_ui.py", LIBDIR / "ui-style.conf"
sys.path.insert(0, str(LIBDIR))
import sunshine_ui  # noqa: E402

ANSI = re.compile(r"\x1b\[")
CASE_SH = '''. "$1"; sun_sec "Network"; sun_item ok "router answers"; sun_item warn "slow"; sun_item bad "no route"; sun_item fixed "radio on"; sun_item info "2 monitors"
sun_step 2 5 "Storage"; sun_bullet "one"; SUN_KV_W=6; sun_kv root "41%"; printf 'Name\\tState\\nsshd\\tactive\\n' | sun_table; sun_summary 3 1 1 1'''


def scratch_env(extra=None):
    d = tempfile.mkdtemp()
    os.makedirs(f"{d}/sunshine")
    Path(d, "sunshine/tools.conf").write_text("night=off\ncozy=on\nanimation=on\n")
    env = {"PATH": os.environ["PATH"], "HOME": d, "XDG_CONFIG_HOME": d, "SUNSHINE_USER_CONF": f"{d}/sunshine/tools.conf", "SUNSHINE_I18N": d + "/none",
           "TERM": "xterm-256color", "LANG": "C.UTF-8"}
    env.update(extra or {})
    return env


def run_pty(cmd, env, cols=80, rows=24):
    """Output of cmd on a terminal of the given size."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe(cmd[0], cmd, env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    out = b""
    while True:
        try:
            d = os.read(fd, 65536)
        except OSError:
            break
        if not d:
            break
        out += d
    os.waitpid(pid, 0)
    return out.decode().replace("\r\n", "\n")


def shell(env, tty=True, cols=80):
    cmd = ["bash", "-c", CASE_SH, "x", str(UI_SH)]
    if tty:
        return run_pty(cmd, env, cols)
    return subprocess.run(cmd, env=env, capture_output=True, text=True).stdout


class Tty(io.StringIO):
    def isatty(self):
        return True


def python(env, tty=True, cols=80):
    s = Tty() if tty else io.StringIO()
    u = sunshine_ui.Ui(stream=s, env=env, night=False, tr=lambda t: t)
    u.width = lambda: cols
    u.sec("Network"); u.ok("router answers"); u.warn("slow"); u.bad("no route"); u.fixed("radio on"); u.info("2 monitors")
    u.step(2, 5, "Storage"); u.bullet("one"); u.kv("root", "41%", 6); u.table([("Name", "State"), ("sshd", "active")]); u.summary(3, 1, 1, 1)
    return s.getvalue()


class Golden(unittest.TestCase):
    def test_plain_shapes(self):
        out = shell(scratch_env(), tty=False)
        self.assertFalse(ANSI.search(out), "escape codes into a pipe")
        self.assertEqual(out, "\n☀ Network\n  ✔ router answers\n  ! slow\n  ✘ no route\n  ↺ fixed: radio on\n  i 2 monitors\n\n☀ Storage  (2/5)\n  • one\n"
                              "  root   41%\n  Name  State\n  sshd  active\n\n3 ok, 1 warnings, 1 problems, 1 fixed\n")

    def test_colour_on_a_terminal(self):
        out = shell(scratch_env())
        self.assertIn("\x1b[%sm" % sunshine_ui.load_style(STYLE)["dark.color.title"], out)        # heading: generated from the design tokens
        self.assertIn("\x1b[%sm" % sunshine_ui.load_style(STYLE)["dark.color.bad"], out)        # failure colour from the tokens
        self.assertEqual(ANSI.sub("", re.sub(r"\x1b\[[0-9;]*m", "", out)), shell(scratch_env(), tty=False))

    def test_no_color_and_dumb_are_plain(self):
        plain = shell(scratch_env(), tty=False)
        out = shell(scratch_env({"NO_COLOR": "1"}))          # no colour, the symbols stay
        self.assertFalse(ANSI.search(out))
        self.assertEqual(out, plain)
        out = shell(scratch_env({"TERM": "dumb"}))
        self.assertFalse(ANSI.search(out))
        self.assertTrue(out.isascii(), out)

    def test_linux_console_gets_ascii_marks_in_both_libraries(self):
        env = scratch_env({"TERM": "linux"})
        out = ANSI.sub("", re.sub(r"\x1b\[[0-9;]*m", "", shell(env)))
        self.assertTrue(out.isascii(), out)
        self.assertIn("+ router answers", out)
        self.assertEqual(ANSI.sub("", re.sub(r"\x1b\[[0-9;]*m", "", python(env, True))), out)

    def test_cozy_off_uses_the_sun_and_the_tick(self):
        env = scratch_env()
        Path(env["XDG_CONFIG_HOME"], "sunshine/tools.conf").write_text("night=off\ncozy=off\nanimation=on\n")
        for out in (shell(env, tty=False), python(env, False)):
            self.assertIn("\u2600 Network", out)
            self.assertIn("\u2714 router answers", out)
            self.assertNotIn("\U0001F319", out)

    def test_python_matches_shell_byte_for_byte(self):
        for tty, extra in ((False, {}), (True, {}), (True, {"NO_COLOR": "1"}), (True, {"TERM": "dumb"})):
            env = scratch_env(extra)
            self.assertEqual(python(env, tty), shell(env, tty), (tty, extra))

    def test_narrow_tables_are_clipped_not_wrapped(self):
        rows = [("Name", "State"), ("a-very-long-service-name-indeed", "active")]
        s = Tty()
        u = sunshine_ui.Ui(stream=s, env=scratch_env({"NO_COLOR": "1"}), night=False)
        u.width = lambda: 20
        u.table(rows)
        for line in s.getvalue().splitlines():
            self.assertLessEqual(len(line), 19)
        out = run_pty(["bash", "-c", '. "$1"; printf "Name\\tState\\nlong-long-long-long-name\\tactive\\n" | sun_table', "x", str(UI_SH)], scratch_env({"NO_COLOR": "1"}), cols=20)
        for line in out.splitlines():
            self.assertLessEqual(len(line), 19, line)
        self.assertIn("…", out)

    def test_reduced_motion_keeps_colour_but_never_animates(self):
        code = '. "$1"; sun_run "Working" sleep 0.3'
        moving = run_pty(["bash", "-c", code, "x", str(UI_SH)], scratch_env())
        still = run_pty(["bash", "-c", code, "x", str(UI_SH)], scratch_env({"SUNSHINE_REDUCE_MOTION": "1"}))
        self.assertIn("\r", moving)                 # the graph is redrawn in place
        self.assertNotIn("\r", still)
        self.assertIn("Working ...", still)
        self.assertIn("\x1b[%sm" % sunshine_ui.load_style(STYLE)["dark.color.ok"], still)            # colour stays
        s = Tty()
        u = sunshine_ui.Ui(stream=s, env=scratch_env({"SUNSHINE_REDUCE_MOTION": "1"}), night=False)
        with u.working("Working"):
            pass
        self.assertEqual(s.getvalue(), "Working ...\n")

    def test_python_spinner_draws_in_place_on_a_terminal(self):
        import time
        s = Tty()
        u = sunshine_ui.Ui(stream=s, env=scratch_env(), night=False)
        with u.working("Working"):
            time.sleep(0.4)
        self.assertIn("\r", s.getvalue())
        self.assertTrue(s.getvalue().endswith("\x1b[?25h"))     # the cursor is back


class Parity(unittest.TestCase):
    def test_both_libraries_only_use_keys_of_the_style_file(self):
        keys = {l.split("=", 1)[0] for l in STYLE.read_text().splitlines() if l and not l.startswith("#")}
        used = set(re.findall(r"S\[((?:color|glyph|cozy|plain|graph|timing|layout)\.[a-z_]+)\]", UI_SH.read_text()))
        used |= set(re.findall(r"""(?:s\[|s\.get\(|sgr\(|S\[)["']((?:color|glyph|cozy|plain|graph|timing|layout)\.[a-z_]+)""", UI_PY.read_text()))
        used |= {"color." + c for c in re.findall(r"_sgr (\w+)", UI_SH.read_text()) + re.findall(r'sgr\("(\w+)"\)', UI_PY.read_text())}
        used |= {"graph." + m for m in ("bars", "wave", "eq", "pulse")}
        self.assertEqual(sorted(used - keys), [], "keys a library reads that the style file lacks")

    def test_plain_fallback_defaults_match_the_file_where_they_overlap(self):
        style = sunshine_ui.load_style(STYLE)
        for k, v in sunshine_ui._PLAIN.items():
            if k.startswith(("graph.cycle", "graph.width", "graph.narrow", "timing", "layout")):
                self.assertEqual(style[k], v, k)

    def test_missing_style_file_gives_plain_ascii(self):
        env = scratch_env({"SUN_UI_STYLE": "/nonexistent"})
        out = subprocess.run(["bash", "-c", '. "$1"; sun_item ok x; sec Y', "x", str(UI_SH)], env=env, capture_output=True, text=True).stdout
        self.assertEqual(out, "  + x\n\n* Y\n")


def library_tools():
    """Every tracked tool that loads the shared library (shell: ui.sh/common.sh; Python: sunshine_ui), found by reading the tree."""
    files = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "overlay", "profile/airootfs", "pkgs"], text=True).split()
    for name in files:
        p = ROOT / name
        if p.is_symlink() or not p.is_file() or p == UI_PY or p == UI_SH:
            continue
        try:
            text = p.read_text()
        except UnicodeDecodeError:
            continue
        if text.startswith("#!") and re.search(r"lib/sunshine/(ui|common)\.sh|sc_need common\.sh|^\s*(import|from) sunshine_ui\b", text, re.M):
            yield name, text


class Conformance(unittest.TestCase):
    RAW = re.compile(r"\\e\[|\\033\[|\\x1b\[|\\E\[|\x1b\[")

    def test_tools_using_the_library_print_no_raw_ansi(self):
        tools = list(library_tools())
        self.assertGreater(len(tools), 20)
        bad = [n for n, t in tools if self.RAW.search(t)]
        self.assertEqual(bad, [], "these tools carry their own escape codes: use the colour variables / sunshine_ui")

    def test_migrated_tools_are_in_the_scan(self):
        names = {n.rsplit("/", 1)[1] for n, _ in library_tools()}
        for tool in ("sunshine-doctor", "sunshine-repo", "sunshine-fix", "sunshine-boot-repair", "sunshine-cleanup", "sunshine-info", "sunshine-services", "sunshine-repos"):
            self.assertIn(tool, names)

    def test_status_glyphs_come_from_the_library(self):
        # a tool that loads the library must not print its own tick/cross lines
        bad = [n for n, t in library_tools() if re.search(r"""printf\s+['"][^'"]*(✔|✘)""", t) and not n.endswith("sunshine-health-scan")]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
