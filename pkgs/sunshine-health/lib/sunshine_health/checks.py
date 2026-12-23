# SPDX-License-Identifier: GPL-3.0-or-later
# Derived from garuda-health, Copyright (C) the Garuda Linux developers. See NOTICE.
"""Checks and their fixes. A check only reads. A fix is a list of strategies; the engine re-runs the check after each one,
so a strategy never has to be believed."""
import fnmatch
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from enum import IntEnum

from .pacman import classify


DAY = 86400
STATE = "/var/lib/sunshine"
GIB = 1024 ** 3


class Severity(IntEnum):
    INFO = 1
    LOW = 2
    HIGH = 3
    CRITICAL = 4


class NotApplicable(Exception):
    pass


class FixError(Exception):
    pass


@dataclass
class Fix:
    strategies: list
    priority: int = 5
    consent: str = "auto"       # auto | risky (needs --yes or an answer) | ask (only an answer at a terminal)


@dataclass
class Issue:
    severity: Severity
    description: str
    fix: Fix = None
    key: str = ""               # identifies the problem across re-checks
    details: dict = field(default_factory=dict)


@dataclass
class Check:
    name: str
    func: object
    sunshine: bool = False      # only meaningful on Sunshine OS
    optin: str = ""             # runs only with this option


CHECKS = []


def check(name, **kw):
    def deco(func):
        CHECKS.append(Check(name, func, **kw))
        return func
    return deco


def issue(severity, text, fix=None, key="", **details):
    return Issue(severity, text, fix, key or text.split(":")[0], details)


class Context:
    def __init__(self, sys_, pac, opts=None):
        self.sys, self.pac, self.opts = sys_, pac, opts
        self.sunshine = sys_.is_sunshine()

    # ---- helpers for checks
    def root_fs(self):
        return self.sys.run(["findmnt", "-no", "FSTYPE", "/"]).out.strip()

    def need_pacman(self):
        if not self.sys.which("pacman"):
            raise NotApplicable("pacman is not available")

    def need_systemd(self):
        if not self.sys.has_systemd():
            raise NotApplicable("systemd is not running here")

    def need_real_machine(self):
        if self.sys.is_container():
            raise NotApplicable("container: the kernel and boot loader belong to the host")
        if self.sys.exists("/etc/sunshine/wsl-release"):
            raise NotApplicable("WSL: Windows provides the kernel and boot")

    def unit_state(self, unit):
        r = self.sys.run(["systemctl", "is-enabled", unit])
        return r.out.split("\n")[0].strip() or "not-found"

    def unit_enabled(self, unit):
        return self.unit_state(unit) in ("enabled", "enabled-runtime", "static", "alias", "indirect")

    def kernels(self):
        """{package base: modules folder} of installed, package-owned kernels."""
        found = {}
        for pkgbase in self.sys.glob("/usr/lib/modules/*/pkgbase"):
            if self.pac.query("-Qo", pkgbase).ok:
                found[self.sys.read(pkgbase).strip() or "linux"] = pkgbase.rsplit("/", 1)[0]
        return found

    def log_lines(self):
        return self.sys.read("/var/log/pacman.log").splitlines()

    def pending_upgrades(self):
        return [l for l in self.pac.query("-Qu").out.splitlines() if l and not l.endswith("[ignored]")]

    # ---- helpers for fixes
    def must(self, argv, timeout=900, env=None):
        r = self.sys.run(argv, timeout=timeout, env=env)
        if not r.ok:
            raise FixError(f"{' '.join(argv)}: {(r.err or r.out).strip()[-300:] or r.code}")
        return r

    def install(self, packages, keep_conflicts=False):
        result = self.pac.install(packages, keep_conflicts=keep_conflicts)
        for line in result.notes + result.preserved:
            self.sys.log("    " + line)
        if not result.ok:
            raise FixError("; ".join(result.errors))
        return f"installed {' '.join(packages)}"


# ---------------------------------------------------------------- strategies used by several checks
def fix_upgrade(ctx, _issue):
    ctx.pac.clear_lock()
    result = ctx.pac.upgrade()
    for line in result.notes + result.preserved:
        ctx.sys.log("    " + line)
    if not result.ok:
        raise FixError("; ".join(result.errors))
    ctx.sys.remove(f"{STATE}/partial_upgrade")
    ctx.sys.write(f"{STATE}/last_update", "")
    os.utime(ctx.sys.path(f"{STATE}/last_update"))
    return "full system upgrade finished"


def fix_upgrade_with_sunshine_update(ctx, _issue):
    if not ctx.sys.which("sunshine-update"):
        raise FixError("sunshine-update is not installed")
    ctx.must(["sunshine-update"], timeout=7200, env={"SUNSHINE_UPDATE_HERE": "1"})
    return "sunshine-update finished"


UPGRADE = Fix([fix_upgrade, fix_upgrade_with_sunshine_update], priority=9)


def fix_install(ctx, iss):
    return ctx.install(iss.details["packages"])


def fix_install_one_by_one(ctx, iss):
    failed = []
    for p in iss.details["packages"]:
        try:
            ctx.install([p])
        except FixError as e:
            failed.append(f"{p}: {e}")
    if failed:
        raise FixError("; ".join(failed))
    return "installed one by one"


def fix_install_aur(ctx, iss):
    """Last resort for packages no repository has: the AUR, built as the person who called sudo. Only with --aur."""
    if not getattr(ctx.opts, "aur", False):
        raise FixError("not in the repositories; run again with --aur to build from the AUR")
    user = os.environ.get("SUDO_USER", "")
    if not user or user == "root":
        raise FixError("the AUR needs an ordinary user: run with sudo from your own account")
    helper = next((h for h in ("paru", "yay") if ctx.sys.which(h)), None)
    if not helper:
        ctx.install(["paru-bin", "base-devel"])
        helper = "paru"
    missing = [p for p in iss.details["packages"] if not ctx.pac.provided(p)]
    ctx.must(["sudo", "-u", user, helper, "-S", "--needed", "--noconfirm", *missing], timeout=3600)
    return "built from the AUR: " + " ".join(missing)


INSTALL = Fix([fix_install, fix_install_one_by_one, fix_install_aur], priority=7)


def packages_issue(ctx, severity, text, exact=(), providable=()):
    ctx.need_pacman()
    missing = [p for p in exact if not ctx.pac.is_installed(p)]
    missing += [p for p in providable if not ctx.pac.provided(p)]
    if not missing:
        return []
    return [issue(severity, f"{text}: {', '.join(missing)}", INSTALL, packages=missing)]


# ---------------------------------------------------------------- the package manager itself (recovery first)
def fix_pacman_static(ctx, _issue):
    static = ctx.sys.which("pacman-static")
    if not static:
        if not ctx.opts.yes:
            raise FixError("pacman-static is needed; it is downloaded unsigned from pkgbuild.com, so only with --yes")
        static = str(ctx.sys.path(f"{STATE}/health/pacman-static"))
        os.makedirs(os.path.dirname(static), exist_ok=True)
        ctx.must(["curl", "-fsSL", "--proto", "=https", "--tlsv1.2", "-o", static,
                  "https://pkgbuild.com/~morganamilo/pacman-static/x86_64/bin/pacman-static"])
        os.chmod(static, 0o755)
    ctx.pac.clear_lock()
    ctx.must([static, "-Syu", "--noconfirm", "--overwrite", "usr/lib/libalpm*", "pacman", "openssl", "gpgme",
              "libarchive", "curl", "glibc"], timeout=3600)
    return "pacman and its libraries reinstalled with pacman-static"


