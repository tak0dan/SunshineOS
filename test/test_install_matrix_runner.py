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
