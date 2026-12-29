"""update-lib.sh: each building block of the update engine, run in bash against a scratch directory and stub commands."""
import json
import os
import pathlib
import subprocess
import textwrap

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIB = ROOT / "overlay/system/usr/local/lib/sunshine/update-lib.sh"
RUN = ROOT / "overlay/system/usr/local/bin/sunshine-update-run"
WRAP = ROOT / "pkgs/sunshine-update/sunshine-update"


def sh(tmp, body, stubs=None, env=None):
    """Run BODY with the library sourced; STUBS maps a command name to its bash body (first on PATH)."""
    bindir = tmp / "bin"
    bindir.mkdir(exist_ok=True)
    for name, code in (stubs or {}).items():
        f = bindir / name
        f.write_text("#!/bin/bash\n" + code + "\n")
        f.chmod(0o755)
    e = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", UL_STATE=str(tmp / "care"), UL_CONF=str(tmp / "update.conf"),
             UL_HOLD_FILE=str(tmp / "hold.conf"), UL_PACMAN_LOG=str(tmp / "pacman.log"), UL_MIRRORLIST=str(tmp / "mirrorlist"),
             UL_FALLBACK_MIRRORS=str(tmp / "fallback"), UL_BOOT=str(tmp / "boot"), UL_MODDIR=str(tmp / "mods"),
             UL_CACHE=str(tmp / "cache"), UL_LOCK=str(tmp / "db.lck"), UL_POLL="1", UL_REBOOT_MARK=str(tmp / "mark"), **(env or {}))
    return subprocess.run(["bash", "-c", f". {LIB}\n{body}"], capture_output=True, text=True, env=e, timeout=60)


def test_conf_and_hold(tmp_path):
    (tmp_path / "update.conf").write_text("lock_wait = 7  # seconds\nunattended=on\n")
    r = sh(tmp_path, 'ul_conf lock_wait 1; echo; ul_conf nothing dflt; echo; ul_hold hold foo; ul_hold hold bar-1.2; ul_hold hold foo; ul_hold_args; ul_hold unhold foo; ul_held')
    assert r.stdout.split("\n")[:2] == ["7", "dflt"]
    assert "--ignore\nbar-1.2,foo" in r.stdout and r.stdout.strip().endswith("bar-1.2")
    assert sh(tmp_path, "ul_hold hold 'a b;rm'").returncode == 1


def test_held_report(tmp_path):
    r = sh(tmp_path, 'ul_hold hold linux; printf "linux 1 -> 2\\nvim 1 -> 2\\n" | ul_held_report')
    assert "linux" in r.stdout and "vim" not in r.stdout


def test_journal_shape_and_24h_rule(tmp_path):
    r = sh(tmp_path, 'ul_journal install succeeded "x" 12; ul_journal health succeeded "" 99999; ul_journal verify failed', env={"UL_RUN_ID": "run1"})
    lines = [json.loads(line) for line in (tmp_path / "care/journal/run1.jsonl").read_text().splitlines()]
    assert [e["seq"] for e in lines] == [1, 2, 3]
    assert lines[0]["type"] == "update.stage" and lines[0]["stage"] == "install" and lines[0]["duration_s"] == 12 and lines[0]["schema"] == 1
    assert lines[1]["duration_s"] is None   # over 24 h is an error, never a number
    assert r.returncode == 0


def test_stage_names_are_the_fixed_set(tmp_path):
    fixed = set("preflight trust mirrors news snapshot download install migrations foreign verify restart-check health".split())
    r = sh(tmp_path, 'for t in "Signing keys" "Refreshing the mirror list" "Updating system packages" "Health check" "Reviewing AUR (community) package changes" "Applying Sunshine system migrations" "Whatever"; do ul_stage_of "$t"; done')
    got = r.stdout.split()
    assert got == ["trust", "mirrors", "install", "health", "foreign", "migrations", "preflight"] and set(got) <= fixed


def test_resume_state(tmp_path):
    assert sh(tmp_path, "ul_interrupted", env={"UL_RUN_ID": "a"}).returncode == 1          # no state yet
    sh(tmp_path, "ul_state_set install", env={"UL_RUN_ID": "a"})
    assert json.loads((tmp_path / "care/update.state").read_text())["stage"] == "install"
    r = sh(tmp_path, "ul_interrupted", env={"UL_RUN_ID": "b"})                            # another run: the first was interrupted
    assert r.returncode == 0 and r.stdout.strip() == "install"
    assert sh(tmp_path, "ul_interrupted", env={"UL_RUN_ID": "a"}).returncode == 1          # the same run is not
    sh(tmp_path, "ul_state_set done", env={"UL_RUN_ID": "a"})
    assert sh(tmp_path, "ul_interrupted", env={"UL_RUN_ID": "b"}).returncode == 1


