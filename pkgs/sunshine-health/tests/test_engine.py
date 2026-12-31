# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Registry, applicability, runner budgets, report format (golden), JSON schema, exit codes, repairs and the before/after comparison."""
import io
import json
import os
import re
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from helpers import Fake, engine
from sunshine_health import cli, core, render
from sunshine_health.core import CATEGORIES, Check, Result, issue, ok, run_checks

PKG = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent


class Registry(unittest.TestCase):
    def test_size_and_shape(self):
        checks = engine.load_checks()
        ids = [c.id for c in checks]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 60)
        for c in checks:
            self.assertIn(c.category, CATEGORIES)
            self.assertTrue(c.what and c.why and c.name, c.id)
            self.assertGreater(c.budget, 0)
            self.assertRegex(c.id, r"^[a-z0-9-]+$")
        self.assertGreaterEqual(len([c for c in checks if c.category == "filesystem"]), 15)

    def test_every_check_has_an_applicability_answer_on_every_kind_of_system(self):
        """No check crashes or gives an empty reason: on an empty root, on the live medium, in WSL, in a container."""
        for kind in ("empty", "live", "wsl", "container"):
            with Fake(deep=True) as f:
                if kind == "live":
                    f.put("/run/archiso/x")
                elif kind == "wsl":
                    f.put("/etc/sunshine/wsl-release")
                elif kind == "container":
                    f.put("/run/.containerenv")
                for c in engine.load_checks():
                    r = f.run(c.id, deep=True)
                    self.assertIn(r.status, ("ok", "issue", "not-applicable", "could-not-run"), (kind, c.id))
                    self.assertTrue(r.reason.strip(), (kind, c.id, r.status))
                    if r.status == "could-not-run":
                        self.assertNotIn("crashed", r.reason, (kind, c.id, r.reason))
                    if kind in ("live", "wsl", "container") and c.category != "memory":
                        self.assertNotEqual(r.status, "issue", (kind, c.id, r.reason))

    def test_every_check_declares_applicability(self):
        """a check that is always shown must be a deliberate choice: none is registered without an applies predicate"""
        self.assertEqual([c.id for c in engine.load_checks() if not c.applies], [])

    def test_not_applicable_reasons_are_specific(self):
        with Fake() as f:
            f.put("/run/archiso/x")
            self.assertIn("live medium", f.run("initramfs").reason)
        with Fake() as f:
            f.put("/run/.containerenv")
            self.assertIn("container", f.run("initramfs").reason)


class Runner(unittest.TestCase):
    def test_a_check_cannot_run_longer_than_its_budget(self):
        slow = Check("slow", "Slow", "system", "w", "y", lambda ctx: (time.sleep(5), ok("never"))[1], budget=0.3)
        quick = Check("quick", "Quick", "system", "w", "y", lambda ctx: ok("fine"), budget=1)
        with Fake() as f:
            t = time.monotonic()
            res = run_checks(f.ctx(), [slow, quick])
            self.assertLess(time.monotonic() - t, 2.5)
        self.assertEqual(res["slow"].status, "could-not-run")
        self.assertIn("time budget of 0.3 s", res["slow"].reason)
        self.assertEqual(res["quick"].status, "ok")

    def test_commands_are_capped_by_the_budget(self):
        def sleeper(ctx):
            ctx.run(["sleep", "30"], 30)
            return ok("this must not be reported as ok")
        with Fake() as f:
            f.tool("sleep", "read -t 30 x </dev/null; exit 0")
            os.system(f"cp /usr/bin/sleep {f.bin}/sleep")
            t = time.monotonic()
            r = core._execute(f.ctx(), Check("s", "S", "system", "w", "y", sleeper, budget=0.5))
            self.assertLess(time.monotonic() - t, 3)
            self.assertEqual(r.status, "could-not-run")
            self.assertIn("did not finish within the time budget", r.reason)

    def test_crash_is_could_not_run_never_ok(self):
        def boom(ctx):
            raise ValueError("bad input")
        with Fake() as f:
            r = core._execute(f.ctx(), Check("b", "B", "system", "w", "y", boom))
        self.assertEqual((r.status, "ValueError: bad input" in r.reason), ("could-not-run", True))

    def test_checks_run_in_parallel(self):
        cs = [Check(f"p{i}", "P", "system", "w", "y", lambda ctx: (time.sleep(0.4), ok("x"))[1], budget=2) for i in range(8)]
        with Fake() as f:
            t = time.monotonic()
            run_checks(f.ctx(), cs, workers=8)
            self.assertLess(time.monotonic() - t, 1.5)


