#!/usr/bin/env python3
"""Drive one QEMU test VM (UEFI by default): boot an ISO or the installed disk, click, type, take screenshots, ssh.

  test/qvm.py iso FILE.iso [--bios]   a fresh 80 GB (sparse) target disk, boot the live medium
  test/qvm.py disk [--bios]           boot the installed target disk
  test/qvm.py user-ssh PASSWORD       the same on an installed system, after logging in
  test/qvm.py shot FILE.png | click X Y | type TEXT | key COMBO... | ssh [CMD] | live-ssh | wait-ssh [SEC] | stop

Installed systems run no sshd: log in on the display first, then use user-ssh. live-ssh/user-ssh type keys, so never run them while GRUB
or the login screen has the focus (the letter e in "konsole" opens GRUB's edit mode).
Coordinates are those of the screenshot. live-ssh opens a terminal in the live session and lets this host in over ssh.
QVM_COW_TREE=DIR (with iso): boot the ISO's kernel directly and give the live session DIR as its writable layer (archiso cow_label/cow_directory),
so the live system is the ISO plus that tree, with no ISO rebuild and no key typing (see docs/DEVLOOP.md; DIR is made by test/devloop.sh tree).
State lives in ~/.cache/sunshine-qvm (SUNSHINE_QVM overrides). QVM_MEM sets memory; QVM_PORT overrides the per-VM SSH port.
"""
import http.server
import json
import os
import pathlib
import re
import shlex
import socket
import struct
import subprocess
import sys
import threading
import time

D = pathlib.Path(os.environ.get("SUNSHINE_QVM", pathlib.Path.home() / ".cache/sunshine-qvm"))


def port_for(directory, override=None):
    """Persist one locally allocated SSH forward per VM directory; retain explicit ports for older scripts."""
    if override is not None:
        try:
            port = int(override)
        except ValueError as error:
            raise SystemExit(f"qvm: invalid QVM_PORT: {override!r}") from error
        if not 1 <= port <= 65535:
            raise SystemExit(f"qvm: invalid QVM_PORT: {override!r}")
        return str(port)

    directory = pathlib.Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "ssh-port"
    try:
        port = path.read_text(encoding="ascii").strip()
        if not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise SystemExit(f"qvm: invalid saved SSH port in {path}")
        return port
    except FileNotFoundError:
        pass

    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = str(reservation.getsockname()[1])
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return port_for(directory)
    with os.fdopen(fd, "w", encoding="ascii") as saved:
        saved.write(port + "\n")
    return port


PORT = port_for(D, os.environ.get("QVM_PORT"))
LIVE_SSH_ATTEMPTS = 3
TEXT_KEY_DELAY = float(os.environ.get("QVM_KEY_DELAY", "0.2"))   # a loaded host duplicates or drops keys at a faster cadence
CODE = "/usr/share/edk2/x64/OVMF_CODE.4m.fd"
VARS = "/usr/share/edk2/x64/OVMF_VARS.4m.fd"
SSH = ["ssh", "-i", str(D / "key"), "-p", PORT, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "root@127.0.0.1"]
PLAIN = {" ": "spc", "-": "minus", "=": "equal", "[": "bracket_left", "]": "bracket_right", ";": "semicolon", "'": "apostrophe",
         "`": "grave_accent", "\\": "backslash", ",": "comma", ".": "dot", "/": "slash", "\n": "ret", "\t": "tab"}
SHIFT = {"_": "minus", "+": "equal", "{": "bracket_left", "}": "bracket_right", ":": "semicolon", '"': "apostrophe",
         "~": "grave_accent", "|": "backslash", "<": "comma", ">": "dot", "?": "slash", "!": "1", "@": "2", "#": "3", "$": "4",
         "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0"}
ALIAS = {"meta": "meta_l", "alt": "alt", "ctrl": "ctrl", "shift": "shift", "enter": "ret", "esc": "esc", "pgdn": "pgdn"}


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
            raise SystemExit(f"qvm: {execute}: {reply['error']['desc']}")
        out.append(reply["return"])
    s.close()
    return out[1:]


def send(keys):
    qmp(("send-key", {"keys": [{"type": "qcode", "data": k} for k in keys], "hold-time": 40}))
    time.sleep(0.06)


def type_text(text):
    for c in text:
        if c.isascii() and c.isalnum():
            send(["shift", c.lower()] if c.isupper() else [c])
        elif c in PLAIN:
            send([PLAIN[c]])
        else:
            send(["shift", SHIFT[c]])
        # SDDM can drop consecutive QMP key events at the default send cadence.
        time.sleep(TEXT_KEY_DELAY)