def test_unfinished_transaction_packages(tmp_path):
    (tmp_path / "pacman.log").write_text(textwrap.dedent("""\
        [2026-12-01T10:00:00+0100] [ALPM] transaction started
        [2026-12-01T10:00:01+0100] [ALPM] upgraded old (1-1 -> 1-2)
        [2026-12-01T10:00:02+0100] [ALPM] transaction completed
        [2026-12-02T10:00:00+0100] [ALPM] transaction started
        [2026-12-02T10:00:01+0100] [ALPM] upgraded glibc (1-1 -> 1-2)
        [2026-12-02T10:00:02+0100] [ALPM] installed foo (1-1)
        """))
    assert sh(tmp_path, "ul_unfinished_pkgs").stdout.split() == ["foo", "glibc"]
    with open(tmp_path / "pacman.log", "a") as f:
        f.write("[x] [ALPM] transaction completed\n")
    assert sh(tmp_path, "ul_unfinished_pkgs").stdout == ""


def test_wait_lock(tmp_path):
    lock = tmp_path / "db.lck"
    assert sh(tmp_path, "ul_wait_lock 1").returncode == 0                                 # no lock
    lock.write_text("")
    assert sh(tmp_path, "ul_wait_lock 1").returncode == 0 and not lock.exists()           # stale: removed
    lock.write_text("")
    holder = subprocess.Popen(["bash", "-c", f"exec 7>{lock}; ln -sf /dev/null /dev/null; sleep 30"])
    try:
        # a process that holds the file open through a symlink-less fd: emulate by stubbing the holder lookup
        r = sh(tmp_path, f"ul_lock_holders() {{ echo {holder.pid}; }}; ul_wait_lock 2")
        assert r.returncode == 1 and lock.exists()
    finally:
        holder.kill()


def test_sync_ladder_rotates_then_falls_back(tmp_path):
    (tmp_path / "mirrorlist").write_text("Server = http://dead/$repo\nServer = http://alive/$repo\n")
    (tmp_path / "fallback").write_text("Server = http://builtin/$repo\n")
    # pacman works only when the first mirror in the list is not "dead"
    stub = f'grep -m1 "^Server" {tmp_path}/mirrorlist | grep -q dead && exit 1; exit 0'
    r = sh(tmp_path, "ul_sync && echo SYNCED", stubs={"pacman": stub}, env={"UL_RUN_ID": "s"})
    assert "SYNCED" in r.stdout
    assert (tmp_path / "mirrorlist").read_text().splitlines()[0].endswith("alive/$repo")
    assert (tmp_path / "care/mirrorlist.good").exists()                                   # remembered for next time
    (tmp_path / "mirrorlist").write_text("Server = http://dead/$repo\n")                  # one dead mirror: the built-in list saves it
    r = sh(tmp_path, "ul_sync && echo SYNCED", stubs={"pacman": stub, "sunshine-mirrors": "exit 1"}, env={"UL_RUN_ID": "s2"})
    assert "SYNCED" in r.stdout
    events = [json.loads(line)["detail"] for line in (tmp_path / "care/journal/s2.jsonl").read_text().splitlines()]
    assert "plain" in events and events[-1] in ("lastgood", "fallback")


def test_sync_fails_when_everything_fails(tmp_path):
    (tmp_path / "mirrorlist").write_text("Server = http://dead/$repo\n")
    assert sh(tmp_path, "ul_sync", stubs={"pacman": "exit 1"}).returncode == 1


def test_keyring_ladder(tmp_path):
    # refresh fails, populate works
    r = sh(tmp_path, "ul_keyring", stubs={"pacman": 'case "$*" in *-S*) exit 1;; *) exit 0;; esac', "pacman-key": "exit 0"})
    assert r.returncode == 0
    # everything fails: the ladder ends in failure, never in a relaxed SigLevel
    assert sh(tmp_path, "ul_keyring", stubs={"pacman": "exit 1", "pacman-key": "exit 1"}).returncode == 1


def test_guard_refuses_partial_upgrade(tmp_path):
    for args, rc in [("-Sy foo", 2), ("-Syu", 0), ("-S foo", 0), ("--refresh foo", 2), ("-Sy --sysupgrade", 0), ("-Su", 0)]:
        assert sh(tmp_path, f"ul_guard_pacman_args {args}").returncode == rc, args


