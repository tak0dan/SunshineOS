#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""sunshine-doctor runs sunshine-health first, lists what it found, repairs, runs it again and prints before/after.
The doctor's four health functions are cut out of the script and run with (a) scripted fake sunshine-health outputs and
(b) the real engine on a fake root."""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCTOR = (ROOT / "profile/airootfs/usr/local/bin/sunshine-doctor").read_text()
HEALTH = ROOT / "pkgs/sunshine-health/bin/sunshine-health"


def funcs():
    names = ("health_run", "health_before", "health_after", "health_lines")
    return "\n".join(re.search(rf"^{n}\(\) \{{.*?^\}}$", DOCTOR, re.M | re.S).group(0) for n in names)


def issue(cid, sev="high", auto=True, reason="broken", fix="run x"):
    return {"id": cid, "name": cid, "category": "system", "status": "issue", "severity": sev, "reason": reason, "auto_fixable": auto, "fix": fix, "evidence": [], "seconds": 0.1}


def okc(cid):
    return {"id": cid, "name": cid, "category": "system", "status": "ok", "severity": "", "reason": "fine", "auto_fixable": False, "fix": "", "evidence": [], "seconds": 0.1}


def report(*checks, rc=None, seconds=1.0):
    bad = [c for c in checks if c["status"] == "issue" and c["severity"] != "info"]
    s = {"total": len(checks), "ok": sum(c["status"] == "ok" for c in checks), "issue": sum(c["status"] == "issue" for c in checks), "not-applicable": 0, "could-not-run": 0}
    return {"checks": list(checks), "seconds": seconds, "summary": s, "exit_code": 1 if bad else 0}


class Flow(unittest.TestCase):
    def run_flow(self, before, after, fix_rc=0, fix=1, health_fails=False, dry=0):
        """before/after: report dicts. A fake sunshine-health returns them in turn and records its calls."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "r1.json").write_text(json.dumps(before))
            (d / "r2.json").write_text(json.dumps(after))
            real = HEALTH
            stub = d / "bin" / "sunshine-health"
            stub.parent.mkdir()
            stub.write_text(f"""#!/bin/bash
echo "$*" >> {d}/calls
case "$1" in
  --json) if [ -n "{int(health_fails)}" ] && [ "{int(health_fails)}" = 1 ]; then echo boom >&2; exit 2; fi
          n=$(grep -c -- '^--json' {d}/calls); cat {d}/r$n.json; exit 0;;
  todo|doctor-lines|compare) exec "{real}" "$@";;
  --fix*) exit {fix_rc};;
esac
exit 0
""")
            stub.chmod(0o755)
            script = f"""
HEALTH_DIR={d}/h; mkdir -p $HEALTH_DIR; FIX={fix}; DRY={dry}; HFLAGS=(); HEALTH_ON=1; HEALTH_OK=0; LIVE=0; RESCUE=0
ok() {{ echo "OK $*"; }}; warn() {{ echo "WARN $*"; }}; bad() {{ echo "BAD $*"; }}; note() {{ echo "NOTE $*"; }}; sec() {{ echo "== $*"; }}; loc() {{ echo "$*"; }}
{funcs()}
health_before; health_after; health_lines; echo "HEALTH_OK=$HEALTH_OK"
"""
            env = {"PATH": f"{d}/bin:/usr/bin:/bin", "HOME": str(d), "SUNSHINE_HEALTH_ROOT": str(d)}
            out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env).stdout
            calls = (d / "calls").read_text() if (d / "calls").exists() else ""
            return out, calls

    def test_all_fixed(self):
        out, calls = self.run_flow(report(issue("a"), issue("b", "low")), report(okc("a"), okc("b")))
        self.assertIn("found these to solve", out)
        self.assertRegex(out, r"1\. \[high\] a: broken")
        self.assertIn("found 2 issue(s) before; fixed 2; still open 0; new 0", re.sub(r"\x1b\[[0-9;]*m", "", out))
        self.assertEqual(len(re.findall(r"^--json", calls, re.M)), 2)
        self.assertNotIn("BAD", out)

    def test_partly_fixed_reports_what_stays_open_as_doctor_findings(self):
        out, _ = self.run_flow(report(issue("a"), issue("b", "medium", auto=False, reason="needs choice", fix="decide")),
                               report(okc("a"), issue("b", "medium", auto=False, reason="needs choice", fix="decide")))
        plain = re.sub(r"\x1b\[[0-9;]*m", "", out)
        self.assertIn("still open b (medium): needs choice", plain)
        self.assertIn("needs your decision", plain)
        self.assertIn("WARN b: needs choice", out)
        self.assertNotIn("BAD", out)

    def test_new_issue_after_the_fix_is_listed_and_counts(self):
        out, _ = self.run_flow(report(issue("a")), report(okc("a"), issue("n", "high", reason="appeared")))
        self.assertIn("new n (high): appeared", re.sub(r"\x1b\[[0-9;]*m", "", out))
        self.assertIn("BAD n: appeared", out)

    def test_health_failing_is_said_not_hidden(self):
        out, calls = self.run_flow(report(), report(), health_fails=True)
        self.assertIn("WARN sunshine-health could not produce a report", out)
        self.assertIn("HEALTH_OK=0", out)
        self.assertEqual(len(re.findall(r"^--json", calls, re.M)), 1)          # no second run, no false comparison

    def test_check_mode_runs_once_and_lists(self):
        out, calls = self.run_flow(report(issue("a")), report(okc("a")), fix=0)
        self.assertEqual(len(re.findall(r"^--json", calls, re.M)), 1)
        self.assertIn("BAD a: broken", out)
        self.assertNotIn("Before / after", out)

    def test_second_run_failing_is_not_a_claim_of_success(self):
        out, _ = self.run_flow(report(issue("a")), "not json")
        self.assertIn("the second sunshine-health run failed", out)


