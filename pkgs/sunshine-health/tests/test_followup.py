# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""User units go to their own manager, one failed restart does not stop the rest, the question is short and safe,
and what is left after a repair run is offered again: retry, details, skip."""
import builtins
import io
import json
import os
import sys
import termios
import unittest
from unittest import mock

from helpers import Fake, engine
from sunshine_health import cards, cli, followup

USER = "0::/user.slice/user-1000.slice/user@1000.service/{}\n"


class Tty(io.StringIO):
    def isatty(self):
        return True

    def fileno(self):
        return 0


def proc(f, pid, cgroup):
    f.put(f"/proc/{pid}/maps", "7f00-7f10 r-xp 0 08:01 5 /usr/lib/libc.so.6 (deleted)\n")
    f.put(f"/proc/{pid}/cgroup", cgroup)


def services(f, fail=""):
    """cups and sshd are system units, kdeconnect belongs to the user's manager; `fail` names the one that cannot restart"""
    f.put("/etc/passwd", "root:x:0:0::/root:/bin/sh\nalice:x:1000:1000::/nowhere:/bin/sh\n")
    f.tool("pacman")
    for name in ("systemctl", "runuser"):
        f.tool(name, f'echo "{name} $*" >> "{f.bin}/calls"\ncase "$*" in *"{fail or "no-such-unit"}"*) echo "not loaded" >&2; exit 5;; esac')
    proc(f, 100, "0::/system.slice/cups.service\n")
    proc(f, 101, "0::/system.slice/sshd.service\n")
    proc(f, 102, USER.format("app.slice/dbus-:1.2-org.kde.kdeconnect@0.service"))


def repair(f, check, opts, ask=None, typed=None):
    c, lines = f.ctx(), []
    out = engine.apply_fixes(c, engine.run(c, engine.select(only=[check])), opts, lines.append, ask, typed)
    return out, "\n".join(lines)


def calls(f):
    p = f.bin / "calls"
    return p.read_text() if p.exists() else ""


class Restarts(unittest.TestCase):
    def test_user_units_are_restarted_by_the_users_manager(self):
        with Fake() as f:
            services(f)
            repair(f, "restart-needed", {"yes": True})
            unit = "dbus-:1.2-org.kde.kdeconnect@0.service"
            self.assertIn(f"runuser -u alice -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus systemctl --user try-restart {unit}", calls(f))
            self.assertNotIn(f"systemctl restart {unit}", calls(f))

    def test_session_units_of_the_user_are_never_restarted(self):
        with Fake() as f:
            proc(f, 100, USER.format("session.slice/plasma-kwin_wayland.service"))
            proc(f, 101, USER.format("session.slice/wayland-wm@hyprland.desktop.service"))
            r = f.run("restart-needed")
            self.assertEqual(r.data["user_safe"], [])
            self.assertEqual(len(r.data["deferred"]), 2)

    def test_one_failure_does_not_stop_the_others_and_is_named(self):
        with Fake() as f:
            services(f, fail="restart cups.service")
            out, shown = repair(f, "restart-needed", {"yes": True})
            self.assertIn("restart sshd.service", calls(f))
            self.assertIn("kdeconnect", calls(f))
            self.assertIn("failed: systemctl restart cups.service exited 5: not loaded", shown)
            self.assertNotIn("failed: systemctl restart sshd.service", shown)
            self.assertNotIn("reboot", calls(f))
            self.assertEqual(out[0]["result"], "failed")          # not "skipped": the failure is not hidden by the declined reboot
            self.assertIn("1 of 3 failed", out[0]["why"])


