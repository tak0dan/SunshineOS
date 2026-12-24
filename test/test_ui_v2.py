"""UI v2 primitives (header, progress, timeline, ladder, card, before/after, grid, modes and fallbacks) in sunshine_ui.py and ui.sh."""
import io, os, re, subprocess, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ui_style import LIBDIR, UI_SH, ROOT, STYLE, Tty, run_pty, scratch_env, sunshine_ui  # noqa: E402
from ui_color16 import nearest16  # noqa: E402

I18N = ROOT / "overlay/system/usr/share/sunshine/i18n"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
BOX = re.compile("[─│╭╮╰╯▕▏█░▉▊▋▌▍▎✔✘☀🌙→↺•–…⠋]")


def ui(extra=None, cols=80, tty=True, night=False):
    s = Tty() if tty else io.StringIO()
    u = sunshine_ui.Ui(stream=s, env=scratch_env(extra), night=night, tr=lambda t: t)
    u.width = lambda: cols
    return u, s


def fixture(u):
    u.header("Update", "13.4.7", "Sol")
    u.progress("Download", 10).finish()
    u.ladder([{"strategy": "Reinstall from cache", "kind": "strategy", "state": "failed", "error": "not found"},
              {"strategy": "Reinstall from mirror", "state": "timed-out", "seconds": 30},
              {"strategy": "Offline payload", "state": "ok", "seconds": 4}, {"strategy": "Manual", "state": "pending"}])
    u.before_after("Kernel", [("linux-zen", "6.1.2", "6.1.4"), ("initramfs", "ok", "ok")])
    u.card("Restore point", [("kind", "btrfs"), "a plain line"], "warn")
    u.grid([("Name", "State"), ("sshd", "active"), ("a-very-long-service-name-indeed", "failed")])


class Helpers(unittest.TestCase):
    def test_width_counts_cells(self):
        self.assertEqual(sunshine_ui.vlen("abc"), 3)
        self.assertEqual(sunshine_ui.vlen("\x1b[31mabc\x1b[0m"), 3)
        self.assertEqual(sunshine_ui.vlen("🌙"), 2)
        self.assertEqual(sunshine_ui.vlen("Оновлення"), 9)

    def test_clip(self):
        self.assertEqual(sunshine_ui.clip("abcdef", 4), "abc…")
        self.assertEqual(sunshine_ui.clip("abc", 4), "abc")
        self.assertLessEqual(sunshine_ui.vlen(sunshine_ui.clip("🌙🌙🌙🌙", 5)), 5)
        self.assertEqual(sunshine_ui.clip("abc", 0), "")

    def test_eta_is_a_range(self):
        self.assertEqual(sunshine_ui.fmt_eta(7), "about 5 s")
        self.assertEqual(sunshine_ui.fmt_eta(100), "about 2 min")
        self.assertEqual(sunshine_ui.fmt_dur(65), "1m 05s")