class HealthRepairInvocation(unittest.TestCase):
    """In a terminal sunshine-health runs un-captured so its per-repair card and y/N prompt are visible; captured to a hidden file it must never prompt
    (--non-interactive) and, without --yes, applies nothing."""
    def code(self):
        return "\n".join(l for l in DOCTOR.splitlines() if not l.lstrip().startswith("#"))

    def test_doctor_disables_prompts_for_hidden_health_repair(self):
        code = self.code()
        self.assertNotIn("--ask", code)
        line = next(l for l in code.splitlines() if "hf=(" in l and "--fix" in l)
        self.assertIn("--fix", line)
        self.assertNotIn("--ask", line)
        self.assertIn("[ $YES = 1 ] && hf+=(--yes)", line)
        hidden = next(l for l in code.splitlines() if "> \"$HEALTH_DIR/fix.txt\"" in l)
        self.assertIn("--non-interactive", code[:code.index(hidden)].splitlines()[-1] + hidden)

    def test_doctor_reaches_the_prompt_in_a_terminal(self):
        code = self.code()
        tty = next(l for l in code.splitlines() if '[ -t 0 ] && [ -t 1 ]' in l and "DRY = 0" in l)
        nxt = code.splitlines()[code.splitlines().index(tty) + 1]
        self.assertIn('sunshine-health "${hf[@]}"', nxt)
        self.assertNotIn(">", nxt)                  # not captured: the person sees the card and can answer
        self.assertIn("no repair of sunshine-health was applied: there is no terminal to ask on", code)