def fix_pacman_from_cache(ctx, _issue):
    pkgs = []
    for name in ("pacman", "openssl", "gpgme", "libarchive", "curl"):
        found = [p for p in ctx.sys.glob(f"/var/cache/pacman/pkg/{name}-[0-9]*.pkg.tar.*") if not p.endswith(".sig")]
        if found:
            pkgs.append(str(ctx.sys.path(max(found, key=lambda p: ctx.sys.path(p).stat().st_mtime))))
    if not pkgs:
        raise FixError("no cached copies of pacman and its libraries")
    for p in pkgs:
        ctx.must(["bsdtar", "-xpf", p, "-C", ctx.sys.root or "/", "--exclude", ".*", "--exclude", "etc"])
    return "pacman restored from the package cache"


@check("pacman")
def check_pacman_runs(ctx):
    ctx.need_pacman()
    r = ctx.sys.run(["pacman", "-V"])
    if r.ok:
        return []
    return [issue(Severity.CRITICAL, f"pacman does not start: {r.text.strip()[-200:]}",
                  Fix([fix_pacman_from_cache, fix_pacman_static], priority=30), key="pacman-broken")]


def fix_lock(ctx, _issue):
    if not ctx.pac.stale_lock():
        raise FixError("a package manager is using the lock")
    ctx.sys.remove("/var/lib/pacman/db.lck")
    return "stale lock removed"


@check("stale_lock")
def check_stale_lock(ctx):
    if not ctx.pac.stale_lock():
        return []
    return [issue(Severity.HIGH, "A stale package lock blocks every update (/var/lib/pacman/db.lck)",
                  Fix([fix_lock], priority=28), key="lock")]


def broken_db_entries(ctx):
    bad = []
    for d in ctx.sys.glob("/var/lib/pacman/local/*"):
        p = ctx.sys.path(d)
        # "files" is empty for a package that installs none (base is one): it only has to exist
        if p.is_dir() and (not (p / "desc").is_file() or not (p / "desc").stat().st_size or not (p / "files").is_file()):
            bad.append(d)
    return bad