class Shapes(unittest.TestCase):
    def test_golden_plain_pipe(self):
        u, s = ui(tty=False, extra={"TERM": "xterm-256color"})
        fixture(u)
        out = s.getvalue()
        self.assertFalse(ANSI.search(out))
        self.assertIn("☀ Sunshine Update", out.splitlines()[0])
        self.assertTrue(out.splitlines()[0].endswith("Sol · 13.4.7"))
        for line in ("  ✘ 1  Reinstall from cache strategy", "  ✘ 2  Reinstall from mirror", "  ✔ 3  Offline payload", "  – 4  Manual", "  linux-zen 6.1.2 → 6.1.4", "  initramfs ok"):
            self.assertIn(line, out)
        self.assertIn("fixed in 4s", out)
        self.assertIn("timed out", out)

    def test_ladder_run_stops_at_first_success(self):
        u, s = ui(tty=False)
        calls = []

        def bad():
            calls.append("bad"); raise RuntimeError("command not found")

        def good():
            calls.append("good"); return 7
        r = u.ladder_run("Rebuild", [("one", bad, "strategy"), ("two", good), ("three", good)])
        self.assertTrue(r.ok); self.assertEqual((r.name, r.value, calls), ("two", 7, ["bad", "good"]))
        self.assertEqual([a["state"] for a in r.attempts], ["failed", "ok", "pending"])
        self.assertIn("command not found", s.getvalue())
        r = u.ladder_run("Rebuild", [("one", bad)])
        self.assertFalse(r.ok); self.assertIsNone(r.name)

    def test_shell_matches_python_for_ladder_card_beforeafter_bar(self):
        env = scratch_env({"NO_COLOR": "1"})
        u, s = ui(tty=False, extra={"NO_COLOR": "1"})
        u.width = lambda: 80
        u.ladder([{"strategy": "A", "kind": "strategy", "state": "failed", "error": "not found"}, {"strategy": "B", "state": "ok", "seconds": 4}, {"strategy": "C", "state": "pending"}])
        u.before_after("Kernel", [("linux-zen", "6.1.2", "6.1.4"), ("initramfs", "ok", "ok")])
        u.card("Restore point", [("kind", "btrfs")], "warn")
        code = '''. "$1"; printf 'A\\tfailed\\tnot found\\t\\tstrategy\\nB\\tok\\t\\t4\\nC\\tpending\\n' | sun_ladder
printf 'linux-zen\\t6.1.2\\t6.1.4\\ninitramfs\\tok\\tok\\n' | sun_before_after Kernel; printf 'kind\\tbtrfs\\n' | sun_card "Restore point" warn'''
        sh = subprocess.run(["bash", "-c", code, "x", str(UI_SH)], env=env, capture_output=True, text=True).stdout
        self.assertEqual(sh, s.getvalue())
        u2, _ = ui(tty=False, extra={"NO_COLOR": "1"})
        bar = subprocess.run(["bash", "-c", '. "$1"; sun_bar 42 20', "x", str(UI_SH)], env=env, capture_output=True, text=True).stdout
        self.assertEqual(bar, ANSI.sub("", u2.bar(0.42, 20)))


class Modes(unittest.TestCase):
    def test_ascii_has_no_non_ascii(self):
        for extra in ({"SUNSHINE_ASCII": "1"}, {"LANG": "C"}, {"LC_ALL": "POSIX"}):
            u, s = ui(extra=extra)
            fixture(u)
            self.assertEqual([c for c in ANSI.sub("", s.getvalue()) if ord(c) > 127], [], extra)
            code = '. "$1"; sun_header Update 1.0 Sol; sun_progress X 50 100; sun_progress_end; printf "A\\tfailed\\tx\\n" | sun_ladder; printf "k\\tv\\n" | sun_card T ok; sun_sec Y; ok Z'
            out = run_pty(["bash", "-c", code, "x", str(UI_SH)], scratch_env(extra))
            self.assertEqual([c for c in ANSI.sub("", out) if ord(c) > 127], [], ("sh", extra))
        self.assertIn("[=", ANSI.sub("", ui({"SUNSHINE_ASCII": "1"})[0].bar(0.5, 10)))

    def test_plain_screen_reader(self):
        u, s = ui(extra={"SUNSHINE_PLAIN": "1"})
        fixture(u); u.sec("Network"); u.ok("fine"); u.bad("broken"); u.warn("slow")
        with u.working("Waiting"):
            pass
        out = s.getvalue()
        self.assertFalse(ANSI.search(out)); self.assertNotIn("\r", out); self.assertFalse(BOX.search(out), BOX.search(out))
        for w in ("Attempt 1 of 4", "FAILED", "WORKED", "OK: fine", "FAILED: broken", "Warning: slow", "Waiting ..."):
            self.assertIn(w, out)
        u, s = ui(extra={"SUNSHINE_PLAIN": "1"})
        tl = u.timeline(["A", "B"])
        with tl:
            with tl.step("A"):
                pass
            tl.skip("B", "offline")
        self.assertEqual(s.getvalue().splitlines(), ["Step 1 of 2: A: working", "Step 1 of 2: A: done", "Step 2 of 2: B: skipped: offline"])
        code = '. "$1"; sun_header U 1; sun_sec Y; printf "A\\tfailed\\tx\\n" | sun_ladder; sun_progress L 100 100'
        sh = run_pty(["bash", "-c", code, "x", str(UI_SH)], scratch_env({"SUNSHINE_PLAIN": "1"}))
        self.assertFalse(ANSI.search(sh)); self.assertNotIn("\r", sh); self.assertIn("Attempt 1 of 1: A: FAILED (x)", sh); self.assertIn("L: 100 percent", sh)

    def test_sixteen_colours_use_only_basic_codes(self):
        for extra in ({"TERM": "xterm"}, {"TERM": "linux"}):
            u, s = ui(extra=extra, night=True)
            self.assertEqual(u.depth, 16)
            fixture(u); u.sec("X"); u.lead_ok("fine")
            codes = set(re.findall(r"\x1b\[([0-9;]*)m", s.getvalue()))
            self.assertTrue(codes)
            self.assertFalse([c for c in codes if c.startswith("38")], codes)
            out = run_pty(["bash", "-c", '. "$1"; sun_header U 1; sun_sec Y; sun_progress L 50 100; sun_progress_end', "x", str(UI_SH)], scratch_env(extra))
            self.assertFalse([c for c in set(re.findall(r"\x1b\[([0-9;]*)m", out)) if c.startswith("38")], ("sh", extra))
        self.assertEqual(ui({"TERM": "xterm-256color"})[0].depth, 256)
        self.assertEqual(ui({"COLORTERM": "truecolor"})[0].depth, 24)

    def test_color16_keys_are_derived_by_code(self):
        st = sunshine_ui.load_style(STYLE)
        for k in ("title", "accent", "warn", "pine", "rose", "iris"):
            self.assertEqual(int(st["color16." + k]), nearest16(st["color." + k]), k)

    def test_compact_and_verbose(self):
        n, sn = ui(); c, sc = ui({"SUNSHINE_UI_MODE": "compact"}); v, sv = ui({"SUNSHINE_UI_MODE": "verbose"})
        for u in (n, c, v):
            u.header("X"); u.sec("S"); u.detail("the command tried"); u.step(1, 2, "T")
        self.assertGreater(len(sn.getvalue().splitlines()), len(sc.getvalue().splitlines()))
        self.assertNotIn("the command tried", sn.getvalue()); self.assertNotIn("the command tried", sc.getvalue())
        self.assertIn("the command tried", sv.getvalue())
        out = subprocess.run(["bash", "-c", '. "$1"; sun_detail seen', "x", str(UI_SH)], env=scratch_env({"SUNSHINE_UI_MODE": "verbose"}), capture_output=True, text=True).stdout
        self.assertIn("seen", out)

    def test_v1_output_unchanged_without_new_modes(self):
        u, s = ui(tty=False)
        u.sec("A"); u.ok("b"); u.step(1, 2, "C")
        self.assertEqual(s.getvalue(), "\n☀ A\n  ✔ b\n\n☀ C  (1/2)\n")