class FollowUp(unittest.TestCase):
    """After the second run the doctor hands what is open to `sunshine-health followup`, only with a person at the terminal."""
    def run_after(self, tty, yes=0, json_=0, rc=10):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            stub = d / "sunshine-health"
            stub.write_text(f'#!/bin/bash\necho "$1" >> {d}/calls\ncase "$1" in --json) echo "{{}}";; followup) exit {rc};; esac\nexit 0\n')
            stub.chmod(0o755)
            script = f"""HEALTH_DIR={d}; FIX=1; DRY=0; YES={yes}; JSON={json_}; HFLAGS=(); HEALTH_ON=1; HEALTH_OK=1
sec() {{ :; }}; warn() {{ :; }}
{funcs()}
health_after"""
            cmd = ["bash", "-c", script]
            if tty:     # util-linux script(1) gives the functions a real terminal
                (d / "s.sh").write_text(script)
                cmd = ["script", "-qec", f"bash {d}/s.sh", "/dev/null"]
            subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, env={"PATH": f"{d}:/usr/bin:/bin"}, timeout=60)
            return (d / "calls").read_text().split()

    def test_offered_in_a_terminal_and_health_is_read_again_after_a_retry(self):
        calls = self.run_after(True)
        self.assertIn("followup", calls)
        self.assertEqual(calls.count("--json"), 2)          # the second run, and once more after the retry
        self.assertEqual(self.run_after(True, rc=0).count("--json"), 1)

    def test_not_offered_without_a_terminal_or_with_yes_or_json(self):
        for kw in ({"tty": False}, {"tty": True, "yes": 1}, {"tty": True, "json_": 1}):
            self.assertNotIn("followup", self.run_after(**kw), kw)


class RealEngine(unittest.TestCase):
    """The doctor functions with the real engine on a fake root: an interrupted-update lock is found, repaired, and verified by the second run."""
    def test_lock_found_fixed_and_verified(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            root, bindir = d / "root", d / "bin"
            for p in ("proc/sys/kernel", "var/lib/pacman", "etc/pacman.d"):
                (root / p).mkdir(parents=True)
            (root / "proc/sys/kernel/osrelease").write_text("6.1\n")
            (root / "var/lib/pacman/db.lck").write_text("")
            (root / "etc/pacman.d/mirrorlist").write_text("Server = https://mirror.example/$repo\n")
            bindir.mkdir()
            for name, body in (("pacman", "exit 0"), ("pgrep", "exit 1"),
                               ("rm", f'rm_target="$2"; echo "$@" >> {d}/rm.calls; /bin/rm -f "{root}$rm_target"; exit 0')):
                (bindir / name).write_text(f"#!/bin/sh\n{body}\n")
                (bindir / name).chmod(0o755)
            wrapper = d / "wrapbin" / "sunshine-health"
            wrapper.parent.mkdir()
            wrapper.write_text(f"""#!/bin/bash
export SUNSHINE_HEALTH_ROOT={root} SUNSHINE_HEALTH_PATH={bindir}:/bin:/usr/bin
case " $* " in *" --json "*) exec {HEALTH} "$@" --only pacman-lock,mirrors;; *" --fix "*) exec {HEALTH} "$@" --only pacman-lock;; esac
exec {HEALTH} "$@"
""")
            wrapper.chmod(0o755)
            (bindir / "pacman").write_text("#!/bin/sh\nexit 0\n")
            script = f"""
HEALTH_DIR={d}/h; mkdir -p $HEALTH_DIR; FIX=1; DRY=0; HFLAGS=(); HEALTH_ON=1; HEALTH_OK=0
ok() {{ echo "OK $*"; }}; warn() {{ echo "WARN $*"; }}; bad() {{ echo "BAD $*"; }}; note() {{ echo "NOTE $*"; }}; sec() {{ echo "== $*"; }}; loc() {{ echo "$*"; }}
{funcs()}
health_before
SUNSHINE_HEALTH_CALLER=1 sunshine-health --fix --yes > $HEALTH_DIR/fix.txt 2>&1; echo "fix rc=$?"
health_after; health_lines
"""
            env = {"PATH": f"{d}/wrapbin:/usr/bin:/bin", "HOME": str(d)}
            out = re.sub(r"\x1b\[[0-9;]*m", "", subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env).stdout)
            self.assertIn("1. [high] pacman-lock", out)
            self.assertIn("fixed pacman-lock", out)
            self.assertIn("found 1 issue(s) before; fixed 1; still open 0; new 0", out)
            self.assertFalse((root / "var/lib/pacman/db.lck").exists())
            self.assertNotIn("BAD", out)


if __name__ == "__main__":
    unittest.main()
