import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import installed_boot_probe as probe


def ok(stdout=""):
    return subprocess.CompletedProcess([], 0, stdout, "")


def test_verifier_checks_identity_database_and_failed_units():
    command = probe.verifier_command({"sun": "sol", "moons": "luna,io"})
    assert "install-complete" in command
    assert "= sol" in command
    assert "= 'luna io'" in command
    assert "pacman -Dk" in command
    assert "systemctl --failed" in command
    assert "awk '{print $1}'" in command
    assert "failed unit:" in command


def test_allowlisted_failed_unit_is_explicit():
    command = probe.verifier_command(
        {"sun": "sirius", "moons": "none"}, frozenset({"systemd-networkd-wait-online.service"}),
    )
    assert "systemd-networkd-wait-online.service" in command


def test_bios_boot_uses_user_ssh_and_verifies_installed_guest(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        if args[:1] != ["shot"] or not args[1].endswith("greeter-wait.png"):   # the greeter poll is tested on its own
            calls.append(args)
        return ok("verified")

    case = {"firmware": "bios", "encryption": "off", "sun": "sol", "moons": "none"}
    assert probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None)
    assert calls[0] == ["stop"]
    assert calls[1] == ["disk", "--bios"]
    assert calls[2] == ["click", "20", "20"]
    assert calls[3] == ["shot", str(tmp_path / "installed-login.png")]
    assert calls[4] == ["type", "pass"]
    assert calls[5] == ["key", "ret"]
    assert calls[6] == ["shot", str(tmp_path / "installed-submitted.png")]
    assert calls[7] == ["shot", str(tmp_path / "installed-after-login.png")]
    assert calls[8:10] == [["key", "alt-f4"]] * 2
    assert calls[10] == ["user-ssh", "pass"]
    assert not any(args == ["type", "tester"] for args in calls)
    assert "pacman -Dk" in calls[11][1]
    assert (tmp_path / "installed-verify.log").read_text() == "verified"


def test_uefi_encrypted_boot_unlocks_before_user_login(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        if args[:1] != ["shot"] or not args[1].endswith("greeter-wait.png"):
            calls.append(args)
        return ok()

    case = {"firmware": "uefi", "encryption": "on", "sun": "sol", "moons": "none"}
    assert probe.probe({}, case, "pass", "luks-secret", tmp_path, qvm=fake, sleep=lambda _: None)
    assert calls[0] == ["stop"]
    assert calls[1] == ["disk"]
    assert calls[2] == ["type", "luks-secret\n"]
    assert calls[3] == ["click", "20", "20"]
    assert calls[4] == ["shot", str(tmp_path / "installed-login.png")]
    assert calls[5] == ["type", "pass"]
    assert calls[6] == ["key", "ret"]
    assert calls[7] == ["shot", str(tmp_path / "installed-submitted.png")]
    assert calls[8] == ["shot", str(tmp_path / "installed-after-login.png")]
    assert calls[9:11] == [["key", "alt-f4"]] * 2
    assert calls[11] == ["user-ssh", "pass"]


def test_login_checkpoint_capture_failure_does_not_hide_ssh_failure(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        calls.append(args)
        if args == ["shot", str(tmp_path / "installed-after-login.png")]:
            return subprocess.CompletedProcess([], 1, "capture unavailable", "")
        if args == ["user-ssh", "pass"]:
            return subprocess.CompletedProcess([], 1, "", "ssh unavailable")
        return ok("boot evidence")

    case = {"firmware": "uefi", "encryption": "off", "sun": "sol", "moons": "none"}
    assert not probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None)
    assert calls.index(["shot", str(tmp_path / "installed-after-login.png")]) < calls.index(["user-ssh", "pass"])
    assert (tmp_path / "installed-after-login-capture.log").read_text() == "capture unavailable"


def test_failed_installed_login_saves_screenshot_and_logs(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        calls.append(args)
        if args[0] == "user-ssh":
            return subprocess.CompletedProcess([], 1, "", "login failed")
        return ok("boot evidence")

    case = {"firmware": "uefi", "encryption": "off", "sun": "sol", "moons": "none"}
    assert not probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None)
    assert ["shot", str(tmp_path / "installed-failure.png")] in calls
    assert (tmp_path / "installed-probe-error.log").exists()
    assert (tmp_path / "installed-boot-log.log").read_text() == "boot evidence"


def test_start_failure_is_not_a_pass(tmp_path):
    def fake(args, env, timeout=0):
        return subprocess.CompletedProcess([], 1, "", "qemu failed")

    case = {"firmware": "bios", "encryption": "off", "sun": "sol", "moons": "none"}
    assert not probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None)