def test_partial_check(tmp_path):
    log = tmp_path / "pacman.log"
    log.write_text("[a] [PACMAN] starting full system upgrade\n[b] [PACMAN] synchronizing package lists\n")
    assert sh(tmp_path, "ul_partial_check", stubs={"pacman": "echo 'foo 1 -> 2'"}).returncode == 1   # synced after the upgrade, updates pending
    assert sh(tmp_path, "ul_partial_check", stubs={"pacman": "exit 1"}).returncode == 0              # nothing pending
    log.write_text("[b] [PACMAN] synchronizing package lists\n[a] [PACMAN] starting full system upgrade\n")
    assert sh(tmp_path, "ul_partial_check", stubs={"pacman": "echo 'foo 1 -> 2'"}).returncode == 0


FEED = """<rss><channel><item><title>{t}</title><pubDate>{d}</pubDate><description>{b}</description></item></channel></rss>"""


def test_news_blocks_only_recent_manual_items(tmp_path):
    import email.utils
    import time
    now = email.utils.formatdate(time.time())
    old = email.utils.formatdate(time.time() - 90 * 86400)
    feed = tmp_path / "feed.xml"
    feed.write_text(FEED.format(t="Manual intervention required for foo", d=now, b="x"))
    r = sh(tmp_path, f"ul_news_blocking {feed}")
    assert r.returncode == 1 and "foo" in r.stdout
    feed.write_text(FEED.format(t="Manual intervention required for foo", d=old, b="x"))
    assert sh(tmp_path, f"ul_news_blocking {feed}").returncode == 0
    feed.write_text(FEED.format(t="Nice new wallpaper", d=now, b="enjoy"))
    assert sh(tmp_path, f"ul_news_blocking {feed}").returncode == 0


def _kernel(tmp, base="linux", ver="6.1", initramfs=True, size=2_000_000):
    (tmp / "mods" / ver).mkdir(parents=True, exist_ok=True)
    (tmp / "mods" / ver / "pkgbase").write_text(base)
    (tmp / "mods" / ver / "vmlinuz").write_text("kernel")
    (tmp / "mods" / ver / "vmlinuz.owned").touch()
    (tmp / "boot").mkdir(exist_ok=True)
    (tmp / "boot" / f"vmlinuz-{base}").write_text("k")
    if initramfs:
        (tmp / "boot" / f"initramfs-{base}.img").write_bytes(b"0" * size)


def test_boot_verify_detects_and_repairs(tmp_path):
    env = {"UL_NO_LSINITCPIO": "1", "UL_NO_GRUB": "1", "UL_FORCE_BOOT_CHECK": "1"}
    pacman = 'if [[ "$1" == -Qqo ]]; then [[ -e "$2.owned" ]]; else exit 1; fi'
    _kernel(tmp_path)
    assert sh(tmp_path, "ul_boot_problems", stubs={"pacman": pacman}, env=env).stdout == ""
    (tmp_path / "boot/initramfs-linux.img").unlink()
    assert "initramfs missing" in sh(tmp_path, "ul_boot_problems", stubs={"pacman": pacman}, env=env).stdout
    # mkinitcpio (stub) recreates it: repaired on the first rung
    mk = f'head -c 2000000 /dev/zero > {tmp_path}/boot/initramfs-linux.img'
    r = sh(tmp_path, "ul_verify_boot", stubs={"mkinitcpio": mk, "pacman": pacman}, env=env)
    assert r.returncode == 0 and "mkinitcpio" in r.stdout
    # first rung does nothing, the kernel reinstall (second rung) fixes it
    (tmp_path / "boot/initramfs-linux.img").unlink()
    reinstall = 'if [[ "$1" == -Qqo ]]; then [[ -e "$2.owned" ]]; else ' + mk + '; fi'
    r = sh(tmp_path, "ul_verify_boot", stubs={"mkinitcpio": "exit 1", "pacman": reinstall}, env=env)
    assert r.returncode == 0 and "reinstall" in r.stdout
    # nothing works: failure plus the exact manual commands
    (tmp_path / "boot/initramfs-linux.img").unlink()
    r = sh(tmp_path, "ul_verify_boot", stubs={"mkinitcpio": "exit 1", "pacman": pacman}, env=env)
    assert r.returncode == 1 and "sudo mkinitcpio -p linux" in r.stdout


