# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""The fix registry: ordered rungs, a verify after each, skipped rungs with reasons, a manual last rung, and the restart checks."""
import os
import unittest

from helpers import Fake, engine
from sunshine_health import fixes


def fix(f, only, opts=None):
    c = f.ctx()
    rep = engine.run(c, engine.select(only=[only]))
    return rep, engine.apply_fixes(c, rep, opts or {}, lambda *_: None)


class Ladder(unittest.TestCase):
    def mirrors(self, f):
        f.tool("pacman")
        f.put("/etc/pacman.d/mirrorlist", "#Server = http://a/\n")
        f.put("/etc/pacman.d/mirrorlist", "# nothing active\n")

    def test_second_rung_runs_when_the_first_fails_and_the_check_is_verified(self):
        with Fake() as f:
            self.mirrors(f)
            f.tool("sunshine-mirrors", "exit 1")                                      # rung 1 fails
            f.tool("sed", "exit 0")                                                    # rung 2 "works" but changes nothing: the check still fails
            f.tool("cp")
            f.tool("tee", f'while IFS= read -r l; do echo "$l"; done > "{f.root}/etc/pacman.d/mirrorlist"')   # rung 3 writes the static mirror
            rep, out = fix(f, "mirrors")
            o = out[0]
            self.assertEqual(o["result"], "fixed")
            self.assertEqual(o["strategy"], "static-mirror")
            self.assertEqual([t["strategy"] for t in o["tried"]], ["rank-mirrors", "enable-commented", "static-mirror"])   # enable-commented is tried and does not apply (no #Server line)
            self.assertEqual(o["tried"][0]["result"], "failed")
            self.assertIn("geo.mirror", (f.root / "etc/pacman.d/mirrorlist").read_text())
            self.assertEqual(engine.verify(f.ctx(), rep, out)[0]["result"], "fixed")

    def test_all_rungs_fail_leaves_the_manual_commands(self):
        with Fake() as f:
            self.mirrors(f)
            f.tool("sunshine-mirrors", "exit 1")
            f.tool("cp")
            f.tool("tee", "exit 1")
            rep, out = fix(f, "mirrors")
            self.assertEqual(out[0]["result"], "failed")
            self.assertIn("geo.mirror.pkgbuild.com", out[0]["manual_steps"])

    def test_offline_skips_the_rungs_that_need_the_internet(self):
        with Fake() as f:
            self.mirrors(f)
            f.tool("sunshine-mirrors", "exit 0")
            f.tool("cp")
            f.tool("tee", "exit 1")
            os.environ["SUNSHINE_HEALTH_OFFLINE"] = "1"
            try:
                rep, out = fix(f, "mirrors")
            finally:
                del os.environ["SUNSHINE_HEALTH_OFFLINE"]
            t = out[0]["tried"][0]
            self.assertEqual((t["strategy"], t["result"]), ("rank-mirrors", "not-applicable"))
            self.assertIn("internet", t["why"])

    def test_a_missing_command_is_named_with_its_package_when_it_cannot_be_installed(self):
        with Fake() as f:
            f.tool("journalctl", 'echo "$@" >> ' + str(f.bin / "j.calls"))
            f.put("/run/systemd/system/x", "")
            c = f.ctx()
            from sunshine_health.core import Result
            r = Result("issue", "x", severity="low", auto=True)
            steps, why = engine.prepare(c, fixes.Strategy("x", "x", lambda c, r: [fixes.Step(["paccache", "-rk1"], "w")]), r, {})
            self.assertIsNone(steps)
            self.assertIn("paccache is not installed (package pacman-contrib)", why)

    def test_risky_rung_without_yes_is_skipped_not_run(self):
        with Fake() as f:
            f.tool("pacman", f'echo "$@" >> "{f.bin}/pacman.calls"')
            f.put("/var/lib/pacman/local/bash-5.2-1/files")
            f.tool("pgrep", "exit 1")
            rep, out = fix(f, "pacman-db")
            self.assertEqual(out[0]["result"], "skipped")
            self.assertFalse((f.bin / "pacman.calls").exists())


