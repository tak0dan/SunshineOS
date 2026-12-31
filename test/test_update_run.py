"""sunshine-update-run: the pre-update checks (news and NVIDIA pair) behave as before, with stubbed curl and pacman."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "overlay/system/usr/local/bin/sunshine-update-run")


def functions():
    text = Path(SCRIPT).read_text()
    start = text.index("arch_news() {")
    end = text.index("arch_news\nsay \"Checking for updates\"")
    return text[start:end]


def from_lib(name):
    text = Path(os.path.join(ROOT, "overlay/system/usr/local/lib/sunshine/update-lib.sh")).read_text()
    start = text.index(f"{name}() {{")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError(name)


FEED = """<rss><channel><title>Arch Linux: Recent news updates</title>
<item><title>%s</title><pubDate>%s</pubDate><description>%s</description></item></channel></rss>"""


class Checks(unittest.TestCase):
    def run_bash(self, body, feed="", installed="", stdin=""):
        with tempfile.TemporaryDirectory() as d:
            bindir = os.path.join(d, "bin"); os.mkdir(bindir)
            Path(d, "feed").write_text(feed)
            Path(d, "installed").write_text(installed)
            stubs = {
                "curl": f'#!/bin/sh\n[ -s {d}/feed ] && cat {d}/feed || exit 22\n',
                "pacman": f'#!/bin/sh\ncase "$1" in -Q) sed "s/$/ 1.0-1/" {d}/installed;; -Qq) if [ -n "$2" ]; then grep -qx "$2" {d}/installed; else cat {d}/installed; fi;; *) exit 1;; esac\n',
            }
            pf = os.path.join(ROOT, "BUILDING_MATERIALS/newpkgs/sunshine-preflight/bin/sunshine-preflight")
            stubs["sunshine-preflight"] = f'#!/bin/sh\nexec /usr/bin/python3 {pf} "$@"\n'     # the tool of this tree, never the one installed on the host
            for name, code in stubs.items():
                path = os.path.join(bindir, name); Path(path).write_text(code); os.chmod(path, 0o755)
            script = ('say() { echo "SAY $*"; }; bad() { echo "BAD $*"; }; finish() { echo "FINISH $1"; exit "$1"; }\n'
                      'ul_journal() { :; }\nY=; B=; N=\n' + from_lib("ul_news_blocking") + "\n" + functions() + body)
            r = subprocess.run(["bash", "-c", script], input=stdin, capture_output=True, text=True,
                               env={"PATH": bindir + ":/usr/bin:/bin"})
            return r

    def test_headlines_listed(self):
        feed = FEED % ("Qt update", "Mon, 01 Jan 2024 00:00:00 +0000", "nothing special")
        r = self.run_bash("arch_news\n", feed=feed)
        self.assertIn("Latest Arch Linux news", r.stdout)
        self.assertIn("Qt update", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_offline_feed_is_not_fatal(self):
        r = self.run_bash("arch_news; echo DONE\n", feed="")
        self.assertIn("DONE", r.stdout)

    def test_recent_manual_intervention_asks_and_stops_on_no(self):
        import email.utils, datetime
        now = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
        feed = FEED % ("glibc: manual intervention required", now, "do it before upgrading")
        r = self.run_bash("arch_news; echo CONTINUED\n", feed=feed, stdin="n\n")
        self.assertIn("may need your action", r.stdout)
        self.assertIn("FINISH 0", r.stdout)
        self.assertNotIn("CONTINUED", r.stdout)

    def test_recent_manual_intervention_continues_on_yes(self):
        import email.utils, datetime
        now = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
        feed = FEED % ("glibc: manual intervention required", now, "x")
        r = self.run_bash("arch_news; echo CONTINUED\n", feed=feed, stdin="y\n")
        self.assertIn("CONTINUED", r.stdout)

    def test_old_intervention_news_is_ignored(self):
        feed = FEED % ("old: manual intervention required", "Mon, 01 Jan 2024 00:00:00 +0000", "x")
        r = self.run_bash("arch_news; echo CONTINUED\n", feed=feed)
        self.assertIn("CONTINUED", r.stdout)
        self.assertNotIn("may need your action", r.stdout)

    def test_nvidia_kernel_without_driver_blocks(self):
        r = self.run_bash('nvidia_pair_check "linux\nfoo"; echo PASSED\n', installed="linux\nnvidia-open\n")
        self.assertIn("BAD linux would update without nvidia-open", r.stdout)
        self.assertIn("FINISH 1", r.stdout)
        self.assertNotIn("PASSED", r.stdout)

    def test_nvidia_pair_together_passes(self):
        r = self.run_bash('nvidia_pair_check "linux\nnvidia-open"; echo PASSED\n', installed="linux\nnvidia-open\n")
        self.assertIn("PASSED", r.stdout)

    def test_no_nvidia_installed_skips(self):
        r = self.run_bash('nvidia_pair_check "linux"; echo PASSED\n', installed="linux\n")
        self.assertIn("PASSED", r.stdout)

    def test_script_runs_one_doctor_pass_and_fetches_news_once(self):
        text = Path(SCRIPT).read_text()
        self.assertEqual(len(re.findall(r"archlinux\.org/feeds/news/", text)), 1)
        self.assertEqual(text.count("sunshine-doctor --fix"), 1)          # one repairing pass ...
        self.assertEqual(text.count("sunshine-doctor --before-update"), 1)   # ... and one quick look before the update

    def test_aur_updates_do_not_accept_builds_without_review(self):
        text = Path(SCRIPT).read_text()
        aur = text[text.index('aurh=$(command -v paru'):text.index('\nsay "Tidying up"')]
        self.assertIn('--review', aur)
        self.assertNotIn('--noconfirm', aur)
        self.assertIn('AUR', aur)


class UpdateFinished(unittest.TestCase):
    """B4 of research/240: the update's own doctor --fix installed a package after the last full upgrade; the doctor then said 'partially upgraded'."""
    def test_marker_line_makes_both_partial_upgrade_checks_quiet(self):
        text = Path(SCRIPT).read_text()
        m = re.search(r"^mark_update_finished\(\) \{.*?^\}\n", text, re.S | re.M)
        self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as d:
            log = Path(d, "pacman.log")
            log.write_text("[t] [PACMAN] starting full system upgrade\n[t] [PACMAN] synchronizing package lists\n[t] [ALPM] upgraded a (1 -> 2)\n")
            bindir = Path(d, "bin"); bindir.mkdir()
            (bindir / "pacman").write_text("#!/bin/sh\nexit 0\n"); (bindir / "pacman").chmod(0o755)
            subprocess.run(["bash", "-c", m.group(0) + "\nmark_update_finished"], env={"PATH": f"{bindir}:/usr/bin:/bin", "SUNSHINE_PACMAN_LOG": str(log)}, check=True)
            lines = log.read_text().splitlines()
            self.assertIn("[SUNSHINE] update finished", lines[-1])
            doctor = (Path(ROOT) / "profile/airootfs/usr/local/bin/sunshine-doctor").read_text()
            awk = re.search(r"awk '(/synchronizing.*?)' /var/log/pacman.log", doctor).group(1)
            r = subprocess.run(["awk", awk, str(log)])
            self.assertEqual(r.returncode, 1)          # exit !bad: no partial upgrade


