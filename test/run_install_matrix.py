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
INSTALL_TIMEOUT = int(os.environ.get("SUNSHINE_INSTALL_TIMEOUT", "14400"))   # hard cap only; a real hang is caught by the stall watchdog below
STALL_SECONDS = int(os.environ.get("SUNSHINE_INSTALL_STALL", "1200"))        # no log output, disk writes or CPU for this long = hung
POLL_SECONDS = int(os.environ.get("SUNSHINE_INSTALL_POLL", "30"))
FAIL_INFO = {}   # case id -> why it failed (phase, reason, log tail, serial tail, screenshot); attempt_case copies it into the result row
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
        'unmount() { for i in 1 2 3 4 5 6; do umount "$1" 2>/dev/null && return 0; sleep 5; done; '
        'echo "umount $1 still busy after 30 s; holders:" >&2; fuser -vm "$1" >&2 || true; umount "$1"; }',
        'unmount "$MNT/boot/efi"',
    ]
    if case["filesystem"] == "btrfs":
        script.append('unmount "$MNT/home"')
    script.append('unmount "$MNT"')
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


POLL_COMMAND = (
    "bash -c 'printf \"rc=%s\\n\" \"$(cat /tmp/matrix-install.rc 2>/dev/null)\"; set -- $(cat /sys/block/vda/stat); echo vda=$7; "
    "read _ u n sy _ </proc/stat; echo cpu=$((u+n+sy)); echo size=$(stat -c %s /tmp/matrix-install.log 2>/dev/null || echo 0); "
    "echo --LOG--; tail -n 50 /tmp/matrix-install.log 2>/dev/null'"
)
HUNG_EVIDENCE = ("ps -eo pid,ppid,etime,time,stat,args --sort=-time | head -30; echo; dmesg | tail -30; echo; "
                 "tail -n 40 /var/log/sunshine-install.log 2>/dev/null")


def parse_poll(text):
    """The guest's heartbeat line set: rc (empty while running), disk sectors written, busy CPU jiffies, log size, log tail."""
    head, _, tail = text.partition("--LOG--\n")
    values = dict(line.split("=", 1) for line in head.splitlines() if "=" in line)
    number = lambda key: int(values[key]) if values.get(key, "").isdigit() else None
    return {"rc": values.get("rc", "").strip(), "vda": number("vda"), "cpu": number("cpu"), "size": number("size"), "log": tail}


def phase_of(log_tail):
    """The step the installer was in: a running step (last line ends with ...), else the last '==>' / tick line, else the last line."""
    lines = [line.strip() for line in log_tail.splitlines() if line.strip()]
    if lines and lines[-1].endswith("..."):   # a step that started and has not printed its tick yet is the one that is running
        return lines[-1][:120]
    marks = [line for line in lines if line.startswith("==>") or line.startswith("✔")]
    return (marks or lines or ["(no output)"])[-1][:120]


def host_activity(env):
    """What the guest's qemu process did on the host: (CPU jiffies, bytes read+written) or None. Works when the guest cannot answer ssh,
    so a guest that is busy but starved (swapping, a hook running without output) is not mistaken for a hung one."""
    try:
        pid = int((pathlib.Path(env["SUNSHINE_QVM"]) / "pid").read_text())
        stat = pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        io = dict(line.split(": ") for line in pathlib.Path(f"/proc/{pid}/io").read_text().splitlines())
        return int(stat[11]) + int(stat[12]), int(io["rchar"]) + int(io["wchar"])
    except (OSError, KeyError, ValueError, IndexError):
        return None


