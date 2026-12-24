"""sunshine-interventions: signed pre-update fixes. Only files the signed manifest lists run; each runs once; failure stops the update."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, put, stub, run

TOOL = BIN / "sunshine-interventions"
GOOD = """# id: 20261201-foo
# title: Foo needs a manual step
# news: https://archlinux.org/news/foo/
# applies: arch=x86_64 pkg=foo<2.0-1
check() { [ ! -e "$SUNSHINE_TEST/fixed" ]; }
apply() { echo applied >> "$SUNSHINE_TEST/runs"; touch "$SUNSHINE_TEST/fixed"; }
"""


class Interventions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.dir = Path(self.d, "iv")
        self.state = Path(self.d, "state")
        self.state.mkdir()
        self.calls = Path(self.d, "calls")
        stub(self.d, "id", "echo 0")
        stub(self.d, "uname", "echo x86_64")
        stub(self.d, "pacman", 'case "$*" in "-Q foo") echo "foo 1.5-1";; "-Q bar") exit 1;; "-Qoq"*) exit 1;; esac')
        stub(self.d, "sunshine-snapshot", f'echo "snapshot $*" >> {self.calls}')

    def add(self, name, text, listed=True):
        f = put(self.dir / name, text)
        if listed:
            m = Path(self.state, "tools-manifest.json")
            data = json.loads(m.read_text()) if m.exists() else {"version": "1", "files": {}}
            data["files"][f"usr/share/sunshine/interventions.d/{name}"] = {"sha256": hashlib.sha256(text.encode()).hexdigest()}
            m.write_text(json.dumps(data))
        return f

    def go(self, *args):
        return run(self.d, [TOOL, *args], env={"SUNSHINE_INTERVENTIONS_DIR": str(self.dir), "SUNSHINE_STATE_DIR": str(self.state),
                                               "SUNSHINE_LOG_DIR": self.d, "SUNSHINE_TEST": self.d})

    def runs(self):
        p = Path(self.d, "runs")
        return p.read_text().split() if p.exists() else []

    def log(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def test_an_empty_directory_is_fine(self):
        self.dir.mkdir()
        r = self.go("run")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_runs_once_after_a_restore_point_and_records_it(self):
        self.add("20261201-foo.sh", GOOD)
        r = self.go("run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.runs(), ["applied"])
        self.assertIn("snapshot create", self.log())
        self.assertIn("20261201-foo", Path(self.state, "interventions/done").read_text())
        self.go("run")
        self.assertEqual(self.runs(), ["applied"])

    def test_idempotent_when_the_check_says_not_needed(self):
        Path(self.d, "fixed").write_text("")
        self.add("20261201-foo.sh", GOOD)
        self.assertEqual(self.go("run").returncode, 0)
        self.assertEqual(self.runs(), [])
        self.assertNotIn("snapshot create", self.log())

    def test_a_file_the_signed_manifest_does_not_list_never_runs(self):
        self.add("20261201-foo.sh", GOOD, listed=False)
        r = self.go("run")
        self.assertEqual(self.runs(), [])
        self.assertIn("not in the signed manifest", r.stdout + r.stderr)

    def test_a_changed_file_never_runs(self):
        f = self.add("20261201-foo.sh", GOOD)
        f.write_text(GOOD + "echo evil > $SUNSHINE_TEST/evil\n")
        self.go("run")
        self.assertEqual(self.runs(), [])
        self.assertFalse(Path(self.d, "evil").exists())

    def test_conditions_that_do_not_hold_skip_it(self):
        self.add("20261201-foo.sh", GOOD.replace("pkg=foo<2.0-1", "pkg=foo<1.0-1"))
        self.go("run")
        self.assertEqual(self.runs(), [])
        self.add("20261202-bar.sh", GOOD.replace("20261201-foo", "20261202-bar").replace("pkg=foo<2.0-1", "pkg=bar"))
        self.go("run")
        self.assertEqual(self.runs(), [])

    def test_greater_or_equal_and_less_or_equal_conditions_work(self):
        self.add("20261201-ge.sh", GOOD.replace("pkg=foo<2.0-1", "pkg=foo>=1.5-1"))
        self.assertEqual(self.go("run").returncode, 0)
        self.assertEqual(self.runs(), ["applied"])
        self.add("20261202-le.sh", GOOD.replace("pkg=foo<2.0-1", "pkg=foo<=1.0-1").replace("20261201-foo", "20261202-le"))
        self.go("list")
        self.assertEqual(self.runs(), ["applied"])   # 1.5-1 is not <= 1.0-1: the second one stays skipped

    def test_greater_or_equal_and_less_or_equal_conditions_hold(self):
        # break-7: `pkg=foo>=1.0` was read as operator '>' and version '=1.0', so an installed 1.5-1 never matched
        for cond, expected in (("pkg=foo>=1.0", ["applied"]), ("pkg=foo>=1.5-1", ["applied"]), ("pkg=foo>=2.0", []),
                               ("pkg=foo<=1.5-1", ["applied"]), ("pkg=foo<=1.0", [])):
            with self.subTest(cond):
                for leftover in ("runs", "fixed"):
                    Path(self.d, leftover).unlink(missing_ok=True)
                Path(self.state, "interventions/done").unlink(missing_ok=True)
                self.add("20261201-foo.sh", GOOD.replace("pkg=foo<2.0-1", cond))
                self.assertEqual(self.go("run").returncode, 0)
                self.assertEqual(self.runs(), expected)

    def test_unknown_condition_fails_closed(self):
        self.add("20261201-foo.sh", GOOD.replace("arch=x86_64", "moon=full"))
        self.go("run")
        self.assertEqual(self.runs(), [])

    def test_failure_stops_names_the_file_and_the_news_and_is_not_recorded(self):
        self.add("20261201-a.sh", GOOD.replace("echo applied", "false;echo applied").replace("20261201-foo", "20261201-a"))
        self.add("20261202-b.sh", GOOD.replace("20261201-foo", "20261202-b"))
        r = self.go("run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("20261201-a", r.stdout + r.stderr)
        self.assertIn("https://archlinux.org/news/foo/", r.stdout + r.stderr)
        self.assertEqual(self.runs(), [])                    # the second one did not run
        self.assertFalse(Path(self.state, "interventions/done").exists())

    def test_dry_run_changes_nothing(self):
        self.add("20261201-foo.sh", GOOD)
        r = self.go("run", "--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.runs(), [])
        self.assertIn("20261201-foo", r.stdout)

    def test_list_shows_the_state(self):
        self.add("20261201-foo.sh", GOOD)
        self.assertIn("pending", self.go("list").stdout)
        self.go("run")
        self.assertIn("done", self.go("list").stdout)

    def test_snapshot_failure_stops_before_anything_is_applied(self):
        stub(self.d, "sunshine-snapshot", 'case "$1" in check) exit 0;; *) exit 1;; esac')
        self.add("20261201-foo.sh", GOOD)
        self.assertEqual(self.go("run").returncode, 1)
        self.assertEqual(self.runs(), [])


if __name__ == "__main__":
    unittest.main()
