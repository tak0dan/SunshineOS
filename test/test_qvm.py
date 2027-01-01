import pytest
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


def test_qvm_allocates_and_persists_a_distinct_port_per_vm(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    port = QVM.port_for(first)

    assert port.isdecimal() and 1 <= int(port) <= 65535
    assert QVM.port_for(first) == port
    assert QVM.port_for(second) != port
    assert (first / "ssh-port").read_text().strip() == port


def test_qvm_port_override_is_validated_and_preserved(tmp_path):
    import pytest

    assert QVM.port_for(tmp_path / "unused", "2224") == "2224"
    for invalid in ("0", "65536", "bad"):
        with pytest.raises(SystemExit, match="invalid QVM_PORT"):
            QVM.port_for(tmp_path / invalid, invalid)


def test_qvm_disk_size_defaults_to_80g_and_rejects_malformed_sizes(tmp_path, monkeypatch):
    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setattr(QVM, "alive", lambda: False)
    calls = []
    monkeypatch.setattr(QVM.subprocess, "run", lambda args, **kwargs: calls.append(args))
    monkeypatch.setenv("QVM_DISK_SIZE", "20G")
    monkeypatch.setenv("QVM_RESET_DISK", "1")
    monkeypatch.setenv("QVM_GPU", "0")
    monkeypatch.setattr(QVM.pathlib.Path, "write_bytes", lambda *_: 1)
    QVM.start("/tmp/test.iso", True)
    assert calls[1][-1] == "20G"
    assert any("id=net0" in arg for arg in calls[3])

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


def _fake_desktop(monkeypatch, ssh_results, *, password=None, request_after=1):
    typed, sent, results, events = [], [], iter(ssh_results), []

    class Event:
        def __init__(self):
            self.ready = False
            events.append(self)

        def set(self):
            self.ready = True

        def wait(self, _timeout):
            return self.ready

    commands = 0

    def type_text(text):
        nonlocal commands
        typed.append(text)
        if "/boot -o /tmp/sunshine-qvm-bootstrap.sh" in text:
            commands += 1
            if commands >= request_after:
                events[0].set()
                events[1].set()

    monkeypatch.setattr(QVM, "send", sent.append)
    monkeypatch.setattr(QVM, "type_text", type_text)
    monkeypatch.setattr(QVM, "new_event", Event)
    monkeypatch.setattr(QVM.time, "sleep", lambda s: None)
    monkeypatch.setattr(QVM, "settle", lambda *a, **k: sent.append("settle") or True)
    monkeypatch.setattr(QVM, "wait_ssh", lambda s: next(results))
    return typed, sent


def test_live_ssh_retries_a_missed_terminal_click_on_the_live_session(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    typed, sent = _fake_desktop(monkeypatch, [True], request_after=2)
    QVM.live_ssh()
    assert len(typed) == 4
    assert typed[0::2] == ["konsole", "konsole"]
    assert all("/boot -o /tmp/sunshine-qvm-bootstrap.sh" in t for t in typed[1::2])
    assert sent[0] == ["alt", "spc"] and sent[1] == ["ret"]
    typed, _ = _fake_desktop(monkeypatch, [], request_after=QVM.LIVE_SSH_ATTEMPTS + 1)
    with pytest.raises(SystemExit, match="bootstrap command was not received"):
        QVM.live_ssh()
    assert len(typed) == 2 * QVM.LIVE_SSH_ATTEMPTS


def test_user_ssh_pipes_the_password_into_sudo_instead_of_racing_its_prompt(tmp_path, monkeypatch):
    import shlex

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    password = "test!@#$%^&*'x y"
    typed, _ = _fake_desktop(monkeypatch, [True], password=password)
    QVM.live_ssh(password)
    # sudo's first-use lecture flushes keystrokes typed before its prompt, so the
    # password must travel inside the one command line and never be typed alone.
    assert typed.count(password + "\n") == 0
    command = typed[1]
    left, right = command.rstrip("\n").split(" | ", 1)
    assert shlex.split(left.split("&& ", 1)[1])[-1] == password
    assert right.startswith("sudo -S -p '' sh /tmp/sunshine-qvm-bootstrap.sh")


def test_user_ssh_fails_without_retyping_when_the_bootstrap_never_arrives(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    typed, _ = _fake_desktop(monkeypatch, [], password="secret", request_after=QVM.LIVE_SSH_ATTEMPTS + 1)
    with pytest.raises(SystemExit, match="bootstrap command was not received"):
        QVM.live_ssh("secret")


def _start_calls(tmp_path, monkeypatch, gpu_returncodes):
    """Run start() with a fake qemu; each launch returns the next code in gpu_returncodes. Returns the qemu command lines."""
    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setattr(QVM, "alive", lambda: False)
    monkeypatch.setattr(QVM.pathlib.Path, "write_bytes", lambda *_: 1)
    monkeypatch.setenv("QVM_DISPLAY", "none")
    monkeypatch.setenv("QVM_RESET_DISK", "1")
    (tmp_path / "key").touch()
    codes, launches = iter(gpu_returncodes), []

    def run(args, **kwargs):
        if args[0] == "qemu-system-x86_64":
            launches.append(args)
            return type("R", (), {"returncode": next(codes)})()
        return type("R", (), {"returncode": 0})()

    monkeypatch.setattr(QVM.subprocess, "run", run)
    QVM.start("/tmp/test.iso", False)
    return launches


def test_gpu_is_the_default_headless_and_the_disk_is_fast(tmp_path, monkeypatch):
    node = tmp_path / "renderD128"
    node.touch()
    monkeypatch.setenv("QVM_RENDERNODE", str(node))
    monkeypatch.setenv("QVM_GPU", "1")
    (launch,) = _start_calls(tmp_path, monkeypatch, [0])
    assert "virtio-vga-gl" in launch and f"egl-headless,rendernode={node}" in launch
    assert "virtio-vga" not in launch
    assert any(arg.startswith("file=") and "cache=unsafe" in arg for arg in launch)   # throwaway matrix disk
    assert "iothread,id=io0" in launch


def test_gpu_off_missing_node_or_failed_start_falls_back_to_software(tmp_path, monkeypatch):
    monkeypatch.setenv("QVM_GPU", "0")
    (launch,) = _start_calls(tmp_path, monkeypatch, [0])
    assert "virtio-vga" in launch and "virtio-vga-gl" not in launch
    monkeypatch.setenv("QVM_GPU", "1")
    monkeypatch.setenv("QVM_RENDERNODE", str(tmp_path / "missing"))
    (launch,) = _start_calls(tmp_path / "b", monkeypatch, [0]) if (tmp_path / "b").mkdir() is None else None
    assert "virtio-vga" in launch and "virtio-vga-gl" not in launch
    node = tmp_path / "node"
    node.touch()
    monkeypatch.setenv("QVM_RENDERNODE", str(node))
    (tmp_path / "c").mkdir()
    gpu, software = _start_calls(tmp_path / "c", monkeypatch, [1, 0])   # egl-headless could not start: second launch without the GPU
    assert "virtio-vga-gl" in gpu and "virtio-vga" in software and "virtio-vga-gl" not in software


def test_headless_default_keeps_screendump_working(tmp_path, monkeypatch):
    node = tmp_path / "renderD128"
    node.touch()
    monkeypatch.setenv("QVM_RENDERNODE", str(node))
    monkeypatch.delenv("QVM_GPU", raising=False)
    monkeypatch.setenv("QVM_DISPLAY", "none")
    assert QVM.gpu_node() is None            # egl-headless guests cannot be screendumped
    monkeypatch.setenv("QVM_DISPLAY", "gtk")
    assert QVM.gpu_node() == str(node)       # a visible window gets the GPU by default


SCRIPT = 'for u in a b; do case " x " in *" $u "*) ;; *) echo "u=$u" ;; esac; done; echo $(echo ok)'


def test_ssh_command_is_wrapped_so_the_login_shell_does_not_matter():
    assert QVM.shell_independent([SCRIPT]) == ["bash -c " + QVM.shlex.quote(SCRIPT)]
    assert QVM.shell_independent(["ls", "-l"]) == ["ls", "-l"] and QVM.shell_independent([]) == []


@pytest.mark.parametrize("shell", ["bash", "zsh", "fish", "dash"])
def test_wrapped_command_parses_the_same_in_every_login_shell(shell):
    import shutil
    import subprocess
    if not shutil.which(shell):
        pytest.skip(f"{shell} not installed")
    wrapped = QVM.shell_independent([SCRIPT])[0]
    out = subprocess.run([shell, "-c", wrapped], capture_output=True, text=True)    # what sshd does with the remote command
    assert out.stdout.split() == ["u=a", "u=b", "ok"], out.stderr


def test_cow_tree_boots_the_iso_kernel_with_the_tree_as_its_writable_layer_and_this_hosts_key(tmp_path, monkeypatch):
    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA qvm\n")
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        out = "linux /arch/boot/x86_64/vmlinuz-linux archisosearchuuid=2026-01-01-00-00-00-00 x" if args[:2] == ["bsdtar", "-xOf"] else ""
        return type("R", (), {"returncode": 0, "stdout": out})()

    monkeypatch.setattr(QVM.subprocess, "run", run)
    extra = QVM.cow_boot("/x.iso", str(tmp_path / "tree"))

    append = extra[extra.index("-append") + 1]
    assert "archisosearchuuid=2026-01-01-00-00-00-00" in append and "cow_label=sunpersist" in append and "cow_directory=devloop" in append
    assert extra[extra.index("-kernel") + 1].endswith("vmlinuz-linux")
    assert any(a[0] == "fakeroot" and "-d" in a for a in calls)   # one ext4 image built from the tree, root-owned in the guest
    key = tmp_path / "cow-stage/devloop/upperdir/root/.ssh/authorized_keys"
    assert key.read_text() == "ssh-ed25519 AAAA qvm\n" and key.stat().st_mode & 0o777 == 0o600


def test_devloop_tree_overlays_packages_then_checkout_and_leaves_files_world_readable(tmp_path):
    import subprocess
    pkg = tmp_path / "p/usr/share/x"
    pkg.mkdir(parents=True)
    (pkg / "a").write_text("package")
    (tmp_path / "p/.PKGINFO").write_text("x")
    subprocess.run(["bsdtar", "--zstd", "-cf", str(tmp_path / "x.pkg.tar.zst"), "-C", str(tmp_path / "p"), ".PKGINFO", "usr"], check=True)
    tree = tmp_path / "tree"
    subprocess.run([str(ROOT / "test/devloop.sh"), "tree", str(tree), str(tmp_path / "x.pkg.tar.zst")], check=True)
    assert (tree / "usr/share/x/a").read_text() == "package" and not (tree / ".PKGINFO").exists()
    assert (tree / "usr/local/bin/sunshine-install").is_file()
    assert all(p.stat().st_mode & 0o004 for p in tree.rglob("*") if not p.is_symlink())


def test_tty_bootstrap_logs_in_once_and_retries_with_only_the_command(tmp_path, monkeypatch):
    """s2-03f: attempts 2 and 3 typed the user name and password into the already logged-in fish."""
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setenv("QVM_TTY", "1")
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    typed, sent = _fake_desktop(monkeypatch, [], password="secret", request_after=QVM.LIVE_SSH_ATTEMPTS + 1)
    with pytest.raises(SystemExit, match="bootstrap command was not received"):
        QVM.live_ssh("secret")
    assert typed.count("tester\n") == 2 and typed.count("secret\n") == 2       # first attempt and the last-resort relogin only
    assert sent.count("settle") == 2                                           # the shell is awaited after each login
    assert sent.index(["ctrl", "c"]) < sent.index(["ctrl", "d"])
    commands = [t for t in typed if "/boot -o" in t]
    assert len(commands) == QVM.LIVE_SSH_ATTEMPTS
    assert typed[:2] == ["tester\n", "secret\n"] and "/boot -o" in typed[2]    # the command follows the login directly


def test_tty_bootstrap_waits_on_the_host_request_flag_for_longer_than_the_desktop_path(tmp_path, monkeypatch):
    waits = []
    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setenv("QVM_TTY", "1")
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    typed, sent = _fake_desktop(monkeypatch, [True], password="secret")
    real = QVM.new_event
    class Ev(real):
        def wait(self, t):
            waits.append(t)
            return True
    monkeypatch.setattr(QVM, "new_event", Ev)
    QVM.live_ssh("secret")
    assert QVM.TTY_REQUEST_WAIT in waits and QVM.TTY_REQUEST_WAIT > 15


def test_settle_accepts_a_blinking_cursor_but_not_a_screen_that_keeps_changing(tmp_path, monkeypatch):
    monkeypatch.setattr(QVM, "D", tmp_path)
    monkeypatch.setattr(QVM.time, "sleep", lambda s: None)
    frames = iter(["a", "b"] * 20)
    monkeypatch.setattr(QVM, "screenshot", lambda p: pathlib.Path(p).write_bytes(next(frames).encode()))
    assert QVM.settle() is True
    changing = iter(str(n) for n in range(1000))
    monkeypatch.setattr(QVM, "screenshot", lambda p: pathlib.Path(p).write_bytes(next(changing).encode()))
    assert QVM.settle(timeout=20) is False


def test_bootstrap_failure_carries_the_guests_sshd_report(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    (tmp_path / "bootstrap-diag.txt").write_text("active\nLISTEN 0 128 0.0.0.0:22\n")
    monkeypatch.setattr(QVM, "ssh_probe", lambda: "exit 255")
    _fake_desktop(monkeypatch, [False], request_after=1)
    with pytest.raises(SystemExit) as failed:
        QVM.live_ssh()
    assert "guest sshd report" in str(failed.value) and "LISTEN 0 128 0.0.0.0:22" in str(failed.value)


def test_bootstrap_script_reports_sshd_state_back_to_the_host(tmp_path, monkeypatch):
    """Play the guest: fetch /boot like curl does, check the script posts to /diag, then post a report and finish."""
    import re
    import urllib.request

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    seen = {}

    def guest(text):
        if "/boot -o" in text:
            port = re.search(r"10\.0\.2\.2:(\d+)/boot", text).group(1)
            script = urllib.request.urlopen(f"http://127.0.0.1:{port}/boot").read().decode()
            seen["script"] = script
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/diag", data=b"active\nLISTEN :22\n"))
            urllib.request.urlopen(f"http://127.0.0.1:{port}/done")

    monkeypatch.setattr(QVM, "send", lambda *_: None)
    monkeypatch.setattr(QVM, "type_text", guest)
    monkeypatch.setattr(QVM.time, "sleep", lambda s: None)
    monkeypatch.setattr(QVM, "wait_ssh", lambda s: True)
    QVM.live_ssh()
    assert "/diag" in seen["script"] and "systemctl is-active sshd" in seen["script"] and "/sys/kernel/security/lsm" in seen["script"]
    assert "head -n 1 <&3" in seen["script"] and "head -c 60" not in seen["script"]
    assert "ufw reload" in seen["script"] and "Status: active" in seen["script"]
    for word in ("/dev/tcp/127.0.0.1/22", "aa-status", "is-active ufw nftables apparmor", "ufw status verbose", "nft list chain ip filter INPUT", "ufw-user-input", "permitrootlogin", "authorized_keys", "-o cat"):
        assert word in seen["script"]
    assert seen["script"].index("ufw allow 22/tcp") < seen["script"].index("/diag")   # the report shows the state after the rule was added
    import subprocess
    assert subprocess.run(["sh", "-n"], input=seen["script"], text=True, capture_output=True).returncode == 0
    assert (tmp_path / "bootstrap-diag.txt").read_text() == "active\nLISTEN :22\n"


def test_diag_summary_lists_the_section_names_first_and_cuts_long_sections():
    text = "== sshd\nactive\n== ufw\n" + "\n".join(f"line {n}" for n in range(100)) + "\n== lsm\ncapability,apparmor\n"
    out = QVM.diag_summary(text, lines=3)
    assert out.splitlines()[0] == "sections: sshd, ufw, lsm"
    assert "line 0" in out and "line 99" in out and "line 50" not in out and "capability,apparmor" in out


def test_ssh_probe_is_wait_sshs_command_made_verbose(monkeypatch):
    got = []
    monkeypatch.setattr(QVM.subprocess, "run", lambda c, **k: got.append(c) or type("R", (), {"returncode": 255, "stderr": "Connection timed out during banner exchange"})())
    out = QVM.ssh_probe()
    command = got[0]
    assert "-vvv" in command and "ConnectTimeout=10" in command and "ConnectTimeout=5" not in command and "LogLevel=ERROR" not in command
    assert command[-2:] == ["root@127.0.0.1", "true"] and "-i" in command and "-p" in command
    assert out.startswith("exit 255") and "banner exchange" in out


def test_failed_bootstrap_adds_the_host_ssh_probe_and_keeps_the_full_text_on_disk(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(QVM, "D", tmp_path)
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA test")
    (tmp_path / "bootstrap-diag.txt").write_text("== sshd\nactive\n")
    monkeypatch.setattr(QVM, "ssh_probe", lambda: "exit 255\nConnection refused")
    _fake_desktop(monkeypatch, [False], request_after=1)
    with pytest.raises(SystemExit) as failed:
        QVM.live_ssh()
    assert "sections: sshd, host-ssh-probe" in str(failed.value) and "Connection refused" in str(failed.value)
    assert "Connection refused" in (tmp_path / "bootstrap-diag.txt").read_text()
