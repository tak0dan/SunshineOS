#!/usr/bin/env python3
"""ptydrive.py PASSWORD [PASSWORD...] -- CMD ARGS : run CMD on a pty and answer every password prompt with the next PASSWORD; exit code of CMD."""
import os, pty, sys, select
i = sys.argv.index("--"); pws = [p.encode() for p in sys.argv[1:i]]; cmd = sys.argv[i + 1:]
pid, fd = pty.fork()
if pid == 0:
    os.execvp(cmd[0], cmd)
buf = b""; sent = 0; log = b""
while True:
    r, _, _ = select.select([fd], [], [], 20)
    if not r: os.kill(pid, 9); print("TIMEOUT", file=sys.stderr); sys.exit(124)
    try: d = os.read(fd, 4096)
    except OSError: break
    if not d: break
    buf += d; log += d
    if buf.endswith((b"[y/N] ", b"characters: ")):          # sunshine-secure's consent and acknowledgement prompts
        if sent < len(pws): os.write(fd, pws[sent] + b"\n"); sent += 1
        buf = b""
    elif buf.lower().rstrip().endswith((b"assword:", b"assword: ")) or b"assword" in buf[-40:].lower() and buf.rstrip().endswith(b":"):
        if sent < len(pws): os.write(fd, pws[sent] + b"\n"); sent += 1
        buf = b""
_, st = os.waitpid(pid, 0)
if os.environ.get("PTY_VERBOSE"): sys.stderr.write(log.decode(errors="replace"))
sys.exit(os.waitstatus_to_exitcode(st))
