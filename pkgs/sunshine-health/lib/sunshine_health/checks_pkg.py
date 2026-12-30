# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Packages and repositories: the pacman database, lock, keyring, mirrors, repository order, leftovers."""
import fnmatch
import os
import re

from .core import Step, check, installed_system, issue, needs, ok, pacman_system

# the packages a Sunshine system must never lose to a pacman -Rns (the same list every shipped pacman.conf holds)
HOLD_LINE = "HoldPkg = pacman glibc mkinitcpio grub btrfs-progs sunshine-base"
HELD = HOLD_LINE.split("= ", 1)[1].split()
# sunshine-base installs it under /usr/lib/sunshine; the overlay of the ISO builder keeps /usr/local/lib/sunshine
REPO_ORDERS = ("/usr/lib/sunshine/repo_order.py", "/usr/local/lib/sunshine/repo_order.py")


def repo_order_path(ctx):
    return next((p for p in REPO_ORDERS if ctx.exists(p)), "")


def pm(ctx):
    """installed system with pacman"""
    return installed_system(ctx) or pacman_system(ctx)


def lock_plan(ctx, r):
    return [Step(["rm", "-f", "/var/lib/pacman/db.lck"], "remove the stale lock (no pacman process is running)")]


@check("pacman-lock", "Package database lock", "packages",
       "whether /var/lib/pacman/db.lck exists while no package manager runs",
       "a leftover lock makes every install and update fail with 'unable to lock database'", 5, pm, lock_plan)
def pacman_lock(ctx):
    if not ctx.exists("/var/lib/pacman/db.lck"):
        return ok("no lock file /var/lib/pacman/db.lck")
    if ctx.run(["pgrep", "-x", "pacman"]).rc == 0:
        return ok("the lock file exists, but a pacman process is running now, so the lock is in use and correct")
    return issue("high", "the lock file exists and no pacman process is running", "an interrupted update left it behind",
                 "remove /var/lib/pacman/db.lck", "/var/lib/pacman/db.lck present, pgrep -x pacman found nothing", auto=True)


@check("pacman-db", "Package database files", "packages",
       "that every installed package has a readable description in /var/lib/pacman/local",
       "a package without its 'desc' file is invisible to pacman and cannot be updated or removed", 10, pm)
def pacman_db(ctx):
    base = ctx.p("/var/lib/pacman/local")
    if not base.is_dir():
        return issue("critical", "/var/lib/pacman/local does not exist", "the local package database is gone",
                     "restore it from a restore point or reinstall from a rescue system")
    dirs = [d for d in base.iterdir() if d.is_dir()]
    bad = [d.name for d in dirs if not (d / "desc").is_file()]
    if bad:
        return issue("high", f"{len(bad)} of {len(dirs)} package entries have no desc file", "an interrupted transaction or a disk error",
                     "remove the broken entries and reinstall those packages", *bad[:10], entries=bad)
    return ok(f"all {len(dirs)} package entries in /var/lib/pacman/local have a desc file")


@check("pacman-deps", "Dependency consistency", "packages",
       "pacman -Dk: missing dependencies, conflicts and file ownership clashes among the installed packages",
       "a broken dependency tree means a library can disappear on the next removal or update", 40, needs("pacman"))
def pacman_deps(ctx):
    r = ctx.run(["pacman", "-Dk"], 40)
    if r.rc == 124:
        return issue("low", "pacman -Dk did not finish in time", "slow disk or a huge database", "run pacman -Dk by hand")
    lines = [l for l in (r.out + r.err).splitlines() if l.strip()]
    if r.rc != 0:                        # on success pacman -Dk prints "No database errors have been found!"
        return issue("medium", f"pacman -Dk reports {len(lines)} problem(s)", "packages installed with --nodeps or a removed dependency",
                     "install the missing dependencies (pacman -S) or remove the package that needs them", *lines[:10],
                     missing=sorted({m for l in lines for m in re.findall(r"missing '([^'<>=]+)", l)}),
                     dependents=sorted({m for l in lines for m in re.findall(r"dependency for '([^']+)'", l)}))
    return ok("pacman -Dk found no missing dependencies or conflicts")


