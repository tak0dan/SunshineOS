import io, json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.dirname(HERE); sys.path.insert(0, TOP)
os.environ["SUNSHINE_TOOLBOX_CATALOGUE"] = os.path.join(TOP, "catalogue")
from sunshine_toolbox import catalogue, cli, runner

CATS, ACTIONS = catalogue.load()


class CatalogueTests(unittest.TestCase):
    def test_parity_areas_present(self):
        have = {c["id"] for c in CATS}
        self.assertTrue({"maintenance", "repair", "components", "settings", "gaming", "kernels", "bootopts", "diagnostics", "configs", "services"} <= have)
        for needed in ("update.system", "mirrors.arch", "pacman.keys", "clean.cache", "clean.orphans", "pacman.reinstall-native", "reset.bash",
                       "dns.cloudflare", "service.enable", "kernel.install", "grub.timeout", "diag.report", "containers.docker", "firewall.ufw"):
            self.assertIn(needed, ACTIONS)

    def test_every_action_builds(self):
        sample = {"unit": "sshd.service", "packages": ["vim"], "username": "u", "group": "wheel", "kernel": "linux-zen", "seconds": "5", "level": "5", "label": "x", "desktop": "xfce"}
        for a in ACTIONS.values():
            params = {k: sample[k] for k in a.placeholders()}
            catalogue.build(a, params)
            if a.kind == "toggle":
                catalogue.build(a, params, off=True)

    def test_injection_and_option_smuggling_refused(self):
        for aid, params in [("service.stop", {"unit": "a.service; rm -rf /"}), ("service.stop", {"unit": "--user.service"}),
                            ("package.install", {"packages": ["--overwrite=*"]}), ("package.install", {"packages": ["a b"]}), ("package.install", {"packages": []}),
                            ("grub.timeout", {"seconds": "999"}), ("user.add-group", {"username": "u", "group": "../x"}),
                            ("kernel.install", {"kernel": "bash"}), ("clean.cache", {"extra": "1"}), ("service.stop", {})]:
            with self.assertRaises(catalogue.CatalogueError, msg=(aid, params)):
                catalogue.build(ACTIONS[aid], params)

    def test_whole_queue_is_checked_before_anything_runs(self):
        with self.assertRaises(catalogue.CatalogueError):
            runner.plan([{"id": "clean.cache"}, {"id": "nope.x"}], ACTIONS)
        with self.assertRaises(catalogue.CatalogueError):
            runner.plan([{"id": "clean.cache", "off": True}], ACTIONS)
        with self.assertRaises(catalogue.CatalogueError):
            runner.plan([{"id": "clean.cache", "run": [["rm", "-rf", "/"]]}], ACTIONS)

    def test_catalogue_rejects_dangerous_definitions(self):
        for bad in ({"id": "a.b", "title": "t", "description": "d", "run": [["bash", "-c", "echo {x}"]], "params": {"x": ".*"}},
                    {"id": "a.b", "title": "t", "description": "d", "run": [["{x}"]], "params": {"x": ".*"}},
                    {"id": "a.b", "title": "t", "description": "d", "run": [["true", "{x}"]]},
                    {"id": "a.b", "title": "t", "description": "d", "run": [["true"]], "surprise": 1}):
            with self.assertRaises(catalogue.CatalogueError):
                catalogue.parse(bad, "c", "s", "test")


class RunnerTests(unittest.TestCase):
    def steps(self, *cmds):
        acts = {f"t.{i}": catalogue.parse({"id": f"t.{i}", "title": f"T{i}", "description": "d", "run": [list(c)], "root": False, "live": True}, "c", "s", "t") for i, c in enumerate(cmds)}
        return runner.plan([{"id": k} for k in acts], acts)

    def test_sequential_and_stop_on_failure(self):
        mark = tempfile.mktemp()
        out = io.StringIO()
        res = runner.run_steps(self.steps(["true"], ["false"], ["touch", mark]), out=out, live=False)
        self.assertEqual([r["rc"] for r in res], [0, 1, None])
        self.assertFalse(os.path.exists(mark))
        res = runner.run_steps(self.steps(["false"], ["touch", mark]), out=io.StringIO(), live=False, keep_going=True)
        self.assertEqual([r["rc"] for r in res], [1, 0]); self.assertTrue(os.path.exists(mark))

    def test_missing_program_and_live_refusal(self):
        res = runner.run_steps(self.steps(["definitely-not-a-program"]), out=io.StringIO(), live=False)
        self.assertEqual(res[0]["rc"], 127)
        a = {"x.y": catalogue.parse({"id": "x.y", "title": "t", "description": "d", "run": [["true"]]}, "c", "s", "t")}
        res = runner.run_steps(runner.plan([{"id": "x.y"}], a), out=io.StringIO(), live=True)
        self.assertEqual(res[0]["rc"], 3)

    def test_root_environment_is_clean(self):
        os.environ["LD_PRELOAD_TEST"] = "x"
        self.assertNotIn("LD_PRELOAD_TEST", runner.environment(root=True))

    def test_segments_keep_order(self):
        q = [{"id": "clean.cache"}, {"id": "clean.journal"}, {"id": "diag.info"}, {"id": "update.system"}, {"id": "boot.menu"}]
        self.assertEqual([k for k, _ in cli.segments(q, ACTIONS)], ["root", "user", "terminal", "root"])


