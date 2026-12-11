# SPDX-License-Identifier: GPL-3.0-or-later
# Derived from garuda-health, Copyright (C) the Garuda Linux developers. See NOTICE.
"""Everything that touches the system goes through here, so tests can use a fake root and stub commands."""
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import NamedTuple


class Result(NamedTuple):
    code: int
    out: str
    err: str = ""

    @property
    def ok(self):
        return self.code == 0

    @property
    def text(self):
        return self.out + ("\n" + self.err if self.err else "")


class System:
    def __init__(self, root=None):
        self.root = (root if root is not None else os.environ.get("SUNSHINE_HEALTH_ROOT", "")).rstrip("/")
        self.quiet = False
        self.writable = False        # set by --fix/--transform: only then is anything logged or changed

    # ---- files
    def path(self, p):
        return Path(self.root + str(p))

    def exists(self, p):
        return self.path(p).exists()

    def read(self, p, default=""):
        try:
            return self.path(p).read_text(errors="replace")
        except OSError:
            return default

    def write(self, p, text, mode=None):
        target = self.path(p)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".sunshine-tmp")
        tmp.write_text(text)
        if mode is None and target.exists():
            mode = target.stat().st_mode & 0o7777
        tmp.chmod(mode if mode is not None else 0o644)
        os.replace(tmp, target)

    def remove(self, p):
        try:
            self.path(p).unlink()
        except FileNotFoundError:
            pass

    def glob(self, pattern):
        """Matches under the fake root, returned as system paths (without the root)."""
        base = Path(self.root or "/")
        return sorted("/" + str(m.relative_to(base)) for m in base.glob(pattern.lstrip("/")))

    # ---- commands
    def which(self, name):
        return shutil.which(name)

    def env(self, extra=None):
        env = dict(os.environ, LC_ALL="C", LANG="C", LANGUAGE="C")
        env.update(extra or {})
        return env

    def run(self, argv, timeout=60, stdin=None, env=None):
        try:
            p = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=timeout,
                               env=self.env(env), input=stdin, stdin=subprocess.DEVNULL if stdin is None else None)
            return Result(p.returncode, p.stdout.strip(), p.stderr.strip())
        except FileNotFoundError:
            return Result(127, "", f"{argv[0]}: command not found")
        except subprocess.TimeoutExpired:
            return Result(124, "", f"{argv[0]}: timed out after {timeout} seconds")
        except OSError as e:
            return Result(126, "", f"{argv[0]}: {e}")

    def stream(self, argv, env=None):
        """Long running command (pacman): shown while it runs and returned for analysis.
        It runs in its own session and is never abandoned: while it runs, interrupts are only recorded and passed on once
        (pacman finishes the package it is on and stops); they take effect here after it has ended."""
        received = []
        process = []

        def handler(signum, _frame):
            received.append(signum)
            if len(received) == 1 and process:
                process[0].send_signal(signal.SIGINT)

        old = {}
        if threading.current_thread() is threading.main_thread():
            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                old[signum] = signal.signal(signum, handler)
        try:
            try:
                p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     env=self.env(env), text=True, errors="replace", start_new_session=True)
            except FileNotFoundError:
                return Result(127, f"{argv[0]}: command not found")
            process.append(p)
            if received:          # it arrived before there was anything to pass it to
                p.send_signal(signal.SIGINT)
            lines = []
            with p.stdout:
                for line in p.stdout:
                    lines.append(line)
                    try:
                        self.log(line.rstrip("\n"), echo=not self.quiet)
                    except OSError:
                        self.quiet = True      # the terminal is gone: the work goes on
            code = p.wait()
        finally:
            for signum, previous in old.items():
                signal.signal(signum, previous)
        if received:
            raise KeyboardInterrupt
        return Result(code, "".join(lines).strip())

    # ---- messages
    def log(self, message, echo=True):
        if echo:
            print(message, flush=True)
        if not self.writable:
            return
        try:
            path = self.path("/var/log/sunshine/health.log")
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a") as f:
                f.write(time.strftime("[%F %T] ") + message + "\n")
        except OSError as e:
            print(f"(log not written: {e})", file=sys.stderr)

    def is_root(self):
        return bool(self.root) or os.geteuid() == 0

    # ---- facts
    def os_release(self):
        data = {}
        for line in (self.read("/etc/os-release") or self.read("/usr/lib/os-release")).splitlines():
            key, sep, value = line.partition("=")
            if sep:
                data[key] = value.strip().strip('"')
        return data

    def is_sunshine(self):
        osr = self.os_release()
        ids = {osr.get("ID", "")} | set(osr.get("ID_LIKE", "").split())
        return bool(ids & {"sunshine", "sunshineos"})

    def has_systemd(self):
        return self.exists("/run/systemd/system")

    def is_container(self):
        if self.root:
            return self.exists("/.dockerenv")
        return self.exists("/.dockerenv") or self.exists("/run/.containerenv") or \
            self.run(["systemd-detect-virt", "--quiet", "--container"]).ok

    def is_live(self):
        return self.exists("/run/archiso") or self.exists("/run/miso")

    def in_snapshot(self):
        cmdline = self.read("/proc/cmdline")
        return "/.snapshots/" in cmdline and "/snapshot" in cmdline