class RestorePoints(unittest.TestCase):
    """B6 of research/210: the first update left 49 restore points although 20 are kept; the doctor then complained."""
    def run_fn(self, fstype, conf_exists):
        text = Path(SCRIPT).read_text()
        m = re.search(r"^trim_restore_points\(\) \{.*?^\}\n", text, re.S | re.M)
        self.assertIsNotNone(m, "sunshine-update-run has no trim_restore_points")
        with tempfile.TemporaryDirectory() as d:
            bindir = Path(d, "bin"); bindir.mkdir()
            (bindir / "findmnt").write_text(f"#!/bin/sh\necho {fstype}\n")
            (bindir / "snapper").write_text(f'#!/bin/sh\necho "$@" >> {d}/calls\n')
            for f in bindir.iterdir():
                f.chmod(0o755)
            conf = Path(d, "root"); conf.touch() if conf_exists else None
            r = subprocess.run(["bash", "-c", 'ok() { echo "OK $*"; }\n' + m.group(0) + "\ntrim_restore_points"],
                               env={"PATH": f"{bindir}:/usr/bin:/bin", "SUNSHINE_SNAPPER_CONF": str(conf)}, capture_output=True, text=True)
            calls = Path(d, "calls").read_text().splitlines() if Path(d, "calls").exists() else []
        return r, calls

    def test_btrfs_with_snapper_is_cleaned_to_the_configured_limit(self):
        r, calls = self.run_fn("btrfs", True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, ["-c root cleanup number"])

    def test_other_systems_are_left_alone(self):
        for fstype, conf in (("ext4", True), ("btrfs", False)):
            r, calls = self.run_fn(fstype, conf)
            self.assertEqual((r.returncode, calls), (0, []))




