# SPDX-License-Identifier: GPL-3.0-or-later
"""Unit tests with stub commands and a fake root: python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "lib"))

from sunshine_health import checks, cli, pacman, transform  # noqa: E402
from sunshine_health.checks import Context, Fix, FixError, Issue, Severity  # noqa: E402
from sunshine_health.pacman import Pacman  # noqa: E402
from sunshine_health.system import System  # noqa: E402

# A pacman whose world is a JSON file: installed packages, and scripted answers for transactions.
STUB_PACMAN = r'''#!/usr/bin/env python3
import json, os, sys
root = os.environ["SUNSHINE_HEALTH_ROOT"]
path = root + "/stub.json"
s = json.load(open(path))
a = sys.argv[1:]
if a[:1] == ["--config"]:
    a = a[2:]
op, rest = a[0], [x for x in a[1:] if not x.startswith("-")]
def save():
    json.dump(s, open(path, "w"))
if op == "-V": sys.exit(0)
if op == "-Q": print("\n".join(f"{p} 1-1" for p in s["installed"])); sys.exit(0)
if op == "-Qq":
    if not rest: print("\n".join(s["installed"])); sys.exit(0)
    ok = [p for p in rest if p in s["installed"]]
    print("\n".join(ok)); sys.exit(0 if len(ok) == len(rest) else 1)
if op in ("-Qk", "-Dk"): sys.exit(0)
if op in ("-Qu", "-Qm", "-Qqe", "-Qo", "-Qqg"): sys.exit(1)
if op in ("-Si",): sys.exit(0 if rest[0] in s.get("repo", []) else 1)
# a transaction
s.setdefault("calls", []).append(sys.argv[1:])
if s.get("answers"):
    ans = s["answers"].pop(0)
    save()
    print(ans["out"]); sys.exit(ans.get("code", 1))
if op.startswith("-S"):
    s["installed"] += [p for p in rest if p not in s["installed"]]
if op.startswith("-R"):
    s["installed"] = [p for p in s["installed"] if p not in rest]
save()
'''


class Fake(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = Path(self.tmp) / "root"
        self.bin = Path(self.tmp) / "bin"
        self.root.mkdir()
        self.bin.mkdir()
        self.env = dict(os.environ)
        os.environ["SUNSHINE_HEALTH_ROOT"] = str(self.root)
        os.environ["PATH"] = f"{self.bin}:/usr/bin:/bin"
        self.write("etc/os-release", 'ID=arch\nPRETTY_NAME="Arch Linux"\n')
        self.write("etc/pacman.conf", "[options]\nSigLevel = Required DatabaseOptional\n\n[core]\nInclude = x\n\n"
                                      "[extra]\nInclude = x\n\n[multilib]\nInclude = x\n")
        self.write("etc/pacman.d/mirrorlist", "Server = https://example.invalid/$repo\n")
        self.write("proc/meminfo", "MemTotal: 1000000 kB\nMemAvailable: 900000 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n")
        self.write("var/log/pacman.log", "")
        (self.root / "var/lib/pacman/local").mkdir(parents=True)
        (self.root / ".dockerenv").touch()
        self.stub_state({"installed": ["base", "pacman", "sudo"]})
        self.stub("pacman", STUB_PACMAN)
        self.stub("df", "#!/bin/sh\necho Avail; echo 99999999999\n")
        self.stub("findmnt", "#!/bin/sh\necho ext4\n")
        self.stub("gpg", "#!/bin/sh\necho 'uid Arch Linux'\n")
        self.stub("bsdtar", "#!/bin/sh\nexit 0\n")
        self.stub("pgrep", "#!/bin/sh\nexit 1\n")
        for name in ("reflector", "rate-mirrors", "sunshine-mirrors"):
            self.stub(name, "#!/bin/sh\nexit 1\n")
        for name in ("pacman-key", "gpgconf", "journalctl", "paccache"):
            self.stub(name, "#!/bin/sh\nexit 0\n")
        for repo in ("core", "extra", "multilib"):
            self.write(f"var/lib/pacman/sync/{repo}.db", "x")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def stub(self, name, text):
        p = self.bin / name
        p.write_text(text)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)

    def stub_state(self, data=None):
        if data is not None:
            self.write("stub.json", json.dumps(data))
        return json.loads((self.root / "stub.json").read_text())

    def ctx(self, *argv):
        sys_ = System()
        sys_.quiet = True
        sys_.writable = True
        return Context(sys_, Pacman(sys_), cli.parser().parse_args(list(argv)))

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def tree(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}


class CheckTests(Fake):
    def test_foreign_system_is_reported_not_passed(self):
        code, out = self.run_cli()
        self.assertEqual(code, 1, out)
        self.assertIn("not Sunshine OS", out)

    def test_check_changes_nothing(self):
        self.write("var/lib/pacman/db.lck", "")
        self.write("etc/pacman.conf", "[options]\nSigLevel = Never\n")
        before = self.tree()
        code, out = self.run_cli("--check")
        self.assertEqual(code, 1)
        self.assertIn("stale package lock", out)
        self.assertEqual(self.tree(), before)

    def test_json(self):
        code, out = self.run_cli("--json")
        self.assertEqual(code, 1)
        self.assertIn("HIGH", json.loads(out))

    def test_a_check_that_cannot_run_is_never_success(self):
        self.write("etc/os-release", "ID=sunshine\nID_LIKE=arch\n")
        self.write("proc/meminfo", "garbage")
        code, out = self.run_cli("--only", "available_ram")
        self.assertEqual(code, 3, out)
        self.assertIn("COULD NOT BE VERIFIED", out)
        self.assertNotIn("passed", out)


class NeverDownloaded(Fake):
    """M2 of research/270: databases that were never downloaded (an install without internet) are a notice, not damage."""
    def setUp(self):
        super().setUp()
        self.write("etc/os-release", "ID=sunshine\nID_LIKE=arch\n")
        self.write("etc/pacman.conf", "[options]\n\n[core]\nInclude = x\n\n[extra]\nInclude = x\n")

    def test_missing_files_are_a_notice(self):
        for repo in ("core", "extra", "multilib"):
            (self.root / f"var/lib/pacman/sync/{repo}.db").unlink()
        code, out = self.run_cli("--only", "sync_databases")
        self.assertNotIn("damaged", out)
        self.assertIn("not downloaded yet", out)
        self.assertEqual(code, 0, out)

    def test_an_unreadable_file_is_still_damage(self):
        self.stub("bsdtar", "#!/bin/sh\nexit 1\n")
        code, out = self.run_cli("--only", "sync_databases")
        self.assertIn("damaged", out)
        self.assertNotEqual(code, 0, out)


class NoUplink(Fake):
    """B3 of research/330: the repair of the package lists ran `pacman -Sy` for minutes on a network without uplink."""
    def setUp(self):
        super().setUp()
        for repo in ("core", "extra", "multilib"):
            (self.root / f"var/lib/pacman/sync/{repo}.db").unlink()

    def test_no_answer_from_the_servers_stops_the_repair_before_pacman(self):
        self.stub("curl", "#!/bin/sh\nexit 28\n")
        code, out = self.run_cli("--fix", "--optional", "--only", "sync_databases")
        self.assertIn("no internet", out)
        state = json.loads((self.root / "stub.json").read_text())
        self.assertEqual(state.get("calls", []), [], "pacman must not run")

    def test_the_doctors_own_result_is_honoured(self):
        os.environ["SUNSHINE_NO_NET"] = "1"
        self.addCleanup(os.environ.pop, "SUNSHINE_NO_NET", None)
        code, out = self.run_cli("--fix", "--optional", "--only", "sync_databases")
        self.assertIn("no internet", out)
        self.assertEqual(json.loads((self.root / "stub.json").read_text()).get("calls", []), [])


class FixTests(Fake):
    def test_repository_order_is_reported_and_fixed_with_the_shared_module(self):
        order = HERE.parent.parent / "overlay/system/usr/local/lib/sunshine/repo_order.py"
        self.write("etc/os-release", "ID=sunshine\n")
        self.stub("sunshine-repo", f'#!/bin/sh\nif [ "$1" = order ]; then shift; exec python3 {order} "$@" --conf "$SUNSHINE_PACMAN_CONF"; fi\nexit 0\n')
        self.write("etc/pacman.conf", "[options]\nSigLevel = Required DatabaseOptional\n\n[core]\nInclude = x\n\n[extra]\nInclude = x\n\n"
                   "[sunshine]\nServer = https://example.invalid/r\n\n[chaotic-aur]\nInclude = y\n\n[multilib]\nInclude = x\n")
        code, out = self.run_cli("--only", "pacman_conf")
        self.assertIn("not in order", out)
        code, out = self.run_cli("--fix", "--only", "pacman_conf")
        conf = (self.root / "etc/pacman.conf").read_text()
        self.assertEqual([l for l in conf.splitlines() if l.startswith("[")], ["[options]", "[core]", "[extra]", "[multilib]", "[chaotic-aur]", "[sunshine]"], out)
        code, out = self.run_cli("--only", "pacman_conf")
        self.assertNotIn("not in order", out)

    def test_fix_repairs_lock_and_config_then_second_run_does_nothing(self):
        self.write("var/lib/pacman/db.lck", "")
        self.write("etc/pacman.conf", "[options]\nSigLevel = Never\n\n[community]\nInclude = x\n\n[custom]\nServer = file:///c\n")
        for repo in ("custom",):
            self.write(f"var/lib/pacman/sync/{repo}.db", "x")
        only = "stale_lock,pacman_conf,sync_databases"
        code, out = self.run_cli("--fix", "--only", only)
        self.assertEqual(code, 0, out)
        conf = (self.root / "etc/pacman.conf").read_text()
        self.assertNotIn("community", conf)
        self.assertNotIn("Never", conf)
        self.assertIn("[custom]\nServer = file:///c", conf)          # the user's repository stays
        self.assertFalse((self.root / "var/lib/pacman/db.lck").exists())
        after = self.tree()
        code, out = self.run_cli("--fix", "--only", only)
        self.assertEqual(code, 0, out)
        self.assertNotIn("Applying fixes", out)
        self.assertEqual({k: v for k, v in self.tree().items() if "health" not in k},
                         {k: v for k, v in after.items() if "health" not in k})

    def probe(self, strategies, consent="auto", severity=Severity.HIGH):
        def check(ctx):
            if ctx.sys.exists("/broken"):
                return [Issue(severity, "probe is broken", Fix(strategies, consent=consent), key="probe")]
            return []
        checks.CHECKS.append(checks.Check("probe", check))
        self.addCleanup(checks.CHECKS.pop)
        self.write("broken", "")

    def test_a_lying_fix_is_not_believed_and_the_fallback_runs(self):
        calls = []

        def lies(ctx, i):
            calls.append("lies")
            return "all good"

        def works(ctx, i):
            calls.append("works")
            ctx.sys.remove("/broken")
            return "fixed"
        self.probe([lies, works])
        code, out = self.run_cli("--fix", "--only", "probe")
        self.assertEqual((code, calls), (0, ["lies", "works"]), out)
        self.assertIn("still broken", out)

    def test_unfixable_is_listed_and_nonzero(self):
        def fails(ctx, i):
            raise FixError("no mirror answers")
        self.probe([fails])
        code, out = self.run_cli("--fix", "--only", "probe")
        self.assertEqual(code, 1)
        self.assertIn("STILL NOT SOLVED", out)
        self.assertIn("no mirror answers", out)

    def test_risky_fix_needs_consent(self):
        self.probe([lambda ctx, i: ctx.sys.remove("/broken") or "x"], consent="risky")
        code, out = self.run_cli("--fix", "--only", "probe")
        self.assertEqual(code, 1)
        self.assertTrue((self.root / "broken").exists())
        self.assertIn("--yes", out)
        code, out = self.run_cli("--fix", "--yes", "--only", "probe")
        self.assertEqual(code, 0, out)

    def test_fix_installs_missing_core_package(self):
        self.stub_state({"installed": ["base", "pacman"]})
        code, out = self.run_cli("--fix", "--only", "core_packages")
        self.assertEqual(code, 0, out)
        self.assertIn("sudo", self.stub_state()["installed"])

    def test_partial_upgrade_from_log(self):
        self.assertTrue(checks.log_partial(["[x] [PACMAN] synchronizing package lists", "[x] [ALPM] installed a (1)"]))
        self.assertFalse(checks.log_partial(["synchronizing package lists", "starting full system upgrade",
                                             "[ALPM] upgraded a (1 -> 2)"]))

    def test_btrfs_timers_native_units_count_and_there_is_no_defrag_timer(self):
        class Ctx:
            def __init__(self, on):
                self.on = on

            def need_systemd(self):
                pass

            def root_fs(self):
                return "btrfs"

            def unit_enabled(self, unit):
                return unit in self.on

        self.assertEqual(checks.check_btrfs_timers(Ctx({"btrfs-scrub@-.timer", "sunshine-btrfs-balance.timer"})), [])
        self.assertEqual(checks.check_btrfs_timers(Ctx({"btrfs-scrub.timer", "btrfs-balance.timer"})), [])
        found = checks.check_btrfs_timers(Ctx(set()))[0]
        self.assertEqual(found.details["units"], ["btrfs-scrub@-.timer", "sunshine-btrfs-balance.timer"])

    def test_the_installers_own_package_steps_are_not_a_partial_upgrade(self):
        done = "[t] [SUNSHINE] installation finished: the package state is complete"
        self.assertFalse(checks.log_partial(["[x] [PACMAN] synchronizing package lists", "[x] [ALPM] installed a (1)", done]))
        self.assertTrue(checks.log_partial(["[x] [PACMAN] synchronizing package lists", "[x] [ALPM] installed a (1)", done,
                                            "[x] [PACMAN] synchronizing package lists", "[x] [ALPM] installed b (1)"]))

    def test_interrupted_transaction_detection(self):
        log = ["[t] [ALPM] transaction started", "[t] [ALPM] upgraded a (1 -> 2)"]
        self.assertEqual(checks.interrupted_transaction(log), ["a"])
        self.assertIsNone(checks.interrupted_transaction(log + ["[t] [ALPM] transaction completed"]))

    def test_a_database_entry_is_never_dropped_without_a_replacement(self):
        entry = self.write("var/lib/pacman/local/foo-1.0-1/desc", "")
        self.stub_state({"installed": ["base"], "repo": ["foo"], "answers": [{"out": "error: no", "code": 1}]})
        code, out = self.run_cli("--fix", "--only", "local_database")
        self.assertEqual(code, 1, out)
        self.assertTrue(entry.exists(), out)

    def test_signature_checking_of_own_repositories_is_left_alone(self):
        own = "[options]\nSigLevel = Required DatabaseNever\n[core]\n[mine]\nSigLevel = Never\n"
        self.assertEqual(checks.unchecked_lines(own), [])
        self.assertEqual(checks.unchecked_lines("[options]\nSigLevel = Never\n[extra]\nSigLevel = PackageNever\n"), [1, 3])

    def test_a_package_without_files_is_not_damaged(self):
        self.write("var/lib/pacman/local/base-3-3/desc", "%NAME%\nbase\n")
        self.write("var/lib/pacman/local/base-3-3/files", "")
        self.assertEqual(checks.broken_db_entries(self.ctx()), [])

    def test_damaged_database_entry(self):
        self.write("var/lib/pacman/local/foo-1.0-1/desc", "")
        self.stub_state({"installed": ["base"], "repo": ["foo"]})
        code, out = self.run_cli("--fix", "--only", "local_database")
        self.assertEqual(code, 0, out)
        self.assertIn("foo", self.stub_state()["installed"])


class PacmanTests(Fake):
    def test_mirrors_are_ranked_by_sunshine_mirrors(self):
        self.stub("sunshine-mirrors", f'#!/bin/sh\necho "$@" > {self.root}/args\n'
                                      f"echo 'Server = https://new.invalid/$repo' > {self.root}/etc/pacman.d/mirrorlist\n")
        note = self.ctx().pac.remedy_mirrors(2)
        self.assertEqual((self.root / "args").read_text(), "refresh arch --now\n")
        self.assertIn("sunshine-mirrors", note)

    def logging_pacman(self):
        self.stub("pacman-real", (self.bin / "pacman").read_text())
        self.stub("pacman", f'#!/bin/sh\necho "$@" >> {self.root}/calls\nexec {self.bin}/pacman-real "$@"\n')

    def test_a_removal_marks_the_held_packages_explicit_first(self):
        """--noconfirm answers the HoldPkg question with no: a held dependency would stop a recursive removal."""
        self.write("etc/pacman.conf", (self.root / "etc/pacman.conf").read_text().replace("[options]\n", "[options]\nHoldPkg = base ghost\n"))
        self.logging_pacman()
        self.assertTrue(self.pac(installed=("base", "foo")).transaction(["-Rs"], ["foo"]).ok)
        calls = (self.root / "calls").read_text().splitlines()
        self.assertIn("-D --asexplicit base", calls)
        self.assertLess(calls.index("-D --asexplicit base"), next(i for i, c in enumerate(calls) if c.startswith("-Rs")))

    def test_the_retry_configuration_of_a_removal_still_has_no_holdpkg(self):
        pac = self.ctx().pac
        self.write("etc/pacman.conf", "[options]\nHoldPkg = base\nParallelDownloads = 5\n")
        pac.config = pac.without_hold()
        pac.remedy_mirrors(1)
        text = Path(pac.config).read_text()
        self.assertNotIn("HoldPkg", text)
        self.assertNotIn("ParallelDownloads", text)

    def pac(self, *answers, installed=("base",)):
        self.stub_state({"installed": list(installed), "answers": [{"out": a, "code": 1} for a in answers]})
        return self.ctx("--fix").pac

    def test_classify(self):
        self.assertEqual(pacman.classify("error: x: signature from \"A\" is unknown trust")[0], "signature")
        self.assertEqual(pacman.classify("error: failed to commit transaction (conflicting files)")[0], "files")
        self.assertEqual(pacman.classify("error: target not found: zzz"), ["notfound"])
        self.assertEqual(pacman.package_conflicts(":: jack2-1.9-1 and pipewire-jack-1:1.0-2 are in conflict. Remove?"),
                         [("jack2", "pipewire-jack")])

    def test_stale_lock_is_cleared(self):
        self.write("var/lib/pacman/db.lck", "")
        r = self.pac().install(["x"])
        self.assertTrue(r.ok, r.errors)

    def test_signature_error_repairs_keyring_and_retries(self):
        p = self.pac("error: x: signature from \"A\" is unknown trust")
        r = p.install(["x"])
        self.assertTrue(r.ok, r.errors)
        self.assertTrue(any("keyring" in n for n in r.notes), r.notes)

    def test_download_error_switches_mirrors(self):
        p = self.pac(*["error: failed retrieving file 'core.db' from x : Could not resolve host"] * 3)
        r = p.install(["x"])
        self.assertTrue(r.ok, r.errors)
        self.assertIn("geo.mirror.pkgbuild.com", (self.root / "etc/pacman.d/mirrorlist").read_text())
        self.assertIn("example.invalid", (self.root / "etc/pacman.d/mirrorlist").read_text())

    def test_gives_up_with_the_reason(self):
        p = self.pac(*["error: failed retrieving file 'core.db' : Could not resolve host"] * 12)
        r = p.install(["x"])
        self.assertFalse(r.ok)
        self.assertTrue(r.errors)

    def test_users_file_is_kept_and_incoming_recorded(self):
        mine = self.write("etc/tool.conf", "mine")
        self.stub_state({"installed": []})
        p = self.ctx("--fix").pac
        real = p.sys.stream
        calls = []

        def stream(argv, env=None):
            calls.append(argv)
            if len(calls) == 1:
                return type("R", (), {"ok": False, "code": 1, "out": "error: failed to commit transaction (conflicting files)\n"
                                      "pkg: /etc/tool.conf exists in filesystem"})()
            mine.write_text("theirs")
            return real(argv, env=env)
        p.sys.stream = stream
        r = p.install(["pkg"])
        self.assertTrue(r.ok, r.errors)
        self.assertEqual(mine.read_text(), "mine")
        incoming = list(self.root.glob("var/lib/sunshine/health/conflicts/*/incoming/etc/tool.conf"))
        self.assertEqual(incoming[0].read_text(), "theirs")

    def test_outside_etc_the_package_file_stays_and_the_old_one_is_saved(self):
        stale = self.write("usr/lib/x.so", "half written")
        p = self.pac()
        result = pacman.TxResult()
        kept = p.preserve([("pkg", "/usr/lib/x.so", "")], result)
        stale.write_text("good")
        p.restore_preserved(kept, result)
        self.assertEqual(stale.read_text(), "good")
        self.assertEqual(next(self.root.glob("var/lib/sunshine/health/conflicts/*/yours/usr/lib/x.so")).read_text(), "half written")

    def test_set_aside_files_come_back_after_a_power_cut(self):
        mine = self.write("etc/x.conf", "mine")
        p = self.pac()
        p.preserve([("pkg", "/etc/x.conf", "")], pacman.TxResult())
        self.assertFalse(mine.exists())
        self.ctx("--fix").pac.install(["y"])
        self.assertEqual(mine.read_text(), "mine")

    def test_nothing_moves_when_one_file_belongs_to_someone(self):
        first = self.write("etc/a", "a")
        self.assertIsNone(self.pac().preserve([("p", "/etc/a", ""), ("p", "/etc/b", "other")], pacman.TxResult()))
        self.assertTrue(first.exists())

    def test_manjaro_mirrors_are_never_replaced(self):
        self.write("etc/os-release", "ID=manjaro\nID_LIKE=arch\n")
        self.pac().remedy_mirrors(3)
        self.assertNotIn("geo.mirror", (self.root / "etc/pacman.d/mirrorlist").read_text())

    def test_useless_mirror_change_is_undone(self):
        r = self.pac(*["error: failed retrieving file 'core.db' : Could not resolve host"] * 12).install(["x"])
        self.assertFalse(r.ok)
        self.assertNotIn("geo.mirror", (self.root / "etc/pacman.d/mirrorlist").read_text())

    def test_interrupt_waits_for_pacman(self):
        # two signals in a row, as `timeout` and some terminals send them
        self.stub("slow", f"#!/bin/sh\ntrap 'sleep 1; echo done > {self.tmp}/finished; exit 1' INT\n"
                          "echo started\nsleep 5 >/dev/null 2>&1 &\nwait\n")
        sys_ = System()

        def log(line, echo=True):
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGINT)
        sys_.log = log
        with self.assertRaises(KeyboardInterrupt):
            sys_.stream(["slow"])
        self.assertTrue((Path(self.tmp) / "finished").exists())

    def test_a_file_of_another_package_is_not_overwritten(self):
        p = self.pac("error: failed to commit transaction (conflicting files)\n"
                     "a: /usr/bin/x exists in filesystem (owned by b)")
        r = p.install(["a"])
        self.assertFalse(r.ok)

    def test_package_conflict_keeps_the_installed_one(self):
        p = self.pac(":: mine-new-1-1 and mine-1-1 are in conflict. Remove mine? [y/N]\n"
                     "error: unresolvable package conflicts detected", installed=("mine",))
        r = p.install(["mine-new", "other"], keep_conflicts=True)
        self.assertTrue(r.ok, r.errors)
        self.assertEqual(r.conflicts, [("mine-new", "mine")])
        self.assertIn("mine", self.stub_state()["installed"])
        self.assertNotIn("mine-new", self.stub_state()["installed"])

    def test_missing_target_installs_the_rest_but_reports_failure(self):
        self.stub_state({"installed": ["base"], "answers": [{"out": "error: target not found: ghost", "code": 1},
                                                            {"out": "", "code": 0},          # the forced refresh
                                                            {"out": "error: target not found: ghost", "code": 1}]})
        p = self.ctx("--fix").pac
        r = p.install(["ghost", "real"])
        self.assertFalse(r.ok)
        self.assertEqual(r.not_found, ["ghost"])
        self.assertIn("real", self.stub_state()["installed"])


class TransformTests(Fake):
    def preflight(self, osrel, *argv, systemd=True):
        self.write("etc/os-release", osrel)
        if systemd:
            self.write("usr/lib/systemd/systemd", "")
        self.stub("uname", "#!/bin/sh\necho x86_64\n")
        self.stub("systemctl", "#!/bin/sh\nexit 1\n")
        return transform.Transform(self.ctx("--transform", *argv)).preflight()[0]

    def test_refusals(self):
        self.assertIn("systemd", self.preflight("ID=artix\nID_LIKE=arch\n", systemd=False)[0])
        self.assertIn("SteamOS", self.preflight("ID=steamos\nID_LIKE=arch\n")[0])
        self.assertTrue(any("not an Arch" in x for x in self.preflight("ID=debian\n")))
        self.assertTrue(any("--accept-branch-switch" in x for x in self.preflight("ID=manjaro\nID_LIKE=arch\n")))
        self.assertTrue(any("--force-derivative" in x for x in self.preflight("ID=weird\nID_LIKE=arch\n")))
        self.assertEqual(self.preflight("ID=endeavouros\nID_LIKE=arch\n"), [])
        self.assertEqual(self.preflight("ID=cachyos\n"), [])

    def test_refused_transform_changes_nothing(self):
        self.write("etc/os-release", "ID=debian\n")
        before = self.tree()
        code, out = self.run_cli("--transform")
        self.assertEqual(code, 2, out)
        new = set(self.tree()) - set(before)
        self.assertEqual({k for k in new if not k.startswith(("run/", "var/log/sunshine/"))}, set())

    def test_low_space_refused(self):
        self.stub("df", "#!/bin/sh\necho Avail; echo 1000\n")
        self.assertTrue(any("free space" in x for x in self.preflight("ID=arch\n")))

    def finished_conversion(self, **extra):
        self.stub_state({"installed": ["base", "added-by-us", "installed-later"]})
        journal = {"id": "1", "status": "done", "done": [], "before": {"base": "1-1"}, "upgraded": {"base": "1-1"},
                   "added": ["added-by-us"], "removed": [], "saved": [], "after": {}, **extra}
        self.write("var/lib/sunshine/health/transform/journal.json", json.dumps(journal))
        self.stub("systemctl", "#!/bin/sh\nexit 0\n")

    def test_undoing_a_finished_conversion_needs_consent(self):
        self.finished_conversion()
        code, out = self.run_cli("--rollback")
        self.assertEqual(code, 2, out)
        self.assertIn("added-by-us", self.stub_state()["installed"])

    def test_rollback_keeps_what_was_installed_later(self):
        self.finished_conversion()
        code, out = self.run_cli("--rollback", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.stub_state()["installed"], ["base", "installed-later"])

    def test_rollback_is_not_stopped_by_holdpkg(self):
        """pacman --noconfirm answers the HoldPkg question with no, so the removal the user asked for would abort."""
        self.finished_conversion()
        conf = self.root / "etc/pacman.conf"
        conf.write_text(conf.read_text().replace("[options]\n", "[options]\nHoldPkg = added-by-us\n"))
        stub = (self.bin / "pacman").read_text()
        self.stub("pacman-real", stub)
        self.stub("pacman", "#!/bin/sh\ncase \"$*\" in *-R*) c=/etc/pacman.conf; [ \"$1\" != --config ] || c=$2\n"
                            f"  grep -q '^HoldPkg' \"$c\" 2>/dev/null && exit 1; [ \"$1\" = --config ] || exit 1;; esac\n"
                            f"exec {self.bin}/pacman-real \"$@\"\n")
        code, out = self.run_cli("--rollback", "--yes")
        self.assertEqual(code, 0, out)
        self.assertNotIn("added-by-us", self.stub_state()["installed"])

    def test_the_users_file_survives_an_interrupted_payload(self):
        self.write("etc/app.conf", "payload")
        self.write("etc/app.conf.pre-sunshine", "mine")
        t = transform.Transform(self.ctx("--transform"))
        t.j = {"id": "1", "pre_sunshine": []}
        t.keep_user_files()
        self.assertEqual((self.root / "etc/app.conf").read_text(), "mine")

    def test_rollback_without_conversion(self):
        self.assertEqual(self.run_cli("--rollback")[0], 2)


class HelperTests(unittest.TestCase):
    PKGS = HERE.parent

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "bin").mkdir()
        self.env = dict(os.environ, SUNSHINE_ROOT=str(self.tmp), PATH=f"{self.tmp}/bin:/usr/bin:/bin")

    def stub(self, name, text):
        p = self.tmp / "bin" / name
        p.write_text("#!/bin/sh\n" + text)
        p.chmod(0o755)

    def write(self, rel, text=""):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def run_tool(self, name, *args):
        return subprocess.run([str(self.PKGS / name / name), *args], env=self.env, capture_output=True, text=True)

    def test_dkms_rebuild_reports_failure(self):
        self.write("usr/src/foo-1.0/dkms.conf", 'PACKAGE_NAME="foo"\nPACKAGE_VERSION="1.0"\n')
        self.write("usr/lib/modules/6.1/pkgbase", "linux")
        self.write("usr/lib/modules/6.1/build/Makefile")
        self.stub("dkms", f'echo "$@" >> {self.tmp}/calls\nexit 0\n')
        self.assertEqual(self.run_tool("sunshine-dkms-rebuild").returncode, 0)
        self.assertIn("install foo/1.0 -k 6.1 --force", (self.tmp / "calls").read_text())
        self.stub("dkms", "exit 1\n")
        self.assertEqual(self.run_tool("sunshine-dkms-rebuild").returncode, 1)

    def test_boot_rebuild(self):
        self.write("usr/lib/modules/6.1/pkgbase", "linux")
        self.write("usr/lib/modules/6.1/vmlinuz", "kernel")
        old = self.write("boot/initramfs-linux.img", "old")
        (self.tmp / "var").mkdir()
        self.stub("mkinitcpio", "exit 1\n")
        r = self.run_tool("sunshine-boot-rebuild")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(old.read_text(), "old")                     # a failed build never replaces the old image
        self.assertFalse((self.tmp / "boot/vmlinuz-linux").exists())      # nor the kernel that goes with it
        self.stub("mkinitcpio", 'while [ "$1" != -g ]; do shift; done; echo new > "$2"\n')
        r = self.run_tool("sunshine-boot-rebuild")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(old.read_text(), "new\n")
        self.assertEqual((self.tmp / "boot/vmlinuz-linux").read_text(), "kernel")

    def test_snapper_tools(self):
        info = "<snapshot><date>{}</date><description>d</description>{}</snapshot>"
        long_ago, today = "2020-01-01 10:00:00", time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
        self.write(".snapshots/1/info.xml", info.format(long_ago, ""))
        self.write(".snapshots/2/info.xml", info.format(long_ago, "<cleanup>number</cleanup>"))
        self.write(".snapshots/3/info.xml", info.format(today, ""))
        (self.tmp / "top").mkdir()
        self.env["SUNSHINE_BTRFS_TOP"] = str(self.tmp / "top")
        self.stub("btrfs", "exit 0\n")
        self.stub("findmnt", "echo /@\n")
        self.stub("snapper", f'echo "$@" >> {self.tmp}/calls\n')
        r = self.run_tool("sunshine-snapper-tools", "find-old")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), ["snapshot", "1", "d"])
        self.assertEqual(self.run_tool("sunshine-snapper-tools", "delete-old").returncode, 0)
        self.assertEqual((self.tmp / "calls").read_text(), "-c root delete 1\n")
        (self.tmp / ".snapshots/1/info.xml").unlink()
        self.assertEqual(self.run_tool("sunshine-snapper-tools", "find-old").returncode, 1)

    def test_a_fresh_restore_leftover_is_not_old(self):
        (self.tmp / "top/@_backup_1").mkdir(parents=True)
        os.utime(self.tmp / "top/@_backup_1", (0, 0))          # an old directory date, as a copied subvolume has
        self.env["SUNSHINE_BTRFS_TOP"] = str(self.tmp / "top")
        self.stub("findmnt", "echo /@\n")
        show = 'case "$2" in list) echo "ID 9 gen 1 top level 5 path @_backup_1";; show) echo "  Creation time:   {}";; esac\n'
        self.stub("btrfs", show.format(time.strftime("%Y-%m-%d %H:%M:%S +0000", time.gmtime())))
        self.assertEqual(self.run_tool("sunshine-snapper-tools", "find-old").returncode, 1)
        self.stub("btrfs", show.format("2020-01-01 10:00:00 +0000"))
        r = self.run_tool("sunshine-snapper-tools", "find-old")
        self.assertIn("@_backup_1", r.stdout, r.stderr)


if __name__ == "__main__":
    unittest.main()
