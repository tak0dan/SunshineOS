import importlib.util
import pathlib
import shlex
import signal
import subprocess
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test"))
SPEC = importlib.util.spec_from_file_location("install_matrix_runner", ROOT / "test/run_install_matrix.py")
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


def result(code):
    return subprocess.CompletedProcess([], code, "", "")


def verifier_source(command):
    return shlex.split(command)[2]


def test_expected_negative_cases_require_the_expected_message_and_no_disk_changes():
    assert RUNNER.expected_failure(
        {"expected": "failure", "reason": "empty-password"},
        result(1), "ERROR: Empty password.", "disk-before", "disk-before",
    )
    assert RUNNER.expected_failure(
        {"expected": "failure", "reason": "empty-password"},
        result(1), "ERROR: Empty secret file: /tmp/password", "disk-before", "disk-before",
    )
    assert RUNNER.expected_failure(
        {"expected": "failure", "reason": "disk-too-small"},
        result(1), "ERROR: /dev/vda is too small:", "disk-before", "disk-before",
    )


def test_negative_case_fails_if_installer_succeeds_writes_disk_or_reports_wrong_error():
    case = {"expected": "failure", "reason": "empty-password"}
    assert not RUNNER.expected_failure(case, result(0), "Empty password.", "same", "same")
    assert not RUNNER.expected_failure(case, result(1), "other error", "same", "same")
    assert not RUNNER.expected_failure(case, result(1), "Empty password.", "before", "after")
    assert not RUNNER.expected_failure(
        {"expected": "success", "reason": "empty-password"}, result(1), "Empty password.", "same", "same",
    )


def test_disk_write_counters_cover_target_writes_after_the_first_mebibyte(monkeypatch):
    responses = iter(("  0 0 4096 1 0 0 0 0 0 0 0 0 0 0 0 0 0", "0 0 4096 1 1 0 8 2 0 0 0 0 0 0 0 0 0"))

    def fake_guest(env, command):
        assert command == "cat /sys/block/vda/stat"
        return subprocess.CompletedProcess([], 0, next(responses), "")

    monkeypatch.setattr(RUNNER, "guest", fake_guest)
    before = RUNNER.disk_write_stats({})
    after = RUNNER.disk_write_stats({})
    assert before == "0 0"
    assert after == "1 8"
    assert not RUNNER.expected_failure(
        {"expected": "failure", "reason": "empty-password"},
        result(1), "Empty password.", before, after,
    )


def test_disk_write_counter_read_failure_is_not_treated_as_no_writes(monkeypatch):
    monkeypatch.setattr(
        RUNNER, "guest", lambda env, command: subprocess.CompletedProcess([], 1, "", "ssh failed"),
    )
    assert RUNNER.disk_write_stats({}) == ""


def test_termination_signal_becomes_an_exception_so_case_cleanup_runs():
    import pytest

    with pytest.raises(KeyboardInterrupt, match="received signal"):
        RUNNER.interrupt(signal.SIGTERM, None)


def test_install_command_timeout_has_host_side_transport_margin():
    item = {
        "password": "special", "encryption": "on", "moons": "luna,io",
        "sun": "betelgeuse", "filesystem": "btrfs", "swap": "file",
    }
    password, command = RUNNER.install_command(item)
    assert password == RUNNER.PASS["special"]
    assert "SUNSHINE_MOONS='luna,io'" in command
    assert "SUNSHINE_SWAP=swap" in command
    assert f"timeout {RUNNER.INSTALL_TIMEOUT}s sunshine-install" in command
    assert RUNNER.INSTALL_SSH_TIMEOUT > RUNNER.INSTALL_TIMEOUT


def test_secret_file_command_preserves_printf_and_shell_metacharacters(tmp_path):
    secret_path = tmp_path / "matrix password"
    injected_path = tmp_path / "injected"
    secret = f"test!@#$%^&*' $(touch {injected_path})"
    command = RUNNER.secret_file_command(str(secret_path), secret)

    subprocess.run(["bash", "-c", command], check=True)

    assert secret_path.read_text() == secret
    assert not injected_path.exists()