@check("pacman-conf", "pacman configuration and HoldPkg", "packages",
       "that pacman.conf parses and that the packages Sunshine must keep are protected by HoldPkg",
       "without HoldPkg a careless removal could take the boot tools or the system base with it", 8, pm,
       lambda c, r: [Step(["sunshine-fix-pacman"], "restore the shipped pacman configuration")])
def pacman_conf(ctx):
    text = ctx.read("/etc/pacman.conf")
    if not text.strip():
        return issue("high", "/etc/pacman.conf is missing or empty", "deleted or overwritten", "run sunshine-fix-pacman")
    r = ctx.run(["pacman-conf"], 8)
    if r.rc not in (0, 127):
        return issue("high", "pacman-conf cannot parse /etc/pacman.conf", "a syntax error", "fix the file or run sunshine-fix-pacman", r.err.strip()[:200])
    held = set(" ".join(re.findall(r"^\s*HoldPkg\s*=\s*(.+)$", text, re.M)).split())
    missing = sorted(set(HELD) - held)
    if missing:
        return issue("medium", f"HoldPkg does not protect: {', '.join(missing)}", "the pacman.conf of an older installation or a plain Arch default",
                     f"set '{HOLD_LINE}' in [options] (sunshine-fix-pacman does it)", f"HoldPkg now: {' '.join(sorted(held)) or 'empty'}",
                     auto=ctx.have("sunshine-fix-pacman"))
    return ok(f"pacman.conf parses and HoldPkg protects all {len(HELD)} required packages")


def _repo_order_applies(ctx):
    """installed system with pacman and sunshine-base's repo_order.py"""
    return pm(ctx) or (None if repo_order_path(ctx) else "repo_order.py is not installed (sunshine-base provides it in /usr/lib/sunshine)")


@check("repo-order", "Repository order", "repositories",
       "the order of the repositories in pacman.conf: core, extra, multilib, chaotic-aur, blackarch, the family sections in the order of this Sun, then the others (decided by repo_order.py)",
       "pacman takes a package from the first repository that has it, so the order decides which one wins", 8, _repo_order_applies,
       lambda c, r: [Step(["python3", repo_order_path(c), "fix", "--quiet"], "put the repositories in the canonical order (a backup FILE.pre-repo-order is made)")])
def repo_order(ctx):
    r = ctx.run(["python3", str(ctx.p(repo_order_path(ctx))), "check", "--conf", str(ctx.p("/etc/pacman.conf")), "--quiet"], 8)
    if r.rc == 0:
        return ok("repo_order.py check: the repositories are in the canonical order")
    if r.rc == 1:
        return issue("medium", "the repositories are not in the canonical order", "a repository was added by hand or by another tool",
                     "run sunshine-repo order (or sunshine-health --fix)", (r.out + r.err).strip()[:300], auto=True)
    return issue("low", f"repo_order.py failed with exit {r.rc}", "unreadable pacman.conf", "check /etc/pacman.conf", r.err.strip()[:200])


@check("sunshine-repo", "The [sunshine] repository", "repositories",
       "that pacman.conf contains the signed [sunshine] repository with required signatures",
       "without it Sunshine tools receive no updates, and an unsigned entry would trust anyone", 5, pm)
def sunshine_repo(ctx):
    text = ctx.read("/etc/pacman.conf")
    m = re.search(r"^\[sunshine\]\s*\n((?:(?!\[).*\n?)*)", text, re.M)
    if not m:
        return issue("medium", "pacman.conf has no [sunshine] section", "removed by hand or replaced by a plain Arch pacman.conf", "run sunshine-repo ensure")
    sig = re.search(r"^\s*SigLevel\s*=\s*(.+)$", m.group(1), re.M)
    level = sig.group(1).strip() if sig else "(default from [options])"
    if sig and re.search(r"Never|Optional", level) and "Required" not in level:
        return issue("high", f"[sunshine] SigLevel is '{level}'", "signature checking was weakened", "use SigLevel = Required DatabaseOptional", level)
    return ok(f"[sunshine] is configured; SigLevel = {level}")