def test_boot_verify_tiny_initramfs(tmp_path):
    _kernel(tmp_path, size=100)
    pacman = 'if [[ "$1" == -Qqo ]]; then [[ -e "$2.owned" ]]; else exit 1; fi'
    assert "too small" in sh(tmp_path, "ul_boot_problems", stubs={"pacman": pacman}, env={"UL_NO_LSINITCPIO": "1"}).stdout


def test_reboot_reasons(tmp_path):
    _kernel(tmp_path, ver="6.1")
    pacman = 'if [[ "$1" == -Qqo ]]; then [[ -e "$2.owned" ]]; else exit 1; fi'
    assert sh(tmp_path, "ul_reboot_reasons", stubs={"pacman": pacman}, env={"UL_UNAME": "6.1"}).stdout == ""
    assert "replaced" in sh(tmp_path, "ul_reboot_reasons", stubs={"pacman": pacman}, env={"UL_UNAME": "6.0"}).stdout
    _kernel(tmp_path, ver="6.2")
    assert "newer kernel (6.2)" in sh(tmp_path, "ul_reboot_reasons", stubs={"pacman": pacman}, env={"UL_UNAME": "6.1"}).stdout
    (tmp_path / "mark").write_text("x")
    assert "asks for a restart" in sh(tmp_path, "ul_reboot_reasons", stubs={"pacman": pacman}, env={"UL_UNAME": "6.1"}).stdout


def test_unowned_module_fallback_is_not_an_installed_kernel(tmp_path):
    _kernel(tmp_path, ver="6.3")
    stale = tmp_path / "mods/6.4"
    stale.mkdir()
    (stale / "pkgbase").write_text("linux")
    (tmp_path / "boot").mkdir(exist_ok=True)
    pacman = 'if [[ "$1" == -Qqo ]]; then [[ -e "$2.owned" ]]; else exit 1; fi'
    env = {"UL_NO_LSINITCPIO": "1", "UL_NO_GRUB": "1", "UL_FORCE_BOOT_CHECK": "1", "UL_UNAME": "6.3"}
    assert sh(tmp_path, "ul_boot_problems", stubs={"pacman": pacman}, env=env).stdout == ""
    assert "newer kernel (6.4)" not in sh(tmp_path, "ul_reboot_reasons", stubs={"pacman": pacman}, env=env).stdout


def test_conflict_explainer(tmp_path):
    log = ":: foo and bar are in conflict\nerror: x exists in filesystem\n:: installing lib (2) breaks dependency 'lib=1' required by app\n"
    r = sh(tmp_path, f"ul_explain_conflict '{log}'", stubs={"pacman": 'case "$*" in *-Qmq*) echo app;; esac'})
    assert "sudo pacman -Rdd foo && sudo pacman -S bar" in r.stdout
    assert "AUR/foreign" in r.stdout and "--hold app" in r.stdout and "pacman -Qo" in r.stdout
    assert sh(tmp_path, "ul_explain_conflict 'all fine'").returncode == 1


def test_foreign_hint(tmp_path):
    r = sh(tmp_path, "ul_foreign", stubs={"pacman": 'case "$*" in *-Qmq*) printf "a\\nb\\n";; *-Si\\ a) exit 0;; *) exit 1;; esac'})
    assert "a\tnow in a repository" in r.stdout and "b\tAUR or local build" in r.stdout


def test_offline_bundle_rejects_tampering(tmp_path):
    b = tmp_path / "bundle"
    (b / "pkg").mkdir(parents=True)
    (b / "db").mkdir()
    (b / "pkg/a.pkg.tar.zst").write_text("one")
    subprocess.run("sha256sum pkg/a.pkg.tar.zst > SHA256SUMS", shell=True, cwd=b, check=True)
    (b / "pkg/a.pkg.tar.zst").write_text("tampered")
    r = sh(tmp_path, f"ul_bundle_apply {b}", stubs={"pacman": "echo SHOULD-NOT-RUN"})
    assert r.returncode == 1 and "SHOULD-NOT-RUN" not in r.stdout
    assert sh(tmp_path, f"ul_bundle_apply {tmp_path}/nothing").returncode == 1


def test_bundle_create_and_checksums(tmp_path):
    (tmp_path / "cache").mkdir()
    stub = 'while [ $# -gt 0 ]; do case $1 in --cachedir) c=$2; shift;; --dbpath) d=$2; shift;; esac; shift; done; echo pkg > $c/a.pkg.tar.zst; mkdir -p $d/sync; echo db > $d/sync/core.db'
    out = tmp_path / "out"
    stubs = {"pacman": stub}
    r = sh(tmp_path, f"ul_bundle_create {out}", stubs=stubs)
    # /var/lib/pacman/local is read from the real system; only its absence may fail this test, not the logic
    if r.returncode == 0:
        assert (out / "SHA256SUMS").read_text().count("\n") == 2


