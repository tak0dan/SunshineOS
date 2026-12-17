#!/usr/bin/env python3
"""B8 of research/240: `sunshine-update --help` ran the bootstrap and printed a JSONDecodeError traceback before the usage text."""
import os
import pathlib
import subprocess
import tempfile
import unittest

WRAPPER = pathlib.Path(__file__).resolve().parent.parent / "pkgs/sunshine-update/sunshine-update"


class Help(unittest.TestCase):
    def run_wrapper(self, *args):
        with tempfile.TemporaryDirectory() as d:
            t = pathlib.Path(d)
            (t / "src").mkdir()
            (t / "src/engine.py").write_text(
                "import sys\nif '--help' in sys.argv or '-h' in sys.argv:\n    print('usage: engine [--plan|--apply]'); sys.exit(0)\n"
                "print('this is not json'); sys.exit(0)\n")
            (t / "hooks").mkdir()
            (t / "hooks/10-fail").write_text("#!/bin/sh\necho HOOK RAN >&2; exit 1\n")
            (t / "hooks/10-fail").chmod(0o755)
            env = {"PATH": "/usr/bin:/bin", "SUNSHINE_ENGINE_DIR": d, "SUNSHINE_PRE_UPDATE_DIR": str(t / "hooks"),
                   "SUNSHINE_UPDATE_RUN": str(t / "none")}
            return subprocess.run(["bash", str(WRAPPER), *args], env=env, capture_output=True, text=True, timeout=30)

    def test_help_starts_with_the_plain_update(self):
        r = self.run_wrapper("--help")
        self.assertIn("sunshine-update --window", r.stdout)
        self.assertIn("the full update", r.stdout)

    def test_help_prints_usage_only(self):
        for flag in ("--help", "-h"):
            r = self.run_wrapper(flag)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("usage", r.stdout)
            self.assertNotIn("Traceback", r.stdout + r.stderr)
            self.assertNotIn("HOOK RAN", r.stderr)         # nothing that can change the system runs for --help


if __name__ == "__main__":
    unittest.main()


class Yes(unittest.TestCase):
    """research/270: `sunshine-update --yes` died with the argparse error of a sub tool (planning failed)."""
    def test_yes_is_taken_by_the_front_end_and_never_reaches_the_engine(self):
        with tempfile.TemporaryDirectory() as d:
            t = pathlib.Path(d)
            runner = t / "run"
            runner.write_text('#!/bin/sh\necho "RUNNER yes=${SUNSHINE_ASSUME_YES:-no} args=$*"\n')
            runner.chmod(0o755)
            (t / "src").mkdir()
            (t / "src/engine.py").write_text("import sys\nprint('ENGINE', sys.argv[1:])\n")
            for flag in ("--yes", "-y"):
                r = subprocess.run(["bash", str(WRAPPER), flag], capture_output=True, text=True, timeout=30,
                                   env={"PATH": "/usr/bin:/bin", "SUNSHINE_ENGINE_DIR": d, "SUNSHINE_UPDATE_RUN": str(runner)})
                self.assertIn("RUNNER yes=1", r.stdout, r.stderr)
                self.assertNotIn("ENGINE", r.stdout + r.stderr)
                self.assertNotIn("unrecognized", r.stdout + r.stderr)
