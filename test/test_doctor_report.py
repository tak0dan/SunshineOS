"""sunshine-doctor v2: findings carry a severity (info/low/high/critical); --json and --before-update report them."""
import json
import unittest

from test_system_tools import Case, ISO, function, text

DOCTOR = text("doctor", ISO)
LIB = "\n".join(function(DOCTOR, n) for n in ("rec", "ok", "warn", "bad", "crit", "note", "sec", "emit_report"))
PRE = 'Q=0; JSON=0; BEFORE=0; fails=0; warns=0; fixed=0; Y=; G=; R=; D=; B=; N=; loc() { printf "%s" "$*"; }; EV=(); SECNAME=\n'


class Report(Case):
    def report(self, events, health="", mode="json"):
        flag = "JSON=1" if mode == "json" else "BEFORE=1"
        code = PRE + f"{flag}\nexec 3>&1\n{LIB}\n{{ {events or ':'}; }} >/dev/null\nemit_report"
        return self.sh(code, HEALTH_JSON=health)

    def test_findings_get_a_severity_and_a_section(self):
        r = self.report('sec "Boot"; ok "grub fine"; warn "slow disk"; bad "no kernel in /boot"; note "FYI"')
        data = json.loads(r.stdout)
        found = {i["message"]: (i["severity"], i["section"]) for i in data["issues"]}
        self.assertEqual(found, {"slow disk": ("low", "Boot"), "no kernel in /boot": ("high", "Boot"), "FYI": ("info", "Boot")})
        self.assertEqual(data["counts"], {"critical": 0, "high": 1, "low": 1, "info": 1, "ok": 1})
        self.assertEqual(data["status"], "problems")

    def test_health_checks_are_merged_with_their_own_severity(self):
        health = json.dumps({"CRITICAL": [{"description": "pacman broken", "fix_available": True}],
                             "LOW": [{"description": "timers off", "fix_available": False}]})
        data = json.loads(self.report("", health).stdout)
        sev = {i["message"]: (i["severity"], i["source"]) for i in data["issues"]}
        self.assertEqual(sev["pacman broken"], ("critical", "health"))
        self.assertEqual(sev["timers off"], ("low", "health"))
        self.assertEqual(data["status"], "critical")

    def test_a_critical_finding_of_the_doctor_itself_blocks_the_update(self):
        r = self.report('sec "Package manager"; crit "pacman.conf does not list the [core] repository"', mode="before")
        self.assertEqual(r.returncode, 3)
        self.assertIn("critical: pacman.conf does not list the [core]", r.stdout)

    def test_the_missing_core_repository_is_reported_as_critical(self):
        self.assertIn('crit "pacman.conf does not list the [$r] repository"', DOCTOR)

    def test_all_good(self):
        data = json.loads(self.report('ok "fine"').stdout)
        self.assertEqual((data["status"], data["issues"]), ("ok", []))

    def test_bad_health_json_is_not_fatal(self):
        r = self.report('ok "fine"', "not json")
        self.assertEqual(json.loads(r.stdout)["status"], "ok")

    def test_before_update_prints_only_high_and_critical_and_blocks_only_on_critical(self):
        r = self.report('warn "slow disk"; bad "something high"', mode="before")
        self.assertEqual(r.returncode, 0)
        self.assertIn("something high", r.stdout)
        self.assertNotIn("slow disk", r.stdout)
        crit = json.dumps({"CRITICAL": [{"description": "pacman broken", "fix_available": True}]})
        r = self.report("", crit, mode="before")
        self.assertEqual(r.returncode, 3)
        self.assertIn("pacman broken", r.stdout)


class SkippedChecksExist(unittest.TestCase):
    """break-7: the doctor skipped a check named `outdated`; sunshine-health has no such check, so it failed with "unknown check" and every
    finding (including the critical ones that must stop an update) was dropped from --before-update."""

    def test_every_check_the_doctor_skips_is_a_real_check_of_sunshine_health(self):
        import pathlib
        import re
        root = pathlib.Path(__file__).resolve().parent.parent
        checks = (root / "pkgs/sunshine-health/lib/sunshine_health/checks.py").read_text()
        known = set(re.findall(r'^@check\("([a-z_]+)"', checks, re.M))
        self.assertIn("partial_upgrade", known)
        skipped = set()
        for names in re.findall(r'skip(?:\+?=)["\x27]?,?([a-z_,]+)["\x27]?', DOCTOR) + re.findall(r'--skip "([a-z_,]+)"', DOCTOR):
            skipped |= {n for n in names.split(",") if n}
        self.assertTrue({"sunshine_doctor", "old_btrfs_snapshots", "outdated_system"} <= skipped, skipped)
        self.assertEqual(skipped - known, set(), "sunshine-health does not know these checks")

    def test_an_update_is_not_blocked_by_the_state_it_is_about_to_fix(self):
        self.assertIn('skip+=",outdated_system,partial_upgrade"', DOCTOR)


if __name__ == "__main__":
    unittest.main()