class Question(unittest.TestCase):
    def test_compact_by_default_full_card_on_request_default_no(self):
        with Fake() as f:
            services(f)
            answers = iter(["d", ""])
            out, shown = repair(f, "restart-needed", {}, lambda q: next(answers))
            before, _, after = shown.partition(cards.LABELS["problem"])
            self.assertIn("YOUR ANSWER IS NEEDED: restart-needed", before)
            self.assertNotIn(cards.LABELS["rollback"], before)
            self.assertIn(cards.LABELS["rollback"], after)
            self.assertEqual(out[0]["result"], "skipped")
            self.assertEqual(calls(f), "")

    def test_typed_ahead_input_is_discarded_before_asking(self):
        order = []
        with mock.patch.object(sys, "stdin", Tty()), mock.patch.object(termios, "tcflush", lambda fd, q: order.append(("flush", q))), \
                mock.patch.object(builtins, "input", lambda p: order.append("input") or "y"):
            self.assertEqual(followup.ask("ok?"), "y")
        self.assertEqual(order, [("flush", termios.TCIFLUSH), "input"])

    def test_closed_input_or_no_terminal_device_answers_nothing(self):
        def eof(_p):
            raise EOFError
        with mock.patch.object(sys, "stdin", io.StringIO()), mock.patch.object(builtins, "input", eof):
            self.assertEqual(followup.ask("ok?"), "")


def journal(f):
    f.put("/run/systemd/system/x")
    f.says("journalctl", "\n".join(f"error {i} \x1b]0;evil\x07" for i in range(60)))
    f.tool("systemctl")


class Followup(unittest.TestCase):
    def offer(self, f, ids, answers):
        answers, asked, shown = list(answers), [], []
        out = followup.offer(f.ctx(), [{"id": i} for i in ids], shown.append, lambda q: asked.append(q) or answers.pop(0))
        return out, asked, "\n".join(shown)

    def lock(self, f, works=True):
        f.tool("pacman")
        f.put("/var/lib/pacman/db.lck")
        f.tool("pgrep", "exit 1")
        f.tool("rm", f'echo "$@" >> "{f.bin}/calls"; /bin/rm -f "{f.root}$2"' if works else 'echo denied >&2; exit 1')

    def test_skip_is_the_default_and_changes_nothing(self):
        with Fake() as f:
            self.lock(f)
            out, asked, _ = self.offer(f, ["pacman-lock"], [""])
            self.assertEqual(out, [])
            self.assertIn("[r]", asked[0])
            self.assertEqual(calls(f), "")

    def test_retry_asks_again_and_reports_fixed(self):
        with Fake() as f:
            self.lock(f)
            out, asked, shown = self.offer(f, ["pacman-lock"], ["r", "y"])
            self.assertIn("[y/N]", asked[1])
            self.assertEqual(out[0]["result"], "fixed")
            self.assertIn("pacman-lock: fixed", shown)

    def test_retry_declined_applies_nothing(self):
        with Fake() as f:
            self.lock(f)
            out, _, _ = self.offer(f, ["pacman-lock"], ["r", "", "s"])
            self.assertEqual(out[0]["result"], "skipped")
            self.assertEqual(calls(f), "")

    def test_failing_retry_says_so_and_asks_what_next(self):
        with Fake() as f:
            self.lock(f, works=False)
            out, asked, shown = self.offer(f, ["pacman-lock"], ["r", "y", "n", "s"])
            self.assertEqual(out[0]["result"], "failed")
            self.assertIn("denied", shown)
            self.assertEqual(asked[-1], asked[0])

    def test_view_without_an_automatic_fix_is_read_only_and_cannot_retry(self):
        with Fake() as f:
            journal(f)
            out, asked, shown = self.offer(f, ["journal-errors"], ["r"])
            self.assertIn("no automatic fix", asked[0])
            self.assertEqual(out, [])
            out, asked, shown = self.offer(f, ["journal-errors"], ["v", "s"])
            self.assertIn("error messages the system wrote", shown)
            self.assertIn("$ journalctl -p 3 -b", shown)
            self.assertNotIn("\x1b", shown)
            self.assertNotIn("\x07", shown)

    def test_a_reboot_needs_yes_and_the_typed_word(self):
        with Fake() as f:
            f.put("/proc/stat", "cpu 1\nbtime 1700000000\n")
            f.put("/var/log/pacman.log", "[2023-11-15T00:00:00+0000] [ALPM] upgraded systemd (1 -> 2)\n")
            f.tool("pacman")
            f.tool("systemctl", f'echo "$*" >> "{f.bin}/calls"')
            self.offer(f, ["reboot-pending"], ["r", "y", "", "s"])
            self.assertEqual(calls(f), "")

    def test_details_for_crashes_fragmentation_and_pacnew_only_read(self):
        with Fake() as f:
            f.says("coredumpctl", json.dumps([{"exe": "/usr/bin/foo"}] * 3))
            f.says("filefrag", "x: 90 extents found")
            f.says("df", "Filesystem")
            f.says("find", "/etc/shadow.pacnew\n/etc/a.conf.pacnew")
            f.says("diff", "-old\n+new", 1)
            self.assertIn("/usr/bin/foo (3)", "\n".join(followup._coredumps(f.ctx(), None)))
            r = mock.Mock(evidence=["/var/lib/db/big: 90 extents, 1.0 GiB"])
            self.assertIn(f"$ filefrag {f.root}/var/lib/db/big", "\n".join(followup._fragmentation(f.ctx(), r)))
            shown = "\n".join(followup._pacnew(f.ctx(), r))
            self.assertIn("/etc/shadow: not shown", shown)
            self.assertNotIn("diff -u /etc/shadow", shown)
            self.assertIn("$ diff -u /etc/a.conf /etc/a.conf.pacnew", shown)

    def test_a_crashing_command_in_details_is_reported(self):
        with Fake() as f:
            f.tool("journalctl", "echo boom >&2; exit 1")
            self.assertIn("could not run, exit 1: boom", "\n".join(followup._journal(f.ctx(), None)))