def screenshot(path):
    path = os.path.abspath(path)
    qmp(("screendump", {"filename": path, "format": "png"}))


def size():
    screenshot(D / "size.png")
    return struct.unpack(">II", (D / "size.png").read_bytes()[16:24])


def click(x, y):
    w, h = size()
    where = [{"type": "abs", "data": {"axis": a, "value": int(v * 32767 / m)}} for a, v, m in (("x", x, w), ("y", y, h))]
    button = lambda down: ("input-send-event", {"events": [{"type": "btn", "data": {"button": "left", "down": down}}]})
    qmp(("input-send-event", {"events": where}))
    time.sleep(0.2)
    qmp(button(True))
    time.sleep(0.1)
    qmp(button(False))


def alive():
    try:
        os.kill(int((D / "pid").read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def cow_boot(iso, tree):
    """Direct-kernel boot of the live ISO with TREE as its upper layer: returns the extra qemu arguments. The image is rebuilt on every start, so each run is a fresh copy of the tree."""
    boot = D / "boot"
    boot.mkdir(exist_ok=True)
    subprocess.run(["bsdtar", "-xf", iso, "-C", str(boot), "arch/boot/x86_64/vmlinuz-linux", "arch/boot/x86_64/initramfs-linux.img"], check=True)
    grub = subprocess.run(["bsdtar", "-xOf", iso, "boot/grub/grub.cfg"], capture_output=True, text=True, check=True).stdout
    uuid = re.search(r"archisosearchuuid=(\S+)", grub).group(1)
    stage = D / "cow-stage"
    subprocess.run(["rm", "-rf", str(stage)], check=True)
    (stage / "devloop/workdir").mkdir(parents=True)
    subprocess.run(["cp", "-a", f"{tree}/.", str(stage / "devloop/upperdir")], check=True)
    ssh = stage / "devloop/upperdir/root/.ssh"   # sshd is already enabled in the live image; only this host's key is missing
    ssh.mkdir(parents=True, exist_ok=True)
    (ssh / "authorized_keys").write_text((D / "key.pub").read_text())
    os.chmod(ssh, 0o700), os.chmod(ssh.parent, 0o700), os.chmod(ssh / "authorized_keys", 0o600)
    (D / "cow.img").unlink(missing_ok=True)
    # fakeroot: the tree is made by an ordinary user, but its files must be root-owned in the guest
    subprocess.run(["fakeroot", "mke2fs", "-q", "-t", "ext4", "-L", "sunpersist", "-d", str(stage), str(D / "cow.img"),
                    os.environ.get("QVM_COW_SIZE", "4G")], check=True)
    subprocess.run(["rm", "-rf", str(stage)], check=True)
    append = f"archisobasedir=arch archisosearchuuid={uuid} cow_label=sunpersist cow_directory=devloop loglevel=3 console=ttyS0"
    return ["-kernel", str(boot / "arch/boot/x86_64/vmlinuz-linux"), "-initrd", str(boot / "arch/boot/x86_64/initramfs-linux.img"),
            "-append", append, "-drive", f"file={D}/cow.img,if=virtio,format=raw"]


def start(iso, bios):
    if alive():
        raise SystemExit("qvm: already running (test/qvm.py stop)")
    D.mkdir(parents=True, exist_ok=True)
    if not (D / "key").exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "qvm", "-f", str(D / "key")], check=True)
    if (D / "key").exists(): os.chmod(D / "key", 0o600)   # a default ACL (shared work folders) leaves 0640 and ssh then ignores the key
    if iso:
        disk = D / "target.qcow2"
        if disk.exists():
            if os.environ.get("QVM_RESET_DISK") != "1":
                raise SystemExit(f"qvm: refusing to replace existing target disk: {disk} (set QVM_RESET_DISK=1 to reset)")
            disk.unlink()
        disk_size = os.environ.get("QVM_DISK_SIZE", "80G")
        if not re.fullmatch(r"[1-9][0-9]*G", disk_size):
            raise SystemExit(f"qvm: invalid QVM_DISK_SIZE: {disk_size!r} (expected e.g. 80G)")
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), disk_size], check=True)
        (D / "vars.fd").write_bytes(pathlib.Path(VARS).read_bytes())
    elif not bios and not (D / "vars.fd").exists():
        # A BIOS-installed target can later be rebooted with UEFI to exercise
        # the opposite firmware path in the same VM directory.
        (D / "vars.fd").write_bytes(pathlib.Path(VARS).read_bytes())
    firmware = [] if bios else ["-drive", f"if=pflash,format=raw,readonly=on,file={CODE}", "-drive", f"if=pflash,format=raw,file={D}/vars.fd"]
    media = ["-drive", f"file={os.path.abspath(iso)},media=cdrom,readonly=on", "-boot", "d"] if iso else []
    if iso and os.environ.get("QVM_COW_TREE"):
        media += cow_boot(iso, os.environ["QVM_COW_TREE"])
    display = os.environ.get("QVM_DISPLAY", "gtk")   # QVM_DISPLAY=none: headless (screendump over QMP still works)
    if display == "gtk":
        subprocess.run(["hyprctl", "eval", 'hl.window_rule({ name = "sunshine-test-vms", match = { class = "^([Qq]emu.*)$" }, '
                        'workspace = "9 silent", fullscreen = true })'], capture_output=True)
    cache = os.environ.get("QVM_CACHE") or ("unsafe" if os.environ.get("QVM_RESET_DISK") == "1" else "writeback")   # unsafe only for a throwaway matrix disk
    command = ["qemu-system-x86_64", "-name", "sunshine-test-qvm", "-enable-kvm", "-cpu", "host", "-smp", os.environ.get("QVM_SMP", "4"),
               "-m", os.environ.get("QVM_MEM", "4G"), "-machine", "q35", *firmware,
               "-object", "iothread,id=io0", "-drive", f"file={D}/target.qcow2,if=none,id=d0,discard=unmap,cache={cache}",
               "-device", "virtio-blk-pci,drive=d0,iothread=io0", *media,
               "-netdev", f"user,id=n,hostfwd=tcp:127.0.0.1:{PORT}-:22", "-device", "virtio-net-pci,netdev=n,id=net0",
               "-device", "qemu-xhci", "-device", "usb-tablet",
               "-serial", f"file:{D}/serial.log", "-qmp", f"unix:{D}/qmp,server,nowait", "-pidfile", f"{D}/pid", "-daemonize"]
    node = gpu_node()
    if node:   # host GPU through virgl, no window: the guest's Mesa renders on the Intel iGPU instead of llvmpipe
        gl = ["-device", "virtio-vga-gl", "-display", f"egl-headless,rendernode={node}" if display == "none" else f"{display},gl=on"]
        if subprocess.run(command + gl, capture_output=True).returncode == 0:
            return
        print(f"qvm: GPU start failed on {node}, falling back to software rendering", file=sys.stderr)
    subprocess.run(command + ["-device", "virtio-vga", "-display", display], check=True)