class OneRestorePoint(unittest.TestCase):
    def test_the_run_marks_its_session_for_the_snapshot_hook(self):
        text = Path(SCRIPT).read_text()
        self.assertIn("export SUNSHINE_ONE_RESTORE_POINT=1", text)
        self.assertIn("rm -f /run/sunshine/restore-point-session", text)


class FinishedBeforeHealth(unittest.TestCase):
    def test_the_marker_is_written_before_the_health_check_runs(self):
        text = Path(SCRIPT).read_text()
        a = text.index('say "Health check"')
        self.assertIn("mark_update_finished", text[a - 300:a])


class HeaderOnce(unittest.TestCase):
    def test_the_header_is_not_printed_again_after_the_inhibit_restart(self):
        import pathlib
        text = (pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-update-run").read_text()
        i = text.index('say "Sunshine OS update"')
        self.assertIn('[ -n "${SUN_INHIBITED:-}" ] || {', text[i - 200:i])


class MdMonitor(unittest.TestCase):
    def test_the_array_monitor_has_an_alert_command(self):
        import pathlib
        p = pathlib.Path(__file__).resolve().parent.parent / "overlay/system/etc/systemd/system/mdmonitor.service.d/sunshine.conf"
        text = p.read_text()
        self.assertIn("--program=", text)
        self.assertRegex(text, r"(?m)^ExecStart=$")


class PreflightUpdateList(unittest.TestCase):
    """checkupdates runs once; its result is handed to sunshine-preflight (no second checkupdates inside preflight)."""
    def run_it(self, checks):
        import tempfile
        from pathlib import Path
        text = Path(SCRIPT).read_text()
        block = text[text.index("UPDATE_LIST=; UPDATE_LIST_SET="):text.index("# every blocker must be overruled")]
        with tempfile.TemporaryDirectory() as d:
            bindir = os.path.join(d, "bin"); os.mkdir(bindir)
            checks_file = os.path.join(d, "checks"); Path(checks_file).write_text(checks)
            def put(name, body):
                p = os.path.join(bindir, name); Path(p).write_text(body); os.chmod(p, 0o755)
            put("sudo", '#!/bin/bash\nwhile [ "$1" = -u ]; do shift 2; done\nexec "$@"\n')
            put("checkupdates", f'#!/bin/bash\necho call >> "{d}/checkupdates.calls"\ncat "{checks_file}"\n')
            put("sunshine-preflight", f'#!/bin/bash\n{{ for a in "$@"; do printf "%s|" "$a"; done; echo; }} >> "{d}/preflight.calls"\ncase " $* " in *" --json "*) echo \'{{"checks": []}}\';; esac\nexit 0\n')
            script = f'REAL_USER=nobody\nSAY=; bad() {{ echo "BAD $*"; }}; loc() {{ printf "%s" "$*"; }}\n{block}\nrun_preflight; echo rc=$?\npreflight_blockers; echo blockers=$?\nrun_preflight\n'
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                               env={"PATH": bindir + ":/usr/bin:/bin"}, timeout=20)
            calls = Path(d, "checkupdates.calls").read_text().splitlines() if Path(d, "checkupdates.calls").exists() else []
            pf = [line.rstrip("|").split("|") for line in Path(d, "preflight.calls").read_text().splitlines()] if Path(d, "preflight.calls").exists() else []
        return r, calls, pf

    def test_list_is_fetched_once_and_passed_as_one_updates_argument(self):
        r, calls, pf = self.run_it("linux 6.1 -> 6.2\nnvidia-open 1 -> 2\n")
        self.assertIn("rc=0", r.stdout)
        self.assertEqual(len(calls), 1)
        self.assertEqual(pf[0], ["--updates", "linux", "nvidia-open"])
        self.assertEqual(pf[1], ["check", "--json", "--updates", "linux", "nvidia-open"])
        self.assertEqual(pf[2], pf[0])

    def test_no_updates_still_stops_preflight_from_running_checkupdates(self):
        r, calls, pf = self.run_it("")
        self.assertEqual(len(calls), 1)
        self.assertEqual(pf[0], ["--updates", "__sunshine_no_updates__"])