def sample_report():
    with Fake() as f:
        f.tool("pacman")
        f.put("/var/lib/pacman/db.lck")
        f.tool("pgrep", "exit 1")
        f.put("/etc/pacman.d/mirrorlist", "Server = https://a\n")
        chk = engine.select(only=["pacman-lock", "mirrors", "orphans", "esp"])
        rep = engine.run(f.ctx(), chk)
        j = rep.to_json()
    j["created"], j["seconds"] = 0, 0.01
    j["system"]["root"] = "/"
    for c in j["checks"]:
        c["seconds"] = 0.01
    j["summary"]["slowest"] = [{"id": "mirrors", "seconds": 0.01}]
    return j


class Format(unittest.TestCase):
    def test_golden_full_report(self):
        os.environ["SUNSHINE_HEALTH_PLAIN"] = "1"          # the built-in renderer: the same text on a system without the shared library
        try:
            text = render.render(sample_report(), color=False)
        finally:
            del os.environ["SUNSHINE_HEALTH_PLAIN"]
        golden = TESTS / "golden" / "report.txt"
        if os.environ.get("UPDATE_GOLDEN"):
            golden.parent.mkdir(exist_ok=True)
            golden.write_text(text + "\n")
        self.assertEqual(text + "\n", golden.read_text())

    def test_golden_through_the_shared_library(self):
        """The library comes from this tree (overlay/.../sunshine_ui.py; tools/stage-base.sh stages it to /usr/lib/sunshine)."""
        ui_dir = str(PKG.parent.parent / "overlay/system/usr/local/lib/sunshine")
        self.assertTrue((Path(ui_dir) / "sunshine_ui.py").exists())
        os.environ["SUNSHINE_UI_DIR"] = ui_dir
        try:
            text = render.render(sample_report(), color=False)
            colored = render.render(sample_report(), color=True)
        finally:
            del os.environ["SUNSHINE_UI_DIR"]
        golden = TESTS / "golden" / "report-ui.txt"
        if os.environ.get("UPDATE_GOLDEN"):
            golden.write_text(text + "\n")
        self.assertEqual(text + "\n", golden.read_text())
        self.assertIn("\033[", colored)
        self.assertNotIn("\033[", text)

    def test_every_check_lists_name_what_why_and_reasoning(self):
        os.environ["SUNSHINE_HEALTH_PLAIN"] = "1"
        try:
            text = render.render(sample_report(), color=False)
        finally:
            del os.environ["SUNSHINE_HEALTH_PLAIN"]
        for word in ("Examines:", "Why it matters:", "Found:", "Cause:", "Fix:", "Not applicable because:", "Result:", "SUMMARY", "issues found:"):
            self.assertIn(word, text)
        self.assertNotRegex(text, r"\d+/\d+ checks run in")

    def test_json_schema(self):
        j = sample_report()
        self.assertEqual(set(j), {"schema", "tool", "version", "created", "seconds", "workers", "deep", "system", "summary", "exit_code", "checks"})
        self.assertEqual(set(j["summary"]), {"total", "ok", "issue", "not-applicable", "could-not-run", "slowest", "by_severity"})
        keys = {"id", "name", "category", "what", "why", "applies_when", "deep_only", "budget_seconds", "status", "reason", "evidence", "severity",
                "cause", "fix", "auto_fixable", "seconds", "fix_id", "ladder"}
        for c in j["checks"]:
            self.assertEqual(set(c), keys)
            self.assertIn(c["status"], ("ok", "issue", "not-applicable", "could-not-run"))
            self.assertIsInstance(c["evidence"], list)
            if c["status"] == "issue":
                self.assertTrue(c["severity"] and c["cause"] and c["fix"])
        s = j["summary"]
        self.assertEqual(s["ok"] + s["issue"] + s["not-applicable"] + s["could-not-run"], s["total"])
        json.dumps(j)


