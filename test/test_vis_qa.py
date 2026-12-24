"""Visual QA gate: computed contrast (AA), localisation overflow (uk/es/fr), CPU cost of animations, capture matrix sanity, and the rule that
tools use the shared UI library. Known defects live in test/visqa-baseline.json (a ratchet): a NEW failure fails, and so does a baseline entry that
is fixed but still listed (delete it). VISQA_STRICT=1 ignores the baseline: that is the release bar."""
import json, os, pathlib, re, subprocess, sys, tempfile, time, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools/visqa"))
import core  # noqa: E402

BASELINE = REPO / "test/visqa-baseline.json"
STRICT = bool(os.environ.get("VISQA_STRICT"))
try:
    import pyte  # noqa: F401
    import capture
except ImportError:
    capture = None
GUI = core.BIN / "sunshine-update-gui"


def ratchet(tc, name, failures):
    if os.environ.get("VISQA_RECORD"):       # VISQA_RECORD=1 rewrites this test's baseline entry from the current failures
        b = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
        b[name] = sorted(failures)
        BASELINE.write_text(json.dumps(b, indent=1, ensure_ascii=False) + "\n")
        return
    known = set() if STRICT else set(json.loads(BASELINE.read_text()).get(name, [])) if BASELINE.exists() else set()
    failures = set(failures)
    tc.assertEqual(sorted(failures - known), [], "new visual defects (%s)" % name)
    tc.assertEqual(sorted(known - failures), [], "fixed: remove from test/visqa-baseline.json (%s)" % name)