class Cli(unittest.TestCase):
    def run_main(self, f, argv, answers, tty=True, env=()):
        answers, asked = list(answers), []
        out, stdin = (Tty(), Tty()) if tty else (io.StringIO(), io.StringIO())
        environ = {"SUNSHINE_HEALTH_ROOT": str(f.root), "SUNSHINE_HEALTH_PATH": str(f.bin), **dict(env)}
        with mock.patch.dict(os.environ, environ), mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stdin", stdin), \
                mock.patch.object(termios, "tcflush", lambda *_: None), \
                mock.patch.object(builtins, "input", lambda p="": asked.append(p) or answers.pop(0)):
            os.environ.pop("SUNSHINE_HEALTH_CALLER", None) if not env else None
            rc = cli.main(argv)
        return rc, asked, out.getvalue()

    FIX = ["--fix", "--only", "journal-errors"]

    def test_fix_in_a_terminal_offers_what_is_left(self):
        with Fake() as f:
            journal(f)
            rc, asked, out = self.run_main(f, self.FIX, ["v", "s"])
            self.assertEqual(len(asked), 2)
            self.assertIn("still open", out)

    def test_no_follow_up_with_yes_json_no_terminal_or_under_the_doctor(self):
        with Fake() as f:
            journal(f)
            for argv, tty, env in ((self.FIX + ["--yes"], True, ()), (self.FIX + ["--json"], True, ()), (self.FIX + ["--non-interactive"], True, ()),
                                   (self.FIX, False, ()), (self.FIX, True, {"SUNSHINE_HEALTH_CALLER": "1"}.items())):
                rc, asked, out = self.run_main(f, argv, [], tty, env)
                self.assertEqual(asked, [], argv)
                if "--json" in argv:
                    self.assertIn("comparison", json.loads(out))

    def test_followup_command_reads_a_report(self):
        with Fake() as f:
            journal(f)
            report = f.put("/report.json", "")
            rc, asked, out = self.run_main(f, ["--json", "--only", "journal-errors"], [], False)
            report.write_text(out)
            rc, asked, out = self.run_main(f, ["followup", str(report)], ["s"])
            self.assertEqual((rc, len(asked)), (0, 1))
            for extra, tty in (([], False), (["--yes"], True), (["--non-interactive"], True)):
                self.assertEqual(self.run_main(f, ["followup", str(report)] + extra, [], tty)[:2], (0, []))


if __name__ == "__main__":
    unittest.main()
