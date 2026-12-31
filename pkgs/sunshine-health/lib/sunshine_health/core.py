# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""The model of a check, the context checks run in, and the parallel runner.

A check is a small function ``fn(ctx) -> Result`` with
  * a declared applicability predicate ``applies(ctx) -> None | reason`` (None = applies; a string says why not),
  * a time budget in seconds,
  * an optional ``plan(ctx, result) -> [Step]`` that lists the exact commands that would repair what it found.
Checks never share state except through ``ctx.fact`` (a cache of expensive reads) and run independently in threads.
"""
import os
import re
import shutil
import subprocess
import threading
import time
from collections import namedtuple
from dataclasses import dataclass, field
from pathlib import Path

OK, ISSUE, NA, ERROR = "ok", "issue", "not-applicable", "could-not-run"
SEVERITIES = ("critical", "high", "medium", "low", "info")
CATEGORIES = ("packages", "repositories", "boot", "storage", "filesystem", "memory", "system", "graphics", "network", "sun")
Cmd = namedtuple("Cmd", "rc out err")


@dataclass
class Step:
    """One command a repair would run. ``risky`` ones need --yes or a typed answer; ``device`` is checked to be unmounted."""
    argv: list
    why: str
    risky: bool = False
    device: str = ""            # when set, the step is refused unless this device is not mounted
    typed: str = ""             # when set, the user has to type exactly this text first
    record: dict = None         # {"dev", "maxmount"} noted in the state file after success; {"dev", "forget": True} removes the note
    keep_going: bool = False    # independent of the other steps: its failure is reported and the rest still run
    stdin: str = None           # text fed to the command (a file is written with tee, never through a shell)


@dataclass
class Result:
    status: str
    reason: str
    evidence: list = field(default_factory=list)
    severity: str = ""
    cause: str = ""
    fix: str = ""
    auto: bool = False                      # can --fix apply it
    data: dict = field(default_factory=dict)
    seconds: float = 0.0


def ok(reason, *evidence, **data):
    return Result(OK, reason, [str(e) for e in evidence], data=data)


def issue(severity, reason, cause, fix, *evidence, auto=False, **data):
    assert severity in SEVERITIES, severity
    return Result(ISSUE, reason, [str(e) for e in evidence], severity, cause, fix, auto, data)


def na(reason):
    return Result(NA, reason)


@dataclass
class Check:
    id: str
    name: str
    category: str
    what: str
    why: str
    fn: object
    budget: float = 10
    applies: object = None
    plan: object = None
    deep: bool = False          # only with --deep (slow or heavy); in a normal run it is reported as not applicable and says so

    def explain_applicability(self):
        if not self.applies:
            return "always"
        return (self.applies.__doc__ or "").strip() or "when this system has what it checks (the reason is given when it does not)"


REGISTRY = []


def check(id, name, category, what, why, budget=10, applies=None, plan=None, deep=False):
    assert category in CATEGORIES, category

    def deco(fn):
        REGISTRY.append(Check(id, name, category, what, why, fn, budget, applies, plan, deep))
        return fn
    return deco


_tl = threading.local()


class Ctx:
    """Everything a check may look at. ``root`` and ``path`` can be pointed at a fake tree and a directory of command stubs."""

    def __init__(self, root="/", path=None, deep=False, user_home=None):
        self.root = Path(root)
        self.stubbed = bool(path or os.environ.get("SUNSHINE_HEALTH_PATH"))
        self.path = path or os.environ.get("SUNSHINE_HEALTH_PATH") or os.environ.get("PATH", "/usr/bin:/bin")
        self.deep = deep
        self._facts = {}
        self._lock = threading.Lock()
        self.fake = str(self.root) != "/"

    # files
    def p(self, path):
        return self.root / str(path).lstrip("/")

    def read(self, path, default=""):
        try:
            return self.p(path).read_text(errors="replace")
        except OSError:
            return default

    def exists(self, path):
        return self.p(path).exists()

    # commands
    def have(self, name):
        return shutil.which(name, path=self.path) is not None

    def run(self, argv, timeout=15, stdin=None):
        """Run a command; never raises. rc 127 = not installed, 124 = timed out. Capped by the time left in the check's budget."""
        left = getattr(_tl, "deadline", None)
        if left is not None:
            timeout = min(timeout, max(0.2, left - time.monotonic()))
        env = {"PATH": self.path, "LC_ALL": "C", "HOME": os.environ.get("HOME", "/root")}
        try:
            r = subprocess.run([str(a) for a in argv], capture_output=True, text=True, errors="replace", timeout=timeout, env=env, input=stdin)
        except FileNotFoundError:
            return Cmd(127, "", "not installed")
        except subprocess.TimeoutExpired:
            _tl.timeouts = getattr(_tl, "timeouts", 0) + 1
            return Cmd(124, "", "timed out")
        except OSError as e:
            return Cmd(126, "", str(e))
        return Cmd(r.returncode, r.stdout, r.stderr)

    def fact(self, key, fn):
        """A value several checks need (mount table, pacman database listing ...), computed once."""
        with self._lock:
            slot = self._facts.setdefault(key, {"lock": threading.Lock(), "done": False})
        with slot["lock"]:
            if not slot["done"]:
                slot["value"], slot["done"] = fn(), True
        return slot["value"]

    # the kind of system this is
    def kind(self):
        if self.exists("/run/archiso"):
            return "live"
        if self.exists("/etc/sunshine/wsl-release") or "microsoft" in self.read("/proc/sys/kernel/osrelease").lower():
            return "wsl"
        if self.exists("/run/.containerenv") or self.exists("/.dockerenv"):
            return "container"
        return "installed"

    def virtual(self):
        return bool(re.search(r"^flags.*\bhypervisor\b", self.read("/proc/cpuinfo"), re.M))

    def sun(self):
        return self.read("/var/lib/sunshine/flavor").strip().lower()

    def mounts(self):
        def load():
            out = []
            for line in self.read("/proc/self/mounts").splitlines():
                f = line.split()
                if len(f) >= 4:
                    out.append({"source": f[0], "target": f[1].replace("\\040", " "), "fstype": f[2], "options": f[3].split(",")})
            return out
        return self.fact("mounts", load)

    def pkg_version(self, name):
        r = self.run(["pacman", "-Q", name], 8)
        return r.out.split()[1] if r.rc == 0 and len(r.out.split()) > 1 else ""