class Theme(unittest.TestCase):
    def test_light_terminal_uses_token_colours(self):
        for extra in ({"SUNSHINE_THEME": "light"}, {"COLORFGBG": "0;15"}, {"COLORFGBG": "0;default;15"}):
            u, s = ui(extra=extra)
            u.sec("A"); u.lead_ok("fine"); u.bad("broken")
            self.assertIn("\x1b[%sm" % sunshine_ui.load_style(STYLE)["light.color.title"], s.getvalue(), extra)
            self.assertNotIn("\x1b[38;5;220m", s.getvalue())
            out = run_pty(["bash", "-c", '. "$1"; sec A; ok fine', "x", str(UI_SH)], scratch_env(extra))
            self.assertIn("\x1b[%sm" % sunshine_ui.load_style(STYLE)["light.color.title"], out, ("sh", extra))
        u, s = ui(extra={"COLORFGBG": "15;0"}); u.sec("A")
        self.assertIn("\x1b[%sm" % sunshine_ui.load_style(STYLE)["dark.color.title"], s.getvalue())            # dark background: the dark token palette

    def test_sun_follows_the_accent(self):
        want = sunshine_ui.load_style(STYLE)["sun.betelgeuse.dark.accent"]
        self.assertNotEqual(want, sunshine_ui.load_style(STYLE)["sun.sol.dark.accent"])
        u, s = ui(extra={"SUNSHINE_SUN": "betelgeuse"}); u.header("X")
        self.assertIn("\x1b[%sm" % want, s.getvalue())
        out = run_pty(["bash", "-c", '. "$1"; sun_header X', "x", str(UI_SH)], scratch_env({"SUNSHINE_SUN": "betelgeuse"}))
        self.assertIn("\x1b[%sm" % want, out)

    def test_generated_colours_are_current(self):
        subprocess.run([sys.executable, str(ROOT / "tools/gen-ui-colors.py"), "--check"], check=True)


