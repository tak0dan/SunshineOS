# SPDX-License-Identifier: GPL-3.0-or-later
# Derived from garuda-update, Copyright (C) the Garuda Linux developers. See NOTICE.
"""A pacman that does not give up at the first error: every known failure has a remedy, each remedy is tried once."""
import fnmatch
import json
import os
import re
import shutil
import time
from pathlib import Path

# Used only when the configured mirrors fail and no ranking tool can repair the list.
FALLBACK_MIRRORS = [
    "https://geo.mirror.pkgbuild.com/$repo/os/$arch",
    "https://mirror.rackspace.com/archlinux/$repo/os/$arch",
    "https://mirrors.kernel.org/archlinux/$repo/os/$arch",
]
PYCACHE = "/usr/lib/python*/site-packages/*/__pycache__/*"
# Conflicts where the incoming package is the official successor of the installed one (garuda-update's table, trimmed to Arch).
REPLACEMENTS = {
    "python-xdg": "python-pyxdg", "pipewire-media-session": "wireplumber", "jack2": "pipewire-jack",
    "gnu-netcat": "openbsd-netcat", "qemu-base": "qemu-desktop", "proton-ge-custom": "proton-ge-custom-bin",
    "iptables": "iptables-nft",
}


def classify(text):
    """The failures present in pacman's output, most basic first."""
    found = []
    tests = [
        ("broken-pacman", r"(?m)^(\S*/)?pacman: (command not found|error while loading shared libraries|symbol lookup error)|"
                          r"undefined symbol: alpm"),
        ("lock", r"unable to lock database"),
        ("space", r"not enough free disk space|No space left on device|Partition \S+ too full"),
        ("signature", r"unknown trust|marginal trust|signature .*(is invalid|from .* is)|key \"?[0-9A-F]+\"? (is unknown|could not)|"
                      r"required key missing from keyring|keyring is not writable|invalid or corrupted package \(PGP|"
                      r"invalid or corrupted database \(PGP|could not be looked up remotely|GPGME error|missing required signature"),
        ("corrupt", r"invalid or corrupted (package|database)|Unrecognized archive format|Truncated"),
        ("files", r"\(conflicting files\)|exists in filesystem"),
        ("conflict", r"are in conflict|unresolvable package conflicts"),
        ("notfound", r"target not found:|database not found:"),
        ("download", r"failed retrieving file|failed to synchronize|download library error|failed to retrieve|"
                     r"Could not resolve host|Operation too slow|Connection timed out|returned error: [45]\d\d|failed to download"),
        ("deps", r"could not satisfy dependencies|unable to satisfy dependency|breaks dependency"),
    ]
    for name, pattern in tests:
        if re.search(pattern, text):
            found.append(name)
    return found


def conflicting_files(text):
    """[(package, path, owner or None)]"""
    out = []
    for m in re.finditer(r"^(\S+): (/.+?) exists in filesystem(?: \(owned by (\S+)\))?$", text, re.M):
        out.append((m.group(1), m.group(2), m.group(3)))
    return out


def strip_version(full):
    m = re.match(r"^(.+?)-(?:\d+:)?[^-:]+-[0-9.]+$", full)
    return m.group(1) if m else full


def package_conflicts(text):
    """[(incoming, installed)] from pacman's ':: A and B are in conflict' lines."""
    out = []
    for m in re.finditer(r"(\S+) and (\S+) are in conflict", text):
        pair = (strip_version(m.group(1)), strip_version(m.group(2)))
        if pair not in out:
            out.append(pair)
    return out


def missing_targets(text):
    return sorted(set(re.findall(r"target not found: (\S+)", text)))


class TxResult:
    def __init__(self):
        self.ok = False
        self.output = ""
        self.notes = []          # what was done to get through
        self.errors = []         # what stayed broken
        self.not_found = []
        self.conflicts = []      # (incoming, installed) kept as the user had it
        self.preserved = []      # files that existed before: the user's version was kept


# systems whose core and extra are the Arch ones, so that an Arch mirror is the same repository
ARCH_MIRRORED = ("", "arch", "endeavouros", "cachyos", "garuda", "sunshine", "sunshineos")