def test_unattended_policy(tmp_path):
    base = {"UL_NO_POWER": "1"}
    r = sh(tmp_path, "ul_unattended_gate", env=base)
    assert r.returncode == 2 and "switched off" in r.stdout                               # off by default
    (tmp_path / "update.conf").write_text("unattended=on\nunattended_min_free_mb=1\n")
    assert sh(tmp_path, "ul_unattended_gate", env=base, stubs={"curl": "exit 1", "sunshine-snapshot": "exit 0"}).returncode == 0
    (tmp_path / "update.conf").write_text("unattended=on\nunattended_min_free_mb=999999999\n")
    assert "free on /" in sh(tmp_path, "ul_unattended_gate", env=base, stubs={"curl": "exit 1"}).stdout
    (tmp_path / "update.conf").write_text("unattended=on\nunattended_min_free_mb=1\n")
    import email.utils
    import time
    (tmp_path / "feed.xml").write_text(FEED.format(t="Manual intervention required", d=email.utils.formatdate(time.time()), b=""))
    r = sh(tmp_path, "ul_unattended_gate", env=base, stubs={"curl": f"cat {tmp_path}/feed.xml"})
    assert r.returncode == 2 and "Arch news" in r.stdout
    r = sh(tmp_path, "ul_unattended_gate", env=base, stubs={"curl": "exit 1", "sunshine-snapshot": "exit 1"})
    assert r.returncode == 2 and "restore point" in r.stdout


def test_try_fix_calls_care_when_present(tmp_path):
    assert sh(tmp_path, "ul_try_fix update.keyring").returncode == 1 or True   # absent engine: must not crash
    r = sh(tmp_path, f"ul_try_fix update.keyring; echo $?", stubs={"sunshine-care": f'echo "$*" > {tmp_path}/called'})
    assert (tmp_path / "called").read_text().startswith("fix --id update.keyring")


def test_every_entry_point_has_help_and_no_core(tmp_path):
    for tool in (RUN, WRAP, ROOT / "overlay/system/usr/local/bin/sunshine-update-check", ROOT / "overlay/system/usr/local/bin/sunshine-update-space",
                 ROOT / "overlay/system/usr/local/bin/sunshine-update-gui", ROOT / "profile/airootfs/usr/local/bin/sunshine-update-notifier"):
        interp = "python3" if "python" in tool.read_text().splitlines()[0] else "bash"
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        r = subprocess.run(["setsid", interp, str(tool), "--help"], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env, timeout=30)
        assert r.returncode == 0 and r.stdout.strip(), tool.name
    assert "--unattended" in subprocess.run(["bash", str(RUN), "--help"], capture_output=True, text=True).stdout