def gpu_node():
    """The DRM render node for accelerated guests, or None. QVM_GPU=1 forces it, QVM_GPU=0 switches it off; unset: on for a visible window,
    off headless, because under egl-headless the guest's GL scanout has no surface and QMP screendump fails ("no surface"), and the matrix
    needs its screenshots. QVM_RENDERNODE picks another node."""
    want = os.environ.get("QVM_GPU", "0" if os.environ.get("QVM_DISPLAY", "gtk") == "none" else "1")
    if want == "0":
        return None
    node = os.environ.get("QVM_RENDERNODE", "/dev/dri/renderD128")
    return node if os.access(node, os.R_OK | os.W_OK) else None


def shell_independent(args):
    """sshd hands a remote command to the account's login shell (zsh on Betelgeuse, fish elsewhere): a script with for/case/$(...) then fails with
    'zsh:1: parse error'. One command string is wrapped as `bash -c <quoted>`, a single simple word list every shell parses the same way."""
    return ["bash -c " + shlex.quote(args[0])] if len(args) == 1 else args


TTY_REQUEST_WAIT = 45


def settle(timeout=90, quiet=4, interval=2):
    """Wait until the screen stops changing (a console prompt or desktop that finished drawing), at most `timeout` seconds.
    A blinking text cursor alternates between two pictures, so "settled" means the last few pictures are at most two distinct ones."""
    import hashlib
    path = D / "settle.png"
    window, recent, waited = quiet // interval + 2, [], 0
    while waited < timeout:
        time.sleep(interval)
        waited += interval
        try:
            screenshot(str(path))
            recent.append(hashlib.sha256(path.read_bytes()).hexdigest())
        except (OSError, SystemExit):
            recent.append(None)
        recent = recent[-window:]
        if len(recent) == window and None not in recent and len(set(recent)) <= 2:
            return True
    return False


