import unittest
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import post_install_update as pu

CASE = {"firmware": "bios", "encryption": "off", "sun": "sol", "moons": "none"}


def done(out="", code=0):
    return subprocess.CompletedProcess([], code, out, "")


def test_qkk_allows_only_mtime():
    ok = "warning: sunshine-base: /etc/x (Modification time mismatch)\nsunshine-base: 90 total files, 1 altered files\n"
    assert pu.qkk_problems(ok) == []
    bad = ok + "warning: sunshine-base: /usr/bin/y (Size mismatch)(SHA256 checksum mismatch)\n"
    assert pu.qkk_problems(bad) == ["warning: sunshine-base: /usr/bin/y (Size mismatch)(SHA256 checksum mismatch)"]
    assert pu.qkk_problems("error: sunshine-base: /z (No such file or directory)\n")
    assert pu.qkk_problems("warning: other: /z (Size mismatch)\n") == []


def test_versions_command_is_minimum_or_higher():
    cmd = pu.versions_command()
    assert "vercmp" in cmd and "0.9-107" in cmd and "1.0.0-16" in cmd and "sunshine-modules-cleanup" in cmd


def test_a_provided_name_is_not_an_installed_package(tmp_path):
    """s2-05c/s2-06c: sunshine-base provides sunshine-modules-cleanup, so `pacman -Q sunshine-modules-cleanup` succeeded and failed the check."""
    import subprocess
    stub = tmp_path / "pacman"
    stub.write_text('#!/bin/bash\ncase "$1" in -Qq) printf "bash\\nsunshine-base\\n";; -Q) [ "$2" = sunshine-modules-cleanup ] && { echo "sunshine-base 0.9-110"; exit 0; }; '
                    'echo "$2 9999-1";; esac\n')
    stub.chmod(0o755)
    vercmp = tmp_path / "vercmp"
    vercmp.write_text("#!/bin/bash\necho 1\n")
    vercmp.chmod(0o755)
    run = subprocess.run(["bash", "-c", pu.versions_command()], capture_output=True, text=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin"})
    assert run.returncode == 0, run.stderr
    stub.write_text(stub.read_text().replace('printf "bash\\nsunshine-base\\n"', 'printf "bash\\nsunshine-modules-cleanup\\n"'))
    run = subprocess.run(["bash", "-c", pu.versions_command()], capture_output=True, text=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin"})
    assert run.returncode == 1 and "not replaced" in run.stderr


def test_full_path_order_and_success(tmp_path):
    calls = []

    def fake(args, env, timeout=0):
        calls.append(args)
        if args[0] == "ssh" and "kernel verify" in args[1]:
            return done("k=0\ns=0\n")
        return done("ok")

    assert pu.run({}, CASE, "pw", "lk", tmp_path, qvm=fake, sleep=lambda _: None) == (True, "")
    ssh = [c[1] for c in calls if c[0] == "ssh"]
    assert "sunshine-update --check" in ssh[0]
    assert "pacman -Syu --noconfirm" in ssh[1]          # raw pacman first, for the contract row
    assert "sunshine-update-run --yes" in ssh[2]        # then the supported updater
    assert "pacman -Qkk sunshine-base" in ssh[4]
    assert "systemctl reboot" in ssh[5]
    assert ["user-ssh", "pw"] in calls
    assert (tmp_path / "installed-2nd-login.png").parent == tmp_path


CONFLICT = ("error: failed to commit transaction (conflicting files)\n"
            "sunshine-base: /usr/share/sunshine/temple/vm.py exists in filesystem\n")


def test_raw_pacman_contract():
    assert pu.raw_syu_ok(0, "")
    assert pu.raw_syu_ok(1, CONFLICT)                                              # the documented 1.19 conflict
    assert not pu.raw_syu_ok(1, CONFLICT + "other: /etc/x exists in filesystem\n")  # a foreign file conflicts too
    assert not pu.raw_syu_ok(1, "error: failed retrieving file\n")


def test_raw_conflict_is_a_pass_row_when_the_supported_updater_succeeds(tmp_path):
    def fake(args, env, timeout=0):
        if args[0] == "ssh" and "pacman -Syu" in args[1]:
            return done(CONFLICT, 1)
        if args[0] == "ssh" and "kernel verify" in args[1]:
            return done("k=0\ns=0\n")
        return done("ok")

    assert pu.run({}, CASE, "pw", "lk", tmp_path, qvm=fake, sleep=lambda _: None) == (True, "")
    assert pu.run.raw[0] is True and "file conflict" in pu.run.raw[1]


def test_syu_failure_stops_before_reboot(tmp_path):
    def fake(args, env, timeout=0):
        return done("conflict", 1) if args[0] == "ssh" and "update-run" in args[1] else done("ok")

    ok, detail = pu.run({}, CASE, "pw", "lk", tmp_path, qvm=fake, sleep=lambda _: None)
    assert not ok and "update-run" in detail
    assert not (tmp_path / "update-reboot.log").exists()


def test_altered_file_fails(tmp_path):
    def fake(args, env, timeout=0):
        if args[0] == "ssh" and "-Qkk" in args[1]:
            return done("warning: sunshine-base: /etc/a (Permissions mismatch)")
        return done("ok")

    ok, detail = pu.run({}, CASE, "pw", "lk", tmp_path, qvm=fake, sleep=lambda _: None)
    assert not ok and "altered" in detail


class CheckTextTest(unittest.TestCase):
    def test_probe_errors_quoted_in_the_report_are_not_failures(self):
        from post_install_update import check_text
        report = '"sunshine --version: unavailable ([Errno 2] No such file or directory: \'sunshine\')"'
        self.assertTrue(check_text(report, 0))
        self.assertFalse(check_text(report, 1))
        self.assertFalse(check_text("Traceback (most recent call last)", 0))


def test_second_boot_verify_may_outlast_the_settle_wait_it_contains(tmp_path):
    """s2-eliz-ext4-bios: the verifier waits up to 1200 s for the system to settle after the kernel update; the ssh step was cut at 300 s."""
    timeouts = {}

    def fake(args, env, timeout=0):
        if args[0] == "ssh":
            timeouts[args[1][:60]] = timeout
        return done("k=0\ns=0\n") if args[0] == "ssh" and "kernel verify" in args[1] else done("ok")

    pu.run({}, CASE, "pw", "lk", tmp_path, qvm=fake, sleep=lambda _: None)
    verify2 = [t for cmd, t in timeouts.items() if "set -eu" in cmd or "install-complete" in cmd]
    assert verify2 and all(t > 1200 + 120 for t in verify2)
    assert pu.verifier_budget({"sun": "sirius"}) > pu.verifier_budget({"sun": "eliz"}) > 1200
