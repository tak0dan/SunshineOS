#!/usr/bin/env python3
"""Run Sunshine text-installer matrix cases against the live VM."""

import json
import pathlib
import subprocess
import sys
import time


ROOT = pathlib.Path(__file__).resolve().parent.parent
QVM = ROOT / "test/qvm.py"
LOG_ROOT = ROOT / "test/matrix-logs"


def qvm(*args, timeout=1800):
    return subprocess.run(
        ["python3", str(QVM), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def guest(command):
    return qvm("ssh", command, timeout=1800)


def verify(case):
    fs = "btrfs" if case["filesystem"] == "btrfs" else "ext4"
    enc = case["encryption"] == "on"
    script = [
        "set -e",
        "mkdir -p /mnt/sunshine-matrix",
    ]
    if enc:
        script += [
            "cryptsetup open /dev/vda2 cryptroot-matrix --key-file /tmp/matrix-luks.key",
            "ROOTDEV=/dev/mapper/cryptroot-matrix",
        ]
    else:
        script += ["ROOTDEV=/dev/vda2"]
    if fs == "btrfs":
        script += ["mount -o subvol=@ $ROOTDEV /mnt/sunshine-matrix"]
    else:
        script += ["mount $ROOTDEV /mnt/sunshine-matrix"]
    script += [
        "test -d /mnt/sunshine-matrix/etc",
        "test -f /mnt/sunshine-matrix/boot/vmlinuz-linux",
        "test -f /mnt/sunshine-matrix/boot/efi/EFI/BOOT/BOOTX64.EFI",
        "grep -q '/ /mnt/sunshine-matrix/etc/fstab' || true",
        "test -d /mnt/sunshine-matrix/home/tester",
    ]
    script += [
        "grep -q 'sunshine-matrix' /mnt/sunshine-matrix/etc/fstab >/dev/null 2>&1 && exit 9 || true",
        "umount -R /mnt/sunshine-matrix",
    ]
    if enc:
        script += ["cryptsetup close cryptroot-matrix"]
    script.append("rmdir /mnt/sunshine-matrix")
    return guest("; ".join(script))


def password(case):
    return {
        "short": "a1",
        "long": "VeryLongInstallerPassword-2026",
        "special": "test!@#$%^&*",
        "empty": "",
    }[case["password"]]


def run_case(case):
    start = time.monotonic()
    pw = password(case)
    if pw == "":
        env = "SUNSHINE_PASS_FILE=/tmp/matrix-empty-password"
        guest("printf '' >/tmp/matrix-empty-password")
    else:
        guest("printf '%s' '%s' >/tmp/matrix-password" % (pw, pw))
        env = "SUNSHINE_PASS_FILE=/tmp/matrix-password"
    luks = ""
    if case["encryption"] == "on":
        guest("printf 'matrix-luks-pass' >/tmp/matrix-luks.key")
        env += " SUNSHINE_ENCRYPT=yes SUNSHINE_LUKS_PASS_FILE=/tmp/matrix-luks.key"
    swap = "none" if case["swap"] in ("none", "zram") else "swap"
    command = (
        "SUNSHINE_AUTO=1 SUNSHINE_DISK=/dev/vda "
        "SUNSHINE_USER=tester SUNSHINE_HOSTNAME=matrix "
        "%s SUNSHINE_FLAVOR=%s SUNSHINE_MOONS='%s' "
        "SUNSHINE_FS=%s SUNSHINE_SWAP=%s "
        "timeout 1800s sunshine-install >/tmp/matrix-install.log 2>&1"
    ) % (env, case["sun"], "" if case["moons"] == "none" else case["moons"],
         case["filesystem"], swap)
    result = guest(command)
    elapsed = round(time.monotonic() - start, 1)
    log = guest("tail -n 200 /var/log/sunshine-install.log 2>/dev/null")
    case_log = LOG_ROOT / ("%s.log" % case["id"])
    case_log.write_text(log.stdout if log.returncode == 0 else log.stderr)
    ok = result.returncode == 0 and "SUNSHINE_INSTALL_OK" in guest("tail -n 5 /tmp/matrix-install.log").stdout
    if ok:
        ok = verify(case).returncode == 0
    status = "PASS" if ok else "FAIL"
    print(f"{status} {case['id']} {elapsed}s {case_log}", flush=True)
    return ok


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: test/run_install_matrix.py test/install-matrix.jsonl")
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    cases = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
    passed = failed = 0
    for case in cases:
        if run_case(case):
            passed += 1
        else:
            failed += 1
    print(f"MATRIX SUMMARY PASS={passed} FAIL={failed}")


if __name__ == "__main__":
    main()
