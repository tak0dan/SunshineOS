#!/usr/bin/env python3
"""Midra end to end from the real Sunshine ISO: live boot -> Calamares-shaped target -> sunshine-midra-install -> reboot into the result.
Reuses the Eirwen QEMU driver (tools/eirwen-e2e/e2e.py): same QMP typing, screenshots, ssh. State in $MIDRA_E2E (default /var/tmp/midra-e2e), ssh port 2292.
Run the whole session under:  flock /var/tmp/sunshine-vm-slot.lock tools/midra-e2e/iso-e2e.py ...
  live ISO [--fresh] [--size GB]    boot the ISO (text mode), authorise our ssh key through the autologin console, wait for ssh
  boot [--bios]                      boot the installed disk (UEFI by default)
  ssh CMD... | push SRC DEST | type | key | shot FILE | stop    as in e2e.py (push = tar of a file or directory)
The disk (target.qcow2) is deleted by `stop --purge`; delete it when the session ends (shared disk rule).
"""
import importlib.util, os, pathlib, subprocess, sys, time

os.environ.setdefault("EIRWEN_E2E", "/var/tmp/midra-e2e"); os.environ.setdefault("EIRWEN_E2E_PORT", "2292")
spec = importlib.util.spec_from_file_location("e2e", pathlib.Path(__file__).resolve().parents[1] / "eirwen-e2e/e2e.py")
e2e = importlib.util.module_from_spec(spec); spec.loader.exec_module(e2e)
D = e2e.D


def live(iso, fresh, size):
    D.mkdir(parents=True, exist_ok=True)
    boot = D / "isoboot"; boot.mkdir(exist_ok=True)
    if not (boot / "vmlinuz-linux").exists():
        subprocess.run(["7z", "e", "-y", f"-o{boot}", iso, "arch/boot/x86_64/vmlinuz-linux", "arch/boot/x86_64/initramfs-linux.img"], check=True, capture_output=True)
    disk = D / "target.qcow2"
    if fresh or not disk.exists():
        disk.unlink(missing_ok=True); (D / "vars.fd").unlink(missing_ok=True)
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), f"{size}G"], check=True)
    # direct kernel boot: the ISO stays the cdrom (archisodevice), multi-user.target gives the root autologin text console on tty1
    e2e.qemu(["-kernel", str(boot / "vmlinuz-linux"), "-initrd", str(boot / "initramfs-linux.img"), "-append",
              "archisobasedir=arch archisodevice=/dev/sr0 cow_spacesize=2G console=ttyS0 systemd.unit=multi-user.target"], cdrom=iso)
    pub = (D / "key.pub").read_text().strip()
    end = time.time() + 600
    while time.time() < end:   # the console is ready when the serial or screen shows a prompt: simply retry the key setup until ssh answers
        time.sleep(20)
        e2e.type_text("\n"); e2e.type_text(f"mkdir -p /root/.ssh; echo '{pub}' > /root/.ssh/authorized_keys; chmod 700 /root/.ssh; systemctl start sshd\n", 0.03)
        try: e2e.wait_ssh(20); return
        except SystemExit: pass
    raise SystemExit("iso-e2e: no ssh within 10 minutes")


def main(a):
    if a[0] == "live":
        live(a[1], "--fresh" in a, a[a.index("--size") + 1] if "--size" in a else "30")
    elif a[0] == "push":
        subprocess.run(f"tar -C {os.path.dirname(os.path.abspath(a[1]))} -cf - {os.path.basename(a[1])} | {' '.join(e2e.SSH)} root@127.0.0.1 'tar -C {a[2]} -xf -'", shell=True, check=True)
    elif a[0] == "stop" and "--purge" in a:
        e2e.main(["stop"]); [p.unlink(missing_ok=True) for p in D.glob("*.qcow2")]
    else:
        e2e.main(a)


if __name__ == "__main__":
    main(sys.argv[1:])