class HelperTests(unittest.TestCase):
    def test_helper_refuses_without_root(self):
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {TOP!r}); from sunshine_toolbox.helper import main; sys.exit(main())"], input="{}", capture_output=True, text=True)
        self.assertEqual(r.returncode, 126)


class SysToolTests(unittest.TestCase):
    TOOL = os.path.join(TOP, "bin", "sunshine-toolbox-sys")

    def run_tool(self, root, *args, home=None):
        env = dict(os.environ, SUNSHINE_ROOT=root, HOME=home or root)
        return subprocess.run([sys.executable, self.TOOL, *args], capture_output=True, text=True, env=env)

    def test_grub_edits(self):
        root = tempfile.mkdtemp(); os.makedirs(root + "/etc/default")
        open(root + "/etc/default/grub", "w").write('GRUB_TIMEOUT=5\nGRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 nowatchdog"\n')
        self.assertEqual(self.run_tool(root, "grub-timeout", "10").returncode, 0)
        self.assertEqual(self.run_tool(root, "grub-loglevel", "5").returncode, 0)
        text = open(root + "/etc/default/grub").read()
        self.assertIn("GRUB_TIMEOUT=10", text); self.assertIn('GRUB_CMDLINE_LINUX_DEFAULT="loglevel=5 nowatchdog"', text)
        self.assertNotEqual(self.run_tool(root, "grub-loglevel", "345").returncode, 0)

    def test_reset_config_keeps_backup_and_never_deletes_without_default(self):
        root = tempfile.mkdtemp(); home = tempfile.mkdtemp(); os.makedirs(root + "/etc/skel")
        open(home + "/.bashrc", "w").write("mine")
        self.assertNotEqual(self.run_tool(root, "reset-config", "bash", home=home).returncode, 0)
        self.assertEqual(open(home + "/.bashrc").read(), "mine")
        open(root + "/etc/skel/.bashrc", "w").write("default")
        self.assertEqual(self.run_tool(root, "reset-config", "bash", home=home).returncode, 0)
        self.assertEqual(open(home + "/.bashrc").read(), "default")
        found = [os.path.join(d, f) for d, _, fs in os.walk(home + "/.config/sunshine-backup") for f in fs]
        self.assertEqual([open(p).read() for p in found], ["mine"])


class GuiTests(unittest.TestCase):
    """The window, offscreen: queueing, reordering and a real run of harmless user steps."""

    def test_queue_and_run(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["XDG_STATE_HOME"] = tempfile.mkdtemp()
        try:
            from PyQt6.QtCore import QEventLoop, QTimer
            from PyQt6.QtWidgets import QApplication
            from sunshine_toolbox import gui
        except ImportError:
            self.skipTest("PyQt6 not installed")
        app = QApplication.instance() or QApplication([])
        acts = dict(ACTIONS)
        for n, cmd in (("t.ok", ["true"]), ("t.bad", ["false"]), ("t.after", ["true"])):
            acts[n] = catalogue.parse({"id": n, "title": n, "description": "d", "run": [cmd], "root": False, "live": True}, "maintenance", "Test", "t")
        win = gui.Toolbox(CATS, acts)
        for n in ("t.ok", "t.after", "t.bad"):
            self.assertTrue(win.enqueue(n))
        win.queue_list.setCurrentRow(2); win.move(-1)
        self.assertEqual([q["id"] for q in win.queue], ["t.ok", "t.bad", "t.after"])
        # run user steps in this process (the packaged command is not installed during tests)
        def fake_segment():
            st = win.running
            if not st["segments"] or (st["failed"] and not st["keep"]):
                return win._finish()
            kind, items = st["segments"].pop(0)
            st["segment"] = {"kind": kind, "items": items, "ended": 0, "buffer": ""}
            buf = io.StringIO()
            runner.run_steps(runner.plan(items, acts), out=buf, live=False)
            for line in buf.getvalue().splitlines():
                win._line(line)
            st["done_before"] += len(items); fake_segment()
        win._next_segment = fake_segment
        win.start_queue(confirmed=True)
        marks = [win.step_list.item(i).text()[0] for i in range(win.step_list.count())]
        self.assertEqual(marks, ["✓", "✗", "–"])
        self.assertEqual([q["id"] for q in win.queue], ["t.bad", "t.after"])   # what failed or did not run stays queued
        win.close()


if __name__ == "__main__":
    unittest.main()
