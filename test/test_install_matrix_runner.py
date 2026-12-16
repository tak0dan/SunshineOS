import importlib.util
import pathlib
import shlex
import subprocess


ROOT = pathlib.Path(__file__).resolve().parents[1]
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