def run_install(env, command, case, *, poll=None, sleep=time.sleep, clock=time.monotonic, host=host_activity):
    """Run the installer detached in the guest and watch a heartbeat (log growth, disk writes, CPU) instead of one wall-clock timeout:
    a slow host passes, a real hang fails after STALL_SECONDS with the step name. Returns a CompletedProcess whose returncode is the
    installer's (124 hard cap, 125 stalled, 126 guest unreachable) and whose stdout is the last log lines; .phase names the step."""
    poll = poll or guest
    poll(env, "rm -f /tmp/matrix-install.rc; nohup bash -c " + shlex.quote(command + "; echo $? >/tmp/matrix-install.rc") + " >/dev/null 2>&1 &", timeout=60)
    start = last_alive = clock()
    seen, log, phase, seen_host = {}, "", "(starting)", host(env)
    while True:
        sleep(POLL_SECONDS)
        try:
            reply = poll(env, POLL_COMMAND, timeout=90)
            state = parse_poll(reply.stdout) if reply.returncode == 0 else None
        except (subprocess.TimeoutExpired, OSError):
            state = None
        now = clock()
        if state:
            log, phase = state["log"] or log, phase_of(state["log"]) if state["log"] else phase
            if state["rc"].isdigit():
                done = subprocess.CompletedProcess(command, int(state["rc"]), log, "")
                done.phase = phase
                return done
            moved = (state["size"] != seen.get("size") or state["vda"] != seen.get("vda")
                     or (state["cpu"] is not None and seen.get("cpu") is not None and state["cpu"] - seen["cpu"] > 100))
            if moved or not seen:
                last_alive = now
            seen = {key: state[key] for key in ("size", "vda", "cpu")}
        if not state:
            # the guest does not answer: judge by what qemu does on the host (>20% of a core, or >1 MiB of I/O, since the last look)
            sample, before = host(env), seen_host
            if sample and before and (sample[0] - before[0] > POLL_SECONDS * 20 or sample[1] - before[1] > 1 << 20):
                last_alive = now
            seen_host = sample or before
        quiet = now - last_alive
        reason = None
        if now - start > install_timeout(case):
            code, reason = 124, f"hard cap {install_timeout(case)} s reached"
        elif quiet > STALL_SECONDS:
            code, reason = (126, "guest unreachable") if not state else (125, "stalled")
            reason += f" for {int(quiet)} s (no log output, disk writes, guest or qemu CPU; limit {STALL_SECONDS} s)"
        if reason:
            evidence = ""
            try:
                evidence = poll(env, HUNG_EVIDENCE, timeout=60).stdout
            except (subprocess.TimeoutExpired, OSError):
                pass
            done = subprocess.CompletedProcess(command, code, log, reason + "\n" + evidence)
            done.phase = phase
            return done