class Contrast(unittest.TestCase):
    def test_style_roles_reach_aa_on_dark_and_light_terminals(self):
        bad = ["%s@%s=%s" % r for r in core.style_contrast(core.read_style()) if r[2] < core.AA]
        ratchet(self, "style_contrast", bad)

    def test_gui_stylesheet_pairs_reach_aa(self):
        sys.path.insert(0, str(core.LIB))
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        import sunshine_qt as sq
        tokens = sq.load_tokens()
        bad = []
        for sun in tokens["suns"]:
            for mode in ("dark", "light"):
                pairs = core.qss_pairs(sq.Theme(sun=sun, mode=mode, tokens=tokens).qss(), default_bg=None)
                self.assertTrue(pairs)
                bad += ["%s/%s %s %s/%s=%.2f" % (sun, mode, s, f, b, core.contrast(f, b)) for s, f, b in pairs if core.contrast(f, b) < core.AA]
        ratchet(self, "gui_contrast", bad)

    def test_design_tokens_check_passes(self):
        gen = REPO / "tools/design-tokens.py"
        dm = os.environ.get("DESIGNMATH", os.path.expanduser("~/Projects/design-math"))
        if not gen.exists() or not os.path.isdir(dm):
            self.skipTest("design tokens or design-math not present")
        r = subprocess.run([sys.executable, str(gen), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_wcag_maths(self):
        self.assertAlmostEqual(core.contrast("#000000", "#ffffff"), 21.0, 2)
        self.assertEqual(core.sgr_fg("38;5;220"), "#ffd700")
        self.assertEqual(core.sgr_fg("1"), None)
        self.assertEqual(core.sgr_fg("38;2;1;2;3"), "#010203")


@unittest.skipIf(capture is None, "pyte not installed (use the vis-qa venv)")
class Captures(unittest.TestCase):
    def test_every_scene_renders_in_every_matrix_axis(self):
        cells = capture.matrix()
        self.assertGreater(len(cells), 12)
        axes = {k for c in cells for k in c}
        self.assertEqual(axes, {"scheme", "cols", "color", "motion", "sun", "lang"})
        c = capture.run_cell("success")
        self.assertIn("☀", c.text)
        self.assertIn("\x1b[", c.raw)

    def test_no_color_prints_no_escape_codes_and_reduced_motion_never_redraws(self):
        for scene in ("success", "error", "working"):
            c = capture.run_cell(scene, color="off", motion="reduced")
            self.assertEqual(core.ANSI_RE.findall(c.raw), [], scene)
            self.assertNotIn("\r\x1b", c.raw.replace("\r\n", ""), scene)

    def test_drawn_colours_reach_aa_on_both_schemes(self):
        bad = set()
        for scheme in ("dark", "light"):
            for scene in ("success", "warning", "error", "working", "fallback-ladder"):
                c = capture.run_cell(scene, scheme=scheme)
                bg = core.SCHEMES[scheme]["bg"]
                for row in c.cells:
                    for ch, fg, bold, dim in row:
                        if ch.strip() and core.contrast(fg, bg) < core.AA:
                            bad.add("%s@%s %s=%.2f" % (scene, scheme, fg, core.contrast(fg, bg)))
        ratchet(self, "drawn_contrast", bad)


@unittest.skipIf(capture is None, "pyte not installed")
class Localisation(unittest.TestCase):
    def test_no_line_wraps_in_uk_es_fr(self):
        bad = []
        for lang in ("uk", "es", "fr"):
            for cols in (40, 80):
                for scene in ("warning", "error", "needs-reboot", "long-labels", "fallback-ladder"):
                    c = capture.run_cell(scene, lang=lang, cols=cols, color="off", motion="reduced")
                    for line in core.strip_ansi(c.raw).replace("\r", "").split("\n"):
                        if core.width(line) > cols:
                            bad.append("%s@%s@%d" % (scene, lang, cols))
                            break
        ratchet(self, "l10n_wrap", bad)

    def test_translations_of_short_labels_stay_short(self):
        """A label that fits a 48-cell item line in English must still fit in uk/es/fr (GUI buttons and item lines)."""
        bad = []
        for lang in ("uk", "es", "fr"):
            for en, tr in core.load_tsv(lang).items():
                if " " in en and "\\n" not in en and core.width(en) <= 24 and core.width(tr) > 48:
                    bad.append("%s:%s" % (lang, en))
        ratchet(self, "l10n_short_labels", bad)

    def test_gui_button_labels_fit_in_translation(self):
        labels = re.findall(r'self\.button\(tr\("([^"]+)"\)', GUI.read_text())
        self.assertTrue(labels)
        bad = []
        for lang in ("uk", "es", "fr"):
            tsv = core.load_tsv(lang)
            for en in labels:
                if core.width(tsv.get(en, en)) > max(22, 1.6 * core.width(en)):
                    bad.append("%s:%s" % (lang, en))
        ratchet(self, "l10n_gui_buttons", bad)


class GuiCapture(unittest.TestCase):
    """Offscreen Qt captures of the update window in every state and language: text must not be clipped, every button must be reachable with Tab."""
    @classmethod
    def setUpClass(cls):
        try:
            import PyQt6  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("PyQt6 missing")
        cls.out = pathlib.Path(tempfile.mkdtemp(prefix="visqa-gui-"))
        r = subprocess.run([sys.executable, str(REPO / "tools/visqa/gui_capture.py"), "--out", str(cls.out), "--widths", "640", "--langs", "en", "uk", "es", "fr"],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        cls.index = json.loads((cls.out / "gui-index.json").read_text())

    def test_all_states_rendered_as_png(self):
        self.assertEqual({x["state"] for x in self.index}, {"idle", "working", "done", "needs-reboot", "failed", "needs-you"})
        for x in self.index:
            self.assertGreater((self.out / x["file"]).stat().st_size, 2000, x["file"])

    def test_no_text_is_clipped_in_any_language(self):
        ratchet(self, "gui_clipped", ["%s@%s: %s" % (x["state"], x["lang"], c) for x in self.index for c in x["clipped"]])

    def test_every_button_is_a_tab_stop(self):
        for x in self.index:
            self.assertIn("Close" if x["lang"] == "en" else x["tab_stops"][0], x["tab_stops"])
            self.assertGreaterEqual(len(x["tab_stops"]), 3, x["file"])


class Cpu(unittest.TestCase):
    LIMIT = 0.10      # an animation may use at most 10% of one core (a busy loop uses ~100%; measured: python 3-5%, shell 6-12% because it forks sleep per frame)

    def _cpu(self, argv, env, secs):
        """CPU share of the program (and the children it waited for) over a steady-state window, after a 1.5 s warm-up (start-up cost is not animation cost)."""
        import fcntl, pty, select, struct, termios

        def ticks():
            f = open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()
            return sum(int(f[i]) for i in (11, 12, 13, 14)) / os.sysconf("SC_CLK_TCK")
        pid, fd = pty.fork()
        if pid == 0:
            os.execvpe(argv[0], argv, env)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        t0, mark = time.time(), None
        while time.time() - t0 < 1.5 + secs:
            if select.select([fd], [], [], 0.1)[0]:
                try:
                    os.read(fd, 65536)
                except OSError:
                    break
            if mark is None and time.time() - t0 >= 1.5:
                mark = (time.time(), ticks())
        end = (time.time(), ticks())
        os.kill(pid, 15)
        os.waitpid(pid, 0)
        return (end[1] - mark[1]) / (end[0] - mark[0])

    def _env(self, tmp):
        return {"PATH": os.environ["PATH"], "HOME": tmp, "XDG_CONFIG_HOME": tmp, "TERM": "xterm-256color", "LANG": "C.UTF-8", "SUNSHINE_USER_CONF": tmp + "/none",
                "SUNSHINE_SYSTEM_CONF": "/nonexistent", "PYTHONPATH": str(core.LIB)}

    def test_python_animation_is_cheap(self):
        with tempfile.TemporaryDirectory() as tmp:
            use = self._cpu([sys.executable, "-c", "import sunshine_ui as u,time\nwith u.working('x'): time.sleep(60)"], self._env(tmp), 3)
        self.assertLess(use, self.LIMIT, "python spinner CPU share %.3f" % use)

    def test_shell_animation_is_cheap(self):
        with tempfile.TemporaryDirectory() as tmp:
            use = self._cpu(["bash", "-c", '. "$1"; sun_run Working sleep 60', "x", str(core.LIB / "ui.sh")], self._env(tmp), 3)
        self.assertLess(use, self.LIMIT, "shell spinner CPU share %.3f" % use)

    def test_gui_idle_is_cheap(self):
        try:
            import PyQt6  # noqa: F401
        except ImportError:
            self.skipTest("PyQt6 missing")
        code = ("import sys,importlib.machinery as m,importlib.util as u\n"
                "l=m.SourceFileLoader('g','%s');s=u.spec_from_loader('g',l);g=u.module_from_spec(s);l.exec_module(g)\n"
                "from PyQt6.QtWidgets import QApplication\napp=QApplication([]);w=g.Window(autostart=False);w.show();app.exec()" % GUI)
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(self._env(tmp), QT_QPA_PLATFORM="offscreen")
            use = self._cpu([sys.executable, "-c", code], env, 3)
        self.assertLess(use, self.LIMIT, "update window idle CPU share %.3f" % use)


def tracked_tools():
    files = subprocess.check_output(["git", "-C", str(REPO), "ls-files", "overlay/system/usr/local/bin", "profile/airootfs/usr/local/bin", "pkgs"], text=True).split()
    for n in files:
        p = REPO / n
        if p.is_symlink() or not p.is_file() or "/test" in n or n.endswith((".png", ".svg", ".md", ".json", ".desktop", ".conf", ".qml", ".cpp", ".h")):
            continue
        try:
            t = p.read_text()
        except UnicodeDecodeError:
            continue
        if t.startswith("#!"):
            yield n, t


RAW = re.compile(r"\\e\[|\\033\[|\\x1b\[|\\E\[|\x1b\[|\\u001b\[|tput\s+(setaf|setab|bold|sgr0)")
LIBRARY = re.compile(r"lib/sunshine/(ui|common)\.sh|^\s*(import|from) sunshine_ui\b|ui\.sh", re.M)
# the human tools the owner sees (docs/tools-style.md inventory): each must stay on the library
MUST_USE_LIBRARY = ("sunshine-doctor", "sunshine-fix", "sunshine-boot-repair", "sunshine-cleanup", "sunshine-info", "sunshine-services", "sunshine-repos",
                    "sunshine-update-run", "sunshine-health", "sunshine-care", "sunshine-migrate")


class Conformance(unittest.TestCase):
    def test_no_tool_prints_raw_ansi_by_hand(self):
        # has-sixel asks the terminal what it can draw (device attributes): a capability query, not styling
        bad = [n for n, t in tracked_tools() if RAW.search(t) and not n.endswith(("ui.sh", "sunshine_ui.py", "has-sixel"))]
        ratchet(self, "raw_ansi", bad)

    def test_human_tools_load_the_library(self):
        found = {n.rsplit("/", 1)[1]: t for n, t in tracked_tools()}
        present = [t for t in MUST_USE_LIBRARY if t in found]
        self.assertGreaterEqual(len(present), 8, "the inventory tools were not found in the tree")
        # sunshine-health is a bootstrap wrapper (it must run when python is broken); its report is drawn by the package's render.py through sunshine_ui
        delegate = {"sunshine-health": REPO / "pkgs/sunshine-health/lib/sunshine_health/render.py"}
        bad = [t for t in present if not LIBRARY.search(found[t]) and not (t in delegate and re.search(r"sunshine_ui", delegate[t].read_text()))]
        ratchet(self, "bypass_library", bad)

    def test_tools_do_not_print_their_own_status_glyphs(self):
        bad = [n for n, t in tracked_tools() if LIBRARY.search(t) and re.search(r"""(printf|echo|print)\b[^\n]*['"][^'"\n]*(✔|✘|☀)""", t)
               and not n.endswith(("sunshine-health-scan", "sunshine-update-gui"))]
        ratchet(self, "own_glyphs", bad)


if __name__ == "__main__":
    unittest.main()