class Registry(unittest.TestCase):
    def test_every_ladder_belongs_to_a_check_and_every_check_gets_a_manual_last_rung(self):
        checks = {c.id: c for c in engine.load_checks()}
        self.assertFalse(set(fixes.LADDERS) - set(checks), "a ladder for a check that does not exist")
        from sunshine_health.core import Result
        for cid, ch in checks.items():
            r = Result("issue", "x", severity="low", fix="do it by hand")
            rungs = fixes.ladder(ch, r)
            self.assertTrue(rungs[-1].manual, cid)
            ids = [s.id for s in rungs]
            self.assertEqual(len(ids), len(set(ids)), f"{cid}: duplicate rung ids")
            for s in rungs[:-1]:
                self.assertTrue(s.id == "primary" or s.steps, f"{cid}/{s.id} has no steps")

    def test_checks_with_a_repair_have_two_rungs_where_one_exists(self):
        from sunshine_health.core import Result
        checks = engine.load_checks()
        one = [c.id for c in checks if c.plan and len(fixes.automatic(fixes.ladder(c, Result("issue", "x", severity="low")))) < 2]
        # fs-* repairs are single, device-specific commands with typed confirmation; nothing equivalent exists
        self.assertEqual([i for i in one if not i.startswith("fs-") and i != "pacnew"], [], "give these a second rung")   # pacnew: merging is the only repair

    def test_every_command_a_rung_runs_has_a_provider(self):
        import re
        src = (os.path.dirname(fixes.__file__) + "/fixes.py")
        used = set(re.findall(r'Step\(\[\s*"([^"/]+)"', __import__('pathlib').Path(src).read_text()))
        self.assertFalse({u for u in used if u not in fixes.PROVIDERS}, "add the package that ships it to PROVIDERS")

    def test_fix_ids_follow_the_spec(self):
        self.assertEqual(fixes.FIX_IDS["initramfs"], "boot-kernel-image")


class Cli(unittest.TestCase):
    def run_cli(self, f, *args):
        import io
        from contextlib import redirect_stdout
        from sunshine_health import cli
        os.environ["SUNSHINE_HEALTH_ROOT"], os.environ["SUNSHINE_HEALTH_PATH"] = str(f.root), str(f.bin)
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(list(args))
            return rc, buf.getvalue()
        finally:
            del os.environ["SUNSHINE_HEALTH_ROOT"], os.environ["SUNSHINE_HEALTH_PATH"]

    def test_domain_runs_only_its_checks_and_ladders_are_listed(self):
        import json
        with Fake() as f:
            f.tool("pacman")
            rc, out = self.run_cli(f, "--domain", "keyring", "--json")
            self.assertEqual([c["id"] for c in json.loads(out)["checks"]], ["keyring"])
            rc, out = self.run_cli(f, "ladders", "--json")
            d = json.loads(out)
            self.assertEqual([r["id"] for r in d["ladders"]["initramfs"]][0], "boot-rebuild")
            self.assertEqual(d["ladders"]["initramfs"][-1]["kind"], "manual")
            rc, out = self.run_cli(f, "explain", "keyring")
            self.assertIn("ladder: refresh-keyring-package", out)

    def test_exported_fix_files_parse_and_end_with_a_manual_rung(self):
        import tomllib
        with Fake() as f:
            d = f.root / "fx"
            self.run_cli(f, "export-fixes", str(d))
            files = list(d.glob("*.toml"))
            self.assertGreaterEqual(len(files), 68)
            for t in files:
                doc = tomllib.loads(t.read_text())
                self.assertEqual(doc["strategy"][-1]["kind"], "manual", t.name)
            self.assertEqual(tomllib.loads((d / "boot-kernel-image.toml").read_text())["fixes"], ["initramfs"])