class ExitCodes(unittest.TestCase):
    def cli(self, f, *args):
        os.environ["SUNSHINE_HEALTH_ROOT"], os.environ["SUNSHINE_HEALTH_PATH"] = str(f.root), str(f.bin)
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(list(args))
            return rc, buf.getvalue()
        finally:
            del os.environ["SUNSHINE_HEALTH_ROOT"], os.environ["SUNSHINE_HEALTH_PATH"]

    def test_codes(self):
        with Fake() as f:
            f.tool("pacman")
            self.assertEqual(self.cli(f, "--only", "pacman-lock")[0], 0)
            f.put("/var/lib/pacman/db.lck"); f.tool("pgrep", "exit 1")
            self.assertEqual(self.cli(f, "--only", "pacman-lock")[0], 1)
            f.put("/var/lib/sunshine/partial_upgrade")
            rc, out = self.cli(f, "--only", "pacman-lock,partial-upgrade", "--json")
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(out)["exit_code"], 1)

    def test_info_only_is_healthy_and_cannot_verify_is_3(self):
        with Fake() as f:
            f.says("pacman", "leftover")
            self.assertEqual(self.cli(f, "--only", "orphans")[0], 0)      # an info issue is a note, not a failure
            f.mounts("/dev/sda2 / btrfs rw 0 0")
            f.says("btrfs", "ERROR: permission denied", 1)
            self.assertEqual(self.cli(f, "--only", "fs-btrfs-devstats")[0], 3)

    def test_usage_errors_are_2(self):
        with Fake() as f:
            with self.assertRaises(SystemExit) as e:
                self.cli(f, "--only", "no-such-check")
            self.assertIn("unknown check", str(e.exception))
            with self.assertRaises(SystemExit) as e:
                self.cli(f, "--check", "--fix")
            self.assertEqual(e.exception.code, 2)

    def test_list_run_explain_and_issues_filter(self):
        with Fake() as f:
            f.tool("pacman")
            rc, out = self.cli(f, "list")
            self.assertIn("pacman-lock", out)
            self.assertRegex(out, r"\d+ checks")
            rc, out = self.cli(f, "explain", "fs-offline-check")
            self.assertIn("applies when", out)
            self.assertIn("deep only", out)
            rc, out = self.cli(f, "run", "fs-offline-check")        # naming a deep check runs it
            self.assertNotIn("only runs with --deep", out)
            rc, out = self.cli(f, "--only", "pacman-lock,mirrors", "--issues", "--brief")
            self.assertNotIn("pacman-lock  Package database lock  OK", out)


