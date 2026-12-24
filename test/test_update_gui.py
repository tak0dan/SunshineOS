"""The update window, its progress parser and the notification."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "overlay/system/usr/local/lib/sunshine"
BIN = REPO / "overlay/system/usr/local/bin"
sys.path.insert(0, str(LIB))
import update_progress as up  # noqa: E402


class Parser(unittest.TestCase):
    def test_steps_issues_result(self):
        r = up.Run()
        r.feed_progress("STEP\tChecking\nISSUE\tbroken\nSTEP\tTidying up\nRESULT\t0\n")
        self.assertEqual((r.step, r.issues, r.result, r.outcome()), ("Tidying up", ["broken"], 0, up.DONE))

    def test_pacman_counter_gives_the_fraction(self):
        r = up.Run()
        r.feed_log("\x1b[1m:: Running\x1b[0m\n(1/4) upgrading a\n(3/4) upgrading c\n")
        self.assertEqual(r.fraction, 0.75)

    def test_other_parentheses_are_not_progress(self):
        r = up.Run()
        r.feed_log("see (1/2) of the text\nresolving (2/9)\n")
        self.assertIsNone(r.fraction)

    def test_outcomes(self):
        for result, exit_code, want in ((None, 0, up.DONE), (3, 1, up.NEEDS_YOU), (1, 0, up.FAILED), (None, 9, up.FAILED), (None, None, up.FAILED)):
            r = up.Run()
            r.result = result
            self.assertEqual(r.outcome(exit_code), want, (result, exit_code))

    def test_command_uses_pkexec_only_for_a_user(self):
        self.assertEqual(up.command("/p", uid=0)[0], "env")
        cmd = up.command("/p", uid=1000)
        self.assertEqual(cmd[0], "pkexec")
        self.assertIn("SUNSHINE_PROGRESS_FILE=/p", cmd)
        self.assertIn("SUNSHINE_GUIDED=1", cmd)


class Window(unittest.TestCase):
    def run_window(self, fake):
        with tempfile.TemporaryDirectory() as d:
            runner = pathlib.Path(d) / "run"
            runner.write_text(fake)
            runner.chmod(0o755)
            code = f"""import runpy, sys
sys.path.insert(0, {str(LIB)!r})
import update_progress as up
up.RUN = {str(runner)!r}
up.command = lambda f, uid=None: [{str(runner)!r}]
g = runpy.run_path({str(BIN / 'sunshine-update-gui')!r}, run_name='gui')
g['detached'] = lambda cmd: None
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QEventLoop, QTimer
app = QApplication([])
import os
w = g['Window'](autostart=False)
w.proc.start({str(runner)!r}, [])
w.proc.closeWriteChannel()
loop = QEventLoop(); w.proc.finished.connect(lambda *a: QTimer.singleShot(300, loop.quit)); QTimer.singleShot(20000, loop.quit); loop.exec()
print(w.run.outcome(w.proc.exitCode()), '|', w.verdict.text().replace(chr(10), ' / '), '|', w.step.text(), '|', w.report.isHidden())
"""
            return subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60,
                                  env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "HOME": d, "LC_ALL": "C", "LANG": "C"})

    def test_a_successful_run(self):
        fake = '#!/bin/sh\nprintf "STEP\\tChecking\\nRESULT\\t0\\n" >> "$SUNSHINE_PROGRESS_FILE"; echo "(1/1) upgrading x"; exit 0\n'
        r = self.run_window(fake.replace('"$SUNSHINE_PROGRESS_FILE"', '"$PF"').replace("#!/bin/sh\n", "#!/bin/sh\nPF=/dev/null\n"))
        self.assertIn("done |", r.stdout, r.stderr)
        self.assertIn("up to date", r.stdout)

    def test_a_failed_run_shows_the_issue_and_the_report_button(self):
        r = self.run_window("#!/bin/sh\necho oops; exit 1\n")
        self.assertIn("failed |", r.stdout, r.stderr)
        self.assertIn("did not finish", r.stdout)
        self.assertTrue(r.stdout.strip().endswith("| False"), r.stdout)

    def test_a_failure_without_an_issue_line_does_not_say_the_same_sentence_twice(self):
        # break-7: the helper could not even start (no polkit agent): the verdict read "The update did not finish." two times
        r = self.run_window("#!/bin/sh\nexit 1\n")
        self.assertEqual(r.stdout.count("did not finish"), 1, r.stdout)


class Notify(unittest.TestCase):
    NOTIFIER = REPO / "profile/airootfs/usr/local/bin/sunshine-update-notifier"

    def dry(self, state):
        with tempfile.TemporaryDirectory() as d:
            bindir = pathlib.Path(d) / "bin"
            bindir.mkdir()
            for name, code in (("checkupdates", "printf 'a 1 2\\nb 1 2\\n'"), ("sunshine-update-check", "exit 0"), ("notify-send", "exit 0"),
                              ("pacman", "exit 1")):
                (bindir / name).write_text("#!/bin/sh\n" + code + "\n")
                (bindir / name).chmod(0o755)
            cache = pathlib.Path(d) / "cache/sunshine"
            cache.mkdir(parents=True)
            (cache / "update-state.json").write_text(state)
            env = {"PATH": f"{bindir}:/usr/bin:/bin", "HOME": d, "SUNSHINE_LIB": str(REPO / "overlay/system/usr/local/lib/sunshine"), "SUNSHINE_I18N": str(REPO / "overlay/system/usr/share/sunshine/i18n"), "XDG_CACHE_HOME": d + "/cache",
                   "SUNSHINE_ROOT": d, "LC_ALL": "C", "LANG": "C"}
            return subprocess.run(["bash", str(self.NOTIFIER), "--dry-run"], capture_output=True, text=True, env=env, timeout=30)

    def test_waiting_packages_are_announced(self):
        r = self.dry('{"packages": 2, "sunshine": 0, "distro": false}')
        self.assertIn("Updates are waiting", r.stdout, r.stderr)
        self.assertIn("2 package updates", r.stdout)

    def test_a_new_release_is_announced(self):
        self.assertIn("new Sunshine OS release", self.dry('{"packages": 0, "distro": true}').stdout)

    def test_the_actions_open_the_window_and_the_news(self):
        text = self.NOTIFIER.read_text()
        self.assertIn("exec sunshine-update-gui", text)
        self.assertIn("exec sunshine-welcome --news", text)


if __name__ == "__main__":
    unittest.main()