@check("family-repos", "Repositories of this Sun", "repositories",
       "that the family repositories this Sun and its parents switch on ([sunshine-ferum] on Ferruginea, [sunshine-sangvine] on Sangvinius) are in pacman.conf",
       "without them the Sun's own tools are never installed or updated, and the other tools stay the originals", 5, _repo_order_applies,
       lambda c, r: [Step(["sunshine-repos", "sun", "apply"], "switch on the repositories of this Sun (checked key, the order of the Sun)")])
def family_repos(ctx):
    r = ctx.run(["python3", str(ctx.p(repo_order_path(ctx))), "family"], 8)
    if r.rc != 0 or "\t" not in r.out:
        return issue("low", f"repo_order.py family failed with exit {r.rc}", "unreadable flavor data", "reinstall sunshine-starmap", r.err.strip()[:200])
    wanted = r.out.strip("\n").split("\t", 1)[1].split()
    have = set(re.findall(r"^\[([^\]]+)\]", ctx.read("/etc/pacman.conf"), re.M))
    missing = [w for w in wanted if "sunshine-" + w not in have]
    if missing:
        return issue("medium", "pacman.conf lacks " + ", ".join(f"[sunshine-{m}]" for m in missing), "the Sun names these repositories but they were removed or never added",
                     "run sunshine-repos sun apply", ", ".join(missing), auto=False)
    return ok("the repositories this Sun names are in pacman.conf: " + (", ".join("sunshine-" + w for w in wanted) or "none besides [sunshine]"))


@check("keyring", "Package signing keys", "repositories",
       "the pacman keyring: key file present, archlinux-keyring installed, number of expired keys",
       "with a broken or expired keyring every signed package is rejected and updates stop", 15, pm,
       lambda c, r: [Step(["pacman-key", "--init"], "create the keyring if missing"), Step(["pacman-key", "--populate"], "load the distribution keys")])
def keyring(ctx):
    d = ctx.p("/etc/pacman.d/gnupg")
    ring = d / "pubring.gpg"
    if not ring.is_file() or ring.stat().st_size == 0:
        return issue("high", "/etc/pacman.d/gnupg has no keyring (pubring.gpg missing or empty)", "never initialised, or deleted",
                     "pacman-key --init && pacman-key --populate", auto=True)
    if not ctx.pkg_version("archlinux-keyring"):
        return issue("high", "archlinux-keyring is not installed", "removed or never installed", "pacman -S archlinux-keyring")
    r = ctx.run(["gpg", "--homedir", str(d), "--list-keys", "--with-colons"], 10)
    pubs = [l for l in r.out.splitlines() if l.startswith("pub:")]
    expired = [l for l in pubs if l.startswith("pub:e:")]
    # shortcut: retired packagers' keys expire in every current archlinux-keyring, so a few expired keys are normal; more than half means a stale keyring
    if len(expired) * 2 > len(pubs):
        return issue("medium", f"{len(expired)} of {len(pubs)} keys are expired", "keyring not refreshed for a long time",
                     "pacman -Sy archlinux-keyring && pacman-key --populate")
    return ok(f"keyring present with {len(pubs)} keys, {len(expired)} expired (retired keys are normal); archlinux-keyring installed")


@check("mirrors", "Mirror list", "repositories",
       "that /etc/pacman.d/mirrorlist has at least one active Server line",
       "no active mirror means pacman cannot download anything", 3, pm)
def mirrors(ctx):
    text = ctx.read("/etc/pacman.d/mirrorlist")
    if not text:
        return issue("high", "/etc/pacman.d/mirrorlist is missing", "deleted", "sunshine-mirrors refresh arch --now")
    servers = re.findall(r"^\s*Server\s*=\s*(\S+)", text, re.M)
    if not servers:
        return issue("high", "the mirror list has no active Server line", "all lines are commented out", "sunshine-mirrors refresh arch --now")
    return ok(f"{len(servers)} active mirror(s); first: {servers[0]}")


