#!/usr/bin/env python3
"""Run isolated BIOS/UEFI text-installer cases and assert success or safe rejection."""

import argparse
import json
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import time


ROOT = pathlib.Path(__file__).resolve().parent.parent
QVM = ROOT / "test/qvm.py"
LOG_ROOT = ROOT / "test/matrix-logs"
RUN_ROOT = pathlib.Path(os.environ.get("SUNSHINE_MATRIX_TMP", "/var/tmp/sunshine-qvm-matrix"))
PASS = {
    "short": "a1",
    "long": "VeryLongInstallerPassword-2026",
    "special": "test!@#$%^&*",
    "empty": "",
}
FAILURE_TEXT = {
    "empty-password": ("Empty password.", "Empty secret file:"),
    "disk-too-small": "is too small:",
    "selected-packages-too-large": "selected Sun and Moon packages need",
}


def qvm(args, env, timeout=1800):
    return subprocess.run(
        ["python3", str(QVM), *args], env={**os.environ, **env},
        capture_output=True, text=True, timeout=timeout,
    )


def guest(env, command):
    return qvm(["ssh", command], env, timeout=1800)


def disk_digest(env):
    result = guest(env, "dd if=/dev/vda bs=1M count=4 status=none | sha256sum")
    return result.stdout.strip() if result.returncode == 0 else ""


def verify(env, case):
    encrypted = case["encryption"] == "on"
    script = ["set -ex", "mkdir -p /mnt/sunshine-matrix"]
    if encrypted:
        script += [
            "if cryptsetup status cryptroot >/dev/null 2>&1; then ROOTDEV=/dev/mapper/cryptroot; MAPPER_TO_CLOSE=; "
            "else cryptsetup open /dev/vda2 cryptroot-matrix --key-file /tmp/matrix-luks.key; "
            "ROOTDEV=/dev/mapper/cryptroot-matrix; MAPPER_TO_CLOSE=cryptroot-matrix; fi",
        ]
    else:
        script += ["ROOTDEV=/dev/vda2"]
    if case["filesystem"] == "btrfs":
        script += [
            "mount -o subvol=@ $ROOTDEV /mnt/sunshine-matrix",
            "mount -o subvol=@home $ROOTDEV /mnt/sunshine-matrix/home",
        ]
    else:
        script.append("mount $ROOTDEV /mnt/sunshine-matrix")
    script += [
        "test -d /mnt/sunshine-matrix/etc",
        "test -f /mnt/sunshine-matrix/boot/vmlinuz-linux",
        "test -f /mnt/sunshine-matrix/boot/initramfs-linux.img",
        "test -d /mnt/sunshine-matrix/home/tester",
        f"grep -qx '{case['sun']}' /mnt/sunshine-matrix/var/lib/sunshine/flavor",
    ]
    expected_moons = "" if case["moons"] == "none" else case["moons"].replace(",", " ")
    script.append(
        "test \"$(tr '\\n' ' ' </mnt/sunshine-matrix/var/lib/sunshine/moons | sed 's/ $//')\" = "
        + "'" + expected_moons + "'"
    )
    # Pacman duplicate ownership can make every later update appear corrupt even
    # when the first package transaction succeeded. Treat its database check as
    # an install invariant, across both encrypted and plain targets.
    script.append("arch-chroot /mnt/sunshine-matrix pacman -Dk")
    if case["firmware"] == "uefi":
        script += [
            "mkdir -p /mnt/sunshine-matrix/boot/efi",
            "mount /dev/vda1 /mnt/sunshine-matrix/boot/efi",
            "test -f /mnt/sunshine-matrix/boot/efi/EFI/BOOT/BOOTX64.EFI",
            "sync",
            "umount /mnt/sunshine-matrix/boot/efi",
        ]
    else:
        script.append("test -f /mnt/sunshine-matrix/boot/grub/i386-pc/normal.mod")
    if case["filesystem"] == "btrfs":
        script.append("umount /mnt/sunshine-matrix/home")
    script.append("umount /mnt/sunshine-matrix")
    if encrypted:
        script.append('[ -z "$MAPPER_TO_CLOSE" ] || cryptsetup close "$MAPPER_TO_CLOSE"')
    script.append("rmdir /mnt/sunshine-matrix")
    return guest(env, "; ".join(script))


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


def run_case(iso, case, boot_wait):
    started = time.monotonic()
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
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
        setup = qvm(["live-ssh"], env, timeout=120)
        if setup.returncode != 0:
            raise RuntimeError(setup.stderr or setup.stdout)

        before = disk_digest(env) if case["expected"] == "failure" else ""
        password = PASS[case["password"]]
        pass_path = "/tmp/matrix-password"
        guest(env, "printf '%s' '%s' >%s" % (password, password, pass_path))
        env_args = f"SUNSHINE_PASS_FILE={pass_path}"
        if case["encryption"] == "on":
            guest(env, "printf 'matrix-luks-pass' >/tmp/matrix-luks.key")
            env_args += " SUNSHINE_ENCRYPT=yes SUNSHINE_LUKS_PASS_FILE=/tmp/matrix-luks.key"
        swap = "swap" if case["swap"] == "file" else "none"
        command = (
            "SUNSHINE_AUTO=1 SUNSHINE_DISK=/dev/vda SUNSHINE_USER=tester SUNSHINE_HOSTNAME=matrix "
            f"{env_args} SUNSHINE_FLAVOR={case['sun']} SUNSHINE_MOONS='{'' if case['moons'] == 'none' else case['moons']}' "
            f"SUNSHINE_FS={case['filesystem']} SUNSHINE_SWAP={swap} "
            "timeout 1800s sunshine-install >/tmp/matrix-install.log 2>&1"
        )
        result = guest(env, command)
        transcript = guest(env, "cat /tmp/matrix-install.log 2>/dev/null; tail -n 200 /var/log/sunshine-install.log 2>/dev/null")
        log = transcript.stdout + transcript.stderr
        case_log = LOG_ROOT / f"{case['id']}.log"
        if case["expected"] == "failure":
            after = disk_digest(env)
            ok = expected_failure(case, result, log, before, after)
        else:
            marker = guest(env, "tail -n 5 /tmp/matrix-install.log")
            ok = result.returncode == 0 and "SUNSHINE_INSTALL_OK" in marker.stdout
            if ok:
                verification = verify(env, case)
                ok = verification.returncode == 0
                if not ok:
                    log += "\nINSTALL VERIFICATION FAILED\n" + verification.stdout + verification.stderr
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=pathlib.Path)
    parser.add_argument("cases", type=pathlib.Path)
    parser.add_argument("--limit", type=int, help="run the first N selected cases")
    parser.add_argument("--sun", action="append", help="select one or more suns")
    parser.add_argument("--random-sample", type=int, help="sample N cases from the selected input")
    parser.add_argument("--seed", type=int, default=7141, help="seed for --random-sample")
    parser.add_argument("--boot-wait", type=int, default=75, help="seconds for the live desktop to start")
    args = parser.parse_args()
    if not args.iso.is_file():
        parser.error(f"ISO not found: {args.iso}")
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    cases = [json.loads(line) for line in args.cases.read_text().splitlines() if line]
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
    passed = failed = 0
    for case in cases:
        if run_case(args.iso.resolve(), case, args.boot_wait):
            passed += 1
        else:
            failed += 1
    print(f"MATRIX SUMMARY PASS={passed} FAIL={failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