def fix_db_entries(ctx, iss):
    entries = [(d, d.rsplit("/", 1)[1]) for d in iss.details["entries"]]
    names = [full.rsplit("-", 2)[0] for _d, full in entries]
    gone = [n for n in names if not ctx.pac.available(n)]
    if gone:
        raise FixError(f"{' '.join(gone)}: not in any repository, so the entry cannot be rebuilt (left as it is)")
    moved, overwrite = [], []
    for d, full in entries:
        owned = ctx.sys.read(d + "/files").split("%BACKUP%")[0].splitlines()
        owned = [f for f in owned if f and not f.startswith("%") and not f.endswith("/")]
        # the entry is gone, so its own files look unowned: overwrite those; all of them only if the list is lost
        for f in owned or ["*"]:
            overwrite += ["--overwrite", f]
        dst = ctx.sys.path(f"{STATE}/health/backup/localdb-{int(time.time())}/{full}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ctx.sys.path(d)), str(dst))
        moved.append((ctx.sys.path(d), dst))
    ok = False
    try:
        result = ctx.pac.transaction(["-S", *overwrite], names)
        ok = result.ok
    finally:
        if not ok:      # a damaged entry is better than a package the database has forgotten
            for old, saved in moved:
                name = old.name.rsplit("-", 2)[0]
                if saved.exists() and not [p for p in old.parent.glob(f"{name}-*") if p.name.rsplit("-", 2)[0] == name]:
                    shutil.move(str(saved), str(old))
    if not ok:
        raise FixError("; ".join(result.errors))
    return "database entries rebuilt: " + " ".join(names)


@check("local_database")
def check_local_database(ctx):
    bad = broken_db_entries(ctx)
    if not bad:
        return []
    return [issue(Severity.CRITICAL, "Damaged entries in the package database: " + ", ".join(b.rsplit("/", 1)[1] for b in bad),
                  Fix([fix_db_entries], priority=11), entries=bad)]


def interrupted_transaction(lines):
    """Package names of the last transaction if it started and never completed, else None."""
    start = None
    for i, line in enumerate(lines):
        if "[ALPM] transaction started" in line:
            start = i
        elif "[ALPM] transaction completed" in line:
            start = None
    if start is None:
        return None
    names = []
    for line in lines[start:]:
        m = re.search(r"\[ALPM\] (?:installed|upgraded|reinstalled|downgraded) (\S+) \(", line)
        if m:
            names.append(m.group(1))
    return names


def fix_interrupted(ctx, iss):
    fix_upgrade(ctx, iss)
    names = [n for n in iss.details["packages"] if ctx.pac.is_installed(n) and ctx.pac.available(n)]
    # reinstalling runs the hooks again (initramfs, caches), which the cut-off transaction never did
    result = ctx.pac.transaction(["-S"], names or ["pacman"])
    if not result.ok:
        raise FixError("; ".join(result.errors))
    return "the interrupted transaction was completed"


@check("interrupted_transaction")
def check_interrupted(ctx):
    ctx.need_pacman()
    if ctx.pac.lock_held():
        raise NotApplicable("a transaction is running right now")
    names = interrupted_transaction(ctx.log_lines())
    if names is None:
        return []
    return [issue(Severity.CRITICAL, "The last package transaction was interrupted before it finished",
                  Fix([fix_interrupted], priority=10), key="interrupted", packages=names)]


def check_missing(ctx):
    """{package: [missing files]} leaving out what is removed on purpose (configuration, NoExtract, documentation)."""
    noextract = []
    for m in re.finditer(r"^NoExtract\s*=\s*(.+)$", ctx.sys.read("/etc/pacman.conf"), re.M):
        noextract += m.group(1).split()
    skip = ("/etc/", "/boot/", "/usr/share/man/", "/usr/share/locale/", "/usr/share/doc/", "/usr/share/info/",
            "/usr/share/help/", "/usr/share/i18n/", "/usr/share/gtk-doc/", "/var/")
    out = {}
    for line in ctx.pac.query("-Qk", timeout=900).text.splitlines():
        m = re.match(r"warning: (\S+): (/.+?) \(No such file or directory\)$", line)
        if not m:
            continue
        pkg, path = m.group(1), m.group(2)
        if ctx.sys.root:
            path = path.removeprefix(ctx.sys.root)
        rel = path.lstrip("/")
        if path.startswith(skip) or any(fnmatch.fnmatch(rel, p.lstrip("!")) for p in noextract if not p.startswith("!")):
            continue
        out.setdefault(pkg, []).append(path)
    return out


def fix_reinstall(ctx, iss):
    result = ctx.pac.transaction(["-S"], iss.details["packages"])
    if not result.ok:
        raise FixError("; ".join(result.errors))
    return "reinstalled " + " ".join(iss.details["packages"])


def fix_reinstall_one(ctx, iss):
    errors = []
    for p in iss.details["packages"]:
        r = ctx.pac.transaction(["-S", "--overwrite", "*"], [p])
        errors += r.errors
    if errors:
        raise FixError("; ".join(errors))
    return "reinstalled one by one"


@check("missing_files")
def check_missing_files(ctx):
    ctx.need_pacman()
    missing = check_missing(ctx)
    return [issue(Severity.HIGH, f"Files of package {p} are missing ({len(f)}, first: {f[0]})",
                  Fix([fix_reinstall, fix_reinstall_one], priority=8), key="missing:" + p, packages=[p])
            for p, f in sorted(missing.items())]


def fix_dependencies(ctx, iss):
    wanted = sorted(set(re.sub(r"[<>=].*", "", d) for d in iss.details["missing"]))
    return ctx.install(wanted)


@check("dependencies")
def check_dependencies(ctx):
    ctx.need_pacman()
    if ctx.sys.exists("/var/lib/pacman/db.lck"):
        raise NotApplicable("the package database is locked")
    r = ctx.pac.query("-Dk")
    if r.ok:
        return []
    missing = re.findall(r"missing '([^']+)' dependency", r.text)
    others = [l for l in r.text.splitlines() if l.startswith("error:") and "missing '" not in l]
    out = []
    if missing:
        out.append(issue(Severity.HIGH, "Dependencies are missing: " + ", ".join(missing),
                         Fix([fix_dependencies, fix_upgrade], priority=8), key="deps", missing=missing))
    if others or not missing:
        out.append(issue(Severity.HIGH, "The package database is inconsistent: " + "; ".join(others or [r.text[-200:]]),
                         key="dbcheck"))
    return out


# ---------------------------------------------------------------- trust, mirrors, databases
def arch_keys_present(ctx):
    home = str(ctx.sys.path("/etc/pacman.d/gnupg"))
    r = ctx.sys.run(["gpg", "--homedir", home, "--no-permission-warning", "--lock-never", "--batch", "--list-keys"])
    return r.ok and "Arch Linux" in r.out


def fix_keyring(attempt):
    def run(ctx, _issue):
        ctx.pac.clear_lock()
        return ctx.pac.remedy_keyring(attempt)
    return run


@check("keyring")
def check_keyring(ctx):
    ctx.need_pacman()
    if not ctx.sys.is_root():
        raise NotApplicable("needs root")
    if arch_keys_present(ctx):
        return []
    return [issue(Severity.HIGH, "The package keyring is missing or damaged", Fix([fix_keyring(1), fix_keyring(2)], priority=18),
                  key="keyring")]


def fix_mirrors(attempt):
    def run(ctx, _issue):
        return ctx.pac.remedy_mirrors(attempt)
    return run


@check("mirrorlist")
def check_mirrorlist(ctx):
    if re.search(r"^\s*Server\s*=", ctx.sys.read("/etc/pacman.d/mirrorlist"), re.M):
        return []
    return [issue(Severity.HIGH, "The mirror list has no usable server", Fix([fix_mirrors(2), fix_mirrors(3)], priority=19),
                  key="mirrorlist")]


def configured_repos(ctx):
    return re.findall(r"^\[([^\]\s]+)\]", ctx.sys.read("/etc/pacman.conf"), re.M)


def damaged_databases(ctx):
    bad = []
    for repo in configured_repos(ctx):
        if repo == "options":
            continue
        db = f"/var/lib/pacman/sync/{repo}.db"
        if not ctx.sys.exists(db) or not ctx.sys.run(["bsdtar", "-tf", str(ctx.sys.path(db))]).ok:
            bad.append(repo)
    return bad


def internet_or_error(ctx):
    """research/330 B3: a network that is up without a way out held `pacman -Sy` for minutes (10 s for each of hundreds of mirrors).
    The doctor says SUNSHINE_NO_NET=1 when its own test already failed; otherwise three short probes decide. Without curl the answer is unknown: go on."""
    if os.environ.get("SUNSHINE_NO_NET"):
        raise FixError("no internet: connect, then run the repair again")
    last = None
    for url in ("https://geo.mirror.pkgbuild.com/", "https://archlinux.org/", "https://mirrors.kernel.org/archlinux/"):
        r = ctx.sys.run(["curl", "-fsI", "--max-time", "6", url], timeout=12)
        if r.code == 127:
            return
        if r.ok:
            return
        last = r
    raise FixError("no internet: the package servers cannot be reached (the connection may be up without a way out). Connect, then run the repair again")


def fix_databases(ctx, iss):
    internet_or_error(ctx)
    for repo in iss.details["repos"]:
        ctx.sys.remove(f"/var/lib/pacman/sync/{repo}.db")
        ctx.sys.remove(f"/var/lib/pacman/sync/{repo}.db.sig")
    result = ctx.pac.transaction(["-Syy"])
    if not result.ok:
        raise FixError("; ".join(result.errors))
    return "package databases downloaded again"


@check("sync_databases")
def check_sync_databases(ctx):
    ctx.need_pacman()
    bad = damaged_databases(ctx)
    if not bad:
        return []
    # files that are simply not there (an install without internet) are not damage: a notice that says what to do
    missing = [r for r in bad if not ctx.sys.exists(f"/var/lib/pacman/sync/{r}.db")]
    if len(missing) == len(bad):
        return [issue(Severity.INFO, "The package lists are not downloaded yet (" + ", ".join(bad) + "): connect to the internet and run "
                      "sunshine-update, or sunshine-doctor --fix",
                      Fix([fix_databases], priority=13), key="databases", repos=bad)]
    return [issue(Severity.HIGH, "Package databases are missing or damaged: " + ", ".join(bad),
                  Fix([fix_databases], priority=13), key="databases", repos=bad)]


# ---------------------------------------------------------------- garuda-health's checks, for Sunshine OS
CORE = ["base", "pacman", "sudo"]
SUNSHINE_CORE = ["sunshine-keyring", "repo-keys", "chaotic-keyring", "chaotic-mirrorlist"]
IMPORTANT = ["sunshine-base", "sunshine-update", "sunshine-snapshot", "sunshine-mirrors", "sunshine-preflight",
             "sunshine-handoff", "sunshine-pacman-guard"]
OPTIONAL = ["sunshine-toolbox", "sunshine-hwdetect", "sunshine-store"]


@check("core_packages")
def check_core_packages(ctx):
    return packages_issue(ctx, Severity.CRITICAL, "Core packages are missing",
                          exact=SUNSHINE_CORE if ctx.sunshine else [], providable=CORE)


@check("important_packages", sunshine=True)
def check_important_packages(ctx):
    return packages_issue(ctx, Severity.HIGH, "Important Sunshine OS packages are missing", exact=IMPORTANT)


@check("optional_packages", sunshine=True)
def check_optional_packages(ctx):
    return packages_issue(ctx, Severity.INFO, "Optional Sunshine OS utilities are missing", providable=OPTIONAL)


def fix_remove(ctx, iss):
    packages = iss.details["packages"]
    if "steam-native-runtime" in packages and ctx.pac.is_installed("steam") and "steam" not in ctx.pac.query("-Qqe").out.split():
        ctx.must(["pacman", "-D", "--asexplicit", "steam"])
    r = ctx.pac.transaction(["-Rs"], packages)
    if not r.ok:
        raise FixError("; ".join(r.errors))
    return "removed " + " ".join(packages)


def fix_wrappers(ctx, _issue):
    ctx.must(["/usr/lib/sunshine/migrate-wrappers"])
    return "obsolete wrapper packages replaced"


@check("deprecated_packages")
def check_deprecated_packages(ctx):
    ctx.need_pacman()
    out = []
    found = [p for p in ("steam-native-runtime", "garuda-hotfixes") if ctx.pac.is_installed(p)]
    if found:
        out.append(issue(Severity.LOW, f"Deprecated packages should be removed: {', '.join(found)}",
                         Fix([fix_remove], priority=7, consent="risky"), key="deprecated", packages=found))
    wrappers = [p for p in ctx.pac.query("-Qq").out.split() if p.startswith("sunshine-app-")]
    if wrappers:
        out.append(issue(Severity.LOW, f"Obsolete Sunshine wrapper packages: {', '.join(wrappers)}",
                         Fix([fix_wrappers], priority=6), key="wrappers"))
    return out


# repository sections nobody should be on (merged away, or for packagers only)
OBSOLETE_REPOS = ("community", "community-testing", "testing", "core-testing", "extra-testing", "multilib-testing",
                  "staging", "kde-unstable", "gnome-unstable")


OFFICIAL = ("options", "core", "extra", "multilib", "chaotic-aur", "sunshine")


def unchecked_lines(text):
    """Numbers of the lines that switch signature checking of packages off in [options] or an official repository.
    "DatabaseNever" is ordinary, and what the user does in a repository of their own is theirs."""
    section, found = "", []
    for n, line in enumerate(text.splitlines()):
        m = re.match(r"^\[([^\]\s]+)\]", line)
        if m:
            section = m.group(1)
        m = re.match(r"^\s*(?:SigLevel|LocalFileSigLevel)\s*=(.*)$", line)
        if m and section in OFFICIAL and {"Never", "PackageNever"} & set(m.group(1).split("#")[0].split()):
            found.append(n)
    return found


def rewrite_conf(text):
    """core and extra present, obsolete sections gone, signature checking on. Every other section is the user's."""
    out, skip, unchecked = [], False, set(unchecked_lines(text))
    for n, line in enumerate(text.splitlines()):
        m = re.match(r"^\[([^\]\s]+)\]", line)
        if m:
            skip = m.group(1) in OBSOLETE_REPOS
        if skip and (m or re.match(r"^\s*(Server|CacheServer|Include|SigLevel|Usage)\s*=", line)):
            continue
        if n in unchecked:
            line = "SigLevel    = Required DatabaseOptional" if line.lstrip().startswith("SigLevel") \
                else "LocalFileSigLevel = Optional"
        out.append(line)
    text = "\n".join(out).rstrip("\n") + "\n"
    if "[options]" not in text:
        text = "[options]\nHoldPkg = pacman glibc mkinitcpio grub btrfs-progs sunshine-base\nArchitecture = auto\nSigLevel = Required DatabaseOptional\n" \
               "LocalFileSigLevel = Optional\n\n" + text
    missing = "".join(f"[{r}]\nInclude = /etc/pacman.d/mirrorlist\n\n" for r in ("core", "extra")
                      if not re.search(rf"^\[{r}\]", text, re.M))
    if missing:
        # before the first repository after [options]
        m = re.search(r"^\[(?!options\])", text, re.M)
        i = m.start() if m else len(text)
        text = text[:i] + ("" if m else "\n") + missing + text[i:]
    return text


def backup_conf(ctx):
    ctx.sys.write(f"{STATE}/health/backup/pacman.conf-{int(time.time())}", ctx.sys.read("/etc/pacman.conf"))


def try_conf(ctx, text):
    """Write it and keep it only if signatures still verify with it."""
    old = ctx.sys.read("/etc/pacman.conf")
    ctx.sys.write("/etc/pacman.conf", text)
    result = ctx.pac.transaction(["-Sy"])
    if old and not result.ok and "signature" in classify(result.output):
        ctx.sys.write("/etc/pacman.conf", old)
        raise FixError("with the repaired configuration the repositories fail their signature check: yours is back")


def fix_conf_generic(ctx, _issue):
    backup_conf(ctx)
    try_conf(ctx, rewrite_conf(ctx.sys.read("/etc/pacman.conf")))
    return "pacman.conf repaired (the old one is in the backup folder)"


def repo_conf_env(ctx):
    return {"SUNSHINE_PACMAN_CONF": str(ctx.sys.path("/etc/pacman.conf"))}


def fix_conf_sunshine_repo(ctx, _issue):
    ctx.must(["sunshine-repo", "ensure"])
    return "sunshine-repo restored the Sunshine repository"


def fix_repo_order(ctx, _issue):
    r = ctx.sys.run(["sunshine-repo", "order", "fix"], env=repo_conf_env(ctx))
    if not r.ok:
        raise FixError("the repository order could not be put right: " + r.text[-200:])
    return "repositories put in order: core, extra, multilib, chaotic-aur, sunshine, then the others (" + (r.out or "no change") + ")"


def fix_conf_pacnew(ctx, _issue):
    new = ctx.sys.read("/etc/pacman.conf.pacnew")
    if not new:
        raise FixError("no packaged pacman.conf to restore from")
    backup_conf(ctx)
    try_conf(ctx, rewrite_conf(new))
    return "packaged pacman.conf restored"


@check("pacman_conf")
def check_pacman_conf(ctx):
    conf_fix = Fix([fix_conf_generic, fix_conf_pacnew], priority=15)
    if not ctx.sys.exists("/etc/pacman.conf"):
        return [issue(Severity.CRITICAL, "The pacman configuration file is missing", conf_fix, key="conf")]
    text = ctx.sys.read("/etc/pacman.conf")
    repos = configured_repos(ctx)
    out = []
    problems = [f"[{r}] missing" for r in ("core", "extra") if r not in repos]
    problems += [f"obsolete repository [{r}]" for r in repos if r in OBSOLETE_REPOS]
    if unchecked_lines(text):
        problems.append("signature checking is switched off")
    if problems:
        out.append(issue(Severity.CRITICAL, "The pacman configuration is wrong: " + ", ".join(problems), conf_fix, key="conf"))
    if ctx.sunshine:
        wrong = [f"[{r}] missing" for r in ("chaotic-aur", "sunshine") if r not in repos]
        if not wrong and ctx.sys.which("sunshine-repo"):
            order = ctx.sys.run(["sunshine-repo", "order", "check"], env=repo_conf_env(ctx))
            if not order.ok:
                out.append(issue(Severity.HIGH, "The repositories are not in order (core, extra, multilib, chaotic-aur, sunshine, then the others): "
                                 + order.out, Fix([fix_repo_order], priority=13), key="reporder"))
            elif not ctx.sys.run(["sunshine-repo", "check"], env=repo_conf_env(ctx)).ok:
                wrong.append("[sunshine] has the wrong address or signature level")
        if wrong:
            out.append(issue(Severity.CRITICAL, "Sunshine repositories: " + ", ".join(wrong),
                             Fix([fix_conf_sunshine_repo], priority=12), key="sunrepo"))
    if "multilib" not in repos:
        out.append(issue(Severity.INFO, "The multilib repository is not enabled", key="multilib"))
    return out


def has_nvidia_gpu(ctx):
    return any(ctx.sys.read(d + "/vendor").strip() == "0x10de" and ctx.sys.read(d + "/class").startswith("0x03")
               for d in ctx.sys.glob("/sys/bus/pci/devices/*"))


def nvidia_packages(ctx, dkms):
    kernels = ctx.kernels()
    if not dkms and kernels and set(kernels) <= {"linux", "linux-lts"}:
        return [{"linux": "nvidia-open", "linux-lts": "nvidia-open-lts"}[k] for k in kernels] + ["nvidia-utils"]
    return ["nvidia-open-dkms", "nvidia-utils"] + [k + "-headers" for k in kernels]


def fix_nvidia_drivers(ctx, _issue):
    ctx.must(["sunshine-drivers", "install"], timeout=3600)
    return "sunshine-drivers installed the drivers"


def fix_nvidia_hwdetect(ctx, _issue):
    ctx.must(["sunshine-hwdetect", "apply", "--yes", "--gpu"], timeout=3600)
    return "sunshine-hwdetect installed the drivers"


def fix_nvidia_pacman(ctx, _issue):
    return ctx.install(nvidia_packages(ctx, dkms=False), keep_conflicts=False)


@check("nvidia_drivers")
def check_nvidia_drivers(ctx):
    ctx.need_pacman()
    ctx.need_real_machine()
    if not has_nvidia_gpu(ctx) or ctx.pac.provided("NVIDIA-MODULE"):
        return []
    return [issue(Severity.INFO, "An NVIDIA card is present but the NVIDIA drivers are not installed",
                  Fix([fix_nvidia_drivers, fix_nvidia_hwdetect, fix_nvidia_pacman], priority=7), key="nvidia")]


def fix_modprobe(ctx, _issue):
    ctx.must(["modprobe", "nvidia"])
    return "module loaded"


@check("nvidia_module")
def check_nvidia_loaded(ctx):
    ctx.need_pacman()
    ctx.need_real_machine()
    if has_nvidia_gpu(ctx) and ctx.pac.provided("NVIDIA-MODULE") and not ctx.sys.exists("/sys/module/nvidia"):
        return [issue(Severity.HIGH, "The NVIDIA kernel module is not loaded (a restart may be needed)",
                      Fix([fix_modprobe], priority=2), key="nvidia-loaded")]
    return []


def fix_dkms_tool(ctx, _issue):
    ctx.must(["sunshine-dkms-rebuild"], timeout=3600)
    return "DKMS modules rebuilt"


def fix_dkms_auto(ctx, _issue):
    for modules in ctx.kernels().values():
        ctx.must(["dkms", "autoinstall", "-k", modules.rsplit("/", 1)[1]], timeout=3600)
    return "dkms autoinstall finished"


def fix_dkms_headers(ctx, iss):
    ctx.install([k + "-headers" for k in ctx.kernels()])
    return fix_dkms_tool(ctx, iss)


DKMS = Fix([fix_dkms_tool, fix_dkms_headers, fix_dkms_auto], priority=3)


@check("nvidia_kernel_modules")
def check_nvidia_all_kernels(ctx):
    ctx.need_pacman()
    ctx.need_real_machine()
    if not ctx.pac.provided("NVIDIA-MODULE"):
        return []
    missing = [k for k, d in ctx.kernels().items() if not ctx.sys.glob(d + "/**/nvidia.ko*")]
    if not missing:
        return []
    fix = DKMS if ctx.sys.glob("/usr/src/nvidia*") else Fix([fix_nvidia_pacman], priority=3)
    return [issue(Severity.HIGH, "No NVIDIA module for these kernels: " + ", ".join(missing), fix, key="nvidia-kernels")]


def free_bytes(ctx, mount="/"):
    r = ctx.sys.run(["df", "-B1", "--output=avail", mount])
    if not r.ok:
        raise RuntimeError(f"df failed: {r.err}")
    return int(r.out.split()[-1])


def fix_space(ctx, _issue):
    return ctx.pac.remedy_space()


def fix_space_cache(ctx, _issue):
    ctx.must(["pacman", "-Sc", "--noconfirm"])
    return "package cache of removed packages emptied"


@check("root_storage")
def check_root_storage(ctx):
    free = free_bytes(ctx)
    fix = Fix([fix_space, fix_space_cache], priority=24)
    if free < 5 * GIB:
        return [issue(Severity.HIGH, f"The root filesystem has less than 5 GB free ({free // 1024 ** 2} MB)", fix, key="space")]
    if free < 10 * GIB:
        return [issue(Severity.LOW, f"The root filesystem has less than 10 GB free ({free // 1024 ** 2} MB)", fix, key="space")]
    return []


def fix_enable_units(ctx, iss):
    for unit in iss.details["units"]:
        ctx.must(["systemctl", "enable", "--now", unit])
    return "enabled " + " ".join(iss.details["units"])


@check("btrfs_timers")
def check_btrfs_timers(ctx):
    ctx.need_systemd()
    if ctx.root_fs() != "btrfs":
        raise NotApplicable("the root filesystem is not btrfs")
    # a monthly scrub and a quarterly light balance, from btrfs-progs and Sunshine's own timer; the btrfsmaintenance package's timers count too.
    # No defrag timer: defragmenting unshares the extents of snapshots and makes restore points grow.
    wanted = (("btrfs-scrub@-.timer", "btrfs-scrub.timer"), ("sunshine-btrfs-balance.timer", "btrfs-balance.timer"))
    missing = [names[0] for names in wanted if not any(ctx.unit_enabled(u) for u in names)]
    if not missing:
        return []
    return [issue(Severity.LOW, "Btrfs maintenance timers are not enabled: " + ", ".join(missing),
                  Fix([fix_enable_units], priority=1), key="btrfs-timers", units=missing)]


@check("initramfs_tool")
def check_initramfs_tool(ctx):
    ctx.need_pacman()
    ctx.need_real_machine()
    if any(ctx.pac.provided(p) for p in ("mkinitcpio", "dracut", "booster")):
        return []
    return [issue(Severity.HIGH, "No initramfs generator is installed",
                  Fix([fix_install], priority=7), packages=["mkinitcpio"])]


@check("pipewire")
def check_pipewire(ctx):
    ctx.need_pacman()
    if not ctx.pac.provided("pipewire"):
        if not ctx.sys.glob("/usr/share/*sessions/*.desktop"):
            raise NotApplicable("no desktop is installed")
        return [issue(Severity.INFO, "The system is not using PipeWire for audio",
                      Fix([fix_install], priority=5), key="pipewire",
                      packages=["pipewire", "pipewire-alsa", "pipewire-pulse", "wireplumber"])]
    missing = [p for p in ("pipewire-pulse", "wireplumber") if not ctx.pac.provided(p)]
    if missing:
        return [issue(Severity.LOW, "PipeWire is incomplete, missing: " + ", ".join(missing),
                      Fix([fix_install, fix_install_one_by_one], priority=5), key="pipewire", packages=missing)]
    return []


def log_partial(lines):
    synced = dirty = False
    for line in lines:
        if "synchronizing package lists" in line:
            synced = True
        elif "starting full system upgrade" in line or "[SUNSHINE] installation finished" in line or "[SUNSHINE] update finished" in line:
            synced = dirty = False      # the installer's own package steps (pacman -U after a sync) are not a partial upgrade
        elif synced and re.search(r"\[ALPM\] (installed|upgraded) ", line):
            dirty = True
    return dirty


@check("partial_upgrade")
def check_partial_upgrade(ctx):
    ctx.need_pacman()
    if not (ctx.sys.exists(f"{STATE}/partial_upgrade") or log_partial(ctx.log_lines())):
        return []
    if not ctx.pending_upgrades():
        return []
    return [issue(Severity.CRITICAL, "The system is partially upgraded", UPGRADE, key="partial")]


def last_upgrade_time(ctx):
    marker = ctx.sys.path(f"{STATE}/last_update")
    if marker.exists():
        return marker.stat().st_mtime
    for line in reversed(ctx.log_lines()):
        m = re.match(r"\[(\d{4}-\d\d-\d\d)[T ]", line)
        if m and "starting full system upgrade" in line:
            return time.mktime(time.strptime(m.group(1), "%Y-%m-%d"))
    return None


@check("outdated_system")
def check_outdated(ctx):
    last = last_upgrade_time(ctx)
    if last is None:
        raise NotApplicable("no record of an update yet")
    if time.time() - last <= 14 * DAY:
        return []
    return [issue(Severity.HIGH, "The system is outdated (last update more than 2 weeks ago)", UPGRADE, key="outdated")]


@check("pending_reboot")
def check_pending_reboot(ctx):
    ctx.need_real_machine()
    marker = ctx.sys.path(f"{STATE}/last_update")
    m = re.search(r"^btime (\d+)", ctx.sys.read("/proc/stat"), re.M)
    release = ctx.sys.run(["uname", "-r"]).out.strip()
    if release and not ctx.sys.exists(f"/usr/lib/modules/{release}"):
        return [issue(Severity.INFO, "A restart is pending (the running kernel was replaced)", key="reboot")]
    if marker.exists() and m and marker.stat().st_mtime > int(m.group(1)):
        return [issue(Severity.INFO, "A restart is pending (update applied since the last start)", key="reboot")]
    return []


def failed_units(ctx):
    r = ctx.sys.run(["systemctl", "list-units", "--failed", "--full", "--all", "--plain", "--no-legend"])
    if not r.ok:
        raise RuntimeError(f"systemctl failed: {r.err}")
    return [l.split()[0] for l in r.out.splitlines() if l.strip()]


def fix_restart_units(ctx, iss):
    for unit in iss.details["units"]:
        ctx.sys.run(["systemctl", "reset-failed", unit])
        ctx.sys.run(["systemctl", "restart", unit], timeout=120)
    time.sleep(0 if ctx.sys.root else 3)
    return "failed services restarted"


@check("failed_services")
def check_failed_services(ctx):
    ctx.need_systemd()
    units = failed_units(ctx)
    if not units:
        return []
    return [issue(Severity.LOW, "Failed systemd services: " + ", ".join(units),
                  Fix([fix_restart_units], priority=1), key="failed-units", units=units)]


def fix_old_snapshots(ctx, _issue):
    ctx.must(["sunshine-snapper-tools", "delete-old"], timeout=900)
    return "old snapshots removed"


@check("old_btrfs_snapshots")
def check_old_snapshots(ctx):
    if not ctx.sys.which("sunshine-snapper-tools"):
        raise NotApplicable("sunshine-snapper-tools is not installed")
    if not ctx.sys.is_root():
        raise NotApplicable("needs root")
    if ctx.root_fs() != "btrfs":
        raise NotApplicable("the root filesystem is not btrfs")
    r = ctx.sys.run(["sunshine-snapper-tools", "find-old"], timeout=300)
    if r.code == 1:
        return []
    if r.code != 0:
        raise RuntimeError(r.text)
    return [issue(Severity.LOW, "Old btrfs snapshots can be deleted (sunshine-snapper-tools find-old)",
                  Fix([fix_old_snapshots], priority=1, consent="risky"), key="old-snapshots")]


# garuda-health ships this check switched off (false positives); here it runs with --cpu-temp
@check("cpu_temperature", optin="cpu_temp")
def check_cpu_temperature(ctx):
    for zone in ctx.sys.glob("/sys/class/thermal/thermal_zone*"):
        if ctx.sys.read(zone + "/type").strip() == "x86_pkg_temp":
            temp = int(ctx.sys.read(zone + "/temp", "0").strip() or 0)
            if temp > 90000:
                return [issue(Severity.LOW, f"The CPU temperature is too high: {temp / 1000:.1f} C", key="cpu-temp")]
    return []


def fix_ntp(ctx, _issue):
    ctx.must(["timedatectl", "set-ntp", "true"])
    return "network time switched on"


def fix_timesyncd(ctx, _issue):
    ctx.must(["systemctl", "enable", "--now", "systemd-timesyncd.service"])
    ctx.sys.run(["timedatectl", "set-ntp", "true"])
    return "systemd-timesyncd enabled"


@check("time_sync")
def check_time_sync(ctx):
    ctx.need_systemd()
    r = ctx.sys.run(["timedatectl", "show", "--property=NTP", "--value"])
    if not r.ok or not r.out.strip():
        raise RuntimeError("timedatectl gave no answer")
    if r.out.strip() == "yes" or any(ctx.sys.run(["systemctl", "is-active", u]).ok for u in ("chronyd", "ntpd")):
        return []
    return [issue(Severity.HIGH, "Network time is not enabled, the clock may be wrong (breaks signatures)",
                  Fix([fix_ntp, fix_timesyncd], priority=21), key="ntp")]


@check("smart_status")
def check_smart(ctx):
    if not ctx.sys.which("smartctl"):
        raise NotApplicable("smartmontools is not installed")
    if not ctx.sys.is_root():
        raise NotApplicable("needs root")
    ctx.need_real_machine()
    if ctx.sys.run(["systemd-detect-virt", "--quiet"]).ok:
        raise NotApplicable("virtual machine")
    scan = ctx.sys.run(["smartctl", "--scan"])
    if not scan.ok:
        raise RuntimeError(f"smartctl --scan failed: {scan.err}")
    out = []
    for line in scan.out.splitlines():
        device = line.split()[0]
        r = ctx.sys.run(["smartctl", "-H", device])
        if "FAILED" in r.text or (r.ok and "self-assessment" in r.out and "PASSED" not in r.out):
            out.append(issue(Severity.CRITICAL, f"SMART status of {device} is failing: back up your data now",
                             key="smart:" + device))
    return out


@check("available_ram")
def check_ram(ctx):
    data = {k: int(v) for k, v in re.findall(r"^([^:\n]+):\s+(\d+) kB$", ctx.sys.read("/proc/meminfo"), re.M)}
    if "MemAvailable" not in data or "MemTotal" not in data:
        raise RuntimeError("/proc/meminfo could not be read")
    avail, total = data["MemAvailable"], data["MemTotal"]
    swap, swap_free = data.get("SwapTotal", 0), data.get("SwapFree", 0)
    if swap > 0:
        if avail < total * 0.05:
            return [issue(Severity.HIGH, f"Available RAM is below 5% of total: {avail // 1024} MB", key="ram")]
        if swap_free < swap * 0.15 and avail < total * 0.15:
            return [issue(Severity.HIGH, f"Available RAM and swap are both below 15%: {avail // 1024} MB RAM, "
                                         f"{swap_free // 1024} MB swap", key="ram")]
    elif avail < total * 0.10:
        return [issue(Severity.HIGH, f"Available RAM is below 10% of total: {avail // 1024} MB", key="ram")]
    return []


def images_current(ctx):
    """Whether /boot really holds what the marker said was not built."""
    marker = ctx.sys.path(f"{STATE}/initramfs_error")
    since = marker.stat().st_mtime if marker.exists() else 0
    if uses_unified_images(ctx):
        return any(ctx.sys.path(f).stat().st_mtime >= since for d in ("/boot/EFI/Linux", "/efi/EFI/Linux",
                   "/boot/efi/EFI/Linux") for f in ctx.sys.glob(d + "/*.efi"))
    for modules in ctx.kernels().values():
        base = ctx.sys.read(modules + "/pkgbase").strip()
        image = ctx.sys.path(f"/boot/initramfs-{base}.img")
        if not same_file(ctx.sys.path(modules + "/vmlinuz"), ctx.sys.path(f"/boot/vmlinuz-{base}")) \
                or not image.exists() or image.stat().st_mtime < since:
            return False
    return bool(ctx.kernels())


def fix_boot_tool(ctx, _issue):
    ctx.must(["sunshine-boot-rebuild"], timeout=1800)
    ctx.sys.remove(f"{STATE}/initramfs_error")
    return "kernel images and initramfs rebuilt"


def fix_boot_mkinitcpio(ctx, _issue):
    if not ctx.sys.which("mkinitcpio"):
        raise FixError("mkinitcpio is not installed")
    for modules in ctx.kernels().values():
        base = ctx.sys.read(modules + "/pkgbase").strip()
        image, kernel = f"/boot/initramfs-{base}.img", f"/boot/vmlinuz-{base}"
        # both are made next to the old pair, which stays bootable until both are complete
        ctx.must(["mkinitcpio", "-k", modules.rsplit("/", 1)[1], "-g", str(ctx.sys.path(image + ".new"))], timeout=1800)
        ctx.must(["install", "-Dm644", str(ctx.sys.path(modules + "/vmlinuz")), str(ctx.sys.path(kernel + ".new"))])
        for target in (image, kernel):
            os.replace(ctx.sys.path(target + ".new"), ctx.sys.path(target))
    ctx.sys.remove(f"{STATE}/initramfs_error")
    return "kernel images and initramfs rebuilt with mkinitcpio"


def fix_boot_reinstall(ctx, _issue):
    result = ctx.pac.transaction(["-S"], list(ctx.kernels()))
    if not result.ok:
        raise FixError("; ".join(result.errors))
    if not images_current(ctx):      # pacman succeeds even when its initramfs hook failed
        raise FixError("the kernel packages were reinstalled but /boot still has no matching images")
    ctx.sys.remove(f"{STATE}/initramfs_error")
    return "kernel packages reinstalled"


BOOT = Fix([fix_boot_tool, fix_boot_mkinitcpio, fix_boot_reinstall], priority=2)


@check("initramfs_success")
def check_initramfs_success(ctx):
    if ctx.sys.exists(f"{STATE}/initramfs_error"):
        return [issue(Severity.CRITICAL, "The pacman hooks report a failed initramfs build: the system may not boot",
                      BOOT, key="initramfs")]
    return []


def uses_unified_images(ctx):
    return any(ctx.sys.glob(p) for p in ("/boot/EFI/Linux/*.efi", "/efi/EFI/Linux/*.efi", "/boot/efi/EFI/Linux/*.efi",
                                         "/boot/*/*/linux", "/efi/*/*/linux"))


def same_file(a, b):
    import filecmp
    try:
        return filecmp.cmp(a, b, shallow=False)
    except OSError:
        return False


@check("kernels_in_boot")
def check_kernels_in_boot(ctx):
    ctx.need_pacman()
    ctx.need_real_machine()
    kernels = ctx.kernels()
    if not kernels:
        return [issue(Severity.CRITICAL, "No kernel package is installed",
                      Fix([fix_install], priority=7), key="no-kernel", packages=["linux"])]
    if uses_unified_images(ctx):
        raise NotApplicable("unified kernel images / kernel-install layout")
    secure = "SecureBoot enabled" in ctx.sys.run(["mokutil", "--sb-state"]).out
    missing, invalid, valid = [], [], 0
    for name, modules in kernels.items():
        image, initrd = f"/boot/vmlinuz-{name}", f"/boot/initramfs-{name}.img"
        if not ctx.sys.exists(initrd):
            initrd = next(iter(ctx.sys.glob(f"/boot/initramfs-{name}-*.img") + ctx.sys.glob(f"/boot/booster-{name}.img")), initrd)
        if ctx.sys.exists(image) and ctx.sys.exists(initrd) and ctx.sys.path(initrd).stat().st_size:
            if secure or same_file(ctx.sys.path(image), ctx.sys.path(modules + "/vmlinuz")):
                valid += 1
            else:
                invalid.append(name)
        else:
            missing.append(name)
    if not missing and not invalid:
        return []
    text = []
    if missing:
        text.append("missing: " + ", ".join(missing))
    if invalid:
        text.append("do not match the installed kernel: " + ", ".join(invalid))
    return [issue(Severity.CRITICAL if not valid else Severity.HIGH, "Kernels in /boot are " + "; ".join(text), BOOT,
                  key="boot")]


def snapshots_off(ctx):
    conf = ctx.sys.read("/etc/sunshine/snapshots.conf")
    return "BACKEND=none" in conf and "OFF_REASON=setup" not in conf


def fix_snapper_install(ctx, _issue):
    ctx.install(["snapper", "snap-pac"] + (["grub-btrfs"] if ctx.sys.exists("/boot/grub/grub.cfg") else []))
    return "snapper installed"


def fix_snapshot_setup(ctx, _issue):
    ctx.must(["sunshine-snapshot", "setup"])
    return "restore points set up with sunshine-snapshot"


def fix_snapshots_setup_tool(ctx, _issue):
    ctx.must(["sunshine-snapshots-setup", "/"])
    return "restore points set up with sunshine-snapshots-setup"


def fix_snapper_create(ctx, _issue):
    ctx.must(["snapper", "-c", "root", "create-config", "/"])
    return "snapper configuration for / created"


@check("snapper_services")
def check_snapper_services(ctx):
    ctx.need_pacman()
    ctx.need_systemd()
    if ctx.root_fs() != "btrfs" or snapshots_off(ctx):
        raise NotApplicable("no btrfs root, or restore points are switched off")
    missing = [p for p in ("snapper", "snap-pac") if not ctx.pac.is_installed(p)]
    if missing:
        return [issue(Severity.INFO, "Automatic restore points are not set up, missing: " + ", ".join(missing),
                      Fix([fix_snapper_install], priority=6), key="snapper-packages")]
    if not ctx.unit_enabled("snapper-cleanup.timer"):
        return [issue(Severity.LOW, "The snapper cleanup timer is not enabled", Fix([fix_enable_units], priority=1),
                      key="snapper-timer", units=["snapper-cleanup.timer"])]
    return []


@check("snapper_config")
def check_snapper_config(ctx):
    ctx.need_pacman()
    if ctx.root_fs() != "btrfs" or snapshots_off(ctx) or not ctx.pac.is_installed("snap-pac"):
        raise NotApplicable("snapper is not in use")
    missing = [p for p in ("/etc/snapper/configs/root", "/.snapshots") if not ctx.sys.exists(p)]
    if not missing:
        return []
    return [issue(Severity.HIGH, "The snapper configuration is incomplete: " + ", ".join(missing) + " missing",
                  Fix([fix_snapshot_setup, fix_snapshots_setup_tool, fix_snapper_create], priority=10), key="snapper-config")]


@check("efi_bootloader", sunshine=True)
def check_efi(ctx):
    if ctx.sys.exists("/etc/sunshine/health/bypass-wrong-bootloader-check"):
        raise NotApplicable("switched off by bypass-wrong-bootloader-check")
    ctx.need_real_machine()
    if not ctx.sys.exists("/sys/firmware/efi") or not ctx.sys.which("efibootmgr"):
        raise NotApplicable("not an EFI system")
    r = ctx.sys.run(["efibootmgr"])
    current = re.search(r"^BootCurrent: ([0-9A-Fa-f]{4})", r.out, re.M)
    label = current and re.search(rf"^Boot{current.group(1)}\*? ([^\t]+)", r.out, re.M)
    if not r.ok or not label:
        raise RuntimeError("efibootmgr output could not be read")
    if label.group(1).strip().lower().startswith("sunshine"):
        return []
    return [issue(Severity.LOW, f'"SunshineOS" is not the current boot loader ({label.group(1).strip()}); if that is on '
                                "purpose: touch /etc/sunshine/health/bypass-wrong-bootloader-check", key="efi")]


@check("packagekit")
def check_packagekit(ctx):
    ctx.need_pacman()
    found = [p for p in ("packagekit", "packagekit-qt6", "packagekit-qt5", "gnome-packagekit") if ctx.pac.is_installed(p)]
    if not found:
        return []
    return [issue(Severity.INFO, "PackageKit is installed (Discover / GNOME Software): packages installed through it "
                                 "skip Sunshine OS's update safeguards",
                  Fix([fix_remove], priority=7, consent="ask"), key="packagekit", packages=found)]


# ---------------------------------------------------------------- Sunshine OS's own tools
def fix_identity(ctx, _issue):
    ctx.must(["sunshine-identity", "apply"])
    return "identity restored"


@check("identity", sunshine=True)
def check_identity(ctx):
    if not ctx.sys.which("sunshine-identity"):
        raise NotApplicable("sunshine-identity is not installed")
    if ctx.sys.run(["sunshine-identity", "check", "--quiet"]).ok:
        return []
    return [issue(Severity.LOW, "The system identity was changed (os-release, issue or motd)",
                  Fix([fix_identity], priority=4), key="identity")]


def fix_migrations(ctx, _issue):
    ctx.must(["sunshine-migrate"])
    return "migrations applied"


@check("migrations", sunshine=True)
def check_migrations(ctx):
    done = f"{STATE}/migrations/"
    pending = [m.rsplit("/", 1)[1][:-3] for m in ctx.sys.glob("/usr/share/sunshine/migrations/*.sh")
               if ctx.sys.read(done + m.rsplit("/", 1)[1][:-3]).strip() != "ok"]
    if not pending or not ctx.sys.which("sunshine-migrate"):
        return []
    if not ctx.sys.is_root():
        raise NotApplicable("needs root")
    return [issue(Severity.LOW, "Sunshine OS migrations have not run: " + ", ".join(pending),
                  Fix([fix_migrations], priority=4), key="migrations")]


@check("package_integrity", optin="deep")
def check_integrity(ctx):
    if not ctx.sys.which("sunshine-sanity"):
        raise NotApplicable("sunshine-sanity is not installed")
    r = ctx.sys.run(["sunshine-sanity", "--package-integrity"], timeout=3600)
    if r.ok:
        return []
    names = sorted(set(re.findall(r"^\s*(?:warning: )?([a-z0-9@._+-]+): '/", r.out, re.M)))
    if not names:
        raise RuntimeError(r.text[-300:])
    return [issue(Severity.HIGH, "Damaged package files: " + ", ".join(names), Fix([fix_reinstall], priority=8),
                  key="integrity", packages=names)]


def fix_doctor(ctx, _issue):
    ctx.sys.run(["sunshine-doctor", "--fix"], timeout=3600)
    return "sunshine-doctor --fix ran"


@check("sunshine_doctor", sunshine=True)
def check_doctor(ctx):
    if not ctx.sys.which("sunshine-doctor"):
        raise NotApplicable("sunshine-doctor is not installed")
    if not ctx.sys.is_root():
        raise NotApplicable("needs root")
    ctx.need_real_machine()
    r = ctx.sys.run(["sunshine-doctor", "--quiet"], timeout=600)
    lines = [re.sub(r"\x1b\[[0-9;]*m", "", l).strip(" ✘") for l in r.out.splitlines() if "✘" in l]
    if not r.ok and not lines:
        raise RuntimeError("sunshine-doctor failed: " + r.text[-300:])
    # doctor's --fix puts back Plasma and SDDM; a person who removed them on purpose does not want that
    keeps_desktop = ctx.pac.is_installed("plasma-desktop") and ctx.pac.is_installed("sddm")
    out = []
    for line in lines:
        if "core packages missing" in line and set(line.split(":", 1)[1].split()) <= {"sddm", "plasma-desktop"}:
            continue
        out.append(issue(Severity.HIGH, "doctor: " + line,
                         Fix([fix_doctor], priority=0) if keeps_desktop else None, key="doctor:" + line))
    return out