@check("pacnew", "Unmerged configuration files", "packages",
       "*.pacnew and *.pacsave files under /etc",
       "a pending .pacnew means a package shipped a newer default that your file ignores; some are needed by the new version", 10, pm,
       lambda c, r: [Step(["sunshine-pacnew", "auto"], "merge only the safe cases (identical or never edited)")])
def pacnew(ctx):
    found = []
    for dp, _dn, fn in os.walk(ctx.p("/etc")):
        found += [os.path.join(dp, f) for f in fn if f.endswith((".pacnew", ".pacsave"))]
    if found:
        shown = [f[len(str(ctx.root)):] if ctx.fake else f for f in sorted(found)[:10]]
        return issue("low", f"{len(found)} unmerged file(s)", "pacman kept your edited file and saved the new one beside it",
                     "sunshine-pacnew review (auto handles the safe ones)", *shown, auto=ctx.have("sunshine-pacnew"))
    return ok("no .pacnew or .pacsave files under /etc")


@check("partial-upgrade", "Partial upgrade", "packages",
       "the marker /var/lib/sunshine/partial_upgrade that the pacman hook keeps up to date",
       "a half-updated Arch system can break at the next reboot (new libraries, old programs)", 3, pm)
def partial(ctx):
    if ctx.exists("/var/lib/sunshine/partial_upgrade"):
        return issue("high", "the hook says the system is not fully upgraded", "databases were synced and packages installed without a full -Syu",
                     "run sunshine-update (a full upgrade)", "marker /var/lib/sunshine/partial_upgrade exists")
    return ok("no partial-upgrade marker: the last transaction left the system fully upgraded")


@check("orphans", "Unused dependencies", "packages",
       "packages installed as dependencies that nothing needs any more (pacman -Qdtq)",
       "they use disk space and enlarge the update; harmless otherwise", 30, pm)
def orphans(ctx):
    r = ctx.run(["pacman", "-Qdtq"], 30)
    names = [n for n in r.out.split() if n not in HELD]
    if names:
        return issue("info", f"{len(names)} unused dependency package(s)", "left behind after removing the program that needed them",
                     "sunshine-cleanup (it keeps the protected packages)", ", ".join(names[:15]))
    return ok("pacman -Qdtq lists no unused dependencies (protected packages are not counted)")


@check("changed-files", "Missing package files", "packages",
       "pacman -Qkk: files that a package owns but that do not exist on disk or whose size or checksum changed",
       "a deleted library or program file breaks whatever uses it; this finds it before it is needed (it reads every package's file list: about 30 s)", 90, pm,
       lambda c, r: [Step(["pacman", "-S", "--noconfirm", "--needed"] + r.data.get("pkgs", []), "reinstall the packages that lost files", risky=True)], deep=True)
def changed_files(ctx):
    r = ctx.run(["pacman", "-Qkk"], 90)     # -Qkk: missing files AND files whose size or checksum changed; -q would hide the lines naming them
    if r.rc == 124:
        return issue("low", "pacman -Qkk did not finish in its time budget", "slow storage", "run pacman -Qkk by hand")
    lines = (r.out + r.err).splitlines()
    named = [l for l in lines if re.search(r"No such file|checksum mismatch|Size mismatch|Modified \(.*(size|sha256|md5)", l, re.I)]
    skip = [x for x in ctx.run(["pacman-conf", "NoExtract"], 5).out.split() if x]    # files pacman was told never to extract (docs, locales ...)

    def left_out(l):
        m = re.search(r":\s(/\S+)\s\(", l)
        return bool(m) and any(fnmatch.fnmatch(m.group(1).lstrip("/"), pat.lstrip("/")) for pat in skip)
    real = [l for l in named if not re.search(r"\s/(etc|var|home|root)/", l) and not left_out(l)]     # configuration and state files change on purpose
    if real:
        pk = sorted({re.sub(r"^warning:\s*", "", l).split(":")[0].strip() for l in real})
        gone = sum("No such file" in l for l in real)
        return issue("medium", f"{gone} file(s) of installed packages are missing and {len(real) - gone} changed", "deleted or damaged by hand, a failed update or disk errors",
                     "reinstall the packages listed", *real[:8], auto=True, pkgs=pk)
    return ok(f"every file owned by an installed package exists and matches ({len(named) - len(real)} configuration/state files under /etc, /var ignored)")


