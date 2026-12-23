"""sunshine-conflicts: known pacman conflicts are answered from a signed table, unknown ones stop the update; no expect."""
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, put, stub, run

TOOL = BIN / "sunshine-conflicts"
CONFLICT = "error: failed to prepare transaction (conflicting dependencies)\n:: {a} and {b} are in conflict\n"


class Conflicts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.table = put(Path(self.d, "table.tsv"), "# old\tnew\tsince\nold-pkg\tnew-pkg\t2026-12-01\n")
        self.calls = Path(self.d, "calls")

    def pacman(self, out, rc=1, installed=("old-pkg",)):
        inst = "|".join(installed) or "none"
        stub(self.d, "pacman", f'''echo "pacman $*" >> {self.calls}
case "$1" in -Q) case "$2" in {inst}) echo "$2 1-1"; exit 0;; *) exit 1;; esac;; esac
cat <<'EOF'
{out}EOF
exit {rc}''')

    def go(self, *args):
        return run(self.d, [TOOL, *args], env={"SUNSHINE_REPLACES_TABLE": str(self.table)})

    def test_no_conflict_is_quiet_success(self):
        self.pacman("", rc=0)
        r = self.go()
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_known_pair_in_either_order_is_answered(self):
        for a, b in (("new-pkg", "old-pkg"), ("old-pkg", "new-pkg")):
            self.pacman(CONFLICT.format(a=a, b=b))
            r = self.go()
            self.assertEqual((r.returncode, r.stdout.strip()), (10, "--ask 4"), r.stderr)

    def test_last_table_row_without_a_trailing_newline_still_counts(self):
        # break-7: `read` returns false on a last line with no newline, so the final row of the table was silently dropped
        self.table.write_text("# old\tnew\tsince\nold-pkg\tnew-pkg\t2026-12-01")
        self.pacman(CONFLICT.format(a="old-pkg", b="new-pkg"))
        r = self.go()
        self.assertEqual((r.returncode, r.stdout.strip()), (10, "--ask 4"), r.stderr)

    def test_unknown_pair_stops_and_names_the_pair(self):
        self.pacman(CONFLICT.format(a="x", b="y"))
        r = self.go()
        self.assertEqual(r.returncode, 11)
        self.assertIn("x and y", r.stdout + r.stderr)

    def test_one_unknown_among_known_is_unknown(self):
        self.pacman(CONFLICT.format(a="new-pkg", b="old-pkg") + ":: x and y are in conflict\n")
        self.assertEqual(self.go().returncode, 11)

    def test_known_pair_but_the_old_one_is_not_installed_is_unknown(self):
        self.pacman(CONFLICT.format(a="new-pkg", b="old-pkg"), installed=())
        self.assertEqual(self.go().returncode, 11)

    def test_other_failures_pass_through_as_no_opinion(self):
        self.pacman("error: failed to synchronize all databases\n")
        self.assertEqual(self.go().returncode, 0)

    def test_arguments_reach_pacman_and_it_never_asks(self):
        self.pacman("", rc=0)
        self.go("--ignore", "foo")
        call = self.calls.read_text()
        self.assertIn("-Su --print --noconfirm --ignore foo", call)

    def test_missing_table_means_every_conflict_is_unknown(self):
        self.table.unlink()
        self.pacman(CONFLICT.format(a="new-pkg", b="old-pkg"))
        self.assertEqual(self.go().returncode, 11)


if __name__ == "__main__":
    unittest.main()
