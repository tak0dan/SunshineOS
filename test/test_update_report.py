"""When an update fails, the support report is offered; saying nothing never runs it."""
import os, pathlib, pty, re, subprocess, tempfile, unittest

SCRIPT = (pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-update-run").read_text()
OFFER = re.search(r"^offer_report\(\) \{.*?^\}", SCRIPT, re.M | re.S).group(0)


def run(answer, user="jane", terminal=True):
    with tempfile.TemporaryDirectory() as d:
        calls = pathlib.Path(d, "calls")
        for name, body in (("sunshine-support", "exit 0"), ("sudo", f'echo "$*" >> {calls}')):
            stub = pathlib.Path(d, name)
            stub.write_text(f"#!/bin/sh\n{body}\n")
            stub.chmod(0o755)
        script = f'loc() {{ printf %s "$*"; }}; bad() {{ echo "$*"; }}; REAL_USER={user}\n{OFFER}\noffer_report; echo END'
        master, slave = pty.openpty()
        try:
            if terminal:
                os.write(master, (answer + "\n").encode())
            out = subprocess.run(["bash", "-c", script], stdin=slave if terminal else subprocess.DEVNULL, capture_output=True,
                                 text=True, timeout=30, env={**os.environ, "PATH": f"{d}:{os.environ['PATH']}"}).stdout
        finally:
            os.close(master)
            os.close(slave)
        return out, calls.read_text() if calls.exists() else ""


class Offer(unittest.TestCase):
    def test_yes_runs_the_report_as_the_user(self):
        out, calls = run("y")
        self.assertEqual(calls, "-u jane -H sunshine-support\n")
        self.assertIn("END", out)

    def test_no_enter_no_terminal_or_no_user_runs_nothing(self):
        for out, calls in (run("n"), run(""), run("y", terminal=False), run("y", user="")):
            self.assertEqual(calls, "")
            self.assertIn("sunshine-support", out)
            self.assertIn("END", out)

    def test_every_failed_transaction_offers_it(self):
        self.assertRegex(SCRIPT, r'you can run the update again\."; offer_report; finish 1')
        self.assertRegex(SCRIPT, r'then run the update again\.[^\n]*\n\s*offer_report; finish 1')   # the failed-sync message now ends a multi-line block
        # a failed migration does not stop the later steps; the run still ends with an error
        self.assertIn('the update continues."; offer_report; migrate_failed=1', SCRIPT)
        self.assertIn('run_rc=${migrate_failed:-0}', SCRIPT)   # the run's exit status now goes through run_rc


if __name__ == "__main__":
    unittest.main()