class SelfUpdateSync(unittest.TestCase):
    def run_self_update(self, sync_rc):
        import tempfile
        from pathlib import Path
        text = Path(SCRIPT).read_text()
        block = text[text.index("base_adoption_args() {"):text.index("\noffer_report()")]
        with tempfile.TemporaryDirectory() as d:
            script = f'''
say() {{ echo "SAY $*"; }}; bad() {{ echo "BAD $*"; }}; ok() {{ echo "OK $*"; }}; loc() {{ printf "%s" "$*"; }}
ul_sync() {{ echo ULSYNC; return {sync_rc}; }}
pacman() {{ echo "PACMAN $*"; return 1; }}
SELF=/nonexistent; SELF_HASH=x; SUN_ARGS=()
{block}
self_update; echo rc=$?
'''
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                               env={"PATH": "/usr/bin:/bin", "SUNSHINE_IN_RESCUE": ""}, timeout=20)
        return r

    def test_self_update_uses_the_retry_ladder(self):
        import os
        if os.path.isdir("/run/archiso"):
            self.skipTest("live session")
        r = self.run_self_update(1)
        self.assertIn("ULSYNC", r.stdout)
        self.assertIn("tries again", r.stdout)
        self.assertNotIn("PACMAN -Sy", r.stdout)
        self.assertIn("rc=0", r.stdout)
        r = self.run_self_update(0)
        self.assertIn("ULSYNC", r.stdout)
        self.assertNotIn("PACMAN -Sy", r.stdout)
        self.assertNotIn("BAD", r.stdout)


