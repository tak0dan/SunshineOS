# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""The confirmation card of every repair rung: six parts (problem, commands, risks, fallback, how to examine, how to roll back), asked y/N before anything is
applied, logged under --yes, and nothing applied without a terminal or --yes."""
import builtins
import io
import os
import sys
import unittest
from unittest import mock

from helpers import Fake, engine
from sunshine_health import cards, cli, core, fixes
from sunshine_health.core import Result, Step


def issue_for(ch):
    return Result("issue", "something is wrong here", severity="medium", auto=True)


class Cards(unittest.TestCase):
    def test_every_rung_of_every_fix_has_all_six_parts(self):
        checks = engine.load_checks()
        seen = 0
        for ch in checks:
            r = issue_for(ch)
            rungs = fixes.ladder(ch, r)
            for s in fixes.automatic(rungs):
                seen += 1
                m = cards.meta(ch.id, s.id)
                self.assertIsNotNone(m, f"{ch.id}: no card entry in cards.CARDS")
                card = cards.build(ch, r, s, [Step(["true"], "a step")], rungs)
                self.assertEqual(set(card), set(cards.PARTS))
                for part in cards.PARTS:
                    self.assertTrue(card[part].strip(), f"{ch.id}/{s.id}: part '{part}' is empty")
                text = cards.render(card)
                for part in cards.PARTS:
                    self.assertIn(cards.LABELS[part], text, f"{ch.id}/{s.id}: '{part}' is not shown")
                self.assertIn("true   # a step", text)
        self.assertGreater(seen, 60)

    def test_rollback_is_honest_when_it_cannot_be_undone(self):
        self.assertIn("Cannot be undone", cards.meta("journal-size")["rollback"])
        self.assertIn("cannot be undone", cards.meta("fs-offline-check")["rollback"])

    def test_no_card_for_a_check_without_a_repair(self):
        self.assertTrue(set(cards.CARDS) <= {c.id for c in engine.load_checks()} | {k for k in cards.CARDS if "/" in k})


class Gate(unittest.TestCase):
    def setup(self, f):
        f.tool("pacman")
        f.put("/var/lib/pacman/db.lck")
        f.tool("pgrep", "exit 1")
        f.tool("rm", f'echo "$@" >> "{f.bin}/rm.calls"; rm_ok=1; exit 0')

    def go(self, f, opts, ask=None):
        c = f.ctx()
        rep = engine.run(c, engine.select(only=["pacman-lock"]))
        lines = []
        out = engine.apply_fixes(c, rep, opts, lines.append, ask)
        return out, "\n".join(lines), (f.root / "var/log/sunshine-health.log").read_text() if (f.root / "var/log/sunshine-health.log").exists() else ""

    def test_interactive_yes_shows_the_card_asks_and_applies(self):
        with Fake() as f:
            self.setup(f)
            asked = []
            out, shown, log = self.go(f, {}, lambda q: asked.append(q) or ("d" if len(asked) == 1 else "y"))
            self.assertGreaterEqual(len(asked), 1)      # the stub removes nothing, so the second rung is asked too
            self.assertIn("[y/N]", asked[0])
            for part in cards.PARTS:
                self.assertIn(cards.LABELS[part], shown)
            self.assertIn("rm -f /var/lib/pacman/db.lck", shown)
            self.assertTrue((f.bin / "rm.calls").exists())

    def test_interactive_no_applies_nothing(self):
        with Fake() as f:
            self.setup(f)
            for answer in ("n", "", "maybe"):
                out, shown, log = self.go(f, {}, lambda q: answer)
                self.assertEqual(out[0]["result"], "skipped")
                self.assertIn("declined", out[0]["why"])
            self.assertFalse((f.bin / "rm.calls").exists())

    def test_no_terminal_and_no_yes_applies_nothing(self):
        with Fake() as f:
            self.setup(f)
            out, shown, log = self.go(f, {}, None)
            self.assertEqual(out[0]["result"], "skipped")
            self.assertIn("no terminal to ask on", out[0]["why"])
            self.assertFalse((f.bin / "rm.calls").exists())

    def test_yes_applies_and_writes_the_whole_card_to_the_log(self):
        with Fake() as f:
            self.setup(f)
            out, shown, log = self.go(f, {"yes": True}, None)
            self.assertTrue((f.bin / "rm.calls").exists())
            for part in cards.PARTS:
                self.assertIn(cards.LABELS[part], log, part)
            self.assertIn("--yes", log)
            self.assertIn("rm -f /var/lib/pacman/db.lck", log)

    def test_reboot_still_needs_its_typed_word_after_the_card(self):
        with Fake() as f:
            f.put("/proc/stat", "cpu 1\nbtime 1700000000\n")
            f.put("/var/log/pacman.log", "[2023-11-15T00:00:00+0000] [ALPM] upgraded systemd (1 -> 2)\n")
            f.tool("pacman")
            f.tool("systemctl", f'echo "$@" >> "{f.bin}/sc.calls"')
            c = f.ctx()
            rep = engine.run(c, engine.select(only=["reboot-pending"]))
            out = engine.apply_fixes(c, rep, {}, lambda *_: None, lambda q: "y", None)
            self.assertFalse((f.bin / "sc.calls").exists())


class Tty(io.StringIO):
    def isatty(self):
        return True


class Cli(unittest.TestCase):
    """the no-flags and --fix runs through cli.main with a simulated terminal"""
    def env(self, f):
        return mock.patch.dict(os.environ, {"SUNSHINE_HEALTH_ROOT": str(f.root), "SUNSHINE_HEALTH_PATH": str(f.bin)})

    def run_main(self, f, argv, answers, tty=True):
        answers = list(answers)
        out = Tty() if tty else io.StringIO()
        stdin = Tty() if tty else io.StringIO()
        with self.env(f), mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stdin", stdin), \
                mock.patch.object(builtins, "input", lambda p="": (out.write(p), answers.pop(0))[1]):
            rc = cli.main(argv)
        return rc, out.getvalue()

    def lock_setup(self, f):
        f.tool("pacman")
        f.put("/var/lib/pacman/db.lck")
        f.tool("pgrep", "exit 1")
        f.tool("rm", f'echo "$@" >> "{f.bin}/rm.calls"; exit 0')

    def test_plain_run_in_a_terminal_offers_the_repairs_and_prompts_each(self):
        with Fake() as f:
            self.lock_setup(f)
            rc, out = self.run_main(f, ["--only", "pacman-lock"], ["y", "d", "y", "n", "s"])
            self.assertIn("Go through the repairs now?", out)
            self.assertIn("Apply this fix (pacman-lock: primary)? [y/N]", out)
            self.assertIn(cards.LABELS["rollback"], out)
            self.assertTrue((f.bin / "rm.calls").exists())

    def test_plain_run_in_a_terminal_declined_changes_nothing(self):
        with Fake() as f:
            self.lock_setup(f)
            rc, out = self.run_main(f, ["--only", "pacman-lock"], ["n"])
            self.assertFalse((f.bin / "rm.calls").exists())
            self.assertNotIn("Apply this fix", out)

    def test_fix_in_a_terminal_prompts_and_a_no_applies_nothing(self):
        with Fake() as f:
            self.lock_setup(f)
            rc, out = self.run_main(f, ["--fix", "--only", "pacman-lock"], ["n", "s"])
            self.assertIn("Apply this fix", out)
            self.assertNotIn("skipped: needs confirmation", out)
            self.assertFalse((f.bin / "rm.calls").exists())

    def test_no_terminal_is_safe_and_says_why(self):
        with Fake() as f:
            self.lock_setup(f)
            for argv in (["--only", "pacman-lock"], ["--fix", "--only", "pacman-lock"], ["--fix", "--non-interactive", "--only", "pacman-lock"]):
                rc, out = self.run_main(f, argv, [], tty=False)
                self.assertFalse((f.bin / "rm.calls").exists(), argv)
            self.assertIn("no terminal to ask on", out)

    def test_non_interactive_flag_beats_a_terminal(self):
        with Fake() as f:
            self.lock_setup(f)
            rc, out = self.run_main(f, ["--fix", "--non-interactive", "--only", "pacman-lock"], [])
            self.assertNotIn("Apply this fix", out)
            self.assertFalse((f.bin / "rm.calls").exists())

    def test_yes_needs_no_terminal_and_logs_the_card(self):
        with Fake() as f:
            self.lock_setup(f)
            rc, out = self.run_main(f, ["--fix", "--yes", "--only", "pacman-lock"], [], tty=False)
            self.assertTrue((f.bin / "rm.calls").exists())
            self.assertIn(cards.LABELS["examine"], (f.root / "var/log/sunshine-health.log").read_text())


if __name__ == "__main__":
    unittest.main()