def tail_text(path, lines):
    try:
        return "\n".join(pathlib.Path(path).read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def record_failure(case, env, phase, reason, log=""):
    """Everything the next reader needs: phase, the limits in force, the log tail, the guest console tail and a screenshot."""
    shot = LOG_ROOT / f"{case['id']}-fail.png"
    try:
        qvm(["shot", str(shot)], env, timeout=30)
    except (subprocess.TimeoutExpired, OSError):
        shot = "(no screenshot)"
    FAIL_INFO[case["id"]] = (
        f"phase={phase}; {reason}; install cap {install_timeout(case)} s, stall limit {STALL_SECONDS} s\n"
        f"--- install log (last 50) ---\n" + "\n".join(log.splitlines()[-50:]) +
        f"\n--- guest console (serial, last 20) ---\n{tail_text(pathlib.Path(env['SUNSHINE_QVM']) / 'serial.log', 20)}\nscreenshot: {shot}")


# the live root is an overlay (upperdir = the tree); overlay it again over the installer's source, lower = tree over the ISO image
DEVLOOP_SRC_PREP = (
    "set -eu; up=$(findmnt -no OPTIONS / | tr , '\\n' | sed -n 's/^upperdir=//p'); test -d \"$up\"; "
    "mount -t overlay overlay -o \"lowerdir=$up:/run/archiso/airootfs\" /run/archiso/airootfs"
)


def run_case(iso, case, boot_wait, cross_firmware=False):
    started = time.monotonic()
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    case_dir = tempfile.TemporaryDirectory(prefix="sunshine-qvm-matrix-", dir=RUN_ROOT)
    ok = False
    phase = "start-vm"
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
        phase = "live-boot"
        # QVM_COW_TREE (test/devloop.sh): the key is already in the live image, so wait for sshd instead of typing the bootstrap
        devloop = bool(os.environ.get("QVM_COW_TREE"))
        if not devloop:
            time.sleep(boot_wait)
        # A first boot can spend over a minute bringing up KDE before the
        # helper can type into Konsole and establish SSH. Keep that setup
        # budget separate from the live install timeout.
        setup = qvm(["wait-ssh", str(LIVE_SETUP_TIMEOUT)] if devloop else ["live-ssh"], env, timeout=LIVE_SETUP_TIMEOUT + 60)
        if setup.returncode != 0:
            raise RuntimeError(setup.stderr or setup.stdout)
        if devloop:   # sshd is up long before the keyring is populated (pacman-init): the typed bootstrap used to hide that wait
            guest(env, "systemctl is-system-running --wait", timeout=LIVE_SETUP_TIMEOUT)
        boot_metrics.save(qvm, env, LOG_ROOT / f"{case['id']}-live-metrics.json")   # live boot time and memory (research/550 #8)

        if devloop:
            # The installer copies /run/archiso/airootfs (the ISO image). Lay the live session's writable layer (the tree) over that path
            # so the installed system gets the tree's starmap, flavors, repository config and tools, not the ISO's.
            laid = guest(env, DEVLOOP_SRC_PREP)
            if laid.returncode != 0:
                raise RuntimeError("dev loop: cannot lay the tree over the installer source: " + (laid.stderr or laid.stdout).strip()[-200:])
            have = guest(env, f"test -f /run/archiso/airootfs/usr/share/sunshine/flavors/{shlex.quote(case['sun'])}.json")
            if have.returncode != 0 and case["expected"] != "failure":
                reason = f"BLOCKED, not a product bug: neither the ISO nor the tree has the Sun '{case['sun']}'; add its starmap to the tree (test/devloop.sh tree) or use a newer ISO"
                record_failure(case, env, "devloop-iso", reason)
                (LOG_ROOT / f"{case['id']}.log").write_text(reason + "\n")
                print(f"FAIL {case['id']} {reason}", flush=True)
                return False

        before = disk_write_stats(env) if case["expected"] == "failure" else ""
        if case["expected"] == "failure" and not before:
            raise RuntimeError("could not read target-disk write counters before negative case")
        password, command = install_command(case)
        pass_path = "/tmp/matrix-password"
        guest(env, secret_file_command(pass_path, password))
        if case["encryption"] == "on":
            guest(env, "printf 'matrix-luks-pass' >/tmp/matrix-luks.key")
        phase = "install"
        result = run_install(env, command, case)
        transcript = guest(env, "cat /tmp/matrix-install.log 2>/dev/null; echo; echo '--- /var/log/sunshine-install.log (last 200; the installer log copy of the output above) ---'; tail -n 200 /var/log/sunshine-install.log 2>/dev/null")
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
                    if post_install_update.run.raw:   # the plain-pacman contract row: id+update-raw
                        UPDATE_ROWS.append(({**case, "id": case["id"] + "+update-raw"}, *post_install_update.run.raw, 0.0))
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
        if not ok and case["expected"] != "failure":
            installed = getattr(result, "phase", phase)
            why = (result.stderr or "").strip() or f"installer exit {result.returncode}"
            if result.returncode == 0 and "SUNSHINE_INSTALL_OK" in marker.stdout:   # the install passed; verification or boot failed
                installed = "verify/boot of the installed system"
                why = "see INSTALL VERIFICATION FAILED / INSTALLED TARGET BOOT FAILED in the case log"
            record_failure(case, env, installed, why, log)
        case_log.write_text(log)
        elapsed = round(time.monotonic() - started, 1)
        outcome = case.get("expected", "success").upper()
        print(f"{'PASS' if ok else 'FAIL'} {case['id']} expected={outcome} {elapsed}s {case_log}", flush=True)
        return ok
    except Exception as error:
        record_failure(case, env, phase, f"{type(error).__name__}: {error}"[-300:])
        raise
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
        outcome, detail = "ERROR", (FAIL_INFO.pop(case["id"], "") or f"{type(error).__name__}: {error}")[-6000:]
        print(f"ERROR {case['id']} {detail}", flush=True)
    if outcome == "FAIL" and not detail:
        detail = FAIL_INFO.pop(case["id"], "")[-6000:]
    if results is not None:
        row = {**case, "iso": str(iso) if iso else "", "result": outcome, "seconds": round(time.monotonic() - started, 1),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "detail": detail}
        with results.open("a") as stream:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    while UPDATE_ROWS and results is not None:
        up_case, up_ok, up_detail, up_seconds = UPDATE_ROWS.pop(0)
        row = {**up_case, "id": up_case["id"] if "+" in up_case["id"] else up_case["id"] + "+update", "iso": str(iso) if iso else "", "result": "PASS" if up_ok else "FAIL",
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
