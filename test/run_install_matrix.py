#!/usr/bin/env python3
"""Run isolated BIOS/UEFI text-installer cases and assert success or safe rejection."""

import argparse
import contextlib
import fcntl
import json
import os
import pathlib
import random
import re
import shlex
import signal
import subprocess
import sys
import queue
import tempfile
import threading
import time
import boot_metrics
from matrix_schema import load_cases
from installed_boot_probe import probe as probe_installed_boot
import post_install_update

UPDATE_ROWS = []   # (case, ok, detail, seconds) from the update-path step, written by attempt_case as id+update


ROOT = pathlib.Path(__file__).resolve().parent.parent
QVM = ROOT / "test/qvm.py"
LOG_ROOT = ROOT / "test/matrix-logs"
RUN_ROOT = pathlib.Path(os.environ.get("SUNSHINE_MATRIX_TMP", "/var/tmp/sunshine-qvm-matrix"))
INSTALL_TIMEOUT = int(os.environ.get("SUNSHINE_INSTALL_TIMEOUT", "3600"))
INSTALL_SSH_TIMEOUT = INSTALL_TIMEOUT + 120
LIVE_SETUP_TIMEOUT = int(os.environ.get("SUNSHINE_LIVE_SETUP_TIMEOUT", "300"))
PASS = {
    "short": "a1",
    "long": "VeryLongInstallerPassword-2026",
    "special": "test!@#$%^&*",
    "empty": "",
}
FAILURE_TEXT = {
    "empty-password": ("Empty password.", "Empty secret file:"),
    "calamares-only": "graphical Calamares installer",
    "midra-encryption": "Midra's encrypted root",
    "disk-too-small": "is too small:",
    "selected-packages-too-large": "selected Sun and Moon packages need",
}


def qvm(args, env, timeout=1800):
    return subprocess.run(
        ["python3", str(QVM), *args], env={**os.environ, **env},
        capture_output=True, text=True, timeout=timeout,
    )


def guest(env, command, timeout=1800):
    return qvm(["ssh", command], env, timeout=timeout)


def install_timeout(case):
    """Midra downloads and installs Plasma from the binary host (30 to 90 minutes measured): 4 hours unless set higher."""
    return max(INSTALL_TIMEOUT, 14400) if case["sun"] == "midra" else INSTALL_TIMEOUT


def install_command(case):
    password = PASS[case["password"]]
    pass_path = "/tmp/matrix-password"
    env_args = f"SUNSHINE_PASS_FILE={pass_path}"
    if case["encryption"] == "on":
        env_args += " SUNSHINE_ENCRYPT=yes SUNSHINE_LUKS_PASS_FILE=/tmp/matrix-luks.key"
    moons = "" if case["moons"] == "none" else case["moons"]
    swap = "swap" if case["swap"] == "file" else "none"
    command = (
        "SUNSHINE_AUTO=1 SUNSHINE_DISK=/dev/vda SUNSHINE_USER=tester SUNSHINE_HOSTNAME=matrix "
        f"{env_args} SUNSHINE_FLAVOR={case['sun']} SUNSHINE_MOONS='{moons}' "
        f"SUNSHINE_FS={case['filesystem']} SUNSHINE_SWAP={swap} "
        f"timeout {install_timeout(case)}s sunshine-install >/tmp/matrix-install.log 2>&1"
    )
    return password, command


def secret_file_command(path, secret):
    """Write a matrix password literally, even if it contains printf or shell metacharacters."""
    return f"printf '%s' {shlex.quote(secret)} >{shlex.quote(path)}"


def timeout_text(value):
    if value is None:
        return ""
    return value.decode(errors="replace") if isinstance(value, bytes) else str(value)


def disk_write_stats(env):
    """Return Linux block write counters for the whole test target disk."""
    result = guest(env, "cat /sys/block/vda/stat")
    if result.returncode != 0:
        return ""
    fields = result.stdout.split()
    # Linux block stat fields 5 and 7 are completed writes and sectors written.
    if len(fields) < 7 or not all(field.isdecimal() for field in fields):
        return ""
    return " ".join((fields[4], fields[6]))