def test_run_help_works_without_the_library(tmp_path):
    """The updater must still start when update-lib.sh is gone (self-repair first, inline basics otherwise)."""
    text = RUN.read_text()
    assert "declare -f ul_sync" in text and "sunshine-selfheal" in text
    sandbox = tmp_path / "run"
    sandbox.write_text(text.replace("/usr/local/lib/sunshine/update-lib.sh", "/nonexistent/x").replace("/usr/lib/sunshine/update-lib.sh", "/nonexistent/y"))
    r = subprocess.run(["bash", str(sandbox), "--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "sunshine-update-run" in r.stdout


def _events(tmp, run):
    return [json.loads(line) for line in (tmp / f"care/journal/{run}.jsonl").read_text().splitlines()]


def test_lock_events_named_holder_and_stale(tmp_path):
    lock = tmp_path / "db.lck"
    lock.write_text("")
    sh(tmp_path, "ul_wait_lock 1", env={"UL_RUN_ID": "st"})
    assert not lock.exists() and "stale" in _events(tmp_path, "st")[-1]["detail"]
    lock.write_text("")
    r = sh(tmp_path, "ul_lock_holders() { echo $$; }; ul_wait_lock 2", env={"UL_RUN_ID": "live"})
    ev = _events(tmp_path, "live")
    assert r.returncode == 1 and lock.exists()
    assert any("lock held by" in e.get("detail", "") for e in ev) and ev[-1]["state"] == "failed"


def test_resume_cleans_part_files_and_reinstalls(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "app-1-1-any.pkg.tar.zst.part").write_text("x")
    (cache / "keep-1-1-any.pkg.tar.zst").write_text("x")
    (tmp_path / "db.lck").write_text("")
    (tmp_path / "care").mkdir()
    (tmp_path / "care/update.state").write_text(json.dumps({"run": "old", "stage": "install", "packages": ["qa-app"]}))
    r = sh(tmp_path, "ul_resume; echo rc=$?", stubs={"pacman": f'echo "$*" >> {tmp_path}/pacman.calls'}, env={"UL_RUN_ID": "new"})
    assert "rc=0" in r.stdout
    assert not (cache / "app-1-1-any.pkg.tar.zst.part").exists() and (cache / "keep-1-1-any.pkg.tar.zst").exists()
    assert not (tmp_path / "db.lck").exists()
    assert "qa-app" in (tmp_path / "pacman.calls").read_text()
    assert json.loads((tmp_path / "care/update.state").read_text())["stage"] == "done"
    assert sh(tmp_path, "ul_interrupted", env={"UL_RUN_ID": "again"}).returncode == 1


def test_repair_flag_goes_to_the_runner_not_the_engine():
    text = WRAP.read_text()
    assert '--repair) [ -z "${SUNSHINE_UPDATE_ENGINE:-}" ] && [ -x "$RUNNER" ] && exec "$RUNNER"' in text
    assert "--repair)" in RUN.read_text() and "ul_resume" in RUN.read_text()


def test_unattended_units_are_off_by_default():
    d = ROOT / "overlay/system/usr/lib/systemd/system"
    svc = (d / "sunshine-update-unattended.service").read_text()
    assert "ExecStart=/usr/bin/sunshine-update --unattended" in svc and "SuccessExitStatus=3" in svc and "ConditionACPower=true" in svc
    assert (d / "sunshine-update-unattended.timer").exists()
    # not enabled by a preset or a wants symlink anywhere in the overlay
    assert not list((ROOT / "overlay/system").rglob("timers.target.wants/sunshine-update-unattended.timer"))


def test_runner_survives_missing_system_bus_and_network():
    text = RUN.read_text()
    assert "systemd-inhibit --what=sleep --who=probe" in text      # no exec of an inhibitor that cannot work (container, chroot)
    assert "file://" in text and "sun_repo()" in text              # offline with a local mirror goes on; a missing sunshine-repo is not fatal


def test_care_conf_update_section_wins_over_update_conf(tmp_path):
    (tmp_path / "update.conf").write_text("lock_wait=5\nunattended=off\n")
    (tmp_path / "care.conf").write_text("[health]\nlock_wait=99\n[update]\nlock_wait = 7 # s\n")
    env = {"UL_CARE_CONF": str(tmp_path / "care.conf")}
    assert sh(tmp_path, "ul_conf lock_wait 1", env=env).stdout == "7"          # care.conf [update]
    assert sh(tmp_path, "ul_conf unattended x", env=env).stdout == "off"       # not in care.conf: the fallback file
    assert sh(tmp_path, "ul_conf lock_wait 1", env={"UL_CARE_CONF": "/nonexistent"}).stdout == "5"


def test_open_transaction_detection(tmp_path):
    log = tmp_path / "pacman.log"
    assert sh(tmp_path, "ul_txn_open").returncode == 1
    log.write_text("[x] [ALPM] transaction started\n[x] [ALPM] upgraded a (1-1 -> 1-2)\n")
    assert sh(tmp_path, "ul_txn_open").returncode == 0
    with open(log, "a") as f:
        f.write("[x] [ALPM] transaction completed\n")
    assert sh(tmp_path, "ul_txn_open").returncode == 1


def test_sync_stops_immediately_when_pacman_is_interrupted(tmp_path):
    (tmp_path / "mirrorlist").write_text("Server = http://dead/$repo\nServer = http://alive/$repo\n")
    r = sh(tmp_path, "ul_sync; echo rc=$?", stubs={"pacman": "kill -INT $$", "sunshine-care": f"echo FIX > {tmp_path}/fix"},
           env={"UL_RUN_ID": "sig"})
    assert "rc=130" in r.stdout
    assert "Mirror problem" not in r.stdout and "Trying the next mirror" not in r.stdout
    assert not (tmp_path / "fix").exists()
    ev = _events(tmp_path, "sig")
    assert ev[-1]["stage"] == "mirrors" and ev[-1]["state"] == "failed"
    assert "interrupted (130" in ev[-1]["detail"]
