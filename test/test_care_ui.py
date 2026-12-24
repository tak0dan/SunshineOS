"""sunshine-care: the first-aid timeline, restart words, report without personal data, the no-engine fallback and the front door."""
import io
import json
import os
import pathlib
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "overlay/system/usr/local/lib/sunshine"
BIN = REPO / "overlay/system/usr/local/bin/sunshine-care-show"
sys.path.insert(0, str(LIB))
os.environ["SUNSHINE_I18N"] = str(REPO / "overlay/system/usr/share/sunshine/i18n")
import care_ui as cu          # noqa: E402
import sunshine_ui            # noqa: E402

DOC = {"schema": 1, "verb": "fix", "status": "needs-reboot", "exit": 5, "counts": {"ok": 30, "fixed": 1},
       "transaction": {"restore_point": {"kind": "btrfs", "id": "snap-42"}}, "restart": {"services": [{"unit": "dbus-broker.service"}]}, "reboot": {"needed": True},
       "checks": [{"id": "initramfs", "name": "Kernel in /boot is old", "result": "issue", "severity": "high", "why": "the system may not start", "fix_id": "boot-kernel-image"},
                  {"id": "disk", "name": "Disk is almost full", "result": "issue", "severity": "medium", "fix_id": "disk-full"},
                  {"id": "x", "name": "Fine", "result": "ok"}],
       "fixes": [{"fix_id": "boot-kernel-image", "state": "verified", "ladder": [
           {"strategy": "mkinitcpio-all", "label": "Rebuild the boot image", "state": "failed", "error": "no space left"},
           {"strategy": "reinstall", "label": "Reinstall the kernel", "state": "verified", "seconds": 4.2},
           {"strategy": "grub-regen", "label": "Regenerate the loader", "state": "skipped", "skipped_why": "earlier-strategy-worked"}]},
           {"fix_id": "disk-full", "state": "manual", "ladder": [{"strategy": "cache", "label": "Clean the package cache", "state": "failed", "error": "permission"}],
            "manual": ["sudo pacman -Sc"]}]}


def ui():
    return sunshine_ui.Ui(stream=io.StringIO(), env={"TERM": "dumb"}, style=sunshine_ui.load_style(), night=False, tr=lambda t: t)


class Render(unittest.TestCase):
    def test_timeline_has_wrong_why_tried_worked_manual(self):
        u = ui()
        self.assertEqual(cu.render(u, DOC), 5)
        out = u.out.getvalue()
        for want in ("Kernel in /boot is old", "Why it matters:", "1. Rebuild the boot image - no space left", "2. Reinstall the kernel - worked and checked", "3. Regenerate the loader - not needed",
                     "What you can do yourself:", "$ sudo pacman -Sc", "Restart the computer", "dbus-broker.service", "snap-42"):
            self.assertIn(want, out)
        self.assertNotIn("\033", out)

    def test_exit_code_and_counts(self):
        bad = {"checks": [{"id": "x", "name": "X", "result": "issue", "severity": "critical"}]}
        self.assertEqual(cu.render(ui(), bad), 1)
        self.assertEqual(cu.counts(DOC), {"ok": 30, "warn": 1, "fail": 0, "fixed": 1})

    def test_fix_without_check_still_shows_ladder(self):
        u = ui()
        cu.render(u, {"verb": "fix", "status": "needs-attention", "checks": [], "fixes": [DOC["fixes"][1]]})
        self.assertIn("1. Clean the package cache - permission", u.out.getvalue())
        self.assertIn("$ sudo pacman -Sc", u.out.getvalue())

    def test_logout_wording_and_healthy(self):
        u = ui()
        cu.render(u, {"checks": [], "restart": {"logout": True}})
        out = u.out.getvalue()
        self.assertIn("Everything looks healthy.", out)
        self.assertIn("Log out and back in", out)
        self.assertNotIn("Restart the computer", out)

    def test_events_are_one_line_each(self):
        u = ui()
        cu.event(u, {"type": "fix.start", "fix_id": "f"})
        cu.event(u, {"type": "strategy", "strategy": "a", "n": 1, "state": "failed", "stderr_tail": "offline"})
        cu.event(u, {"type": "strategy", "strategy": "b", "n": 2, "state": "verified"})
        self.assertIn("1. a - offline", u.out.getvalue())
        self.assertIn("2. b - worked and checked", u.out.getvalue())

    def test_text_key_falls_back_to_english_text(self):
        self.assertEqual(cu.text_of({"text_key": "care.x.unknown", "text": "Hello %s", "args": ["you"]}), "Hello you")

    def test_translated_rung_words(self):
        import i18n
        for lang in ("uk", "es", "fr"):
            self.assertNotEqual(i18n._load(lang)["worked and checked"], "worked and checked")


class Report(unittest.TestCase):
    def test_no_personal_data(self):
        doc = {"checks": [{"id": "a", "name": "t", "result": "issue", "severity": "low", "evidence": [
            "/home/alice/.config x", "mail bob@example.org ip 192.168.1.20 mac aa:bb:cc:dd:ee:ff uuid 123e4567-e89b-12d3-a456-426614174000 Serial: ABC123"]}]}
        text = cu.report(doc)
        for secret in ("alice", "bob@", "192.168", "aa:bb", "123e4567", "ABC123"):
            self.assertNotIn(secret, text)
        self.assertIn("/home/<user>", text)

    def test_current_user_and_host_removed(self):
        text = cu.report({"checks": [{"id": "a", "result": "issue", "name": "host %s user %s" % (cu.socket.gethostname(), os.environ.get("USER", "zzqq"))}]})
        self.assertNotIn(cu.socket.gethostname(), text)


class Show(unittest.TestCase):
    def show(self, text, *args):
        env = dict(os.environ, SUNSHINE_LIB=str(LIB), TERM="dumb", PATH="/usr/bin:/bin")
        return subprocess.run([sys.executable, str(BIN), *args], input=text, capture_output=True, text=True, env=env)

    def test_events_then_document(self):
        text = json.dumps({"type": "fix.start", "fix_id": "f"}) + "\n" + json.dumps(DOC) + "\n"
        r = self.show(text)
        self.assertEqual(r.returncode, 5, r.stderr)
        self.assertIn("Repairing: f", r.stdout)
        self.assertIn("Kernel in /boot is old", r.stdout)

    def test_pretty_printed_document(self):
        self.assertIn("Kernel in /boot is old", self.show(json.dumps(DOC, indent=1)).stdout)

    def test_health_fallback_says_so(self):
        h = {"summary": {"ok": 3}, "checks": [{"id": "k", "name": "Keys", "status": "issue", "severity": "low", "fix": "pacman-key --init"}]}
        r = self.show(json.dumps(h), "--health")
        self.assertIn("basic health check only", r.stdout)
        self.assertIn("$ pacman-key --init", r.stdout)

    def test_report_flag_and_empty_input(self):
        self.assertIn("Sunshine Care report", self.show(json.dumps(DOC), "--report").stdout)
        self.assertEqual(self.show("").returncode, 3)

    def test_missing_library_names_the_fix(self):
        r = subprocess.run([sys.executable, str(BIN)], capture_output=True, text=True, input="", env=dict(os.environ, SUNSHINE_LIB="/nonexistent", PATH="/usr/bin:/bin"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pacman -S --needed sunshine-base", r.stderr)


if __name__ == "__main__":
    unittest.main()
