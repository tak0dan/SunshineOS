#!/usr/bin/env python3
"""Headless QEMU driver for the Eirwen end-to-end test (NixOS minimal ISO as the live installer).

State lives in $EIRWEN_E2E (default /var/tmp/eirwen-e2e); the VM uses ssh port $EIRWEN_E2E_PORT (default 2294), 3 GB RAM,
no display window.  Run it under:  flock /var/tmp/sunshine-vm-slot.lock tools/eirwen-e2e/e2e.py ...
  live ISO KERNEL INITRD [--fresh]   boot the NixOS minimal live system (UEFI, direct kernel) with the target disk, install our ssh key
  boot [--bios]                      boot the installed target disk (UEFI by default, SeaBIOS with --bios)
  ssh CMD...  | push SRC DEST        run a command / copy a tar of files into the guest (live or installed)
  type TEXT | key KEY... | shot FILE  type on the guest keyboard, send qcodes, take a screenshot
  stop                               power the VM off and forget it (the disk stays)
"""
import json, os, pathlib, re, socket, subprocess, sys, time

D = pathlib.Path(os.environ.get("EIRWEN_E2E", "/var/tmp/eirwen-e2e"))
PORT = os.environ.get("EIRWEN_E2E_PORT", "2294")
CODE, VARS = "/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_VARS.4m.fd"
SSH = ["ssh", "-i", str(D / "key"), "-p", PORT, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes"]
PLAIN = {" ": "spc", "-": "minus", "=": "equal", "[": "bracket_left", "]": "bracket_right", ";": "semicolon", "'": "apostrophe",
         "`": "grave_accent", "\\": "backslash", ",": "comma", ".": "dot", "/": "slash", "\n": "ret", "\t": "tab"}
SHIFT = {"_": "minus", "+": "equal", "{": "bracket_left", "}": "bracket_right", ":": "semicolon", '"': "apostrophe",
         "~": "grave_accent", "|": "backslash", "<": "comma", ">": "dot", "?": "slash", "!": "1", "@": "2", "#": "3", "$": "4",
         "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0"}


def qmp(*commands):
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(D / "qmp"))
    f = s.makefile("rw")
    f.readline()
    out = []
    for execute, arguments in (("qmp_capabilities", None),) + commands:
        f.write(json.dumps({"execute": execute, **({"arguments": arguments} if arguments else {})}) + "\n")
        f.flush()
        while True:
            reply = json.loads(f.readline())
            if "return" in reply or "error" in reply:
                break
        if "error" in reply:
            raise SystemExit(f"e2e: {execute}: {reply['error']['desc']}")
        out.append(reply["return"])
    s.close()
    return out[1:]


def key(*keys):
    qmp(("send-key", {"keys": [{"type": "qcode", "data": k} for k in keys], "hold-time": 40}))
    time.sleep(0.06)


def type_text(text, delay=0.08):
    for c in text:
        if c.isascii() and c.isalnum():
            key("shift", c.lower()) if c.isupper() else key(c)
        elif c in PLAIN:
            key(PLAIN[c])
        else:
            key("shift", SHIFT[c])
        time.sleep(delay)


