"""sunshine-fix repair presets: each says what it will do, needs a yes, and reset-snapper needs its own word."""
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, put, stub, run

TOOL = BIN / "sunshine-fix"


class Presets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.calls = Path(self.d, "calls")
        for name in ("pacman", "snapper", "sunshine-snapshot", "sunshine-keyring-ensure", "sunshine-fix-pacman", "systemctl", "wpctl"):
            stub(self.d, name, f'echo "{name} $*" >> {self.calls}')
        stub(self.d, "id", "echo 0")
        stub(self.d, "pacman", f'''echo "pacman $*" >> {self.calls}
case "$*" in "-Qqn") printf 'bash\\nnano\\n';; "-Qi bash nano") printf 'Installed Size  : 1.00 MiB\\n';; esac''')
        stub(self.d, "snapper", f'echo "snapper $*" >> {self.calls}\ncase "$*" in *list*) printf "number\\n0\\n1\\n2\\n";; esac')
        Path(self.d, "var/cache/pacman/pkg").mkdir(parents=True)
        self.tty = Path(self.d, "tty")

    def go(self, *args, answer=""):
        self.tty.write_text(answer)
        return run(self.d, [TOOL, *args], env={"HOME": self.d, "SUNSHINE_FIX_TTY": str(self.tty), "SUNSHINE_ROOT": self.d,
                                               "SUNSHINE_CMDLINE": f"{self.d}/cmdline"})

    def log(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def test_without_a_yes_it_only_says_what_it_would_do(self):
        r = self.go("keyring")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sunshine-keyring-ensure", r.stdout)
        self.assertNotIn("sunshine-keyring-ensure --force", self.log())

    def test_no_terminal_is_a_quiet_no(self):
        # break-7: without /dev/tty the shell itself printed "/dev/tty: No such device or address" above "Nothing was changed."
        self.tmp_missing = str(Path(self.d, "no-such-tty"))
        r = run(self.d, [TOOL, "keyring"], env={"HOME": self.d, "SUNSHINE_FIX_TTY": self.tmp_missing, "SUNSHINE_ROOT": self.d}, stdin=-3)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Nothing was changed.", r.stdout)
        self.assertNotIn("No such", r.stderr + r.stdout)
        self.assertNotIn("sunshine-keyring-ensure", self.log())

    def test_keyring_with_yes(self):
        self.assertEqual(self.go("keyring", "--yes").returncode, 0)
        self.assertIn("sunshine-keyring-ensure --force", self.log())

    def test_typed_yes_counts_anything_else_does_not(self):
        self.assertNotEqual(self.go("keyring", answer="y\n").returncode, 0)
        self.assertEqual(self.log(), "")
        self.assertEqual(self.go("keyring", answer="yes\n").returncode, 0)

    def test_reset_audio_reinstalls_what_is_installed_and_moves_state_aside(self):
        put(f"{self.d}/.local/state/wireplumber/default-nodes", "x")
        stub(self.d, "pacman", f'''echo "pacman $*" >> {self.calls}
case "$1 $2" in "-Qq pipewire"|"-Qq wireplumber") exit 0;; "-Qq "*) exit 1;; esac''')
        self.assertEqual(self.go("reset-audio", "--yes").returncode, 0)
        log = self.log()
        self.assertIn("pacman -S --noconfirm pipewire wireplumber", log)
        self.assertNotIn("noconfirm pipewire pipewire-alsa", log)
        self.assertFalse(Path(self.d, ".local/state/wireplumber").exists())
        self.assertTrue(list(Path(self.d, ".local/state").glob("wireplumber.sunshine-old.*")))
        self.assertIn("systemctl --user restart", log)

    def test_reinstall_native_takes_a_restore_point_first_and_lists_the_native_packages(self):
        self.assertEqual(self.go("reinstall-native", "--yes").returncode, 0)
        lines = self.log().splitlines()
        snap = next(i for i, l in enumerate(lines) if l.startswith("sunshine-snapshot create"))
        inst = next(i for i, l in enumerate(lines) if "pacman -S --noconfirm" in l and "bash" in l)
        self.assertLess(snap, inst)

    def test_reinstall_native_stops_when_the_restore_point_fails(self):
        stub(self.d, "sunshine-snapshot", 'case "$1" in check) exit 0;; *) exit 1;; esac')
        r = self.go("reinstall-native", "--yes")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("pacman -S --noconfirm", self.log())

    def test_reset_snapper_needs_its_own_flag_or_word(self):
        self.assertNotEqual(self.go("reset-snapper", "--yes").returncode, 0)
        self.assertNotIn("delete", self.log())
        self.assertNotEqual(self.go("reset-snapper", answer="yes\n").returncode, 0)
        self.assertNotIn("delete", self.log())

    def test_reset_snapper_lists_then_deletes_and_sets_up_again(self):
        r = self.go("reset-snapper", answer="reset-snapper\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2", r.stdout)       # how many restore points go
        log = self.log()
        self.assertIn("snapper -c root delete", log)
        self.assertIn("snapper -c root delete-config", log)
        self.assertLess(log.index("delete-config"), log.index("sunshine-snapshot setup"))

    def test_reset_snapper_stops_when_the_restore_points_could_not_be_deleted(self):
        stub(self.d, "snapper", f'echo "snapper $*" >> {self.calls}\ncase "$*" in *list*) printf "number\\n0\\n1\\n2\\n";; *"delete --sync"*) exit 1;; esac')
        r = self.go("reset-snapper", answer="reset-snapper\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("delete-config", self.log())

    def test_reinstall_native_takes_every_native_package_not_only_the_explicit_ones(self):
        self.go("reinstall-native", "--yes")
        self.assertIn("pacman -Qqn", self.log())
        self.assertNotIn("-Qqen", self.log())

    def test_keyring_says_the_databases_are_newer_than_the_system_now(self):
        r = self.go("keyring", "--yes")
        self.assertIn("sunshine-update", r.stdout)

    def test_reset_snapper_refuses_while_booted_from_a_restore_point(self):
        Path(self.d, "cmdline").write_text("root=x rootflags=subvol=@/.snapshots/5/snapshot ro")
        self.assertNotEqual(self.go("reset-snapper", answer="reset-snapper\n").returncode, 0)
        self.assertNotIn("delete", self.log())

    def test_fullfix_runs_the_steps_in_order(self):
        self.assertEqual(self.go("fullfix", "--yes").returncode, 0)
        log = self.log()
        order = [log.index(x) for x in ("sunshine-fix-pacman", "sunshine-keyring-ensure --force", "pacman -Syy", "sunshine-snapshot create")]
        self.assertEqual(order, sorted(order))


if __name__ == "__main__":
    unittest.main()