class Wrap(unittest.TestCase):
    LONG = "Звільнити місце: старі завантаження, непотрібні пакунки, журнали та інші речі, яких більше ніхто не потребує"

    def test_lead_and_bullet_lines_wrap_too(self):
        u, s = ui(cols=40, extra={"NO_COLOR": "1"})
        u.lead_bad(self.LONG); u.lead_ok(self.LONG); u.bullet(self.LONG)
        lines = s.getvalue().splitlines()
        self.assertTrue(all(sunshine_ui.vlen(l) <= 39 for l in lines), lines)
        self.assertGreater(len(lines), 6)
        code = '. "$1"; bad "$2"; ok "$2"; sun_bullet "$2"'
        out = run_pty(["bash", "-c", code, "x", str(UI_SH), self.LONG], scratch_env({"NO_COLOR": "1"}), cols=40)
        self.assertTrue(all(sunshine_ui.vlen(l) <= 39 for l in out.splitlines()), out)

    def test_items_wrap_with_hanging_indent_on_a_terminal(self):
        u, s = ui(cols=40, extra={"NO_COLOR": "1"})
        u.warn(self.LONG); u.kv("key", self.LONG)
        lines = s.getvalue().splitlines()
        self.assertGreater(len(lines), 4)
        self.assertTrue(all(len(l) <= 39 for l in lines), lines)
        self.assertTrue(lines[1].startswith("    "))                  # hanging indent under the text
        self.assertEqual(" ".join(l.strip() for l in lines[:3]).replace("! ", "", 1)[:20], self.LONG[:20])
        p, ps = ui(cols=40, tty=False); p.warn(self.LONG)
        self.assertEqual(len(ps.getvalue().splitlines()), 1)           # a pipe keeps one line
        code = '. "$1"; sun_item warn "$2"; SUN_KV_W=4; sun_kv key "$2"'
        out = run_pty(["bash", "-c", code, "x", str(UI_SH), self.LONG], scratch_env({"NO_COLOR": "1"}), cols=40)
        self.assertTrue(all(len(l) <= 39 for l in out.splitlines()), out)
        self.assertGreater(len(out.splitlines()), 4)

    def test_kv_key_and_table_header_are_translated(self):
        s = Tty(); u = sunshine_ui.Ui(stream=s, env=scratch_env({"NO_COLOR": "1"}), night=False, tr=lambda t: t.upper())
        u.kv("key", "value"); u.table([("name", "state"), ("sshd", "active")])
        self.assertIn("KEY", s.getvalue()); self.assertIn("NAME", s.getvalue()); self.assertIn("sshd  active", s.getvalue())