def alive():
    try:
        os.kill(int((D / "pid").read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def qemu(extra, bios=False, cdrom=None, scratch=None):
    if alive():
        raise SystemExit("e2e: already running (stop first)")
    D.mkdir(parents=True, exist_ok=True)
    if not (D / "key").exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "eirwen-e2e", "-f", str(D / "key")], check=True)
    if not (D / "vars.fd").exists():
        (D / "vars.fd").write_bytes(pathlib.Path(VARS).read_bytes())
    firmware = [] if bios else ["-drive", f"if=pflash,format=raw,readonly=on,file={CODE}", "-drive", f"if=pflash,format=raw,file={D}/vars.fd"]
    media = ["-drive", f"file={cdrom},media=cdrom,readonly=on,if=ide"] if cdrom else []
    (D / "serial.log").write_bytes(b"")
    subprocess.run(["qemu-system-x86_64", "-name", "eirwen-e2e", "-enable-kvm", "-cpu", "host", "-smp", "2", "-m", "3G", "-machine", "q35",
                    *firmware, "-drive", f"file={D}/target.qcow2,if=none,id=t,discard=unmap", "-device", "virtio-blk-pci,drive=t,serial=EIRWENE2E",
                    *(["-drive", f"file={scratch},if=none,id=s,discard=unmap", "-device", "virtio-blk-pci,drive=s,serial=EIRWENSCR"] if scratch else []),
                    *media, "-netdev", f"user,id=n,hostfwd=tcp:127.0.0.1:{PORT}-:22", "-device", "virtio-net-pci,netdev=n",
                    "-device", "virtio-vga", "-device", "qemu-xhci", "-device", "usb-tablet", "-display", "none",
                    "-chardev", f"socket,id=ser,path={D}/serial.sock,server=on,wait=off,logfile={D}/serial.log", "-serial", "chardev:ser",
                    "-qmp", f"unix:{D}/qmp,server,nowait", "-pidfile", f"{D}/pid", "-daemonize", *extra], check=True)


def ssh(*cmd, check=True, timeout=None, stdin=None):
    return subprocess.run([*SSH, f"{os.environ.get('EIRWEN_E2E_USER', 'root')}@127.0.0.1", *cmd], check=check, timeout=timeout, stdin=stdin)


def wait_ssh(seconds, user="root"):
    os.environ["EIRWEN_E2E_USER"] = user
    end = time.time() + seconds
    while time.time() < end:
        if subprocess.run([*SSH, f"{user}@127.0.0.1", "true"], capture_output=True).returncode == 0:
            return
        time.sleep(5)
    raise SystemExit(f"e2e: no ssh as {user} within {seconds} s")


def serial_run(text, wait=2.0):
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(D / "serial.sock"))
    s.sendall(text.encode())
    time.sleep(wait)
    s.close()


def live(iso, kernel, initrd, fresh):
    disk = D / "target.qcow2"
    D.mkdir(parents=True, exist_ok=True)
    if fresh or not disk.exists():
        disk.unlink(missing_ok=True)
        (D / "vars.fd").unlink(missing_ok=True)
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), "40G"], check=True)
    # The live store is a RAM disk (1.5 GB at 3 GB RAM): a disk-backed upper layer keeps the nix store of the live system from filling it.
    scratch = D / "scratch.qcow2"
    scratch.unlink(missing_ok=True)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(scratch), "12G"], check=True)
    qemu(["-kernel", kernel, "-initrd", initrd, "-append",
          "init=" + os.environ["EIRWEN_E2E_INIT"] + " root=fstab loglevel=4 console=ttyS0 console=tty0"], cdrom=iso, scratch=scratch)
    # The live image auto-logs in on the serial console: authorise our key for root, then everything goes through ssh.
    pub = (D / "key.pub").read_text().strip()
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(10)
        if b"nixos@nixos" in (D / "serial.log").read_bytes():
            break
    serial_run(f"\nsudo mkdir -p /root/.ssh && echo '{pub}' | sudo tee /root/.ssh/authorized_keys && sudo chmod 700 /root/.ssh && sudo systemctl start sshd\n", 4)
    wait_ssh(120)


def main(argv):
    cmd, args = argv[0], argv[1:]
    if cmd == "live":
        live(args[0], args[1], args[2], "--fresh" in args)
    elif cmd == "boot":
        qemu([], bios="--bios" in args)
    elif cmd == "ssh":
        user = os.environ.get("EIRWEN_E2E_USER", "root")
        sys.exit(ssh(*args, check=False).returncode)
    elif cmd == "wait-ssh":
        wait_ssh(int(args[0]), args[1] if len(args) > 1 else "root")
    elif cmd == "type":
        type_text(" ".join(args))
    elif cmd == "key":
        key(*args)
    elif cmd == "shot":
        qmp(("screendump", {"filename": os.path.abspath(args[0]), "format": "png"}))
    elif cmd == "stop":
        if alive():
            try:
                qmp(("quit", None))
            except Exception:
                os.kill(int((D / "pid").read_text()), 15)
        time.sleep(2)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