class Repairs(unittest.TestCase):
    def setup(self, f):
        f.tool("pacman")
        f.put("/var/lib/pacman/db.lck")
        f.tool("pgrep", "exit 1")
        f.tool("rm", f'echo "$@" >> "{f.bin}/rm.calls"; ' + f'[ "$1" = -f ] && echo gone > "{f.bin}/lock.gone"; exit 0')

    def test_fix_runs_the_listed_command_and_verifies(self):
        with Fake() as f:
            self.setup(f)
            f.tool("mount")
            c = f.ctx()
            checks = engine.select(only=["pacman-lock"])
            rep = engine.run(c, checks)
            lines = []
            out = engine.apply_fixes(c, rep, {"yes": True}, lines.append)
            self.assertEqual(out[0]["steps"][0]["argv"], ["rm", "-f", "/var/lib/pacman/db.lck"])
            self.assertEqual(out[0]["steps"][0]["rc"], 0)
            self.assertTrue(any("rm -f /var/lib/pacman/db.lck" in l for l in lines))
            self.assertIn("sunshine-health.log", "".join(p.name for p in (f.root / "var/log").iterdir()))
            f.put("/var/lib/pacman/db.lck")                       # the stub did not remove it: the repair must NOT count as fixed
            out = engine.verify(c, rep, out)
            self.assertEqual(out[0]["result"], "failed")
            self.assertIn("still finds the problem", out[0]["why"])
            (f.root / "var/lib/pacman/db.lck").unlink()
            self.assertEqual(engine.verify(c, rep, out)[0]["result"], "fixed")

    def test_dry_run_changes_nothing_and_shows_commands(self):
        with Fake() as f:
            self.setup(f)
            c = f.ctx()
            rep = engine.run(c, engine.select(only=["pacman-lock"]))
            lines = []
            engine.apply_fixes(c, rep, {"dry_run": True}, lines.append)
            self.assertTrue(any("rm -f /var/lib/pacman/db.lck" in l for l in lines))
            self.assertFalse((f.bin / "rm.calls").exists())

    def test_risky_step_needs_yes(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            f.says("dumpe2fs", "Filesystem state: not clean\nFS Error count: 1\nLast checked: Mon Dec  1 10:00:00 2026\nMaximum mount count: -1")
            f.tool("tune2fs", f'echo "$@" >> "{f.bin}/tune.calls"')
            c = f.ctx()
            rep = engine.run(c, engine.select(only=["fs-ext-state"]))
            out = engine.apply_fixes(c, rep, {}, lambda *_: None)
            self.assertEqual(out[-1]["result"], "skipped")
            self.assertFalse((f.bin / "tune.calls").exists())
            out = engine.apply_fixes(c, rep, {"yes": True}, lambda *_: None)
            # the stub changed nothing, so the check still reports the issue: honest "failed", never "fixed" on the strength of an exit code
            self.assertEqual(out[-1]["result"], "failed")
            self.assertIn("still finds the problem", out[-1]["why"])
            self.assertEqual((f.bin / "tune.calls").read_text().strip(), "-c 1 -C 1 /dev/sda2")
            self.assertEqual(json.loads((f.root / "var/lib/sunshine/health/fsck-scheduled.json").read_text())["/dev/sda2"]["maxmount"], "-1")

    def test_fake_root_without_stubs_refuses_repairs(self):
        with Fake() as f:
            c = core.Ctx(f.root)
            self.assertFalse(c.stubbed or os.environ.get("SUNSHINE_HEALTH_PATH"))
            with self.assertRaises(SystemExit):
                engine.apply_fixes(c, engine.Report(c, [], {}, 0), {}, print)


def doc(sev, cid, status="issue", auto=True, fix="do x", reason="r"):
    return {"id": cid, "status": status, "severity": sev if status == "issue" else "", "reason": reason, "auto_fixable": auto, "fix": fix}


def rep(*checks, seconds=1.5):
    return {"checks": list(checks), "seconds": seconds}


class BeforeAfter(unittest.TestCase):
    def test_all_fixed(self):
        c = engine.compare(rep(doc("high", "a"), doc("low", "b")), rep(doc("high", "a", "ok"), doc("low", "b", "ok"), seconds=2.5))
        self.assertEqual((c["found"], len(c["fixed"]), c["still_open"], c["new"], c["exit_code"], c["remaining_problems"]), (2, 2, [], [], 0, 0))
        self.assertEqual(c["seconds"], {"before": 1.5, "after": 2.5})

    def test_partly_fixed_with_reasons(self):
        before = rep(doc("high", "a"), doc("high", "running-kernel", fix="restart the computer", auto=False), doc("high", "fs-offline-check", auto=False, fix="use rescue"),
                     doc("medium", "d", auto=False, fix="decide"))
        after = rep(doc("high", "a", "ok"), doc("high", "running-kernel", fix="restart the computer", auto=False), doc("high", "fs-offline-check", auto=False, fix="use rescue"),
                    doc("medium", "d", auto=False, fix="decide"))
        c = engine.compare(before, after)
        why = {x["id"]: x["why_open"] for x in c["still_open"]}
        self.assertEqual(why, {"running-kernel": "needs a reboot", "fs-offline-check": "needs the rescue system", "d": "needs your decision (no automatic fix)"})
        self.assertEqual((len(c["fixed"]), c["exit_code"]), (1, 1))

    def test_fix_failing_carries_the_error(self):
        fixes = [{"id": "a", "result": "failed", "why": "pacman -Syu exited 1: could not resolve host"}]
        c = engine.compare(rep(doc("high", "a")), rep(doc("high", "a")), fixes)
        self.assertEqual(c["still_open"][0]["why_open"], "fix failed: pacman -Syu exited 1: could not resolve host")
        self.assertEqual(c["exit_code"], 1)

    def test_new_issue_after_the_fix(self):
        c = engine.compare(rep(doc("high", "a")), rep(doc("high", "a", "ok"), doc("medium", "n", reason="appeared")))
        self.assertEqual([x["id"] for x in c["new"]], ["n"])
        self.assertEqual(c["exit_code"], 1)

    def test_info_only_leftover_is_exit_0(self):
        c = engine.compare(rep(doc("info", "o")), rep(doc("info", "o")))
        self.assertEqual((c["remaining_problems"], c["exit_code"]), (0, 0))

    def test_could_not_verify_after(self):
        c = engine.compare(rep(doc("high", "a")), rep(doc("high", "a", "ok"), doc("", "z", "could-not-run", reason="needs root")))
        self.assertEqual((c["could_not_verify"], c["exit_code"]), ([{"id": "z", "reason": "needs root"}], 3))

    def test_rendering_names_everything(self):
        c = engine.compare(rep(doc("high", "a"), doc("high", "b")), rep(doc("high", "b"), doc("low", "n")))
        text = render.strip_ansi(engine.render_compare(c))
        for want in ("found 2", "fixed a", "still open b", "new n", "health run before: 1.50 s"):
            self.assertIn(want, text.replace("✔ ", "").replace("✘ ", "").replace("+ ", ""))


class Conformance(unittest.TestCase):
    def test_no_derived_markers(self):
        bad = re.compile(r"garuda|derived from|garuda-health|TNE\b", re.I)
        hits = []
        for p in PKG.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.name != "test_engine.py" and p.name != "LICENSE":
                for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
                    if bad.search(line):
                        hits.append(f"{p.relative_to(PKG)}:{n}: {line.strip()[:80]}")
        self.assertEqual(hits, [])

    def test_this_file_only_mentions_the_markers_in_the_pattern(self):
        self.assertFalse((PKG / "NOTICE").exists())

    def test_licence_header_everywhere(self):
        for p in list((PKG / "lib").rglob("*.py")) + list((PKG / "bin").glob("*")) + list(TESTS.glob("*.py")):
            head = "\n".join(p.read_text().splitlines()[:4])
            self.assertIn("SPDX-License-Identifier: GPL-3.0-or-later", head, p.name)
            self.assertIn("tak0dan", head, p.name)

    def test_packaging(self):
        text = (PKG / "PKGBUILD").read_text()
        self.assertIn("pkgver=2.1.0", text)
        self.assertNotIn("Derived", text)


class Launcher(unittest.TestCase):
    def test_script_runs_and_lists(self):
        r = subprocess.run([str(PKG / "bin/sunshine-health"), "list", "--category", "filesystem"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fs-btrfs-scrub", r.stdout)


if __name__ == "__main__":
    unittest.main()