def verification_script(case):
    """Build an isolated target verification command, including best-effort cleanup."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}", case["id"]):
        raise ValueError(f"invalid matrix case id: {case['id']!r}")
    encrypted = case["encryption"] == "on"
    mountpoint = "/mnt/sunshine-matrix"
    mapper = f"sunshine-verify-{case['id']}"
    script = [
        "set -eu",
        f"MNT={shlex.quote(mountpoint)}",
        f"MAPPER={shlex.quote(mapper if encrypted else '')}",
        'cleanup() { umount -R "$MNT" 2>/dev/null || umount -Rl "$MNT" 2>/dev/null || true; '
        '[ -z "$MAPPER" ] || cryptsetup close "$MAPPER" 2>/dev/null || true; }',
        "trap cleanup EXIT",
        'mkdir -p "$MNT"',
    ]
    if encrypted:
        script += [
            'if cryptsetup status cryptroot >/dev/null 2>&1; then',
            '  cryptsetup status cryptroot | grep -Eq \'^[[:space:]]*device:[[:space:]]*/dev/vda2$\' || { echo "cryptroot does not map the test target" >&2; exit 1; }',
            '  MAPPER=cryptroot',
            'else',
            '  cryptsetup open /dev/vda2 "$MAPPER" --key-file /tmp/matrix-luks.key',
            'fi',
            'ROOTDEV="/dev/mapper/$MAPPER"',
        ]
    else:
        script.append("ROOTDEV=/dev/vda2")
    if case["filesystem"] == "btrfs":
        script += [
            'mount -o subvol=@ "$ROOTDEV" "$MNT"',
            'mount -o subvol=@home "$ROOTDEV" "$MNT/home"',
        ]
    else:
        script.append('mount "$ROOTDEV" "$MNT"')
    script += [
        'test -d "$MNT/etc"',
        'test -f "$MNT/boot/vmlinuz-linux"',
        'test -f "$MNT/boot/initramfs-linux.img"',
        'test -d "$MNT/home/tester"',
        f"grep -qx {shlex.quote(case['sun'])} \"$MNT/var/lib/sunshine/flavor\"",
    ]
    expected_moons = "" if case["moons"] == "none" else case["moons"].replace(",", " ")
    script.append(
        'test "$(tr \'\\n\' \' \' <"$MNT/var/lib/sunshine/moons" | sed \'s/ $//\')" = '
        + shlex.quote(expected_moons)
    )
    # Pacman duplicate ownership can make every later update appear corrupt even
    # when the first package transaction succeeded. Treat its database check as
    # an install invariant, across both encrypted and plain targets.
    script.append('arch-chroot "$MNT" pacman -Dk')
    script += [
        'test -f "$MNT/boot/grub/i386-pc/normal.mod"',
        'mkdir -p "$MNT/boot/efi"',
        'mount /dev/vda1 "$MNT/boot/efi"',
        'test -f "$MNT/boot/efi/EFI/BOOT/BOOTX64.EFI"',
        "sync",
        'umount "$MNT/boot/efi"',
    ]
    if case["filesystem"] == "btrfs":
        script.append('umount "$MNT/home"')
    script.append('umount "$MNT"')
    script.append('rmdir "$MNT"')
    return "bash -c " + shlex.quote("\n".join(script))


def verify(env, case):
    return guest(env, verification_script(case))


def expected_failure(case, result, log, before, after):
    """Negative cases pass only when the expected validation rejects before disk writes."""
    reason = case.get("reason")
    expected_text = FAILURE_TEXT.get(reason)
    messages = (expected_text,) if isinstance(expected_text, str) else expected_text or ()
    return (
        case.get("expected") == "failure"
        and expected_text is not None
        and result.returncode != 0
        and any(message in log for message in messages)
        and bool(before)
        and before == after
    )


def run_case(iso, case, boot_wait, cross_firmware=False):
    started = time.monotonic()
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    case_dir = tempfile.TemporaryDirectory(prefix="sunshine-qvm-matrix-", dir=RUN_ROOT)
    ok = False
    env = {
        "SUNSHINE_QVM": case_dir.name,
        "QVM_DISK_SIZE": f"{case['disk_size']}G",
        "QVM_RESET_DISK": "1",
    }
    try:
        args = ["iso", str(iso)]
        if case["firmware"] == "bios":
            args.append("--bios")
        started_vm = qvm(args, env, timeout=120)
        if started_vm.returncode != 0:
            raise RuntimeError(started_vm.stderr or started_vm.stdout)
        time.sleep(boot_wait)
        # A first boot can spend over a minute bringing up KDE before the
        # helper can type into Konsole and establish SSH. Keep that setup
        # budget separate from the live install timeout.
        setup = qvm(["live-ssh"], env, timeout=LIVE_SETUP_TIMEOUT)
        if setup.returncode != 0:
            raise RuntimeError(setup.stderr or setup.stdout)
        boot_metrics.save(qvm, env, LOG_ROOT / f"{case['id']}-live-metrics.json")   # live boot time and memory (research/550 #8)

        before = disk_write_stats(env) if case["expected"] == "failure" else ""
        if case["expected"] == "failure" and not before:
            raise RuntimeError("could not read target-disk write counters before negative case")
        password, command = install_command(case)
        pass_path = "/tmp/matrix-password"
        guest(env, secret_file_command(pass_path, password))
        if case["encryption"] == "on":
            guest(env, "printf 'matrix-luks-pass' >/tmp/matrix-luks.key")
        try:
            result = guest(env, command, timeout=install_timeout(case) + 120)
        except subprocess.TimeoutExpired as error:
            transcript = ""
            try:
                remote = guest(env, "cat /tmp/matrix-install.log 2>/dev/null; tail -n 200 /var/log/sunshine-install.log 2>/dev/null", timeout=60)
                transcript = remote.stdout + remote.stderr
            except (subprocess.TimeoutExpired, OSError):
                transcript = "Unable to retrieve guest logs after host-side SSH timeout.\n"
            transcript += "\nHOST-SIDE INSTALL COMMAND TIMEOUT\n"
            transcript += timeout_text(error.stdout) + timeout_text(error.stderr)
            case_log = LOG_ROOT / f"{case['id']}.log"
            case_log.write_text(transcript)
            print(f"FAIL {case['id']} expected={case.get('expected', 'success').upper()} timeout>{install_timeout(case) + 120}s {case_log}", flush=True)
            return False
        transcript = guest(env, "cat /tmp/matrix-install.log 2>/dev/null; tail -n 200 /var/log/sunshine-install.log 2>/dev/null")
        log = transcript.stdout + transcript.stderr
        case_log = LOG_ROOT / f"{case['id']}.log"
        if case["expected"] == "failure":
            after = disk_write_stats(env)
            ok = expected_failure(case, result, log, before, after)
        else:
            marker = guest(env, "tail -n 5 /tmp/matrix-install.log")
            ok = result.returncode == 0 and "SUNSHINE_INSTALL_OK" in marker.stdout
            if ok:
                verification = verify(env, case)
                ok = verification.returncode == 0
                if not ok:
                    log += "\nINSTALL VERIFICATION FAILED\n" + verification.stdout + verification.stderr
            if ok:
                boot_artifacts = LOG_ROOT / f"{case['id']}-installed"
                boot_ok = probe_installed_boot(
                    env,
                    case,
                    PASS[case["password"]],
                    "matrix-luks-pass",
                    boot_artifacts,
                    qvm=qvm,
                )
                ok = boot_ok
                if not boot_ok:
                    log += f"\nINSTALLED TARGET BOOT FAILED; evidence: {boot_artifacts}\n"
                elif os.environ.get("SUNSHINE_UPDATE_PATH") == "1":
                    t0 = time.monotonic()
                    up_ok, up_detail = post_install_update.run(
                        env, case, PASS[case["password"]], "matrix-luks-pass", boot_artifacts, qvm=qvm)
                    UPDATE_ROWS.append((case, up_ok, up_detail, round(time.monotonic() - t0, 1)))
                    print(f"{'PASS' if up_ok else 'FAIL'} {case['id']}+update {up_detail}", flush=True)
                elif cross_firmware:
                    opposite = "bios" if case["firmware"] == "uefi" else "uefi"
                    cross_artifacts = LOG_ROOT / f"{case['id']}-cross-{opposite}"
                    boot_ok = probe_installed_boot(
                        env, case, PASS[case["password"]], "matrix-luks-pass",
                        cross_artifacts, qvm=qvm, firmware=opposite,
                    )
                    ok = boot_ok
                    if not boot_ok:
                        log += f"\nCROSS-FIRMWARE BOOT FAILED ({opposite}); evidence: {cross_artifacts}\n"
        case_log.write_text(log)
        elapsed = round(time.monotonic() - started, 1)
        outcome = case.get("expected", "success").upper()
        print(f"{'PASS' if ok else 'FAIL'} {case['id']} expected={outcome} {elapsed}s {case_log}", flush=True)
        return ok
    finally:
        qvm(["stop"], env, timeout=30)
        time.sleep(1)
        if os.environ.get("SUNSHINE_KEEP_FAILED_QVM") == "1" and ok is False:
            print(f"kept failed VM artifacts: {case_dir.name}", flush=True)
            case_dir._finalizer.detach()
        else:
            case_dir.cleanup()


def passed_ids(results):
    """Case ids already recorded as PASS or FAIL, so a restarted matrix skips them. ERROR cases are retried."""
    if results is None or not results.is_file():
        return set()
    rows = (json.loads(line) for line in results.read_text().splitlines() if line.strip())
    return {row["id"] for row in rows if row["result"] in ("PASS", "FAIL")}


@contextlib.contextmanager
def vm_slot():
    """Hold the shared VM slot lock (SUNSHINE_VM_SLOT_LOCK) for one case, so agents never run two VMs at once."""
    path = os.environ.get("SUNSHINE_VM_SLOT_LOCK")
    if not path:
        yield
        return
    with open(path, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def attempt_case(iso, case, boot_wait, results, cross_firmware=False):
    """Run one case; a harness or VM error is recorded and must not abort the remaining matrix."""
    started = time.monotonic()
    detail = ""
    try:
        with vm_slot():
            outcome = "PASS" if run_case(iso, case, boot_wait, cross_firmware) else "FAIL"
    except Exception as error:
        outcome, detail = "ERROR", f"{type(error).__name__}: {error}"[-500:]
        print(f"ERROR {case['id']} {detail}", flush=True)
    if results is not None:
        row = {**case, "iso": str(iso) if iso else "", "result": outcome, "seconds": round(time.monotonic() - started, 1),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "detail": detail}
        with results.open("a") as stream:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    while UPDATE_ROWS and results is not None:
        up_case, up_ok, up_detail, up_seconds = UPDATE_ROWS.pop(0)
        row = {**up_case, "id": up_case["id"] + "+update", "iso": str(iso) if iso else "", "result": "PASS" if up_ok else "FAIL",
               "seconds": up_seconds, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "detail": up_detail}
        with results.open("a") as stream:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    return outcome == "PASS"


def second_guest_ok(load_limit=10.0, mem_gb=None):
    """The second guest starts only when the 1-minute load average is under the limit and RAM is free for it plus 3 GB for the host."""
    if mem_gb is None:
        text = os.environ.get("QVM_MEM", "4G").upper()   # qemu -m syntax: 3072 (MiB) or 3G
        mem_gb = (float(text[:-1]) if text.endswith("G") else float(text) / 1024) + 3
    with open("/proc/meminfo") as stream:
        avail = next(int(line.split()[1]) for line in stream if line.startswith("MemAvailable:")) / 1048576
    return os.getloadavg()[0] < load_limit and avail >= mem_gb


def run_pool(iso, cases, boot_wait, results, cross_firmware, locks, ok_for_second=second_guest_ok, sleep=time.sleep):
    """Two workers share one queue: the first uses locks[0] always, the second locks[1] and only while ok_for_second() says the host can bear it
    (otherwise the first does everything: one guest). Each case holds its lock for the whole guest run. Returns (passed, failed)."""
    todo = queue.Queue()
    for case in cases:
        todo.put(case)
    tally = {"pass": 0, "fail": 0}
    guard = threading.Lock()

    def worker(lock_path, second):
        while True:
            if second and not ok_for_second():
                if todo.empty():
                    return
                sleep(60)
                continue
            try:
                case = todo.get_nowait()
            except queue.Empty:
                return
            with open(lock_path, "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                passed = attempt_case(iso, case, boot_wait, results, cross_firmware)
            with guard:
                tally["pass" if passed else "fail"] += 1

    threads = [threading.Thread(target=worker, args=(path, index == 1)) for index, path in enumerate(locks)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return tally["pass"], tally["fail"]


def interrupt(signum, _frame):
    raise KeyboardInterrupt(f"received signal {signum}")


def main():
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupt)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=pathlib.Path)
    parser.add_argument("cases", type=pathlib.Path)
    parser.add_argument("--limit", type=int, help="run the first N selected cases")
    parser.add_argument("--sun", action="append", help="select one or more suns")
    parser.add_argument("--random-sample", type=int, help="sample N cases from the selected input")
    parser.add_argument("--seed", type=int, default=7141, help="seed for --random-sample")
    parser.add_argument("--boot-wait", type=int, default=75, help="seconds for the live desktop to start")
    parser.add_argument("--cross-firmware", action="store_true",
                        help="after the native installed boot, reboot each positive case with the opposite firmware")
    parser.add_argument("--two-guests", action="store_true",
                        help="a second guest (lock vm2.lock) runs alongside while the 1-minute load is under 10 and RAM allows; one guest otherwise")
    parser.add_argument("--results", type=pathlib.Path,
                        help="append one JSON result per case here; cases already PASS/FAIL there are skipped")
    args = parser.parse_args()
    if INSTALL_TIMEOUT < 1:
        parser.error("SUNSHINE_INSTALL_TIMEOUT must be a positive number of seconds")
    for name in ("limit", "random_sample"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name.replace('_', '-')} must be a positive integer")
    if args.boot_wait < 0:
        parser.error("--boot-wait must be zero or greater")
    if not args.iso.is_file():
        parser.error(f"ISO not found: {args.iso}")
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    try:
        cases = load_cases(args.cases)
    except (OSError, ValueError) as error:
        parser.error(f"invalid case file: {error}")
    if args.sun:
        selected = set(args.sun)
        cases = [case for case in cases if case["sun"] in selected]
    if args.random_sample:
        if args.random_sample > len(cases):
            parser.error(f"requested {args.random_sample} cases from a set of {len(cases)}")
        cases = random.Random(args.seed).sample(cases, args.random_sample)
    if args.limit:
        cases = cases[:args.limit]
    if not cases:
        parser.error("no cases selected")
    done = passed_ids(args.results)
    cases = [case for case in cases if case["id"] not in done]
    passed = failed = 0
    if args.two_guests:
        lock_dir = pathlib.Path(os.environ.get("SUNSHINE_LOCK_DIR", "/home/tak/shrimp-work/locks"))
        passed, failed = run_pool(args.iso.resolve(), cases, args.boot_wait, args.results, args.cross_firmware,
                                  (lock_dir / "vm.lock", lock_dir / "vm2.lock"))
        cases = []
    for case in cases:
        if attempt_case(args.iso.resolve(), case, args.boot_wait, args.results, args.cross_firmware):
            passed += 1
        else:
            failed += 1
    print(f"MATRIX SUMMARY PASS={passed} FAIL={failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