class AurFailures(unittest.TestCase):
    """the AUR step never ends the update: a network error (told by paru's text or by the probe) is tried again, a declined question or
    a failed build is not, and an unanswered question becomes No"""

    def run_aur(self, paru, curl_rc=0, env=None):
        import tempfile
        from pathlib import Path
        text = Path(SCRIPT).read_text()
        block = text[text.index("AUR_NETWORK_FAILED="):text.index("# preinstalled packages are one-time copies")]
        with tempfile.TemporaryDirectory() as d:
            bindir = os.path.join(d, "bin"); os.mkdir(bindir)
            def put(name, body):
                p = os.path.join(bindir, name); Path(p).write_text(body); os.chmod(p, 0o755)
            put("sudo", '#!/bin/bash\nwhile [ "$1" = -u ]; do shift 2; done\nexec "$@"\n')
            put("paru", f'#!/bin/bash\necho "$*" >> "{d}/paru.calls"\nn=$(wc -l < "{d}/paru.calls")\n{paru}\n')
            put("curl", f'#!/bin/bash\necho "$*" >> "{d}/curl.calls"\nexit {curl_rc}\n')
            script = f'''
say() {{ echo "SAY $*"; }}; bad() {{ echo "BAD $*"; }}; loc() {{ printf "%s" "$*"; }}
finish() {{ echo "FINISH $1"; exit "$1"; }}
ul_journal() {{ printf "%s|%s|%s|%s\\n" "$1" "$2" "$3" "$4" >> "{d}/journal"; }}
REAL_USER=sunshine; UNATTENDED=
aurh=$(command -v paru)
{block}
echo "AF=${{AUR_NETWORK_FAILED:-}} AD=${{AUR_DECLINED:-}}"
'''
            full = {"PATH": bindir + ":/usr/bin:/bin", "SUNSHINE_AUR_BACKOFF": "0", "SUNSHINE_PROMPT_POLL": "1", **(env or {})}
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=full, timeout=60)
            j = Path(d, "journal").read_text() if Path(d, "journal").exists() else ""
            calls = len(Path(d, "paru.calls").read_text().splitlines()) if Path(d, "paru.calls").exists() else 0
        return r, j, calls

    RESET = 'echo "error: error sending request for url (https://aur.archlinux.org/rpc) Connection reset by peer" >&2; exit 1'

    def test_reset_by_peer_is_tried_again_and_then_succeeds(self):
        r, j, calls = self.run_aur(f'[ "$n" -ge 2 ] && exit 0; {self.RESET}')
        self.assertEqual(calls, 2)
        self.assertIn("network error, trying again (1/3)", r.stdout)
        self.assertIn("AF= AD=", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_network_error_that_stays_is_skipped_after_three_tries_without_ending_the_update(self):
        r, j, calls = self.run_aur(self.RESET)
        self.assertEqual(calls, 3)
        self.assertIn("AUR step skipped: network error", r.stdout)
        self.assertNotIn("FINISH", r.stdout)
        self.assertIn("AF=1", r.stdout)
        self.assertIn("foreign|failed|AUR unreachable|", j)
        self.assertEqual(r.returncode, 0)

    def test_tries_follow_the_setting(self):
        r, j, calls = self.run_aur(self.RESET, env={"SUNSHINE_AUR_TRIES": "2"})
        self.assertEqual(calls, 2)

    def test_a_declined_question_is_not_tried_again_and_does_not_end_the_update(self):
        r, j, calls = self.run_aur('echo "Proceed with installation? [y/N] n"; exit 1')
        self.assertEqual(calls, 1)
        self.assertIn("AUR changes were not accepted", r.stdout)
        self.assertNotIn("FINISH", r.stdout)
        self.assertIn("AD=1", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_a_failed_build_is_not_tried_again(self):
        r, j, calls = self.run_aur('echo "error: failed to build foo-git: ==> ERROR: A failure occurred in build()." >&2; exit 1')
        self.assertEqual(calls, 1)
        self.assertIn("AD=1", r.stdout)

    def test_probe_alone_marks_a_network_failure(self):
        r, j, calls = self.run_aur("exit 1", curl_rc=1)
        self.assertEqual(calls, 3)
        self.assertIn("AF=1", r.stdout)

    def test_no_aur_updates_is_quiet(self):
        r, j, calls = self.run_aur("exit 0", curl_rc=1)
        self.assertNotIn("BAD", r.stdout)
        self.assertIn("AF= AD=", r.stdout)

    def test_unanswered_question_is_reminded_then_treated_as_no(self):
        import time
        t0 = time.time()
        r, j, calls = self.run_aur('printf "Proceed with installation? [y/N] "; sleep 40; exit 0',
                                   env={"SUNSHINE_PROMPT_TIMEOUT": "4", "SUNSHINE_PROMPT_REMIND": "2"})
        self.assertLess(time.time() - t0, 30)
        self.assertEqual(calls, 1)
        self.assertIn("treated as No", r.stdout)
        self.assertIn("Still waiting for your answer", r.stderr)
        self.assertIn("AD=1", r.stdout)
        self.assertNotIn("FINISH", r.stdout)

    def test_a_slow_build_without_a_question_is_never_cut_off(self):
        r, j, calls = self.run_aur('echo "building foo..."; sleep 6; exit 0', env={"SUNSHINE_PROMPT_TIMEOUT": "2", "SUNSHINE_PROMPT_REMIND": "1"})
        self.assertIn("AF= AD=", r.stdout)
        self.assertNotIn("treated as No", r.stdout)

    def test_the_exit_status_says_the_run_had_warnings(self):
        text = Path(SCRIPT).read_text()
        self.assertIn('[ -z "$AUR_NETWORK_FAILED$AUR_DECLINED" ] || run_rc=1', text)


class ReadOnlyUsr(unittest.TestCase):
    """s2-26 (Betelgeuse): pacman checks free space before its pre-transaction hooks, so a read-only /usr must be opened by the updater itself."""

    def test_usr_is_opened_before_every_transaction_and_closed_on_exit(self):
        text = Path(SCRIPT).read_text()
        self.assertIn('"$USR_RO" open', text)
        self.assertIn("usr_close; progress RESULT", text)
        before_su = text[:text.index("cmd=(pacman -Su")]
        self.assertTrue(before_su.rstrip().endswith("usr_open   # the 99 hook closed it after the last transaction"))
        self.assertLess(text.index("\nusr_open\nul_keyring"), text.index("cmd=(pacman -Su"))

    def test_helpers_open_and_close_through_the_tool(self):
        text = Path(SCRIPT).read_text()
        start = text.index("USR_RO=")
        block = text[start:text.index("self_update() {", start)]
        with tempfile.TemporaryDirectory() as d:
            tool = Path(d, "ro")
            tool.write_text(f'#!/bin/sh\necho "$1" >> {d}/calls\n'); tool.chmod(0o755)
            env = {"PATH": "/usr/bin:/bin", "SUNSHINE_READONLY": str(tool)}
            subprocess.run(["bash", "-c", block + "\nusr_close; usr_open; usr_close"], env=env, check=True)
            self.assertEqual(Path(d, "calls").read_text().split(), ["open", "close"])


def script_func(name):
    text = Path(SCRIPT).read_text()
    start = text.index(f"{name}() {{")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError(name)


class NetworkWait(unittest.TestCase):
    """before the health check: wait for the network (bounded), then ask only a person at a terminal"""

    def run_gate(self, online_after, tty, stdin="", yes=False, secs=0):
        # online_after: sun_online succeeds from that call number on (0 = never)
        with tempfile.TemporaryDirectory() as d:
            body = (f'calls={d}/n; echo 0 > $calls\n'
                    f'sun_online() {{ local n=$(( $(cat $calls) + 1 )); echo $n > $calls; [ {online_after} -gt 0 ] && [ $n -ge {online_after} ]; }}\n'
                    f'loc() {{ printf "%s" "$*"; }}\nhave_tty() {{ {"true" if tty else "false"}; }}\n'
                    + script_func("net_wait_once") + "\n" + script_func("wait_for_network") + "\nwait_for_network; echo RC=$?\n")
            env = {"PATH": "/usr/bin:/bin", "SUNSHINE_NETWAIT_SECS": str(secs)}
            if yes:
                env["SUNSHINE_ASSUME_YES"] = "1"
            r = subprocess.run(["bash", "-c", body.replace("\\n", "\n")], input=stdin, capture_output=True, text=True, env=env, timeout=60)
            return r.stdout, int(Path(d, "n").read_text())

    def test_online_at_once_prints_nothing_and_checks_once(self):
        out, n = self.run_gate(1, True)
        self.assertEqual((out.strip(), n), ("RC=0", 1))

    def test_comes_up_during_the_wait(self):
        out, _ = self.run_gate(2, True, secs=30)
        self.assertIn("Waiting for the network", out)
        self.assertTrue(out.strip().endswith("RC=0"))
        self.assertNotIn("No internet yet", out)

    def test_yes_waits_then_runs_anyway_without_asking(self):
        out, _ = self.run_gate(0, True, yes=True)
        self.assertNotIn("No internet yet", out)
        self.assertTrue(out.strip().endswith("RC=0"))

    def test_no_tty_never_asks_or_hangs(self):
        out, _ = self.run_gate(0, False)
        self.assertNotIn("No internet yet", out)
        self.assertTrue(out.strip().endswith("RC=0"))

    def test_prompt_skip_run_and_wait(self):
        out, _ = self.run_gate(0, True, stdin="s")
        self.assertIn("[W]ait more", out); self.assertTrue(out.strip().endswith("RC=1"))
        out, _ = self.run_gate(0, True, stdin="r")
        self.assertTrue(out.strip().endswith("RC=0"))
        out, _ = self.run_gate(3, True, stdin="\nw", secs=0)      # Enter/w = wait more, the network arrives on the 3rd check
        self.assertTrue(out.strip().endswith("RC=0"))
        self.assertEqual(out.count("No internet yet"), 2)

    def test_closed_input_runs_the_check_instead_of_looping(self):
        out, _ = self.run_gate(0, True, stdin="")
        self.assertTrue(out.strip().endswith("RC=0"))

    def test_health_step_uses_the_gate(self):
        text = Path(SCRIPT).read_text()
        self.assertIn('if wait_for_network; then /usr/local/bin/sunshine-doctor --fix --quiet', text)


class ServiceRestartOffer(unittest.TestCase):
    """after the update: the restart question never hangs, --yes spares the session, a terminal sees what each group does"""

    def run_offer(self, tty, stdin="", yes=False):
        with tempfile.TemporaryDirectory() as d:
            stub = Path(d, "services")
            stub.write_text("#!/bin/bash\ncase \"$*\" in\n"
                            "'list --mark') echo 'cups.service'; echo 'dbus-broker.service'; exit 10 ;;\n"
                            "'list --kind') printf 'cups.service\\tsafe\\ndbus-broker.service\\tsession\\n' ;;\n"
                            "restart) echo RESTARTED ;;\nesac\n")
            stub.chmod(0o755)
            body = (f'SERVICES={stub}\nloc() {{ printf "%s" "$*"; }}\nsay() {{ echo "== $*"; }}\nbad() {{ echo "BAD $*"; }}\n'
                    f'have_tty() {{ {"true" if tty else "false"}; }}\n' + script_func("offer_service_restart") + "\noffer_service_restart; echo RC=$?\n")
            env = {"PATH": "/usr/bin:/bin"}
            if yes:
                env["SUNSHINE_ASSUME_YES"] = "1"
            r = subprocess.run(["bash", "-c", body], input=stdin, capture_output=True, text=True, env=env, timeout=20)
            return r.stdout

    def test_no_terminal_defaults_to_no_with_one_line(self):
        out = self.run_offer(False)
        self.assertNotIn("RESTARTED", out)
        self.assertIn("not restarted (no terminal to ask)", out)
        self.assertIn("sunshine-update again in a terminal, or restart the computer", out)
        self.assertTrue(out.strip().endswith("RC=0"))

    def test_closed_input_on_a_terminal_defaults_to_no(self):
        out = self.run_offer(True, stdin="")
        self.assertNotIn("RESTARTED", out)
        self.assertIn("were not restarted", out)

    def test_yes_restarts_safe_ones_and_names_what_was_skipped_and_why(self):
        out = self.run_offer(True, yes=True)
        self.assertIn("RESTARTED", out)
        self.assertIn("would end your session", out)
        self.assertIn("dbus-broker.service", out.split("would end your session")[1])
        self.assertIn("only the services that do not end your session: cups.service", out)

    def test_yes_without_a_terminal_still_spares_the_session(self):
        out = self.run_offer(False, yes=True)
        self.assertIn("RESTARTED", out)
        self.assertIn("would end your session", out)

    def test_terminal_shows_both_groups_then_asks(self):
        out = self.run_offer(True, stdin="y\n")
        self.assertIn("without ending your session", out)
        self.assertIn("would end your session", out)
        self.assertIn('"$(loc "Restart these services now?") [y/N] "', Path(SCRIPT).read_text())   # read -p shows it on a terminal only
        self.assertIn("RESTARTED", out)
        self.assertNotIn("RESTARTED", self.run_offer(True, stdin="n\n"))

    def test_helper_marks_session_services(self):
        text = Path(SCRIPT).read_text()
        self.assertIn('"$SERVICES" list --kind', text)


if __name__ == "__main__":
    unittest.main()
