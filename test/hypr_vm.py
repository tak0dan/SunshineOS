#!/usr/bin/env python3
"""Headless QEMU runner for the Hyprland low-memory / GPU measurements (research/670).

  SUNSHINE_QVM=DIR QVM_PORT=2340 test/hypr_vm.py start --disk D.qcow2 [--iso X.iso] [--mem MiB] [--gl none|virtio-gl] [--cpus N]
  ... shot FILE.png | ssh CMD... | wait-ssh SEC | stop

--gl none      : -device virtio-vga, no 3D (Mesa llvmpipe in the guest)
--gl virtio-gl : -device virtio-vga-gl -display egl-headless (host GPU through virglrenderer)
No sound, no gtk window; screenshots go through QMP screendump. The caller holds /var/tmp/sunshine-vm-slot.lock.
"""
import argparse
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import qvm  # noqa: E402  (reads SUNSHINE_QVM and QVM_PORT)


def start(args):
    if qvm.alive():
        raise SystemExit("hypr_vm: already running")
    D = qvm.D
    D.mkdir(parents=True, exist_ok=True)
    if not (D / "key").exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "hyprvm", "-f", str(D / "key")], check=True)
    if args.fresh_vars or not (D / "vars.fd").exists():
        (D / "vars.fd").write_bytes(pathlib.Path(qvm.VARS).read_bytes())
    if args.gl == "virtio-gl":
        video = ["-device", "virtio-vga-gl,xres=1280,yres=800", "-display", "egl-headless,rendernode=/dev/dri/renderD128"]
    else:
        video = ["-device", "virtio-vga,xres=1280,yres=800", "-display", "none"]
    media = ["-drive", f"file={os.path.abspath(args.iso)},media=cdrom,readonly=on", "-boot", "d"] if args.iso else []
    cmd = ["qemu-system-x86_64", "-name", "sunshine-hypr-vm", "-enable-kvm", "-cpu", "host", "-smp", str(args.cpus),
           "-m", str(args.mem), "-machine", "q35",
           "-drive", f"if=pflash,format=raw,readonly=on,file={qvm.CODE}", "-drive", f"if=pflash,format=raw,file={D}/vars.fd",
           "-drive", f"file={args.disk},if=virtio,discard=unmap", *media,
           "-netdev", f"user,id=n,hostfwd=tcp:127.0.0.1:{qvm.PORT}-:22", "-device", "virtio-net-pci,netdev=n,id=net0",
           *video, "-device", "qemu-xhci", "-device", "usb-tablet",
           "-serial", f"file:{D}/serial.log", "-qmp", f"unix:{D}/qmp,server,nowait", "-pidfile", f"{D}/pid", "-daemonize"]
    subprocess.run(cmd, check=True)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--disk", required=True)
    s.add_argument("--iso")
    s.add_argument("--mem", type=int, default=3072)
    s.add_argument("--cpus", type=int, default=2)
    s.add_argument("--gl", choices=("none", "virtio-gl"), default="none")
    s.add_argument("--fresh-vars", action="store_true")
    sub.add_parser("stop")
    sh = sub.add_parser("shot")
    sh.add_argument("file")
    sh = sub.add_parser("ssh")
    sh.add_argument("command", nargs="*")
    w = sub.add_parser("wait-ssh")
    w.add_argument("seconds", type=int, nargs="?", default=300)
    sub.add_parser("live-ssh")
    k = sub.add_parser("key")
    k.add_argument("combo", nargs="+")
    t = sub.add_parser("type")
    t.add_argument("text")
    a = p.parse_args()
    if a.cmd == "start":
        start(a)
    elif a.cmd == "stop":
        if qvm.alive():
            pid = int((qvm.D / "pid").read_text())
            os.kill(pid, 15)
            for _ in range(50):
                try:
                    os.kill(pid, 0)
                except OSError:
                    break
                time.sleep(0.2)
    elif a.cmd == "shot":
        qvm.screenshot(a.file)
    elif a.cmd == "ssh":
        os.execvp("ssh", qvm.SSH + a.command)
    elif a.cmd == "wait-ssh":
        return 0 if qvm.wait_ssh(a.seconds) else 1
    elif a.cmd == "live-ssh":
        qvm.live_ssh()
    elif a.cmd == "key":
        qvm.main(["key", *a.combo])
    elif a.cmd == "type":
        qvm.type_text(a.text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