# Every section starts with "== name" (diag_summary lists the names first); nothing here may stop the bootstrap (set -e): it is one pipeline.
GUEST_REPORT = ("{ r() { echo \"== $1\"; shift; \"$@\" 2>&1 | head -n 40; }; "
                "r sshd systemctl is-active sshd; r listen ss -ltn; "
                "r sshd-journal sh -c \"journalctl -u 'ssh*' --no-pager -o cat | tail -30\"; "
                "r sshd-config sh -c \"sshd -T | grep -E 'permitrootlogin|pubkeyauthentication|authorizedkeysfile|allowusers|denyusers|allowgroups'\"; "
                "r root-ssh sh -c \"ls -la /root/.ssh; cut -c1-60 /root/.ssh/authorized_keys\"; "
                "r ufw ufw status verbose; r nft-input nft list chain ip filter INPUT; r nft-ufw-user-input nft list chain ip filter ufw-user-input; "
                "r ip ip -br addr; r lsm cat /sys/kernel/security/lsm; "
                # sshd from inside: a banner here and none through the forward means a packet filter; no banner means sshd itself (AppArmor, load)
                "r local-banner timeout 8 bash -c 'exec 3<>/dev/tcp/127.0.0.1/22; head -n 1 <&3'; "
                "r services systemctl is-active ufw nftables apparmor auditd sunshine-polaris sunshine-firewall-firstboot; "
                # the first-boot firewall unit may run after the bootstrap and reset the rule; the connection table shows what the host's attempt did
                "r firewall-firstboot sh -c \"systemctl status sunshine-firewall-firstboot --no-pager -n 8 | cut -c1-160; ls -l /var/lib/sunshine/firewall-firstboot-done\"; "
                "r nft-ruleset sh -c 'nft list ruleset | wc -l; nft list tables'; "
                "r connections sh -c 'ss -tn; ip -s -br link'; "
                "r apparmor sh -c \"aa-status 2>&1 | head -12; dmesg | grep -i -E 'apparmor.*(DENIED|STATUS)' | tail -8\"; }")


def diag_summary(text, lines=6):
    """Section names first, then the first and last lines of each section (the results row keeps only a short head of the error)."""
    sections, name = {}, "(start)"
    for line in text.splitlines():
        if line.startswith("== "):
            name = line[3:]
            sections[name] = []
        else:
            sections.setdefault(name, []).append(line)
    out = ["sections: " + ", ".join(sections)]
    for name, body in sections.items():
        shown = body if len(body) <= 2 * lines else body[:lines] + ["..."] + body[-lines:]
        out.append(f"== {name}\n" + "\n".join(shown))
    return "\n".join(out)


def ssh_probe():
    """One verbose attempt exactly like wait_ssh makes it, to see refused / timeout / banner exchange / key refused."""
    args, skip = [], False
    for index, arg in enumerate(SSH[1:], 1):
        if skip:
            skip = False
        elif arg == "-o" and SSH[index + 1] in ("LogLevel=ERROR", "ConnectTimeout=5"):
            skip = True   # -vvv and the longer timeout replace them
        else:
            args.append(arg)
    command = [SSH[0], "-vvv", "-o", "ConnectTimeout=10"] + args + ["true"]
    try:
        run = subprocess.run(command, capture_output=True, text=True, timeout=40)
        return f"exit {run.returncode}\n{run.stderr[-3000:]}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"{type(exc).__name__}: {exc}"