class Live(unittest.TestCase):
    def test_progress_never_lies(self):
        u, s = ui(extra={"SUNSHINE_REDUCE_MOTION": "1"}, tty=False)
        p = u.progress("Load", 100)
        for n in (10, 50, 30, 100):
            p.update(n)
        self.assertEqual(p.n, 100)
        self.assertNotIn("100%", s.getvalue())        # 100% only after finish
        self.assertNotIn("\r", s.getvalue())
        p.finish()
        self.assertTrue(s.getvalue().splitlines()[-1].endswith("100%"))
        p = u.progress("Load", 100); p.update(500); self.assertEqual(p.n, 100)

    def test_eta_needs_samples_and_time(self):
        u, _ = ui(tty=False)
        p = u.progress("L", 100)
        p.samples = [(0, 0), (10, 10)]; p.n = 10
        self.assertIsNone(p.eta())
        p.samples = [(0, 0), (5, 10), (10, 20)]; p.n = 20
        self.assertAlmostEqual(p.eta(), 40.0)
        p.samples = [(0, 0), (0.5, 10), (1, 20)]
        self.assertIsNone(p.eta())

    def test_progress_redraws_in_place_one_write_per_change(self):
        import time
        s = Tty(); u = sunshine_ui.Ui(stream=s, env=scratch_env(), night=False, tr=lambda t: t)
        u.width = lambda: 60
        p = u.progress("Work", 10)
        for n in range(1, 6):
            p.update(n); time.sleep(0.1)
        p.update(5)
        p.finish()
        out = s.getvalue()
        self.assertGreaterEqual(out.count("\r"), 3)
        self.assertNotIn("\x1b[2J", out); self.assertNotIn("\x1b[H", out)
        self.assertEqual(out.count("\n"), 1)

    def test_timeline_one_write_per_frame_and_final_state(self):
        import time
        class W(Tty):
            writes = 0
            def write(self, x):
                W.writes += 1; return super().write(x)
        s = W(); u = sunshine_ui.Ui(stream=s, env=scratch_env(), night=False, tr=lambda t: t)
        u.width = lambda: 70
        tl = u.timeline(["Snapshot", "Download", "Install"])
        with tl:
            with tl.step("Snapshot"):
                time.sleep(0.3)
            with self.assertRaises(RuntimeError):
                with tl.step("Download"):
                    raise RuntimeError("no route\nmore")
            tl.skip("Install", "blocked")
        out = s.getvalue()
        self.assertIn("\x1b[3A", out)                    # the block of 3 rows is rewritten, not reprinted
        self.assertTrue(out.endswith("\x1b[?25h"))
        last = ANSI.sub("", out.split("\x1b[3A")[-1]).replace("\r", "")
        self.assertIn("✘ [2/3] Download", last); self.assertIn("no route", last); self.assertNotIn("more", last); self.assertIn("– [3/3] Install", last)
        frames = out.count("\x1b[3A") + 1
        self.assertLessEqual(W.writes, frames + 4)       # one write per frame (+ cursor hide/show)
        self.assertNotIn("\x1b[2J", out)

    def test_timeline_without_animation_prints_each_step_once(self):
        u, s = ui(extra={"SUNSHINE_REDUCE_MOTION": "1"})
        tl = u.timeline(["A", "B"])
        with tl:
            with tl.step("A"):
                pass
            tl.fail("B", "boom")
        lines = ANSI.sub("", s.getvalue()).splitlines()
        self.assertEqual(len(lines), 2); self.assertIn("[1/2] A", lines[0]); self.assertIn("boom", lines[1]); self.assertNotIn("\r", s.getvalue())

    def test_shell_progress_redraws_and_ends_with_final_line(self):
        out = run_pty(["bash", "-c", '. "$1"; sun_progress L 0 4; sun_progress L 2 4; sun_progress L 4 4; sun_progress_end', "x", str(UI_SH)], scratch_env())
        self.assertIn("\r", out); self.assertTrue(ANSI.sub("", out).rstrip().endswith("100%")); self.assertEqual(out.count("\n"), 1)


def long_strings():
    out = []
    for lang in ("uk", "es", "fr"):
        vals = sorted((l.split("\t", 1)[1].strip() for l in (I18N / (lang + ".tsv")).read_text().splitlines() if "\t" in l and not l.startswith("#")), key=len)[-6:]
        out += vals
    return out


class Overflow(unittest.TestCase):
    """No line is wider than the terminal minus one, at any width, with the longest uk/es/fr strings from the real word lists."""
    def test_nothing_overflows(self):
        words = long_strings()
        self.assertGreater(len(words), 10)
        for cols in (20, 30, 40, 59, 60, 80, 120):
            for extra in ({}, {"SUNSHINE_ASCII": "1"}):
                u, s = ui(extra=extra, cols=cols)
                for w in words:
                    u.header(w, "13.4.7", w)
                    p = u.progress(w, 10); p.update(3); p.finish()
                    u.ladder([{"strategy": w, "kind": w, "state": "failed", "error": w}, {"strategy": w, "state": "ok", "seconds": 4}])
                    u.before_after(w, [(w, w, w)]); u.card(w, [(w, w), w], "bad")
                    u.grid([(w, w, w), (w, w, w)], title=w)
                    tl = u.timeline([w, w]); tl.state = ["done", "failed"]; tl.note = ["", w]; tl.dur = [3, 1]
                    for row in tl.lines():
                        s.write(row + "\n")
                for line in s.getvalue().splitlines():
                    self.assertLessEqual(sunshine_ui.vlen(line), cols - 1, (cols, extra, ANSI.sub("", line)))

    def test_shell_overflow(self):
        words = long_strings()[:6]
        for cols in (30, 60, 80):
            code = '. "$1"; for w in "${@:2}"; do sun_header "$w" 1 "$w"; sun_progress "$w" 3 10; sun_progress_end; printf "$w\\tfailed\\t$w\\t3\\t$w\\n" | sun_ladder; printf "$w\\t$w\\t$w\\n" | sun_before_after "$w"; done'
            out = run_pty(["bash", "-c", code, "x", str(UI_SH)] + words, scratch_env({"NO_COLOR": "1"}), cols=cols)
            for line in out.splitlines():
                self.assertLessEqual(len(ANSI.sub("", line)), cols - 1, (cols, line))


if __name__ == "__main__":
    unittest.main()