def test_btrfs_install_verification_mounts_the_home_subvolume(monkeypatch):
    commands = []

    def fake_guest(env, command):
        commands.append(command)
        return result(0)

    monkeypatch.setattr(RUNNER, "guest", fake_guest)
    case = {
        "id": "case-0001",
        "encryption": "off", "filesystem": "btrfs", "firmware": "uefi",
        "sun": "sol", "moons": "none",
    }
    assert RUNNER.verify({}, case).returncode == 0
    assert 'mount -o subvol=@home "$ROOTDEV" "$MNT/home"' in verifier_source(commands[0])


def test_encrypted_install_verification_reuses_live_root_mapping(monkeypatch):
    commands = []

    def fake_guest(env, command):
        commands.append(command)
        return result(0)

    monkeypatch.setattr(RUNNER, "guest", fake_guest)
    case = {
        "id": "case-0002",
        "encryption": "on", "filesystem": "ext4", "firmware": "uefi",
        "sun": "sol", "moons": "none",
    }
    assert RUNNER.verify({}, case).returncode == 0
    source = verifier_source(commands[0])
    assert 'cryptsetup open /dev/vda2 "$MAPPER"' in source
    assert 'ROOTDEV="/dev/mapper/$MAPPER"' in source
    assert 'cryptsetup close "$MAPPER"' in source
    assert "cryptsetup status cryptroot" in source
    assert "cryptroot does not map the test target" in source


def test_harness_error_is_recorded_retried_and_does_not_abort_the_matrix(monkeypatch, tmp_path):
    def broken(*_args):
        raise RuntimeError("no ssh")

    results = tmp_path / "results.jsonl"
    monkeypatch.setattr(RUNNER, "run_case", broken)
    assert not RUNNER.attempt_case(None, {"id": "case-0001"}, 0, results)
    assert RUNNER.passed_ids(results) == set()
    monkeypatch.setattr(RUNNER, "run_case", lambda *_args: True)
    assert RUNNER.attempt_case(None, {"id": "case-0001"}, 0, results)
    assert RUNNER.passed_ids(results) == {"case-0001"}


