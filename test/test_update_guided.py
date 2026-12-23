"""sunshine-update-run in guided mode: no question, STEP/ISSUE/RESULT lines for the update window, a blocker stops the run and says so."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "overlay/system/usr/local/bin/sunshine-update-run"
TEXT = SCRIPT.read_text()
BLOCK = TEXT[TEXT.index("GUIDED=${SUNSHINE_GUIDED"):TEXT.index("# --- end of guided mode")]
FINISH = [l for l in TEXT.splitlines() if l.startswith("finish() {")][0]


def run(body, progress=True, guided="1"):
    with tempfile.TemporaryDirectory() as d:
        pf = os.path.join(d, "progress")
        open(pf, "w").close()
        env = {"PATH": "/usr/bin:/bin", "SUNSHINE_GUIDED": guided}
        if progress:
            env["SUNSHINE_PROGRESS_FILE"] = pf
        script = ('sec() { printf "SEC %s\\n" "$*"; }; say() { sec "$@"; }; bad() { echo "BAD $*"; }; loc() { printf "%s" "$*"; }\n'
                  + FINISH + "\n" + BLOCK + body)
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=30)
        return r, open(pf).read().splitlines()


class Progress(unittest.TestCase):
    def test_steps_issues_and_the_result_are_written(self):
        r, lines = run('say "Checking for updates"\nbad "Nothing could be fetched"\nfinish 1\n')
        self.assertEqual(lines, ["STEP\tChecking for updates", "ISSUE\tNothing could be fetched", "RESULT\t1"])
        self.assertIn("SEC Checking for updates", r.stdout)      # the terminal output is unchanged
        self.assertIn("BAD Nothing could be fetched", r.stdout)

    def test_a_clean_run_reports_zero(self):
        _, lines = run('say "Tidying up"\nfinish 0\n')
        self.assertEqual(lines[-1], "RESULT\t0")

    def test_finish_does_not_wait_for_enter_in_guided_mode(self):
        r, _ = run("finish 0\n")
        self.assertEqual(r.returncode, 0)                        # stdin is closed: a read would not return 0 ... and would print the prompt
        self.assertNotIn("Press Enter", r.stdout + r.stderr)

    def test_without_a_progress_file_nothing_is_written_and_say_is_untouched(self):
        r, lines = run('say "x"\nfinish 0\n', progress=False)
        self.assertEqual(lines, [])
        self.assertIn("SEC x", r.stdout)

    def test_a_symlinked_progress_file_is_not_followed(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "target"); open(target, "w").close()
            link = os.path.join(d, "link"); os.symlink(target, link)
            script = ('sec() { :; }; say() { sec "$@"; }; bad() { :; }; loc() { printf "%s" "$*"; }\n' + FINISH + "\n" + BLOCK + 'say "x"\nfinish 0\n')
            subprocess.run(["bash", "-c", script], env={"PATH": "/usr/bin:/bin", "SUNSHINE_PROGRESS_FILE": link}, stdin=subprocess.DEVNULL, timeout=30)
            self.assertEqual(open(target).read(), "")


class Prompts(unittest.TestCase):
    def test_every_question_is_skipped_in_guided_mode(self):
        for needle in ('[ -z "$GUIDED" ] || [ -n "${SUN_INHIBITED:-}" ] || { bad "Nothing was updated: this is the live session."',
                       '[ -z "$GUIDED" ] || { bad "Nothing was updated: read the Arch Linux news above first'):
            self.assertIn(needle, TEXT)

    def test_the_live_session_stop_is_not_reported_as_success(self):
        # break-7: it ended with `finish 0`, so the update window said "The system is up to date." although nothing was updated
        self.assertIn('this is the live session."; finish 3; }', TEXT)
        self.assertNotIn('this is the live session."; finish 0; }', TEXT)

    def test_the_news_stop_has_its_own_exit_code(self):
        self.assertIn("finish 3; }", TEXT)


if __name__ == "__main__":
    unittest.main()