class CareEntry(unittest.TestCase):
    def test_care_rung_runs_a_rung_and_the_runner_verifies_it(self):
        with Fake() as f:
            f.tool("pacman")
            f.put("/var/lib/pacman/db.lck")
            f.tool("pgrep", "exit 1")
            f.tool("rm", f'[ "$1" = -f ] && echo gone > "{f.bin}/gone"; exit 0')
            os.environ["SUNSHINE_HEALTH_ROOT"], os.environ["SUNSHINE_HEALTH_PATH"] = str(f.root), str(f.bin)
            try:
                runner = fixes.care_check_runner({"root": str(f.root)})
                self.assertFalse(runner("pacman-lock"))
                ok, info = fixes.care_rung("pacman-lock/primary", {}, {"root": str(f.root), "yes": True})
                self.assertTrue(ok, info)
                self.assertTrue((f.bin / "gone").exists())
                (f.bin / "gone").unlink()
                f.put("/var/lib/pacman/db.lck")
                ok, info = fixes.care_rung("pacman-lock/primary", {}, {"root": str(f.root), "yes": True, "dry_run": True})
                self.assertEqual(info["plan"], [["rm", "-f", "/var/lib/pacman/db.lck"]])
                self.assertFalse((f.bin / "gone").exists())                       # a dry run changes nothing
                self.assertEqual(fixes.care_checks(["pacman-lock", "nope"], {"root": str(f.root)})[0]["status"], "issue")
                row = fixes.care_checks(["pacman-lock"], {"root": str(f.root)})[0]
                self.assertEqual(row["result"], "issue")
                self.assertIn("lock file exists", row["reasoning"])
                self.assertFalse(fixes.care_rung("pacman-lock/nope", {}, {"root": str(f.root)})[0])
                self.assertEqual(fixes.care_rung("no-such/x", {}, {})[1]["exit"], 2)
            finally:
                del os.environ["SUNSHINE_HEALTH_ROOT"], os.environ["SUNSHINE_HEALTH_PATH"]


class Restart(unittest.TestCase):
    def proc(self, f, pid, unit, lib="/usr/lib/libc.so.6"):
        f.put(f"/proc/{pid}/maps", f"7f00-7f10 r-xp 0 08:01 5 {lib} (deleted)\n")
        f.put(f"/proc/{pid}/cgroup", f"0::/system.slice/{unit}\n")

    def test_services_are_split_into_restartable_and_reboot_only(self):
        with Fake() as f:
            self.proc(f, 100, "cups.service")
            self.proc(f, 101, "dbus-broker.service")
            self.proc(f, 102, "systemd-logind.service")
            self.proc(f, 103, "user@1000.service")
            f.put("/proc/104/maps", "7f00-7f10 r-xp 0 08:01 5 /usr/lib/libz.so.1\n")        # not replaced
            f.put("/proc/104/cgroup", "0::/system.slice/sshd.service\n")
            r = f.run("restart-needed")
            self.assertEqual(r.status, "issue")
            self.assertEqual(r.data["safe"], ["cups.service"])
            self.assertEqual(r.data["deferred"], ["dbus-broker.service", "systemd-logind.service", "user@1000.service"])

    def test_nothing_replaced_is_ok(self):
        with Fake() as f:
            f.put("/proc/104/maps", "7f00-7f10 r-xp 0 08:01 5 /usr/lib/libz.so.1\n")
            self.assertEqual(f.run("restart-needed").status, "ok")

    def test_safe_service_restart_asks_under_a_desktop_and_never_touches_the_login_services(self):
        with Fake() as f:
            f.tool("pacman")
            f.tool("systemctl", f'echo "$@" >> "{f.bin}/sc.calls"')
            self.proc(f, 100, "cups.service")
            self.proc(f, 101, "dbus-broker.service")
            f.put("/run/user/1000/wayland-0")
            rep, out = fix(f, "restart-needed")
            self.assertEqual(out[0]["result"], "skipped")                     # a desktop is running and nobody said yes
            self.assertFalse((f.bin / "sc.calls").exists())
            rep, out = fix(f, "restart-needed", {"yes": True})
            calls = (f.bin / "sc.calls").read_text()
            self.assertIn("restart cups.service", calls)
            self.assertNotIn("dbus-broker", calls)
            self.assertNotIn("reboot", calls)                                 # rung 2 needs the typed word

    def test_reboot_pending_reads_upgrades_since_boot(self):
        with Fake() as f:
            f.put("/proc/stat", "cpu 1\nbtime 1700000000\n")
            f.put("/var/log/pacman.log", "[2023-11-14T22:00:00+0000] [ALPM] upgraded linux-zen (1 -> 2)\n[2023-11-15T00:00:00+0000] [ALPM] upgraded systemd (1 -> 2)\n"
                                         "[2023-11-15T00:00:01+0000] [ALPM] upgraded bash (1 -> 2)\n")
            r = f.run("reboot-pending")
            self.assertEqual(r.status, "issue")
            self.assertEqual(r.data["pkgs"], ["systemd"])
            f.put("/proc/stat", "cpu 1\nbtime 1800000000\n")
            self.assertEqual(f.run("reboot-pending").status, "ok")


if __name__ == "__main__":
    unittest.main()
