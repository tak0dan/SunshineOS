#!/usr/bin/env python3
"""Drive a TempleOS VM over QMP: keys, screenshots, CD change. TempleOS needs a PC machine, IDE, PS/2, no network.
vm.py start --cd ISO [--disk IMG] | key K... (k1+k2 chords) | type TEXT | line TEXT | shot PNG | cd ISO | stop"""
import json
import os
import pathlib
import signal
import socket
import subprocess
import sys
import time

D = pathlib.Path(os.environ.get("TEMPLE_VM_DIR", pathlib.Path.home() / ".cache" / "temple-vm"))

PLAIN = {" ": "spc", "\n": "ret", "\t": "tab", "-": "minus", "=": "equal", "[": "bracket_left", "]": "bracket_right",
         ";": "semicolon", "'": "apostrophe", "`": "grave_accent", "\\": "backslash", ",": "comma", ".": "dot",
         "/": "slash"}
SHIFT = dict(zip('!@#$%^&*()_+{}:"~|<>?', ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "minus", "equal",
             "bracket_left", "bracket_right", "semicolon", "apostrophe", "grave_accent", "backslash", "comma",
             "dot", "slash"]))


def qcodes(text):
    out = []
    for c in text:
        if c.isascii() and c.isalnum():
            out.append(["shift", c.lower()] if c.isupper() else [c])
        elif c in PLAIN:
            out.append([PLAIN[c]])
        elif c in SHIFT:
            out.append(["shift", SHIFT[c]])
        else:
            raise ValueError(f"no key for {c!r}")
    return out


def command(cd, disk, net=None):
    """net: None = no network device; else a QEMU -nic spec such as 'user,model=pcnet'."""
    cdrom = ["-drive", f"file={cd},if=ide,index=2,media=cdrom,readonly=on"] if cd else []
    return ["qemu-system-x86_64", "-name", "temple-vm", "-machine", "pc", "-accel", "kvm", "-accel", "tcg",
            "-m", "1g", "-smp", "4", "-nic", net or "none", "-display", "none",
            "-drive", f"file={disk},format={'qcow2' if str(disk).endswith('.qcow2') else 'raw'},if=ide,index=0,media=disk", *cdrom,
            "-boot", "order=cd" if cd else "order=c",
            *(["-serial", f"file:{os.environ['TEMPLE_VM_SERIAL']}"] if os.environ.get("TEMPLE_VM_SERIAL") else []),
            "-qmp", f"unix:{D}/qmp,server,nowait", "-pidfile", f"{D}/pid", "-daemonize"]


def qmp(*commands):
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(D / "qmp"))
    f = s.makefile("rw")
    f.readline()
    replies = []
    for name, args in (("qmp_capabilities", {}), *commands):
        f.write(json.dumps({"execute": name, "arguments": args}) + "\n")
        f.flush()
        while "event" in (reply := json.loads(f.readline())):
            pass
        if "error" in reply:
            raise SystemExit(f"temple-vm: {name}: {reply['error']['desc']}")
        replies.append(reply)
    s.close()
    return replies


def send(keys, hold=40):
    qmp(("send-key", {"keys": [{"type": "qcode", "data": k} for k in keys], "hold-time": hold}))
    time.sleep(hold / 1000 + 0.03)


BAR = 16        # pixel rows of TempleOS's status bar: clock, FPS and CPU change all the time


def changed(a, b, tolerance=0.005):
    """Do two PPM screenshots differ below the status bar by more than `tolerance` of their bytes? A blinking cursor does not count."""
    def split(ppm):
        head = ppm.split(b"\n", 3)
        w, h = map(int, head[1].split())
        return (w, h), head[3][BAR * w * 3:]
    (sa, pa), (sb, pb) = split(a), split(b)
    if sa != sb:
        return True
    return sum(x != y for x, y in zip(pa, pb)) > tolerance * len(pa)


def wait_stable(still=30, timeout=1800, poll=3, tolerance=0.005):
    """Return True once the picture has not changed for `still` seconds, False after `timeout`. Replaces guessed sleeps:
    the install takes 11 minutes with KVM and much longer without."""
    shot = D / "stable.ppm"

    def grab():
        qmp(("screendump", {"filename": str(shot), "format": "ppm"}))
        return shot.read_bytes()
    last, since, end = grab(), time.time(), time.time() + timeout
    while time.time() < end:
        time.sleep(poll)
        now = grab()
        if changed(last, now, tolerance):
            last, since = now, time.time()
        elif time.time() - since >= still:
            return True
    return False


def pid():
    try:
        n = int((D / "pid").read_text())
        return n if "temple-vm" in pathlib.Path(f"/proc/{n}/cmdline").read_text() else None
    except (OSError, ValueError):
        return None


def start(cd, disk, net=None):
    if pid():
        raise SystemExit("temple-vm: already running")
    D.mkdir(parents=True, exist_ok=True)
    if not disk.exists():
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), "2G"], check=True)
    subprocess.run(command(cd and os.path.abspath(cd), disk, net), check=True)


def main(argv):
    cmd, args = argv[0], argv[1:]
    if cmd == "start":
        opt = dict(zip(args[::2], args[1::2]))
        start(opt.get("--cd"), pathlib.Path(opt.get("--disk", D / "disk.qcow2")).resolve(), opt.get("--net"))
    elif cmd == "key":
        for chord in args:
            send(chord.split("+"))
    elif cmd in ("type", "line"):
        for keys in qcodes(args[0] + ("\n" if cmd == "line" else "")):
            send(keys)
    elif cmd == "hold":
        send(args[1].split("+"), int(args[0]))
    elif cmd == "shot":
        qmp(("screendump", {"filename": os.path.abspath(args[0]), "format": "png"}))
    elif cmd == "cd":
        qmp(("blockdev-change-medium", {"device": "ide1-cd0", "filename": os.path.abspath(args[0])}))
    elif cmd == "wait":     # wait SECONDS_STILL [TIMEOUT]
        if not wait_stable(int(args[0]), int(args[1]) if args[1:] else 1800):
            raise SystemExit("temple-vm: the picture never settled")
    elif cmd == "reset":
        qmp(("system_reset", {}))
    elif cmd == "stop":
        if n := pid():
            os.kill(n, signal.SIGTERM)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