def live_ssh(password=None):
    """Type one command into a terminal that fetches this host's key and starts sshd. The live user has passwordless sudo;
    on an installed system the logged-in user's sudo password is sent only after the bootstrap command reaches the host."""
    public = (D / "key.pub").read_text().strip()
    requested, completed = new_event(), new_event()

    class Once(http.server.BaseHTTPRequestHandler):
        def do_POST(self):   # /diag: what the guest says about sshd right after the bootstrap started it
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            (D / "bootstrap-diag.txt").write_bytes(body)
            self.send_response(204)
            self.end_headers()

        def do_GET(self):
            if self.path == "/done":
                completed.set()
                self.send_response(204)
                self.end_headers()
                return
            script = ("#!/bin/sh\nset -eu\n"
                      "install -d -m700 /root/.ssh\n"
                      f"echo '{public}' >> /root/.ssh/authorized_keys\n"
                      "systemctl start sshd\n"
                      # the default firewall (ufw, deny incoming) is on at the first boot: the rule must be live, not only in user.rules (s2-sol-n1: the host got no SSH banner)
                      "if command -v ufw >/dev/null 2>&1; then ufw allow 22/tcp; "
                      "if ufw status | grep -q '^Status: active'; then ufw status | grep -Eq '^22(/tcp)? +ALLOW' || ufw reload; fi; fi\n"
                      # evidence for "SSH did not start" (Polaris, second boot): the guest's own view after everything above, sent back here
                      f"{GUEST_REPORT} | curl -fsS --data-binary @- http://10.0.2.2:{server.server_port}/diag >/dev/null || true\n"
                      f"curl -fsS http://10.0.2.2:{server.server_port}/done >/dev/null\n").encode()
            requested.set()
            self.send_response(200)
            self.send_header("Content-Length", str(len(script)))
            self.end_headers()
            self.wfile.write(script)

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Once)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # Calamares can cover the desktop on first boot, so coordinates for a dock
    # icon are unreliable. KRunner is a global Plasma shortcut and opens
    # Konsole even while the installer window has focus. Retry until the command
    # fetches the script; after that, never retype an installed-system password.
    ok = False
    try:
        tty = password is not None and os.environ.get("QVM_TTY") == "1"
        for attempt in range(LIVE_SSH_ATTEMPTS):
            if tty:
                # A text console needs no window focus: first-login windows (Sunshine Store) swallow KRunner/Konsole typing.
                if attempt == 0 or attempt == LIVE_SSH_ATTEMPTS - 1:
                    # the credentials go in at the first attempt and, as a last resort, after logging the shell out (Ctrl+D): a login
                    # typed into an already logged-in shell (s2-03f) lands in fish as text
                    if attempt:
                        send(["ctrl", "c"])
                        send(["ctrl", "d"])
                    send(["ctrl", "alt", "f3"])
                    time.sleep(6)
                    type_text(os.environ.get("QVM_TTY_USER", "tester") + "\n")
                    time.sleep(3)
                    type_text(password + "\n")
                    settle()   # the shell greets with a heavy prompt (fastfetch on Polaris): typing into it too early garbles the command
                else:
                    send(["ctrl", "c"])   # logged in already: drop the half-typed line, retype only the command
                    time.sleep(1)
            else:
                send(["alt", "spc"])
                time.sleep(2)
                type_text("konsole")
                send(["ret"])
                time.sleep(5)
            # sudo's first-use lecture flushes keystrokes typed before its prompt, so an
            # installed system's password travels inside the command, never typed separately.
            sudo = "sudo -S sh" if password is None else f"printf '%s\\n' {shlex.quote(password)} | sudo -S -p '' sh"
            type_text("curl -fsS http://10.0.2.2:%d/boot -o /tmp/sunshine-qvm-bootstrap.sh && " % server.server_port
                      + sudo + " /tmp/sunshine-qvm-bootstrap.sh\n")
            if not requested.wait(TTY_REQUEST_WAIT if tty else 15):   # the host's own request flag, not a fixed look at the screen
                continue
            if not completed.wait(45):
                raise SystemExit("qvm: bootstrap command did not complete")
            ok = wait_ssh(60)
            break
    finally:
        server.shutdown()
        server.server_close()
    if not ok:
        diag = D / "bootstrap-diag.txt"
        report = diag.read_text(errors="replace") if diag.exists() else "(the guest sent no sshd report: the bootstrap script did not run)"
        probe = ssh_probe() if diag.exists() else ""
        if diag.exists():
            diag.write_text(report + "\n== host-ssh-probe\n" + probe)   # the full text stays on disk
        raise SystemExit("qvm: bootstrap command was not received or SSH did not start; take a screenshot and look\nguest sshd report:\n"
                         + diag_summary(report + "\n== host-ssh-probe\n" + probe if probe else report))


def wait_ssh(seconds):
    end = time.time() + seconds
    while time.time() < end:
        if subprocess.run(SSH + ["true"], capture_output=True).returncode == 0:
            return True
        time.sleep(5)
    return False


def new_event():
    return threading.Event()


def main(argv):
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    if command == "iso" and args:
        start(args[0], "--bios" in args)
    elif command == "disk":
        start(None, "--bios" in args)
    elif command == "shot" and args:
        screenshot(args[0])
    elif command == "click" and len(args) == 2:
        click(int(args[0]), int(args[1]))
    elif command == "type" and args:
        type_text(args[0])
    elif command == "key" and args:
        for combo in args:
            send([ALIAS.get(k, k) for k in combo.split("-")])
            time.sleep(0.3)
    elif command == "link" and len(args) == 1 and args[0] in ("up", "down"):
        qmp(("set_link", {"name": "net0", "up": args[0] == "up"}))
    elif command == "ssh":
        os.execvp("ssh", SSH + shell_independent(args))
    elif command == "live-ssh":
        live_ssh()
    elif command == "user-ssh" and args:
        live_ssh(args[0])
    elif command == "wait-ssh":
        return 0 if wait_ssh(int(args[0]) if args else 300) else 1
    elif command == "stop":
        if alive():
            os.kill(int((D / "pid").read_text()), 15)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