def _base_applies(ctx):
    """installed system with pacman and sunshine-base"""
    return pm(ctx) or (None if ctx.pkg_version("sunshine-base") else "sunshine-base is not installed (not a full Sunshine OS system)")


@check("sunshine-base", "sunshine-base version", "packages",
       "the installed sunshine-base against the version in the synced [sunshine] database",
       "sunshine-base carries the identity, tools and hooks; an old one means missing fixes", 15, _base_applies)
def sunshine_base(ctx):
    have = ctx.pkg_version("sunshine-base")
    r = ctx.run(["pacman", "-Qu", "sunshine-base"], 10)
    if r.rc == 0 and r.out.strip():
        return issue("low", f"sunshine-base {have} has a newer version: {r.out.strip()}", "an update is available", "run sunshine-update")
    return ok(f"sunshine-base {have} is the newest version in the synced database")


def _aur_applies(ctx):
    """installed system with paru or yay"""
    return installed_system(ctx) or (None if ctx.have("paru") or ctx.have("yay") else "no AUR helper (paru, yay) is installed")


@check("aur-helper", "AUR helper", "packages",
       "that paru or yay, when present, starts",
       "a helper broken by a library update blocks AUR updates", 8, _aur_applies)
def aur_helper(ctx):
    h = "paru" if ctx.have("paru") else "yay"
    r = ctx.run([h, "--version"], 8)
    if r.rc != 0:
        return issue("medium", f"{h} --version fails (exit {r.rc})", "a rebuilt dependency changed (often libalpm)",
                     f"rebuild {h} from the AUR", r.err.strip()[:200])
    return ok(f"{h} starts: {r.out.splitlines()[0] if r.out else 'ok'}")


@check("flatpak", "Flatpak", "packages",
       "that flatpak runs and has at least one remote",
       "without a remote no Flatpak app can be installed or updated", 8, needs("flatpak"))
def flatpak(ctx):
    r = ctx.run(["flatpak", "remotes"], 8)
    if r.rc != 0:
        return issue("low", f"flatpak remotes fails (exit {r.rc})", "a broken flatpak installation", "reinstall flatpak", r.err.strip()[:200])
    n = len([l for l in r.out.splitlines() if l.strip()])
    if n == 0:
        return issue("info", "flatpak has no remote", "flathub was never added", "flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo")
    return ok(f"flatpak works with {n} remote(s)")


@check("package-cache", "Package cache size", "packages",
       "the size of /var/cache/pacman/pkg",
       "old downloaded packages can fill the disk; paccache keeps the last versions for rollback", 15, pm,
       lambda c, r: [Step(["paccache", "-rk2"], "keep the two newest versions of each package")])
def cache(ctx):
    total = 0
    for dp, _dn, fn in os.walk(ctx.p("/var/cache/pacman/pkg")):
        for f in fn:
            try:
                total += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    gib = total / 2**30
    df = ctx.run(["df", "-P", str(ctx.p("/var/cache/pacman/pkg"))], 5).out.splitlines()
    pct = int(df[-1].split()[4].rstrip("%")) if len(df) > 1 and len(df[-1].split()) > 4 and df[-1].split()[4].rstrip("%").isdigit() else 0
    if pct >= 90:
        return issue("medium", f"the volume holding the package cache is {pct}% full ({gib:.1f} GiB of packages)", "downloaded packages filled it; the next update cannot download",
                     "pacman -Sc keeps the installed versions and removes the rest", f"df: {pct}% used", auto=False)
    if gib > 10:
        return issue("low", f"the package cache is {gib:.1f} GiB (limit 10 GiB)", "old versions accumulate", "paccache -rk2", auto=ctx.have("paccache"))
    return ok(f"the package cache is {gib:.1f} GiB (limit 10 GiB)")