def test_positive_case_requires_installed_target_boot(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(RUNNER, "RUN_ROOT", tmp_path / "runs")
    monkeypatch.setattr(RUNNER, "LOG_ROOT", tmp_path / "logs")
    monkeypatch.setattr(RUNNER.time, "sleep", lambda _: None)
    monkeypatch.setattr(RUNNER, "qvm", lambda *_args, **_kwargs: result(0))

    def fake_guest(_env, command, timeout=0):
        if "tail -n 5 /tmp/matrix-install.log" in command:
            return subprocess.CompletedProcess([], 0, "SUNSHINE_INSTALL_OK", "")
        return result(0)

    monkeypatch.setattr(RUNNER, "guest", fake_guest)
    monkeypatch.setattr(RUNNER, "run_install", lambda env, command, case: fake_guest(env, command))
    monkeypatch.setattr(RUNNER, "verify", lambda *_args: result(0))
    monkeypatch.setattr(
        RUNNER, "probe_installed_boot",
        lambda env, case, password, luks, artifact_dir, **_kwargs:
        calls.append((case["sun"], password, luks, artifact_dir.name)) or True,
    )
    case = {
        "id": "case-0003", "disk_size": "40", "encryption": "off", "expected": "success",
        "filesystem": "ext4", "firmware": "uefi", "moons": "none", "password": "short",
        "sun": "sol", "swap": "none",
    }
    assert RUNNER.run_case(tmp_path / "test.iso", case, 0)
    assert calls == [("sol", RUNNER.PASS["short"], "matrix-luks-pass", "case-0003-installed")]


def test_expected_negative_case_never_reboots_target(monkeypatch, tmp_path):
    monkeypatch.setattr(RUNNER, "RUN_ROOT", tmp_path / "runs")
    monkeypatch.setattr(RUNNER, "LOG_ROOT", tmp_path / "logs")
    monkeypatch.setattr(RUNNER.time, "sleep", lambda _: None)
    monkeypatch.setattr(RUNNER, "qvm", lambda *_args, **_kwargs: result(0))
    monkeypatch.setattr(RUNNER, "disk_write_stats", lambda _env: "0 0")
    monkeypatch.setattr(RUNNER, "guest", lambda _env, _command, **_kwargs:
                        subprocess.CompletedProcess([], 1, "Empty password.", ""))
    monkeypatch.setattr(RUNNER, "run_install", lambda env, command, case: RUNNER.guest(env, command))
    monkeypatch.setattr(RUNNER, "probe_installed_boot", lambda *_args, **_kwargs: False)
    case = {
        "id": "case-0004", "disk_size": "40", "encryption": "off", "expected": "failure",
        "filesystem": "ext4", "firmware": "bios", "moons": "none", "password": "empty",
        "reason": "empty-password", "sun": "sol", "swap": "none",
    }
    assert RUNNER.run_case(tmp_path / "test.iso", case, 0)


def test_vm_slot_lock_serialises_each_case_with_other_agents(monkeypatch, tmp_path):
    import fcntl

    lock = tmp_path / "slot.lock"
    monkeypatch.setenv("SUNSHINE_VM_SLOT_LOCK", str(lock))
    seen = []

    def run(*_args):
        with lock.open() as other:
            try:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                seen.append("free")
            except BlockingIOError:
                seen.append("held")
        return True

    monkeypatch.setattr(RUNNER, "run_case", run)
    assert RUNNER.attempt_case(None, {"id": "case-0001"}, 0, None)
    assert seen == ["held"]
    monkeypatch.delenv("SUNSHINE_VM_SLOT_LOCK")
    assert RUNNER.attempt_case(None, {"id": "case-0001"}, 0, None)
    assert seen == ["held", "free"]


def test_second_guest_needs_low_load_and_free_ram(monkeypatch):
    monkeypatch.setenv("QVM_MEM", "3072")
    monkeypatch.setattr(RUNNER.os, "getloadavg", lambda: (3.0, 5.0, 5.0))
    monkeypatch.setattr("builtins.open", lambda *a, **k: __import__("io").StringIO("MemAvailable:    8388608 kB\n"))
    assert RUNNER.second_guest_ok()           # 8 GiB free >= 3 GiB guest + 3 GiB host
    monkeypatch.setattr(RUNNER.os, "getloadavg", lambda: (11.0, 5.0, 5.0))
    assert not RUNNER.second_guest_ok()       # load 11 >= 10
    monkeypatch.setattr(RUNNER.os, "getloadavg", lambda: (3.0, 5.0, 5.0))
    monkeypatch.setattr("builtins.open", lambda *a, **k: __import__("io").StringIO("MemAvailable:    4194304 kB\n"))
    assert not RUNNER.second_guest_ok()       # 4 GiB free < 6


def test_pool_runs_every_case_once_on_one_guest_when_the_host_is_busy(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(RUNNER, "attempt_case", lambda iso, case, *a: seen.append(case["id"]) or case["id"] != "c3")
    cases = [{"id": f"c{i}"} for i in range(5)]
    locks = (tmp_path / "vm.lock", tmp_path / "vm2.lock")
    passed, failed = RUNNER.run_pool("iso", cases, 1, None, False, locks, ok_for_second=lambda: False, sleep=lambda s: None)
    assert (passed, failed) == (4, 1) and sorted(seen) == [c["id"] for c in cases]


def test_pool_uses_both_guests_when_the_host_allows(monkeypatch, tmp_path):
    import threading
    barrier, names = threading.Barrier(2, timeout=5), []

    def fake(iso, case, *a):
        names.append(threading.current_thread().name)
        barrier.wait()          # only passes when two cases are in flight at once
        return True

    monkeypatch.setattr(RUNNER, "attempt_case", fake)
    cases = [{"id": "a"}, {"id": "b"}]
    locks = (tmp_path / "vm.lock", tmp_path / "vm2.lock")
    assert RUNNER.run_pool("iso", cases, 1, None, False, locks, ok_for_second=lambda: True) == (2, 0)
    assert len(set(names)) == 2


def poll_reply(rc="", vda=100, cpu=1000, size=10, log="==> Formatting\n"):
    return subprocess.CompletedProcess([], 0, f"rc={rc}\nvda={vda}\ncpu={cpu}\nsize={size}\n--LOG--\n{log}", "")


def watch(replies, case=None, stall=100, poll_s=10, cap=10**6, host=lambda env: None):
    """Drive run_install with scripted guest replies and a fake clock that advances one poll interval per sleep."""
    clock = {"t": 0}
    steps = iter(replies)

    def fake_poll(env, command, timeout=0):
        if command is RUNNER.POLL_COMMAND:
            return next(steps)
        return subprocess.CompletedProcess([], 0, "ps output", "")

    RUNNER.STALL_SECONDS, RUNNER.POLL_SECONDS, old = stall, poll_s, (RUNNER.STALL_SECONDS, RUNNER.POLL_SECONDS)
    try:
        return RUNNER.run_install({}, "sunshine-install", case or {"sun": "sol"}, poll=fake_poll,
                                  sleep=lambda s: clock.update(t=clock["t"] + s), clock=lambda: clock["t"], host=host)
    finally:
        RUNNER.STALL_SECONDS, RUNNER.POLL_SECONDS = old


def test_parse_poll_and_phase():
    state = RUNNER.parse_poll(poll_reply(rc="0", log="==> Formatting\nCopying\n✔ Copying Sunshine OS to disk\nlast line\n").stdout)
    assert (state["rc"], state["vda"], state["cpu"], state["size"]) == ("0", 100, 1000, 10)
    assert RUNNER.phase_of(state["log"]) == "✔ Copying Sunshine OS to disk"
    assert RUNNER.phase_of("") == "(no output)"


def test_slow_but_alive_install_finishes_without_stalling():
    # the log never grows for 20 polls (200 s > stall 100 s) but the disk keeps being written: alive
    replies = [poll_reply(vda=100 + 50 * i) for i in range(20)] + [poll_reply(rc="0", vda=5000)]
    done = watch(replies)
    assert done.returncode == 0 and done.phase == "==> Formatting"


def test_hung_install_fails_early_with_the_step_name_and_evidence():
    log = "==> Configuring installed system\nConfiguring the installed system ...\n"
    done = watch([poll_reply(log=log)] * 40)
    assert done.returncode == 125 and done.phase == "Configuring the installed system ..."
    assert "stalled" in done.stderr and "ps output" in done.stderr


def test_unreachable_guest_is_reported_as_such():
    bad = subprocess.CompletedProcess([], 255, "", "refused")
    done = watch([poll_reply()] + [bad] * 40)
    assert done.returncode == 126 and "guest unreachable" in done.stderr


def test_unanswering_guest_whose_qemu_is_busy_is_not_declared_dead():
    """s2-02f: ssh timed out in the banner exchange for 1231 s while the guest was most likely just starved; qemu's own CPU/IO says so."""
    bad = subprocess.CompletedProcess([], 255, "", "Connection timed out during banner exchange")
    ticks = iter(range(10**6))
    busy = lambda env: (next(ticks) * 1000, 0)          # 1000 jiffies per 10 s poll = a full core
    done = watch([poll_reply()] + [bad] * 40 + [poll_reply(rc="0", vda=9999)], host=busy)
    assert done.returncode == 0
    idle = lambda env: (5, 0)                           # qemu does nothing: really gone
    done = watch([poll_reply()] + [bad] * 40, host=idle)
    assert done.returncode == 126 and "qemu CPU" in done.stderr


def test_host_activity_reads_the_qemu_process(tmp_path):
    import os
    (tmp_path / "pid").write_text(str(os.getpid()))
    jiffies, io = RUNNER.host_activity({"SUNSHINE_QVM": str(tmp_path)})
    assert jiffies >= 0 and io > 0
    assert RUNNER.host_activity({"SUNSHINE_QVM": str(tmp_path / "nope")}) is None


def test_hard_cap_stops_a_busy_install(monkeypatch):
    monkeypatch.setattr(RUNNER, "INSTALL_TIMEOUT", 50)
    done = watch([poll_reply(vda=100 + 50 * i, size=10 + i) for i in range(40)])
    assert done.returncode == 124 and "hard cap" in done.stderr


def test_failed_case_row_carries_the_detail(monkeypatch, tmp_path):
    monkeypatch.setattr(RUNNER, "run_case", lambda *_a: RUNNER.FAIL_INFO.update({"c1": "phase=install; stalled"}) or False)
    results = tmp_path / "r.jsonl"
    assert not RUNNER.attempt_case(None, {"id": "c1"}, 0, results)
    assert "phase=install; stalled" in __import__("json").loads(results.read_text())["detail"]


def test_failure_transcript_command_is_valid_shell():
    """An apostrophe inside the single-quoted echo once made bash fail and the whole failure transcript was lost."""
    import re, subprocess, pathlib
    source = (pathlib.Path(__file__).with_name("run_install_matrix.py")).read_text()
    line = next(l for l in source.splitlines() if "cat /tmp/matrix-install.log 2>/dev/null; echo;" in l)
    command = re.search(r'guest\(env, "(.*)"\)', line).group(1)
    assert subprocess.run(["bash", "-n", "-c", command]).returncode == 0


def test_verification_unmount_waits_for_a_transient_holder(tmp_path):
    """s2-04e: `umount $MNT/boot/efi` said 'target is busy' once after a good install; the check now retries, then names the holders."""
    script = RUNNER.verification_script({"id": "x", "sun": "sol", "moons": "none", "filesystem": "ext4", "firmware": "bios", "encryption": "off"})
    body = shlex.split(script)[2]
    start = body.index("unmount() {")
    function = body[start:body.index("\n", body.index("fuser", start))]
    count = tmp_path / "n"
    for name, text in {
        "umount": f'#!/bin/bash\nn=$(cat {count} 2>/dev/null || echo 0); echo $((n+1)) > {count}; [ "$n" -ge 2 ]\n',
        "sleep": "#!/bin/bash\nexit 0\n",
        "fuser": "#!/bin/bash\necho holder-pid >&2\n",
    }.items():
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin"}
    ok = subprocess.run(["bash", "-c", function + '\nunmount /m'], capture_output=True, text=True, env=env)
    assert ok.returncode == 0 and count.read_text().strip() == "3"
    (tmp_path / "umount").write_text("#!/bin/bash\nexit 32\n")
    bad = subprocess.run(["bash", "-c", function + '\nunmount /m'], capture_output=True, text=True, env=env)
    assert bad.returncode == 32 and "holders" in bad.stderr and "holder-pid" in bad.stderr


def test_devloop_lays_the_tree_over_the_installer_source_and_refuses_a_missing_sun(monkeypatch, tmp_path):
    monkeypatch.setenv("QVM_COW_TREE", str(tmp_path))
    monkeypatch.setattr(RUNNER, "RUN_ROOT", tmp_path / "runs")
    monkeypatch.setattr(RUNNER, "LOG_ROOT", tmp_path / "logs")
    monkeypatch.setattr(RUNNER.time, "sleep", lambda _: None)
    monkeypatch.setattr(RUNNER, "qvm", lambda *_args, **_kwargs: result(0))
    monkeypatch.setattr(RUNNER.boot_metrics, "save", lambda *_args: None)
    installs = []
    monkeypatch.setattr(RUNNER, "run_install", lambda *_args: installs.append(1))
    monkeypatch.setattr(RUNNER, "guest", lambda _env, command, timeout=0: result(1 if "test -f /run/archiso/airootfs/usr/share/sunshine/flavors/ferruginea.json" in command else 0))
    case = {"id": "case-0004", "disk_size": "40", "encryption": "off", "expected": "success", "filesystem": "btrfs",
            "firmware": "uefi", "moons": "none", "password": "short", "sun": "ferruginea", "swap": "none"}
    assert not RUNNER.run_case(tmp_path / "test.iso", case, 0)
    assert "findmnt" in RUNNER.DEVLOOP_SRC_PREP and "lowerdir=$up:/run/archiso/airootfs" in RUNNER.DEVLOOP_SRC_PREP
    assert not installs and "neither the ISO nor the tree" in (tmp_path / "logs/case-0004.log").read_text()
