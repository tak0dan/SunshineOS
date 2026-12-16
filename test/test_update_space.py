"""sunshine-update-space: the disk check before an update is sized to the transaction (stub pacman, df, btrfs, findmnt)."""
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, run, stub

GIB = 1024 ** 3
MIB = 1024 ** 2


class Space(unittest.TestCase):
    def check(self, free, plan="core/a %d" % GIB, info="Installed Size  : 2048.00 MiB", fs="ext4", args=(), old=""):
        with tempfile.TemporaryDirectory() as d:
            stub(d, "findmnt", f"echo {fs}")
            stub(d, "df", f"echo Avail; echo {free if fs == 'ext4' else 100 * GIB}")
            stub(d, "btrfs", f"printf '    Free (estimated):\\t\\t{free}\\t(min: 1)\\n'")
            stub(d, "pacman", f'echo "$@" >> {d}/calls\ncase "$1" in -Sup) printf "%s\\n" "{plan}";; -Si) echo "{info}";; -Qi) echo "{old}";; esac')
            r = run(d, [BIN / "sunshine-update-space", *args])
            calls = Path(d, "calls")
            r.calls = calls.read_text() if calls.exists() else ""
            return r

    def test_three_gib_needed_and_three_and_a_half_free_is_refused(self):
        r = self.check(int(3.5 * GIB))
        self.assertEqual(r.returncode, 2)
        self.assertIn("3.5 GiB", r.stdout)
        self.assertIn("4.0 GiB", r.stdout)
        self.assertIn("sunshine-cleanup", r.stdout)

    def test_three_gib_needed_and_six_free_proceeds(self):
        self.assertEqual(self.check(6 * GIB).returncode, 0)

    def test_buffer_is_ten_percent_of_a_large_update(self):
        args = dict(plan="core/a %d" % (10 * GIB), info="Installed Size  : 10.00 GiB")
        self.assertEqual(self.check(int(21.5 * GIB), **args).returncode, 2)
        self.assertEqual(self.check(int(22.5 * GIB), **args).returncode, 0)

    def test_btrfs_uses_the_estimated_free_space(self):
        self.assertEqual(self.check(int(3.5 * GIB), fs="btrfs").returncode, 2)
        self.assertEqual(self.check(6 * GIB, fs="btrfs").returncode, 0)

    def test_unreadable_sizes_leave_only_the_floor(self):
        for bad in (dict(plan="garbage"), dict(info="garbage")):
            self.assertEqual(self.check(1600 * MIB, **bad).returncode, 0, bad)
            self.assertEqual(self.check(1400 * MIB, **bad).returncode, 2, bad)

    def test_unreadable_free_space_never_blocks(self):
        self.assertEqual(self.check("nonsense").returncode, 0)

    def test_replaced_files_are_not_counted_twice(self):
        old = "Installed Size  : 2048.00 MiB"      # same size before and after: only the download and the margin
        self.assertEqual(self.check(int(2.5 * GIB), old=old).returncode, 0)
        self.assertEqual(self.check(int(1.9 * GIB), old=old).returncode, 2)

    def test_a_shrinking_package_does_not_reduce_the_download(self):
        r = self.check(int(3.5 * GIB), plan="core/a %d" % (3 * GIB), old="Installed Size  : 9.00 GiB")
        self.assertEqual(r.returncode, 2)

    def test_nothing_to_update_needs_no_space(self):
        for plan in ("", " there is nothing to do", ":: Starting full system upgrade..."):
            self.assertEqual(self.check(100 * MIB, plan=plan).returncode, 0, plan)

    def test_ignored_packages_are_passed_to_the_plan(self):
        r = self.check(6 * GIB, args=["--ignore", "foo"])
        self.assertIn("--ignore foo", r.calls)


if __name__ == "__main__":
    unittest.main()
