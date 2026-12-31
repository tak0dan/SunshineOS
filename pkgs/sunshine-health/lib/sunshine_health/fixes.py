# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""The fix registry: every check has an ORDERED LADDER of strategies. The engine tries them in order, re-runs the check after each one
and stops at the first that makes the issue go away. The last rung is always a manual one that prints the exact commands.

A strategy is plain data: ``steps(ctx, result) -> [Step]`` (an empty list means "does not apply here"). The commands it needs are taken
from the steps; one that is missing is installed from ``PROVIDERS`` when possible, otherwise the rung is skipped and says why.
``net`` rungs are skipped offline; ``safe`` rungs may run without a question, all others ask (or need --yes)."""
import re
import socket
from dataclasses import dataclass, field

from .core import Step

DOMAINS = {   # the first-aid ladder walks these in order (sunshine-fix first-aid); ids missing here are reached by "everything else"
    "packages": ["pacman-lock", "pacman-db", "pacman-deps", "pacman-conf", "repo-order", "sunshine-repo", "family-repos", "partial-upgrade", "package-cache", "changed-files", "pacnew"],
    "keyring": ["keyring"],
    "mirrors": ["mirrors", "network"],
    "boot": ["initramfs", "bootloader-entries", "grub-btrfs", "microcode", "running-kernel", "fstab", "esp", "bootguard"],
    "filesystem": ["readonly-root", "disk-space", "inodes", "fs-ext-state", "fs-btrfs-devstats", "fs-btrfs-allocation", "fs-btrfs-scrub", "fs-xfs",
                   "fs-vfat-dirty", "fs-btrfs-timers", "fs-trim", "restore-points"],
    "services": ["failed-units", "restart-needed", "reboot-pending", "display-manager", "time-sync", "journal-size"],
    "drivers": ["gpu-driver", "nvidia", "dkms", "hybrid-graphics"],
}

# command -> the package that ships it (used to install a missing tool, and to tell the user which package it was)
PROVIDERS = {"paccache": "pacman-contrib", "btrfs": "btrfs-progs", "xfs_repair": "xfsprogs", "xfs_fsr": "xfsprogs", "fsck.vfat": "dosfstools",
             "mkinitcpio": "mkinitcpio", "grub-mkconfig": "grub", "grub-install": "grub", "dkms": "dkms", "pacman-key": "pacman", "pacman": "pacman",
             "systemctl": "systemd", "journalctl": "systemd", "timedatectl": "systemd", "rm": "coreutils", "mv": "coreutils", "cp": "coreutils",
             "mkdir": "coreutils", "runuser": "util-linux", "tee": "coreutils", "sed": "sed", "find": "findutils", "mount": "util-linux", "python3": "python",
             "tune2fs": "e2fsprogs", "e2fsck": "e2fsprogs", "e4defrag": "e2fsprogs", "umount": "util-linux", "snapper": "snapper",
             "sunshine-boot-rebuild": "sunshine-boot-rebuild", "sunshine-mirrors": "sunshine-mirrors", "sunshine-snapshot": "sunshine-snapshot",
             "sunshine-fix-pacman": "sunshine-base", "sunshine-keyring-ensure": "sunshine-base", "sunshine-pacnew": "sunshine-base",
             "sunshine-identity": "sunshine-base", "sunshine-boot-repair": "sunshine-base", "sunshine-drivers": "sunshine-base",
             "sunshine-repo": "sunshine-base", "sunshine-repos": "sunshine-base", "sunshine-cleanup": "sunshine-base", "sunshine-update": "sunshine-update", "sunshine-selfheal": "sunshine-base"}


@dataclass
class Strategy:
    id: str
    why: str
    steps: object = None            # callable(ctx, result) -> [Step]
    net: bool = False               # needs the internet
    safe: bool = False              # may run unattended (it removes nothing of the user's and changes no running service)
    manual: str = ""                # a manual rung: the exact commands/steps to print; it is never run
    needs: tuple = field(default_factory=tuple)   # extra commands beyond the steps' own


FIX_IDS = {"initramfs": "boot-kernel-image", "bootloader-entries": "boot-loader-config"}   # the fix id of docs/FRAMEWORK-SPEC.md sec 4; default: the check id


def kind_of(s):
    """spec sec 2 ladder kinds, derived so the content stays one list"""
    if s.manual:
        return "manual"
    if s.id.startswith(("reinstall", "boot-repair", "reboot", "rebuild", "install-")) or "full-upgrade" in s.id:
        return "escalation"
    if s.net or "cache" in s.id or "static" in s.id or "sync" in s.id:
        return "alt-source"
    return "strategy"


def S(id, why, steps, **kw):
    return Strategy(id, why, steps, **kw)


def online(ctx):
    """True when pacman can get packages: a local file:// repository that exists, or a configured or well-known host that answers. Only an unreachable network is offline.
    Stubbed contexts (tests) say yes unless SUNSHINE_HEALTH_OFFLINE=1."""
    import os
    if os.environ.get("SUNSHINE_HEALTH_OFFLINE") == "1":
        return False
    if ctx.stubbed:
        return True

    def servers():
        """the Server lines pacman will use: pacman.conf and the files it includes"""
        out, todo, seen = [], ["/etc/pacman.conf"], set()
        while todo and len(seen) < 12:
            f = todo.pop(0)
            if f in seen:
                continue
            seen.add(f)
            for line in ctx.read(f).splitlines():
                m = re.match(r"\s*(Server|Include)\s*=\s*(\S+)", line)
                if m and m.group(1) == "Server":
                    out.append(m.group(2))
                elif m:
                    todo.append(m.group(2))
        return out

    def reachable(url):
        from urllib.parse import urlparse
        u = urlparse(url)
        if u.scheme == "file":     # a local repository (an offline mirror, the ISO payload) needs no network at all
            return ctx.p(u.path.split("$")[0]).exists()
        try:
            socket.create_connection((u.hostname, u.port or (443 if u.scheme == "https" else 80)), 3).close()
            return True
        except (OSError, TypeError):
            return False

    def probe():
        if any(reachable(u) for u in servers()[:6]):
            return True
        for host in ("geo.mirror.pkgbuild.com", "archlinux.org"):
            try:
                socket.create_connection((host, 443), 4).close()
                return True
            except OSError:
                continue
        return False
    return ctx.fact("online", probe)


def _fs_balance(r, *flags):
    from .fs import _balance
    return _balance(r, *flags)


def _pkgs(r, key):
    return [p for p in r.data.get(key, []) if p]


def _name(entry):      # "bash-5.2-1" -> "bash"
    return entry.rsplit("-", 2)[0]


def _cached(ctx, pkg):
    d = ctx.p("/var/cache/pacman/pkg")
    found = sorted(d.glob(f"{pkg}-[0-9]*.pkg.tar.*")) if d.is_dir() else []
    found = [f for f in found if not f.name.endswith(".sig")]
    return "/" + str(found[-1].relative_to(ctx.root)) if found else ""


def _db_move(ctx, r):
    out = [Step(["mkdir", "-p", "/var/lib/sunshine/health/db-backup"], "a place to keep the broken entries")]
    out += [Step(["mv", f"/var/lib/pacman/local/{e}", f"/var/lib/sunshine/health/db-backup/{e}"], f"keep {e} aside (it has no desc file)") for e in _pkgs(r, "entries")]
    return out if r.data.get("entries") else []


def _db_reinstall(ctx, r):
    names = sorted({_name(e) for e in _pkgs(r, "entries")})
    return _db_move(ctx, r) + [Step(["pacman", "-S", "--noconfirm", "--overwrite", "*"] + names, "reinstall them (their files are already on disk: pacman takes them over)", risky=True)] if names else []


def _db_reinstall_synced(ctx, r):
    steps = _db_reinstall(ctx, r)
    return ([Step(["pacman", "-Syy", "--noconfirm"], "download the package lists again")] + steps) if steps else []


def _keyring_cache(ctx, r):
    f = _cached(ctx, "archlinux-keyring")
    return [Step(["pacman", "-U", "--noconfirm", f], "install the archlinux-keyring package kept in the cache"),
            Step(["pacman-key", "--populate"], "load the distribution keys")] if f else []


def _mirror_uncomment(ctx, r):
    return [Step(["sed", "-i", "s/^#\\s*Server/Server/", "/etc/pacman.d/mirrorlist"], "switch on the mirrors that are only commented out")] \
        if "#Server" in ctx.read("/etc/pacman.d/mirrorlist").replace("# Server", "#Server") else []


def _mirror_static(ctx, r):
    # the Arch Linux geo-DNS mirror: always resolves to a nearby, current mirror, so it is the safest single static choice
    text = "Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch\n"
    keep = [Step(["cp", "-f", "/etc/pacman.d/mirrorlist", "/etc/pacman.d/mirrorlist.sunshine-old"], "keep the current file")] if ctx.exists("/etc/pacman.d/mirrorlist") else []
    return keep + [Step(["tee", "/etc/pacman.d/mirrorlist"], "write the one static, always valid mirror", stdin=text)]


def _fstab_edit(ctx, r, sed_tail, why):
    safe = [x for x in _pkgs(r, "specs") if re.fullmatch(r"[A-Za-z]+=[\w.:-]+", x)]
    if not safe:
        return []
    return [Step(["cp", "-a", "/etc/fstab", "/etc/fstab.sunshine-save"], "keep the current fstab")] + \
           [Step(["sed", "-i", f"/^{x}[[:space:]]/ {sed_tail}", "/etc/fstab"], why.format(x)) for x in safe]


def _fstab_nofail(ctx, r):
    return _fstab_edit(ctx, r, r"s/^\(\S\+\s\+\S\+\s\+\S\+\s\+\)\(\S\+\)/\1\2,nofail/", "add nofail to {}: a missing disk no longer stops the boot")


def _fstab_comment(ctx, r):
    return _fstab_edit(ctx, r, r"s/^/# sunshine-health: device not found: /", "switch off the line of {} (the backup keeps it)")


def _kernel_cache(ctx, r):
    files = [_cached(ctx, p) for p in _pkgs(r, "pkgs")]
    if not files or not all(files):
        return []
    return [Step(["pacman", "-U", "--noconfirm"] + files, "reinstall the kernel package(s) from the package cache (no download)", risky=True),
            Step(["mkinitcpio", "-P"], "regenerate all initramfs images")]


def _kernel_mirror(ctx, r):
    pk = _pkgs(r, "pkgs")
    return ([Step(["pacman", "-S", "--noconfirm"] + pk, "download and reinstall the kernel package(s)", risky=True)] if pk else []) + [Step(["mkinitcpio", "-P"], "regenerate all initramfs images")]


CACHE_FILE = re.compile(r"^(.+)-([^-]+-[^-]+)-[^-]+\.pkg\.tar\.\w+$")


def _cache_orphans(ctx, r):
    """cached package files that no installed package and no sync database entry needs: not the installed version (rollback keeps those), not the version
    a reinstall would download. Lists nothing when pacman cannot say what is installed or what the databases hold (never guesses)."""
    d = ctx.p("/var/cache/pacman/pkg")
    if not d.is_dir():
        return []
    inst, sync = ctx.run(["pacman", "-Q"], 20), ctx.run(["pacman", "-Sl"], 20)
    if inst.rc != 0 or not inst.out.strip():
        return []
    keep = {f"{n}-{v}" for n, v in (l.split()[:2] for l in inst.out.splitlines() if len(l.split()) >= 2)}
    if sync.rc == 0:
        keep |= {f"{f[1]}-{f[2]}" for f in (l.split() for l in sync.out.splitlines()) if len(f) >= 3}
    gone = []
    for f in sorted(d.iterdir()):
        m = CACHE_FILE.match(f.name)
        if m and f"{m.group(1)}-{m.group(2)}" not in keep:
            gone.append("/" + str(f.relative_to(ctx.root)))
            sig = f.with_name(f.name + ".sig")
            if sig.exists():
                gone.append("/" + str(sig.relative_to(ctx.root)))
    return [Step(["rm", "-f"] + gone[i:i + 100], f"delete {len(gone[i:i + 100])} cached file(s) nothing installed or downloadable needs") for i in range(0, len(gone), 100)]


def _synced(ctx, names):
    """the names the sync databases hold (a package from the AUR or a local build cannot be downloaded again)"""
    out = ctx.run(["pacman", "-Sl"], 20)
    have = {l.split()[1] for l in out.out.splitlines() if len(l.split()) >= 2}
    return [n for n in names if n in have]


def _selfheal(ctx, r):
    """rung 0 for Sunshine packages: selfheal restores from the manifest, the cache and the fallback payload (it owns those files); other packages skip it"""
    names = [n for n in _pkgs(r, "pkgs") if n.startswith("sunshine-")]
    return [Step(["sunshine-selfheal", "repair", "--only", n, "--quiet"], f"restore the files of {n} from its integrity manifest") for n in names]


def _reinstall_cached(ctx, r):
    files = []
    for n in _pkgs(r, "pkgs"):
        ver = ctx.pkg_version(n)
        d = ctx.p("/var/cache/pacman/pkg")
        hit = sorted(f for f in d.glob(f"{n}-{ver}-*.pkg.tar.*") if not f.name.endswith(".sig")) if ver and d.is_dir() else []
        if hit:
            files.append("/" + str(hit[-1].relative_to(ctx.root)))
    return [Step(["pacman", "-U", "--noconfirm", "--overwrite", "*"] + files, "reinstall the installed version from the cache", risky=True)] if files else []


def _reinstall_synced(ctx, r):
    names = _synced(ctx, _pkgs(r, "pkgs"))
    return [Step(["pacman", "-S", "--noconfirm", "--overwrite", "*"] + names, "download and reinstall them (files you changed under /etc stay: pacman keeps them as .pacnew)", risky=True)] if names else []


def _units(ctx, r):
    return [Step(["systemctl", "restart", u], f"start {u} again") for u in _pkgs(r, "units") if not u.endswith((".mount", ".swap", ".device"))]


def _reset_failed(ctx, r):
    return [Step(["systemctl", "reset-failed"], "clear the failed state (a unit that still fails will fail again and show up)")]


def _restart_safe(ctx, r):
    risky = r.data.get("desktop", True)
    steps = [Step(["systemctl", "restart", u], f"restart {u}: it still runs the old library", risky=risky, keep_going=True) for u in _pkgs(r, "safe")]
    names = {int(f[2]): f[0] for f in (l.split(":") for l in ctx.read("/etc/passwd").splitlines()) if len(f) > 2 and f[2].isdigit()}
    for uid, unit in r.data.get("user_safe", []):
        if uid in names:        # the user's own manager, reached over that user's bus
            steps.append(Step(["runuser", "-u", names[uid], "--", "env", f"XDG_RUNTIME_DIR=/run/user/{uid}", f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus",
                               "systemctl", "--user", "try-restart", unit], f"restart {unit} of {names[uid]}: it still runs the old library", risky=risky, keep_going=True))
    return steps


def _reboot(ctx, r):
    return [Step(["systemctl", "reboot"], "restart the computer (closes every open program)", typed="reboot")]


def _kernel_pkgs(ctx, r):
    return [Step(["pacman", "-S", "--noconfirm"] + _pkgs(r, "pkgs"), "reinstall the kernel package(s)", risky=True)] if r.data.get("pkgs") else []


def _mkinitcpio_all(ctx, r):
    return [Step(["mkinitcpio", "-P"], "regenerate all initramfs images")]


def _boot_rebuild(ctx, r):
    return [Step(["sunshine-boot-rebuild"], "rebuild every kernel image and initramfs beside the old ones, swap in only when complete")]


def _boot_repair(ctx, r):
    return [Step(["sunshine-boot-repair", "--yes"], "reinstall GRUB and rebuild the kernel files and the boot menu", risky=True)]


def _grub_cfg(ctx, r):
    return [Step(["grub-mkconfig", "-o", "/boot/grub/grub.cfg"], "regenerate the GRUB menu")]


def _install(*pkgs, why):
    return lambda ctx, r: [Step(["pacman", "-S", "--needed", "--noconfirm", *pkgs], why)]


def _paccache(*args, why):
    return lambda ctx, r: [Step(["paccache", *args], why)]


def _vacuum(arg, why):
    return lambda ctx, r: [Step(["journalctl", arg], why)]


LADDERS = {
    "fs-btrfs-allocation": [S("primary", "drop completely empty chunks (usage 0: moves no data, needs no free scratch space)", None, safe=True),
                            S("balance-data-10", "repack data chunks that are at most 10% full (a balance needs some unallocated space: with about 1 GiB it can fail with ENOSPC)",
                              lambda c, r: _fs_balance(r, "-dusage=10")),
                            S("balance-data-30", "repack data chunks that are at most 30% full", lambda c, r: _fs_balance(r, "-dusage=30"))],
    "pacman-lock": [S("primary", "remove the stale lock", None, safe=True),
                    S("remount-and-remove", "the root filesystem may be read-only: make it writable, then remove the lock",
                      lambda c, r: [Step(["mount", "-o", "remount,rw", "/"], "make / writable", risky=True), Step(["rm", "-f", "/var/lib/pacman/db.lck"], "remove the stale lock")])],
    "pacman-db": [S("reinstall-from-cache", "move the broken entries aside and reinstall those packages (cache first)", _db_reinstall),
                  S("reinstall-after-sync", "refresh the package lists, then reinstall them from the mirrors", _db_reinstall_synced, net=True)],
    "pacman-deps": [S("full-upgrade", "complete the upgrade: a partly upgraded system is the usual cause", lambda c, r: [Step(["pacman", "-Syu", "--noconfirm"], "upgrade every package together", risky=True)], net=True),
                    S("install-missing", "install the missing dependencies",
                      lambda c, r: [Step(["pacman", "-S", "--needed", "--noconfirm"] + _pkgs(r, "missing"), "install what is missing", risky=True)] if r.data.get("missing") else []),
                    S("reinstall-dependents", "reinstall the packages whose dependencies are broken",
                      lambda c, r: [Step(["pacman", "-S", "--noconfirm"] + _pkgs(r, "dependents"), "reinstall them", risky=True)] if r.data.get("dependents") else [], net=True)],
    "pacman-conf": [S("primary", "restore the shipped pacman configuration", None, safe=True),
                    S("merge-pacnew", "merge the package's own configuration where nothing was edited",
                      lambda c, r: [Step(["sunshine-pacnew", "auto"], "merge only the safe cases")], safe=True)],
    "repo-order": [S("primary", "put the repositories in order", None, safe=True),
                   S("restore-shipped-conf", "restore the shipped pacman configuration",
                     lambda c, r: [Step(["sunshine-fix-pacman"], "restore the shipped pacman configuration")], safe=True)],
    "sunshine-repo": [S("ensure-repo", "add the signed [sunshine] repository", lambda c, r: [Step(["sunshine-repo", "ensure"], "add or repair the [sunshine] section")], safe=True),
                      S("restore-shipped-conf", "restore the shipped pacman configuration", lambda c, r: [Step(["sunshine-fix-pacman"], "restore the shipped pacman configuration")], safe=True)],
    "family-repos": [S("primary", "switch on the repositories this Sun names (the key is checked, the order is the Sun's)", None, safe=True, net=True),
                     S("ensure-order", "restore [sunshine] and put the sections in this Sun's order",
                       lambda c, r: [Step(["sunshine-repo", "ensure"], "repair the [sunshine] section and the order"), Step(["sunshine-repos", "sun", "apply"], "then switch on the Sun's repositories")], safe=True, net=True)],
    "keyring": [S("refresh-keyring-package", "update the keyring package from the mirrors, then load its keys",
                  lambda c, r: [Step(["pacman", "-S", "--noconfirm", "archlinux-keyring"], "install the newest keyring package"),
                                Step(["pacman-key", "--populate"], "load the distribution keys")], net=True, safe=True),
                S("primary", "initialise and populate the keyring", None, safe=True),
                S("keyring-from-cache", "install the keyring package kept in the package cache (offline)", _keyring_cache, safe=True),
                S("rebuild-beside-old", "build a new keyring beside the old one and swap it in only when it works",
                  lambda c, r: [Step(["sunshine-keyring-ensure", "--force"], "rebuild from the keyrings the installed packages ship")], safe=True)],
    "mirrors": [S("rank-mirrors", "rank fresh mirrors and keep the old list as a backup", lambda c, r: [Step(["sunshine-mirrors", "refresh", "arch", "--now"], "refresh the mirror list")], net=True, safe=True),
                S("enable-commented", "switch on the mirrors already listed but commented out", _mirror_uncomment, safe=True),
                S("static-mirror", "write one static, always valid mirror (no ranking tool needed)", _mirror_static, safe=True)],
    "partial-upgrade": [S("full-upgrade", "complete the upgrade: pacman -Syu", lambda c, r: [Step(["pacman", "-Syu", "--noconfirm"], "upgrade every package together", risky=True)], net=True),
                        S("full-upgrade-force-sync", "refresh the lists twice (a stale list), then upgrade everything",
                          lambda c, r: [Step(["pacman", "-Syyu", "--noconfirm"], "force a fresh package list and upgrade", risky=True)], net=True)],
    "package-cache": [S("primary", "keep the two newest versions of each package", None, safe=True),
                      S("keep-one", "keep only the newest version", _paccache("-rk1", why="keep the newest version of each package"), safe=True),
                      S("drop-uninstalled", "delete cached files of packages that are no longer installed", _paccache("-ruk0", why="delete cached files of removed packages"), safe=True),
                      S("drop-orphan-cache", "delete cached files that no installed package and no sync-database entry needs (installed versions are kept)", _cache_orphans, safe=True),
                      S("pacman-sc", "pacman -Sc: remove cached files of uninstalled packages, keep every installed version (no pacman-contrib needed)",
                        lambda c, r: [Step(["pacman", "-Sc", "--noconfirm"], "clean the package cache")], safe=True)],
    "changed-files": [S("selfheal", "let sunshine-selfheal restore the Sunshine packages' files (manifest hashes, cache, fallback payload)", _selfheal, safe=True),
                      S("reinstall-from-cache", "put the damaged packages back from the package cache (the installed version, no download)", _reinstall_cached, safe=False),
                      S("reinstall-from-mirror", "download the damaged packages again (only packages the sync databases know)", _reinstall_synced, net=True),
                      S("sync-and-reinstall", "refresh the package lists, then download them again", lambda c, r: [Step(["pacman", "-Sy", "--noconfirm"], "refresh the lists")] + _reinstall_synced(c, r), net=True)],
    "pacnew": [S("primary", "merge the safe cases", None, safe=True)],
    "disk-space": [S("trim-package-cache", "keep one version of each cached package", _paccache("-rk1", why="keep the newest cached version only"), safe=True),
                   S("drop-uninstalled-cache", "delete cached files of removed packages", _paccache("-ruk0", why="delete cached files of removed packages"), safe=True),
                   S("trim-journal", "keep only the newest 200 MiB of the journal", _vacuum("--vacuum-size=200M", "trim the journal"), safe=True),
                   S("drop-coredumps", "delete crash dumps", lambda c, r: [Step(["find", "/var/lib/systemd/coredump", "-type", "f", "-delete"], "delete crash dumps")], safe=True),
                   S("clean-orphan-cache-all", "empty the package cache of everything not installed (pacman -Sc)",
                     lambda c, r: [Step(["pacman", "-Sc", "--noconfirm"], "clean the package cache", risky=True)])],
    "journal-size": [S("primary", "keep the newest 500 MiB", None, safe=True),
                     S("by-age", "keep two weeks", _vacuum("--vacuum-time=2weeks", "keep the last two weeks of the journal"), safe=True),
                     S("small", "keep the newest 100 MiB", _vacuum("--vacuum-size=100M", "trim the journal hard"), safe=True)],
    "time-sync": [S("primary", "turn network time on", None, safe=True),
                  S("enable-timesyncd", "enable and start systemd-timesyncd", lambda c, r: [Step(["systemctl", "enable", "--now", "systemd-timesyncd.service"], "start the time service")], safe=True)],
    "initramfs": [S("boot-rebuild", "rebuild kernels and initramfs beside the old ones (swapped in only when complete)", _boot_rebuild, safe=True),
                  S("mkinitcpio-only", "regenerate only the initramfs images", _mkinitcpio_all, safe=True),
                  S("reinstall-kernel-cache", "reinstall the kernel package from the package cache, then rebuild the initramfs", _kernel_cache),
                  S("reinstall-kernel-mirror", "download the kernel package again, then rebuild the initramfs", _kernel_mirror, net=True),
                  S("boot-repair", "reinstall the boot loader and rebuild everything (sunshine-boot-repair)", _boot_repair)],
    "bootloader-entries": [S("primary", "regenerate the GRUB menu", None, safe=True),
                           S("boot-rebuild", "rebuild the kernel files first, then the menu", lambda c, r: _boot_rebuild(c, r) + _grub_cfg(c, r), safe=True),
                           S("boot-repair", "reinstall the boot loader (sunshine-boot-repair)", _boot_repair)],
    "grub-btrfs": [S("primary", "enable the snapshot watcher and generate its menu", None, safe=True),
                   S("install-grub-btrfs", "install grub-btrfs, then generate the menu",
                     lambda c, r: [Step(["pacman", "-S", "--needed", "--noconfirm", "grub-btrfs"], "install grub-btrfs"),
                                   Step(["systemctl", "enable", "--now", "grub-btrfsd.service"], "watch for new snapshots"),
                                   Step(["grub-mkconfig", "-o", "/boot/grub/grub.cfg"], "regenerate the menu")], net=True, safe=True)],
    "microcode": [S("primary", "install the microcode package", None, safe=True),
                  S("sync-and-install", "refresh the package lists, then install it",
                    lambda c, r: [Step(["pacman", "-Sy", "--noconfirm"], "refresh the lists"), Step(["pacman", "-S", "--needed", "--noconfirm", r.data.get("pkg", "")], "install the microcode package"),
                                  Step(["grub-mkconfig", "-o", "/boot/grub/grub.cfg"], "add it to the boot menu")] if r.data.get("pkg") else [], net=True, safe=True)],
    "restore-points": [S("primary", "make a restore point now", None, safe=True),
                       S("setup-and-create", "set restore points up, then make one",
                         lambda c, r: [Step(["sunshine-snapshot", "setup", "/"], "set up restore points"), Step(["sunshine-snapshot", "create", "sunshine-health: first restore point"], "make one")], safe=True)],
    "sun-identity": [S("primary", "rewrite os-release for this sun", None, safe=True),
                     S("reinstall-base", "reinstall sunshine-base, which ships the identity files", lambda c, r: [Step(["pacman", "-S", "--noconfirm", "sunshine-base"], "reinstall sunshine-base", risky=True)], net=True)],
    "dkms": [S("primary", "build the missing modules", None, safe=True),
             S("rebuild-initramfs-after", "build them, then regenerate the initramfs", lambda c, r: [Step(["dkms", "autoinstall"], "build the modules"), Step(["mkinitcpio", "-P"], "regenerate the initramfs")])],
    "failed-units": [S("restart-failed", "restart the failed services", _units),
                     S("reset-failed", "clear the failed state", _reset_failed, safe=True)],
    "display-manager": [S("enable-sddm", "enable SDDM (the Sunshine default)", lambda c, r: [Step(["systemctl", "enable", "sddm.service"], "enable the login screen")] if c.exists("/usr/lib/systemd/system/sddm.service") else []),
                        S("install-sddm", "install SDDM, then enable it", lambda c, r: [Step(["pacman", "-S", "--needed", "--noconfirm", "sddm"], "install SDDM"),
                                                                                      Step(["systemctl", "enable", "sddm.service"], "enable the login screen")], net=True)],
    "network": [S("restart-nm", "restart NetworkManager", lambda c, r: [Step(["systemctl", "restart", "NetworkManager.service"], "restart the network service")]),
                S("restart-resolved", "restart the DNS resolver", lambda c, r: [Step(["systemctl", "restart", "systemd-resolved.service"], "restart the resolver")])],
    "fstab": [S("nofail", "add nofail to the lines whose device is missing (a backup is kept)", _fstab_nofail),
              S("comment-out", "switch the lines off (a backup is kept)", _fstab_comment)],
    "readonly-root": [S("remount-rw", "remount / read-write", lambda c, r: [Step(["mount", "-o", "remount,rw", "/"], "make the root filesystem writable again", risky=True)])],
    "gpu-driver": [S("detect-and-install", "install the right driver for this GPU", lambda c, r: [Step(["sunshine-drivers", "install"], "install the matching graphics driver", risky=True)], net=True)],
    "nvidia": [S("install-driver", "install the NVIDIA driver", lambda c, r: [Step(["sunshine-drivers", "install"], "install the NVIDIA driver", risky=True)], net=True),
               S("rebuild-modules", "rebuild the kernel modules", lambda c, r: [Step(["dkms", "autoinstall"], "build the modules"), Step(["mkinitcpio", "-P"], "regenerate the initramfs")])],
    "restart-needed": [S("restart-safe-services", "restart the services that still run a replaced library (never the login, session or bus services)", _restart_safe, safe=False),
                       S("reboot", "restart the computer: the only way to renew the login, session and bus services", _reboot)],
    "reboot-pending": [S("reboot", "restart the computer", _reboot)],
    "running-kernel": [S("reboot", "restart into the installed kernel", _reboot)],
}

MANUAL = {   # exact commands for the last rung; checks not listed here print their own `fix` text
    "pacman-lock": "ps aux | grep -E 'pacman|paru|yay'      # make sure nothing runs\nsudo rm -f /var/lib/pacman/db.lck",
    "pacman-db": "sudo pacman -Dk\nsudo pacman -S --overwrite '*' <package>      # for every package named above",
    "keyring": "sudo pacman -U /var/cache/pacman/pkg/archlinux-keyring-*.pkg.tar.zst\nsudo pacman-key --init && sudo pacman-key --populate\n"
               "Live medium: boot it, run `sudo sunshine-rescue repair`; it carries a keyring of its own.",
    "mirrors": "sudo sunshine-mirrors refresh arch --now\nor edit /etc/pacman.d/mirrorlist and add: Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch",
    "fstab": "sudo cp -a /etc/fstab /etc/fstab.save\nlsblk -f      # find the right UUID\nsudo nano /etc/fstab      # correct the UUID, or add nofail to the options\nsudo mount -a      # must print nothing",
    "initramfs": "sudo pacman -S linux linux-headers      # your kernel package(s)\nsudo mkinitcpio -P\nstill failing: choose another kernel in the boot menu, or boot the Sunshine live medium and run `sudo sunshine-rescue repair`",
    "bootloader-entries": "sudo grub-mkconfig -o /boot/grub/grub.cfg\nsudo grub-install --recheck <disk>      # EFI: add --efi-directory=/boot/efi\nlast resort: boot the live medium, `sudo sunshine-rescue repair`",
    "disk-space": "sudo du -xh / --max-depth=2 | sort -h | tail -20      # find what is big\nsudo paccache -rk1 ; sudo journalctl --vacuum-size=200M\nsunshine-snapshot list      # old restore points can be large",
    "restart-needed": "Restart the computer. The login, session and bus services cannot be restarted under a running desktop.",
    "reboot-pending": "Save your work, then restart the computer.",
}


def ladder(ch, r):
    """The ordered list of strategies for this check: the registry rungs (with the check's own plan standing in for "primary"), then a manual rung."""
    rungs = []
    for s in LADDERS.get(ch.id, []):
        if s.id == "primary":
            if ch.plan:
                rungs.append(Strategy("primary", s.why if s.why != "primary" else "the standard repair", ch.plan, safe=s.safe, net=s.net))
        else:
            rungs.append(s)
    if ch.plan and ch.id not in LADDERS:
        rungs.insert(0, Strategy("primary", "the standard repair", ch.plan, safe=bool(r.auto)))
    text = MANUAL.get(ch.id) or r.fix or "see the evidence above"
    rungs.append(Strategy("manual", "do it by hand", manual=text))
    return rungs


def automatic(rungs):
    return [s for s in rungs if not s.manual]


def fixable(ch, r):
    """True when --fix has something to run for this issue (not only the manual rung)"""
    rungs = automatic(ladder(ch, r))
    return bool(rungs) and (bool(r.auto) or any(s.safe or s.id != "primary" for s in rungs))


def describe(ch, r):
    return [{"id": s.id, "kind": kind_of(s), "why": s.why, "safe": s.safe, "needs_net": s.net} for s in ladder(ch, r)]


def export_toml(ch, rungs):
    """fixes.d/<fix-id>.toml of docs/FRAMEWORK-SPEC.md sec 4, for the engine that reads the registry as data. `run` names the rung in this module's ladders."""
    q = lambda t: '"' + str(t).replace("\\", "\\\\").replace('"', '\\"') + '"'
    risk = "none" if all(r["safe"] for r in rungs if r["kind"] != "manual") else "medium"
    out = [f"id = {q(FIX_IDS.get(ch.id, ch.id))}", f"fixes = [{q(ch.id)}]", f"risk = {q(risk)}", "snapshot = " + ("true" if risk != "none" else "false"),
           f"verify = {{ check = {q(ch.id)}, timeout_s = 60 }}", ""]
    for r in rungs:
        out += ["[[strategy]]", f"id = {q(r['id'])}", f"kind = {q(r['kind'])}", f"why = {q(r['why'])}"]
        if r["kind"] == "manual":
            out.append(f"steps = [{q('manual.' + ch.id)}]")
        else:
            out.append(f"run = {q('sunshine_health.fixes:' + ch.id + '/' + r['id'])}")
            if r["needs_net"]:
                out.append('when = "net"')
        out.append("")
    return "\n".join(out)


# ---- entry points for the sunshine-care engine (docs/FRAMEWORK-SPEC.md sec 4): run = "sunshine_health.fixes:<check>/<rung>"
def _care_ctx(ctx):
    import os
    from .core import Ctx
    return Ctx(ctx.get("root") or os.environ.get("SUNSHINE_HEALTH_ROOT", "/"))


def care_check_runner(ctx=None):
    """factory: returns check_runner(check_id) -> True when the check no longer reports an issue (one Ctx for the whole fix run)"""
    from .core import ISSUE, _execute
    from .engine import load_checks
    c = _care_ctx(ctx or {})
    byid = {k.id: k for k in load_checks()}
    return lambda check_id: check_id in byid and _execute(c, byid[check_id]).status != ISSUE


def care_rung(name, args, ctx):
    """run one rung; never raises. Returns (ok, {"error": str, "exit": int})"""
    try:
        from .core import ISSUE, _execute
        from .engine import load_checks, prepare, run_steps
        check_id, _, rung = name.partition("/")
        ch = next((k for k in load_checks() if k.id == check_id), None)
        if ch is None:
            return False, {"error": f"unknown check {check_id}", "exit": 2}
        c = _care_ctx(ctx)
        r = _execute(c, ch)
        if r.status != ISSUE:
            return True, {"plan": []}
        s = next((x for x in ladder(ch, r) if x.id == rung and not x.manual), None)
        if s is None:
            return False, {"error": f"no rung {rung} for {check_id}", "exit": 2}
        opts = {"yes": bool(ctx.get("yes")), "dry_run": bool(ctx.get("dry_run"))}
        steps, why = prepare(c, s, r, opts)
        if steps is None:
            return False, {"error": why, "exit": 3}
        if opts["dry_run"]:      # changes nothing: only says what it would run
            return True, {"error": "", "exit": 0, "plan": [[str(a) for a in st.argv] for st in steps]}
        from . import cards
        from .engine import log
        log(c, f"{check_id}: confirmation card for rung '{s.id}' (the care engine asked for consent)\n" + cards.render(cards.build(ch, r, s, steps, ladder(ch, r))))
        state, recs, note = run_steps(c, check_id, steps, opts, None, None)
        return state == "ok", {"error": note, "exit": 0 if state == "ok" else ((recs[-1]["rc"] if recs else 1) or 1)}
    except Exception as e:     # the engine records any failure as a failed rung
        return False, {"error": f"{type(e).__name__}: {e}", "exit": 1}


def care_checks(ids, ctx=None):
    """the results of these checks as dicts of the health JSON (schema 1 rows), for the engine's `checks` list"""
    from .engine import load_checks, run, select
    c = _care_ctx(ctx or {})
    have = {k.id for k in load_checks()}
    rep = run(c, select([i for i in ids if i in have]))
    rows = rep.to_json()["checks"]
    for row in rows:     # spec 7.2 names: result (= status) and reasoning (= the reason, with the cause for an issue)
        row["result"] = row["status"]
        row["reasoning"] = row["reason"] + (f" (cause: {row['cause']})" if row.get("cause") else "")
    return rows