# applicability predicates: each returns None when the check applies, otherwise the reason it does not
def installed_system(ctx):
    """runs on an installed system (not the live medium, WSL or a container)"""
    k = ctx.kind()
    return None if k == "installed" else {"live": "this is the live medium: nothing of an installed system exists here",
                                          "wsl": "WSL: Windows provides the kernel, boot and hardware",
                                          "container": "running in a container: no real boot, hardware or services"}[k]


def needs(*tools, base=installed_system):
    def pred(ctx):
        if base and (why := base(ctx)):
            return why
        missing = [t for t in tools if not ctx.have(t)]
        return f"{', '.join(missing)} is not installed" if missing else None
    pred.__doc__ = "installed system with " + ", ".join(tools)
    return pred


def pacman_system(ctx):
    """a system with pacman"""
    return None if ctx.have("pacman") else "pacman is not installed (not an Arch based system)"


# runner
class Abandon(Exception):
    pass


def _execute(ctx, c):
    t0 = time.monotonic()
    _tl.deadline = t0 + c.budget
    _tl.timeouts = 0
    try:
        if c.deep and not ctx.deep:
            r = na("deep check: only runs with --deep (it reads a lot of data or takes long)")
        elif (why := c.applies(ctx) if c.applies else None):
            r = na(why)
        else:
            r = c.fn(ctx)
            if not isinstance(r, Result):
                raise TypeError("a check must return a Result")
            if r.status == OK and _tl.timeouts:      # an ok that rests on a command that was cut off would be a false all-clear
                r = Result(ERROR, f"a command this check needs did not finish within the time budget of {c.budget:g} s, so there is no result")
    except Exception as e:        # honest: a crashing check is "could not run", never "ok"
        r = Result(ERROR, f"the check crashed: {type(e).__name__}: {e}")
    r.seconds = round(time.monotonic() - t0, 3)
    return r


def run_checks(ctx, checks, workers=8):
    """Run the checks in parallel, each with its own time budget. Returns {id: Result} in no particular order."""
    results, started, slots = {}, {}, threading.Semaphore(workers)
    lock = threading.Lock()

    def work(c):
        slots.acquire()
        with lock:
            if c.id in results:             # abandoned before it began (cannot happen with the semaphore, kept for safety)
                slots.release()
                return
            started[c.id] = time.monotonic()
        r = _execute(ctx, c)
        with lock:
            if c.id in results:             # the runner gave up on it: the slot was already given back
                return
            results[c.id] = r
        slots.release()

    for c in checks:
        threading.Thread(target=work, args=(c,), daemon=True).start()
    byid = {c.id: c for c in checks}
    while True:
        with lock:
            pending = [i for i in byid if i not in results]
            now = time.monotonic()
            for i in pending:
                if i in started and now - started[i] > byid[i].budget + 1:
                    results[i] = Result(ERROR, f"did not finish within its time budget of {byid[i].budget:g} s and was stopped",
                                        seconds=round(now - started[i], 3))
                    slots.release()
        if not pending:
            return results
        time.sleep(0.02)
