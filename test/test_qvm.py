import importlib.util
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sunshine_qvm", ROOT / "test/qvm.py")
QVM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(QVM)


def test_type_text_sends_the_full_special_password_at_a_safe_cadence(monkeypatch):
    sent, delays = [], []
    monkeypatch.setattr(QVM, "send", sent.append)
    monkeypatch.setattr(QVM.time, "sleep", delays.append)

    QVM.type_text("test!@#$%^&*")

    assert sent == [
        ["t"], ["e"], ["s"], ["t"],
        ["shift", "1"], ["shift", "2"], ["shift", "3"], ["shift", "4"],
        ["shift", "5"], ["shift", "6"], ["shift", "7"], ["shift", "8"],
    ]
    assert delays == [QVM.TEXT_KEY_DELAY] * 12


def test_qvm_disk_size_defaults_to_80g_and_rejects_malformed_sizes(tmp_path, monkeypatch):
    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setattr(QVM, "alive", lambda: False)
    calls = []
    monkeypatch.setattr(QVM.subprocess, "run", lambda args, **kwargs: calls.append(args))
    monkeypatch.setenv("QVM_DISK_SIZE", "20G")
    monkeypatch.setenv("QVM_RESET_DISK", "1")
    monkeypatch.setattr(QVM.pathlib.Path, "write_bytes", lambda *_: 1)
    QVM.start("/tmp/test.iso", True)
    assert calls[1][-1] == "20G"
    assert "id=net0" in calls[3][calls[3].index("-device") + 1]

    monkeypatch.setenv("QVM_DISK_SIZE", "20T; rm -rf /")
    try:
        QVM.start("/tmp/test.iso", True)
    except SystemExit as exc:
        assert "invalid QVM_DISK_SIZE" in str(exc)
    else:
        raise AssertionError("malformed disk size accepted")


def test_qvm_refuses_to_replace_a_existing_disk_without_reset_opt_in(tmp_path, monkeypatch):
    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setattr(QVM, "alive", lambda: False)
    (tmp_path / "key").touch()
    (tmp_path / "target.qcow2").write_bytes(b"preserve")
    monkeypatch.setattr(QVM.subprocess, "run", lambda *_args, **_kwargs: None)
    try:
        QVM.start("/tmp/test.iso", True)
    except SystemExit as exc:
        assert "refusing to replace existing target disk" in str(exc)
    else:
        raise AssertionError("existing disk was not protected")
    assert (tmp_path / "target.qcow2").read_bytes() == b"preserve"


def _fake_desktop(monkeypatch, ssh_results):
    typed, sent, results = [], [], iter(ssh_results)
    monkeypatch.setattr(QVM, "send", sent.append)
    monkeypatch.setattr(QVM, "type_text", typed.append)
    monkeypatch.setattr(QVM.time, "sleep", lambda s: None)
    monkeypatch.setattr(QVM, "wait_ssh", lambda s: next(results))
    return typed, sent


def test_live_ssh_retries_a_missed_terminal_click_on_the_live_session(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    typed, sent = _fake_desktop(monkeypatch, [False, True])
    QVM.live_ssh()
    assert len(typed) == 4
    assert typed[0::2] == ["konsole", "konsole"]
    assert all(t.startswith("curl -s 10.0.2.2:") for t in typed[1::2])
    assert sent[0] == ["alt", "spc"] and sent[1] == ["ret"]
    typed, _ = _fake_desktop(monkeypatch, [False] * QVM.LIVE_SSH_ATTEMPTS)
    with pytest.raises(SystemExit, match="no ssh"):
        QVM.live_ssh()
    assert len(typed) == 2 * QVM.LIVE_SSH_ATTEMPTS


def test_user_ssh_never_retypes_the_password(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    typed, _ = _fake_desktop(monkeypatch, [False])
    with pytest.raises(SystemExit, match="no ssh"):
        QVM.live_ssh("secret")
    assert typed.count("secret\n") == 1