def test_failed_installed_verifier_saves_service_diagnostics(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        calls.append(args)
        if args[0] == "ssh" and "pacman -Dk" in args[1]:
            return subprocess.CompletedProcess([], 1, "failed unit: sunshine-apps.service\\n", "")
        if args[0] == "ssh" and "journalctl -b" in args[1] and "sunshine-apps.service" in args[1]:
            return ok("apps service journal and /var/log/sunshine/apps.log")
        return ok("boot evidence")

    case = {"firmware": "uefi", "encryption": "off", "sun": "polaris", "moons": "none"}
    assert not probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None)
    details = tmp_path / "installed-service-details.log"
    assert details.exists()
    assert "apps service journal and /var/log/sunshine/apps.log" in details.read_text()
    assert any("sunshine-apps.service" in args[1] and "journalctl" in args[1] for args in calls if args[0] == "ssh")


def test_cross_firmware_override_starts_the_opposite_mode(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        calls.append(args)
        return ok()

    case = {"firmware": "bios", "encryption": "off", "sun": "sol", "moons": "none"}
    assert probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None, firmware="uefi")
    assert calls[1] == ["disk"]


def test_failed_verifier_collects_status_and_journal_of_every_failed_unit(tmp_path):
    commands = []

    def fake(args, env, timeout=0):
        if args[0] == "ssh":
            commands.append(args[1])
        if args[0] == "ssh" and "pacman -Dk" in args[1]:
            return subprocess.CompletedProcess([], 1, "failed unit: shadow.service\\n", "")
        return ok("details")

    case = {"firmware": "uefi", "encryption": "off", "sun": "polaris", "moons": "none"}
    assert not probe.probe({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None)
    details = [c for c in commands if "systemctl --failed" in c and "journalctl" in c]
    assert details and "systemctl status" in details[0]


def test_verifier_waits_for_startup_jobs_and_reports_them_when_boot_never_finishes():
    command = probe.verifier_command({"sun": "sol", "moons": "none"})
    assert "timeout 1200 systemctl is-system-running --wait" in command
    assert "systemctl list-jobs" in command and "by name" in command
    assert command.index("is-system-running --wait") < command.index('"$state" = running')


def test_user_ssh_budget_grows_with_the_key_delay():
    slow, fast = probe.user_ssh_budget({"QVM_KEY_DELAY": "0.6"}), probe.user_ssh_budget({})
    assert slow > fast >= 180
    assert slow >= 3 * (170 * 0.6)   # three typed attempts fit


def test_chain_suns_check_repo_order_and_ports_chain():
    ferum = probe.verifier_command({"sun": "ferruginea", "moons": "none"})
    sang = probe.verifier_command({"sun": "sangvinius", "moons": "none"})
    assert "sunshine-ferum sunshine-sangvine sunshine" in ferum and "/usr/lib/sunshine/rust/sunshine-clock" in ferum
    assert "sunshine-sangvine sunshine-ferum sunshine" in sang and "/usr/lib/sunshine/blood/sunshine-clock" in sang
    assert "sunshine-rust-switch status" in ferum and "sunshine-rust-switch" not in probe.verifier_command({"sun": "sol", "moons": "none"})


def test_package_set_check_reads_the_flavor_json_and_reports_missing_names(tmp_path):
    import json, subprocess
    command = probe.package_set_check("eliz")
    assert "/usr/share/sunshine/flavors/eliz.json" in command and "pacman -T" in command
    flavor = tmp_path / "eliz.json"
    flavor.write_text(json.dumps({"packages": ["a", "b"], "sunshine": ["c"]}))
    stub = tmp_path / "pacman"
    stub.write_text('#!/bin/bash\n[ "$1" = -T ] && { shift; for p in "$@"; do [ "$p" = b ] && echo b; done; exit 127; }\n')
    stub.chmod(0o755)
    run = lambda: subprocess.run(["bash", "-c", command.replace("/usr/share/sunshine/flavors/eliz.json", str(flavor))],
                                 capture_output=True, text=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin"})
    bad = run()
    assert bad.returncode == 1 and "not installed: b" in bad.stderr
    stub.write_text('#!/bin/bash\nexit 0\n')
    assert run().returncode == 0


def test_sirius_checks_run_doctor_health_and_the_declare_cycle_only_for_sirius():
    sirius = probe.verifier_command({"sun": "sirius", "moons": "none"})
    for word in ("sunshine-doctor", "sunshine-health", "sunshine-declare plan", "sunshine-declare apply", "sunshine-declare status --quiet", "sunshine-declare rollback", "Traceback"):
        assert word in sirius
    assert "sunshine-declare" not in probe.verifier_command({"sun": "eliz", "moons": "none"})


def test_sirius_rollback_is_preceded_by_a_change_so_a_generation_exists():
    commands = probe.sun_checks("sirius")
    add = next(i for i, c in enumerate(commands) if "sunshine-declare add pacman" in c)
    rollback = next(i for i, c in enumerate(commands) if "sunshine-declare rollback" in c)
    assert add < rollback


def test_sirius_check_fails_on_a_failing_command_and_on_a_traceback(tmp_path):
    import subprocess
    commands = probe.sun_checks("sirius")
    script = "\n".join(c.replace("/tmp/sirius-checks.log", str(tmp_path / "log")) for c in commands)
    for name in ("sunshine-doctor", "sunshine-health", "sunshine-declare", "timeout", "systemctl", "sleep"):
        (tmp_path / name).write_text("#!/bin/bash\n" + ('[ "$1" = 600 ] || [ "$1" = 900 ] || [ "$1" = 300 ] && shift; exec "$@"\n' if name == "timeout" else 'echo ${0##*/} "$@"; exit 0\n' if name != "systemctl" else 'echo inactive\n'))
        (tmp_path / name).chmod(0o755)
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin"}
    run = lambda: subprocess.run(["bash", "-c", "set -e\n" + script], capture_output=True, text=True, env=env)
    health = lambda body: ((tmp_path / "sunshine-health").write_text("#!/bin/bash\necho '" + body + "'\n"), (tmp_path / "sunshine-health").chmod(0o755))
    health('{"summary": {"could-not-run": 0, "by_severity": {"low": 2, "high": 0}}}')
    assert run().returncode == 0
    health('{"summary": {"could-not-run": 0, "by_severity": {"medium": 1}}}')
    assert "failed: timeout 600 sunshine-health" in run().stderr
    health('{"summary": {"could-not-run": 0, "by_severity": {"low": 2}}}')
    (tmp_path / "sunshine-declare").write_text('#!/bin/bash\necho Traceback; exit 0\n')
    assert "raw error" in run().stderr
    (tmp_path / "sunshine-declare").write_text('#!/bin/bash\n[ "$1" = apply ] && exit 3; exit 0\n')
    bad = run()
    assert bad.returncode == 1 and "failed: timeout 900 sunshine-declare apply" in bad.stderr


def _png(path, colours):
    from PIL import Image
    image = Image.new("RGB", (64, 64))
    image.putdata([(i % 256, (i // 256) % 256, i % 7) for i in range(64 * 64)] if colours > 3 else [(0, 0, 0)] * 4096)
    image.save(path)


def test_greeter_shown_tells_the_graphical_greeter_from_console_and_black(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("PIL")
    _png(tmp_path / "black.png", 1)
    _png(tmp_path / "wall.png", 4000)
    assert not probe.greeter_shown(tmp_path / "black.png")
    assert probe.greeter_shown(tmp_path / "wall.png")
    assert probe.greeter_shown(tmp_path / "missing.png")   # unreadable: no judgement, fixed wait stands


def test_login_waits_for_the_greeter_before_typing_the_password(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("PIL")
    events, shots = [], []

    def fake(args, env, timeout=0):
        if args[0] == "shot":
            shots.append(args[1])
            _png(pathlib.Path(args[1]), 1 if len(shots) < 4 else 4000)   # console for the first three shots
        events.append(args[0])
        return ok("")

    case = {"firmware": "bios", "encryption": "off", "sun": "sol", "moons": "none"}
    probe.login({}, case, "pw", "", tmp_path, qvm=fake, sleep=lambda _: None)
    assert events.index("type") > 3 and shots[:3] and events[:4] == ["shot"] * 4


def test_wait_for_greeter_gives_up_after_the_limit(tmp_path):
    pytest = __import__("pytest")
    pytest.importorskip("PIL")
    n = []

    def fake(args, env, timeout=0):
        n.append(1)
        _png(pathlib.Path(args[1]), 1)
        return ok("")

    assert not probe.wait_for_greeter({}, tmp_path, qvm=fake, sleep=lambda _: None, limit=30, step=10)
    assert len(n) == 3


def test_failed_bootstrap_leaves_a_screenshot_of_the_console(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        calls.append(args)
        return subprocess.CompletedProcess([], 1 if args[0] == "user-ssh" else 0, "", "bootstrap command was not received")

    case = {"firmware": "bios", "encryption": "off", "sun": "polaris", "moons": "none"}
    try:
        probe.login({}, case, "pass", "luks", tmp_path, qvm=fake, sleep=lambda _: None, tag="-2nd")
    except RuntimeError:
        pass
    else:
        raise AssertionError("login must fail")
    assert ["shot", str(tmp_path / "installed-2nd-bootstrap-fail.png")] in calls


def test_failed_bootstrap_keeps_the_guests_report_in_the_case_folder(tmp_path):
    qvm_dir = tmp_path / "qvm"
    qvm_dir.mkdir()
    (qvm_dir / "bootstrap-diag.txt").write_text("== ufw\nStatus: active\n")
    art = tmp_path / "art"
    art.mkdir()

    def fake(args, env, timeout=0):
        return subprocess.CompletedProcess([], 1 if args[0] == "user-ssh" else 0, "", "bootstrap command was not received")

    case = {"firmware": "bios", "encryption": "off", "sun": "polaris", "moons": "none"}
    try:
        probe.login({"SUNSHINE_QVM": str(qvm_dir)}, case, "pass", "luks", art, qvm=fake, sleep=lambda _: None, tag="-2nd")
    except RuntimeError:
        pass
    assert (art / "installed-2nd-bootstrap-diag.txt").read_text() == "== ufw\nStatus: active\n"
