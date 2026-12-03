"""pacman, as one full transaction resolved in a private database.

The sync databases are refreshed into the transaction's own directory, every file is downloaded before anything changes, and the same
databases are then put in place and applied with `pacman -Su`: what was checked is what gets installed, also after an interruption.
Never used: --overwrite '*', -Rdd, partial upgrades, removing the lock on its own.
"""
from __future__ import annotations

import glob
import os
import re
import shutil

from .util import StateError, makedirs, run, sha256_file, write_atomic

HOOK_FAILED = re.compile(r"error: command failed to execute correctly|error: could not run transaction hook|==> ERROR:")


class Blocked(StateError):
    """Nothing was damaged and nothing may be forced: the person has to act, then resume."""


def glob_escape(path: str) -> str:
    return re.sub(r"([*?\[\]\\])", r"\\\1", path)


class Pacman:
    def __init__(self, root: str = "/", config: str | None = None, cachedir: str | None = None):
        self.root = os.path.realpath(root or "/")
        r = self.root.rstrip("/")
        self.config = config
        self.dbpath = r + "/var/lib/pacman"
        self.cachedir = cachedir or r + "/var/cache/pacman/pkg"

    def _cmd(self, dbpath: str | None = None) -> list[str]:
        cmd = ["pacman", "--dbpath", dbpath or self.dbpath, "--cachedir", self.cachedir]
        if self.root != "/":
            cmd += ["--root", self.root, "--logfile", self.root + "/var/log/pacman.log", "--hookdir", self.root + "/etc/pacman.d/hooks"]
        if self.config:
            cmd += ["--config", self.config]
        return cmd

    def _do(self, args, dbpath=None, timeout=None):
        return run(self._cmd(dbpath) + args, timeout=timeout)

    # ---- observation
    def installed(self) -> dict[str, str]:
        r = self._do(["-Q"])
        if r.returncode:
            raise StateError(f"pacman cannot read its database: {r.stderr.strip()[-300:]}")
        return dict(line.split()[:2] for line in r.stdout.splitlines() if line.strip())

    def vercmp(self, a: str, b: str) -> int:
        r = run(["vercmp", a, b])
        if r.returncode:
            raise StateError("vercmp failed")
        return int(r.stdout.strip())

    def owner(self, path: str) -> str | None:
        r = self._do(["-Qoq", os.path.join(self.root, path.lstrip("/"))])
        return r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else None

    def required_by(self, name: str) -> list[str]:
        r = self._do(["-Qi", name])
        m = re.search(r"^Required By\s*:(.*?)^\S", r.stdout, re.M | re.S)
        words = m.group(1).split() if m else []
        return [w for w in words if w != "None"]

    def unsatisfied(self, names: list[str]) -> list[str]:
        """Names no installed package satisfies. A variant that `provides` the name satisfies it (sunshine-sources swaps them)."""
        if not names:
            return []
        r = self._do(["-T", *names])
        if r.returncode not in (0, 127):
            raise StateError(f"pacman -T failed: {r.stderr.strip()[-200:]}")
        return r.stdout.split()

    def db_errors(self) -> list[str]:
        r = self._do(["-Dk"], timeout=600)
        return sorted(x for x in (r.stdout + r.stderr).splitlines() if x.startswith("error:"))

    def missing_files(self, names: list[str]) -> list[str]:
        if not names:
            return []
        r = self._do(["-Qk", *names], timeout=600)
        return [x for x in (r.stdout + r.stderr).splitlines() if re.search(r"[1-9]\d* missing files", x)]

    def lock_path(self) -> str:
        return self.dbpath + "/db.lck"

    def running(self) -> bool:
        return run(["pgrep", "-x", "pacman"]).returncode == 0

    def check_lock(self, clear_stale: bool) -> None:
        if not os.path.exists(self.lock_path()):
            return
        if self.running():
            raise Blocked("pacman is running: wait for it to finish, then resume")
        if not clear_stale:
            raise Blocked(f"a pacman lock is left over ({self.lock_path()}). If no package tool is running, resume with --clear-stale-lock")
        os.unlink(self.lock_path())

    # ---- resolution (changes nothing on the system)
    def sync_digests(self, dbpath: str | None = None) -> dict[str, str]:
        return {os.path.basename(p): sha256_file(p) for p in sorted(glob.glob((dbpath or self.dbpath) + "/sync/*.db"))}

    def resolve(self, workdir: str, targets: list[str]) -> dict:
        db = os.path.join(workdir, "db")
        makedirs(db + "/sync", 0o755)
        if not os.path.lexists(db + "/local"):
            os.symlink(self.dbpath + "/local", db + "/local")
        r = self._do(["-Sy", "--noconfirm"], dbpath=db, timeout=900)
        if r.returncode:
            raise StateError(f"the package databases could not be refreshed: {r.stderr.strip()[-300:]}")
        r = self._do(["-Su", "--needed", "--print", "--print-format", "%n %v %s", "--noconfirm", *targets], dbpath=db, timeout=900)
        if r.returncode:
            raise StateError(f"pacman cannot resolve the update: {(r.stderr or r.stdout).strip()[-400:]}")
        have = self.installed()
        wanted = []
        for line in r.stdout.splitlines():
            f = line.split()
            if len(f) == 3 and f[2].isdigit() and have.get(f[0]) != f[1]:
                wanted.append({"name": f[0], "version": f[1], "size": int(f[2])})
        conflicts = set()
        if wanted:
            info = self._do(["-Si", *[w["name"] for w in wanted]], dbpath=db, timeout=300)
            for block in info.stdout.split("\n\n"):
                name = re.search(r"^Name\s*:\s*(\S+)", block, re.M)
                m = re.search(r"^Conflicts With\s*:(.*?)^\S", block, re.M | re.S)
                for word in (m.group(1).split() if m else []):
                    other = re.split(r"[<>=]", word)[0]
                    if name and other != name.group(1) and other in have:
                        conflicts.add(other)
        return {"packages": wanted, "conflicts": sorted(conflicts), "targets": targets, "db_before": self.sync_digests(),
                "db_planned": self.sync_digests(db)}

    def download(self, workdir: str, plan: dict) -> None:
        if not plan["packages"]:
            return
        r = self._do(["-Suw", "--needed", "--noconfirm", *plan["targets"]], dbpath=os.path.join(workdir, "db"), timeout=7200)
        if os.path.exists(os.path.join(workdir, "db", "db.lck")):
            os.unlink(os.path.join(workdir, "db", "db.lck"))        # the private database's own lock: nobody else uses it
        if r.returncode:
            raise StateError(f"the packages could not be downloaded: {r.stderr.strip()[-300:]}")

    def cached(self, name: str, version: str) -> str | None:
        pattern = glob.escape(os.path.join(self.cachedir, f"{name}-{version}-")) + "*.pkg.tar.*"
        hits = [p for p in sorted(glob.glob(pattern)) if not p.endswith(".sig") and not p.endswith(".part")
                and os.path.basename(p)[len(f"{name}-{version}-"):].split(".")[0] in (os.uname().machine, "any", "x86_64_v3", "x86_64_v4")]
        return hits[0] if hits else None

    # ---- changes
    def install_databases(self, workdir: str, plan: dict) -> None:
        now = self.sync_digests()
        for name, planned in plan["db_planned"].items():
            if now.get(name) not in (None, planned, plan["db_before"].get(name)):
                raise Blocked("the package databases were refreshed by something else since this update was planned: "
                              "roll this transaction back and start again")
        for name in plan["db_planned"]:
            with open(os.path.join(workdir, "db", "sync", name), "rb") as f:
                write_atomic(os.path.join(self.dbpath, "sync", name), f.read(), 0o644)

    def interrupted_leftovers(self, plan: dict) -> list[str]:
        """After a transaction that was cut off: files of OUR planned packages that are on disk but that no installed package owns.
        Only these exact paths may be overwritten."""
        owned = {line.rstrip("/") for line in self._do(["-Qlq"], timeout=600).stdout.splitlines()}
        out = set()
        for p in plan["packages"]:
            archive = self.cached(p["name"], p["version"])
            if not archive:
                continue
            for member in run(["bsdtar", "-tf", archive], timeout=600).stdout.splitlines():
                if member.endswith("/") or member.startswith("."):
                    continue
                full = os.path.join(self.root, member)
                if os.path.lexists(full) and not os.path.isdir(full) and full.rstrip("/") not in owned:
                    out.add(member)
        return sorted(out)

    def _transaction(self, args: list[str]) -> None:
        r = self._do(args, timeout=None)
        text = r.stdout + r.stderr
        if r.returncode != 0:                      # every non-zero status is a failure, crashes (134, 139) included
            raise StateError(f"pacman failed with status {r.returncode}: {text.strip()[-500:]}")
        if HOOK_FAILED.search(text):               # pacman exits 0 when a hook (initramfs, boot loader) fails
            raise StateError(f"a package hook failed: {text.strip()[-500:]}")

    def apply(self, workdir: str, plan: dict, replace_conflicts: bool, interrupted: bool) -> None:
        self.install_databases(workdir, plan)
        extra = ["--ask", "4"] if replace_conflicts else []
        if interrupted:
            leftovers = self.interrupted_leftovers(plan)
            for member in leftovers:
                extra += ["--overwrite", glob_escape(member)]
            # no --needed here: a package already recorded may have been cut off before its hooks ran; installing it again runs them
            names = [p["name"] for p in plan["packages"]]
            self._transaction(["-Su", "--noconfirm", *extra, *names])
        else:
            self._transaction(["-Su", "--needed", "--noconfirm", *extra, *plan["targets"]])

    def remove(self, names: list[str]) -> None:
        self._transaction(["-R", "--noconfirm", *names])

    def install_files(self, files: list[str]) -> None:
        self._transaction(["-U", "--noconfirm", "--ask", "4", *files])