class Pacman:
    def __init__(self, sys_, state_dir="/var/lib/sunshine/health"):
        self.sys = sys_
        self.state = state_dir
        self.config = None       # alternative pacman.conf for retries
        self.mirrors_before = None
        self.env = {}

    def base(self):
        argv = ["pacman"]
        if self.config:
            argv += ["--config", self.config]
        return argv

    def query(self, *args, timeout=120):
        return self.sys.run(["pacman", *args], timeout=timeout)

    def installed(self):
        return {l.split()[0] for l in self.query("-Q").out.splitlines() if l.strip()}

    def is_installed(self, name):
        """True only for the package itself, not for another package that provides it."""
        r = self.query("-Qq", name)
        return r.ok and name in r.out.split()

    def provided(self, name):
        return self.query("-Qq", name).ok

    def available(self, name):
        return self.query("-Si", name).ok

    # ---- the lock
    def lock_held(self):
        lock = str(self.sys.path("/var/lib/pacman/db.lck"))
        if self.sys.run(["pgrep", "-x", "pacman"]).ok and not self.sys.root:
            return True
        proc = self.sys.path("/proc")
        for fd_dir in proc.glob("[0-9]*/fd"):
            try:
                for fd in fd_dir.iterdir():
                    if os.readlink(fd) == lock:
                        return True
            except OSError:
                continue
        return False

    def stale_lock(self):
        return self.sys.exists("/var/lib/pacman/db.lck") and not self.lock_held()

    def clear_lock(self, wait=60):
        deadline = time.time() + wait
        while self.sys.exists("/var/lib/pacman/db.lck"):
            if not self.lock_held():
                self.sys.remove("/var/lib/pacman/db.lck")
                return True
            if time.time() > deadline:
                return False
            time.sleep(3)
        return True

    # ---- remedies
    def remedy_keyring(self, attempt):
        s = self.sys
        for pkg in s.glob("/var/cache/pacman/pkg/*.sig"):
            if s.path(pkg).stat().st_size == 0:
                s.remove(pkg)
        if attempt == 1:
            # newest keys first: a signature error is usually an old keyring package
            rings = [p for p in ("archlinux-keyring", "chaotic-keyring", "sunshine-keyring") if self.is_installed(p)]
            s.run(["pacman-key", "--init"], timeout=600)
            s.run(["pacman-key", "--populate"], timeout=900)
            if rings:
                s.run([*self.base(), "-Sy", "--noconfirm", "--needed", *rings], timeout=900, env=self.env)
                s.run(["pacman-key", "--populate"], timeout=900)
            return "keyring populated and keyring packages updated"
        gnupg = s.path("/etc/pacman.d/gnupg")
        if gnupg.exists():
            backup = s.path(f"{self.state}/backup/gnupg-{int(time.time())}")
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(gnupg, backup, symlinks=True,
                            ignore=lambda d, names: [n for n in names if n.startswith("S.")])
            s.run(["gpgconf", "--homedir", str(gnupg), "--kill", "all"])
            if os.path.ismount(gnupg):
                for child in gnupg.iterdir():
                    shutil.rmtree(child) if child.is_dir() else child.unlink()
            else:
                shutil.rmtree(gnupg)
        s.run(["pacman-key", "--init"], timeout=600)
        s.run(["pacman-key", "--populate"], timeout=900)
        trusted = self.trusted_before()
        for key in self.local_keys():
            s.run(["pacman-key", "--add", key])
        for fpr in sorted(trusted - self.valid_keys(gnupg)):
            s.run(["pacman-key", "--lsign-key", fpr], timeout=600)
        return "keyring rebuilt from the installed keyring packages (old one kept in the backup folder)"

    def valid_keys(self, home):
        r = self.sys.run(["gpg", "--homedir", str(home), "--batch", "--no-permission-warning", "--lock-never",
                          "--with-colons", "--list-keys"])
        found, wanted = set(), False
        for line in r.out.splitlines():
            f = line.split(":")
            if f[0] == "pub":
                wanted = f[1] == "f"         # not "u", the old local master key: a new one exists
            elif f[0] == "fpr" and wanted:
                found.add(f[9])
                wanted = False
        return found

    def trusted_before(self):
        backups = self.sys.glob(f"{self.state}/backup/gnupg-*")
        return self.valid_keys(self.sys.path(backups[-1])) if backups else set()

    def local_keys(self):
        """Keys the user trusted by hand are not in a keyring package: put back from the backup."""
        backups = self.sys.glob(f"{self.state}/backup/gnupg-*")
        if not backups:
            return []
        out = str(self.sys.path(f"{self.state}/backup/previous-keys.gpg"))
        r = self.sys.run(["gpg", "--homedir", str(self.sys.path(backups[-1])), "--batch", "--no-permission-warning",
                          "--yes", "--output", out, "--export"])
        return [out] if r.ok and os.path.exists(out) else []

    def remedy_corrupt(self):
        removed = 0
        for pkg in self.sys.glob("/var/cache/pacman/pkg/*.pkg.tar.*"):
            if pkg.endswith(".sig"):
                continue
            path = self.sys.path(pkg)
            if pkg.endswith(".part") or not self.sys.run(["bsdtar", "-tqf", str(path), ".PKGINFO"], timeout=300).ok:
                self.sys.remove(pkg)
                self.sys.remove(pkg + ".sig")
                removed += 1
        for db in self.sys.glob("/var/lib/pacman/sync/*.db"):
            if not self.sys.run(["bsdtar", "-tf", str(self.sys.path(db))]).ok:
                self.sys.remove(db)
                self.sys.remove(db + ".sig")
                removed += 1
        for part in self.sys.glob("/var/cache/pacman/pkg/download-*"):
            shutil.rmtree(self.sys.path(part), ignore_errors=True)
        return f"{removed} damaged download(s) removed"

    def remedy_mirrors(self, attempt, branch_switch=False):
        s = self.sys
        mirrorlist = "/etc/pacman.d/mirrorlist"
        if attempt == 1:
            conf = Path(self.config).read_text() if self.config else s.read("/etc/pacman.conf")   # keeps a conf made for a removal
            slim = re.sub(r"^ParallelDownloads.*\n", "", conf, flags=re.M)
            tmp = f"{self.state}/pacman-retry.conf"
            s.write(tmp, slim)
            self.config = str(s.path(tmp))
            return "retrying with one download at a time"
        ident = s.os_release().get("ID", "")
        if not branch_switch and ident not in ARCH_MIRRORED:
            return f"mirror list left alone: {ident or 'this system'} has its own repositories"
        old = s.read(mirrorlist)
        if re.search(r"^Server", old, re.M) and self.mirrors_before is None:
            self.mirrors_before = old
        if old:
            s.write(f"{self.state}/backup/mirrorlist-{int(time.time())}", old)
        if attempt == 2:
            if s.which("sunshine-mirrors") and s.run(["sunshine-mirrors", "refresh", "arch", "--now"], timeout=600).ok \
                    and re.search(r"^Server", s.read(mirrorlist), re.M) and s.read(mirrorlist) != old:
                return "mirror list refreshed with sunshine-mirrors"
            # ranking not possible: go on to the fixed list
        s.write(mirrorlist, "".join(f"Server = {m}\n" for m in FALLBACK_MIRRORS) +
                "".join(f"{l}\n" for l in old.splitlines() if l.startswith("Server") and l[9:] not in FALLBACK_MIRRORS))
        return "well known Arch mirrors put first in the mirror list (old list kept)"

    def remedy_space(self):
        if self.sys.which("paccache"):
            self.sys.run(["paccache", "-rqk1"], timeout=300)
            self.sys.run(["paccache", "-rquk0"], timeout=300)
        self.sys.run(["journalctl", "--vacuum-size=200M"], timeout=300)
        return "old cached packages and old logs removed"

    # ---- files in the way
    def preserve(self, files, result):
        """Unowned files that block a package: the user's copy is saved, to be put back after the installation."""
        stamp = time.strftime("%Y%m%d-%H%M%S")
        wanted = []
        for pkg, path, owner in files:      # every entry is judged before the first file is moved
            if owner:
                result.errors.append(f"{path} belongs to {owner} and is also in {pkg}: resolve by hand")
                return None
            if not self.sys.root and path.startswith(("/proc/", "/sys/")):
                return None
            if fnmatch.fnmatch(path, PYCACHE):
                self.sys.remove(path)
                continue
            src = self.sys.path(path)
            if not os.path.lexists(src):
                continue
            if src.is_dir() and not src.is_symlink():
                result.errors.append(f"{path} is a folder but {pkg} installs a file there: resolve by hand")
                return None
            wanted.append((pkg, path, f"{self.state}/conflicts/{stamp}"))
        pending = self.pending()
        self.save_pending(pending + wanted)       # on disk before anything moves: a power cut loses nothing
        for _pkg, path, base in wanted:
            dst = self.sys.path(f"{base}/yours{path}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            move(self.sys.path(path), dst)
        return wanted

    def pending(self):
        try:
            return [tuple(e) for e in json.loads(self.sys.read(f"{self.state}/conflicts/pending.json") or "[]")]
        except ValueError:
            return []

    def save_pending(self, entries):
        if entries:
            self.sys.write(f"{self.state}/conflicts/pending.json", json.dumps(entries) + "\n", mode=0o600)
        else:
            self.sys.remove(f"{self.state}/conflicts/pending.json")

    def restore_preserved(self, kept, result):
        """Configuration (/etc) goes back to yours. Anywhere else the package's file stays, because the file in the way
        may be a half written one from a cut-off upgrade; yours is kept in the conflicts folder."""
        left = []
        for pkg, path, base in kept:
            try:
                yours, target = self.sys.path(f"{base}/yours{path}"), self.sys.path(path)
                if not os.path.lexists(yours):
                    continue
                if os.path.lexists(target):
                    if not path.startswith("/etc/"):
                        result.preserved.append(f"{path}: the file from {pkg} is in place; yours is saved in {base}/yours{path}")
                        continue
                    incoming = self.sys.path(f"{base}/incoming{path}")
                    incoming.parent.mkdir(parents=True, exist_ok=True)
                    move(target, incoming)
                    result.preserved.append(f"{path}: your version kept; the one from {pkg} is in {base}/incoming{path}")
                else:
                    result.preserved.append(f"{path}: put back as it was ({pkg} did not install it)")
                move(yours, target)
            except OSError as e:
                left.append((pkg, path, base))
                result.errors.append(f"{path} could not be put back, it is in {base}/yours{path}: {e}")
        done = set(kept) - set(left)
        self.save_pending([e for e in self.pending() if e not in done])

    def hold_explicit(self):
        """Packages of HoldPkg that are installed become explicit: --noconfirm answers the HoldPkg question with no, so a held
        dependency would stop a recursive removal half way."""
        names = [n for l in re.findall(r"^\s*HoldPkg\s*=(.*)$", self.sys.read("/etc/pacman.conf"), flags=re.M) for n in l.split()]
        held = [n for n in names if self.is_installed(n)]
        if held:
            self.sys.run([*self.base(), "-D", "--asexplicit", *held])

    def without_hold(self):
        """A pacman.conf without HoldPkg, for a removal the user asked for: --noconfirm answers that question with no."""
        path = f"{self.state}/pacman-remove.conf"
        self.sys.write(path, re.sub(r"^\s*HoldPkg\s*=.*\n", "", self.sys.read("/etc/pacman.conf"), flags=re.M))
        return str(self.sys.path(path))

    # ---- the transaction
    def transaction(self, args, targets=(), keep_conflicts=False, max_attempts=10):
        """pacman ARGS --noconfirm TARGETS with remedies. keep_conflicts: when a package conflicts with an installed one,
        the installed one stays and the incoming target is left out (only if it is an explicit target)."""
        result = TxResult()
        targets = list(targets)
        counts = {}
        kept = []
        extra = []
        self.mirrors_before = None
        if any(a.startswith("-R") for a in args):
            self.hold_explicit()
        if self.pending():          # an earlier run was cut off while files were set aside
            self.restore_preserved(self.pending(), result)
        try:
            for _ in range(max_attempts):
                if not self.clear_lock():
                    result.errors.append("another package manager is running and did not finish")
                    break
                r = self.sys.stream([*self.base(), *args, "--noconfirm", *extra, *targets], env=self.env)
                result.output = r.out
                if r.ok:
                    result.ok = True
                    break
                problems = classify(r.out)
                if not problems:
                    result.errors.append(last_error(r.out) or f"pacman failed with status {r.code}")
                    break
                kind = problems[0]
                counts[kind] = counts.get(kind, 0) + 1
                n = counts[kind]
                if kind == "broken-pacman":
                    result.errors.append("pacman itself does not start: " + last_error(r.out))
                    break
                if kind == "lock" and n <= 2:
                    continue
                if kind == "space" and n == 1:
                    result.notes.append(self.remedy_space())
                    continue
                if kind == "signature" and n <= 2:
                    result.notes.append(self.remedy_corrupt())
                    result.notes.append(self.remedy_keyring(n))
                    continue
                if kind == "corrupt" and n <= 2:
                    result.notes.append(self.remedy_corrupt())
                    if n == 2:
                        result.notes.append(self.remedy_mirrors(2))
                    continue
                if kind == "download" and n <= 3:
                    result.notes.append(self.remedy_mirrors(n))
                    if "y" not in args[0]:
                        self.sys.run([*self.base(), "-Syy"], timeout=900, env=self.env)
                    continue
                if kind == "files" and n <= 2:
                    files = conflicting_files(r.out)
                    pycache = [f for f in files if fnmatch.fnmatch(f[1], PYCACHE) and not f[2]]
                    if files and len(pycache) == len(files):
                        extra += ["--overwrite", "/usr/lib/python*/site-packages/*/__pycache__/*"]
                        result.notes.append("stale python cache files overwritten")
                        continue
                    moved = self.preserve(files, result) if files else None
                    if moved is not None:
                        kept += moved
                        result.notes.append(f"{len(moved)} file(s) in the way saved and set aside")
                        continue
                    result.errors.append(last_error(r.out))
                    break
                if kind == "conflict" and n <= 3:
                    pairs = package_conflicts(r.out)
                    handled = False
                    for incoming, installed in pairs:
                        if REPLACEMENTS.get(installed) == incoming:
                            if self.sys.stream([*self.base(), "-Rdd", "--noconfirm", installed], env=self.env).ok:
                                result.notes.append(f"{installed} replaced by its successor {incoming}")
                                if incoming not in targets:
                                    targets.append(incoming)
                                handled = True
                        elif keep_conflicts and incoming in targets:
                            targets.remove(incoming)
                            result.conflicts.append((incoming, installed))
                            handled = True
                    if handled and (targets or "u" in args[0]):
                        continue
                    if handled:
                        result.ok = True
                        break
                    result.conflicts += pairs
                    result.errors.append("package conflict that needs your decision: " +
                                         "; ".join(f"{a} wants to replace {b}" for a, b in pairs))
                    break
                if kind == "notfound":
                    gone = missing_targets(r.out)
                    if n == 1 and "y" not in args[0]:
                        self.sys.run([*self.base(), "-Syy"], timeout=900, env=self.env)
                        continue
                    result.not_found += gone
                    targets = [t for t in targets if t not in gone]
                    if gone and (targets or "u" in args[0]) and n <= 3:
                        continue
                    result.errors.append("not in any repository: " + " ".join(gone))
                    break
                result.errors.append(last_error(r.out) or f"{kind} problem that could not be repaired")
                break
            else:
                result.errors.append("pacman still fails after every remedy")
        finally:
            self.restore_preserved(kept, result)
            self.config = None
            if not result.ok and self.mirrors_before:
                self.sys.write("/etc/pacman.d/mirrorlist", self.mirrors_before)
                result.notes.append("the changed mirror list did not help: yours is back")
        if result.ok and result.not_found:
            result.errors.append("not in any repository: " + " ".join(result.not_found))
            result.ok = False
        return result

    def upgrade(self):
        return self.transaction(["-Syu"])

    def install(self, packages, keep_conflicts=False):
        return self.transaction(["-S", "--needed"], packages, keep_conflicts=keep_conflicts)


def move(src, dst):
    """shutil.move that keeps the owner when it has to copy across file systems."""
    st = os.lstat(src)
    shutil.move(src, dst)
    try:
        os.chown(dst, st.st_uid, st.st_gid, follow_symlinks=False)
    except OSError:
        pass


def last_error(text):
    lines = [l for l in text.splitlines()
             if (l.startswith(("error:", ":: ")) or "error" in l.lower()) and not l.startswith(":: Proceed")]
    return " | ".join(lines[-3:]) if lines else (text.splitlines() or [""])[-1]
