# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Boot, storage space, memory, services, graphics and network."""
import glob
import os
import re
import time

from .core import ERROR, Result, Step, check, installed_system, issue, na, needs, ok


def uefi(ctx):
    return ctx.exists("/sys/firmware/efi")


def root_fstype(ctx):
    for m in ctx.mounts():
        if m["target"] == "/":
            return m["fstype"]
    return ""


def systemd_up(ctx):
    """installed system with systemd running"""
    return installed_system(ctx) or (None if ctx.exists("/run/systemd/system") else "systemd is not the running init system")


# ---------------------------------------------------------------- boot
def _kernels(ctx):
    return sorted(p.name for p in ctx.p("/usr/lib/modules").glob("*") if (p / "pkgbase").is_file()) if ctx.p("/usr/lib/modules").is_dir() else []


def _owned_kernels(ctx):
    """{pkgbase: version}: the module directory the kernel package owns (pacman -Qo), never "the newest" or "the last one listed".
    A leftover directory of a removed or downgraded kernel is no kernel. A kernel no package owns keeps its newest version."""
    key = lambda v: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", v)]
    owned, newest = {}, {}
    for ver in sorted(_kernels(ctx), key=key, reverse=True):
        base = ctx.read(f"/usr/lib/modules/{ver}/pkgbase").strip()
        newest.setdefault(base, ver)
        if base not in owned and ctx.run(["pacman", "-Qqo", ctx.p(f"/usr/lib/modules/{ver}/vmlinuz")], 8).rc == 0:
            owned[base] = ver
    return {base: owned.get(base, ver) for base, ver in newest.items()}


def _initramfs_version(ctx, path):
    m = re.search(r"Kernel: (\S+)", ctx.run(["lsinitcpio", "-a", str(ctx.p(path))], 15).out)
    return m.group(1) if m and m.group(1) != "unknown" else ""


def _boot_version(ctx, path):
    """the version string inside a kernel image ('file' reads it from the bzImage header), or '' when it cannot be told"""
    m = re.search(r"version (\S+)", ctx.run(["file", "-bL", str(ctx.p(path))], 8).out)
    return m.group(1) if m else ""


def _kernel_fix(ctx, r):
    steps = []
    if r.data.get("pkgs"):   # a kernel image that is not the installed one: put the package's own back, then the initramfs
        steps.append(Step(["pacman", "-S", "--noconfirm"] + r.data["pkgs"], "reinstall the kernel package(s): this puts the kernel image into /boot again", risky=True))
    return steps + [Step(["mkinitcpio", "-P"], "regenerate all initramfs images")]


@check("initramfs", "Kernel images and initramfs", "boot",
       "for every installed kernel (a /usr/lib/modules/<version>/pkgbase), that /boot has its vmlinuz and initramfs, and that the vmlinuz is the installed version",
       "a kernel without an initramfs, or none at all, or an old image next to new modules, does not boot", 5, installed_system, _kernel_fix)
def initramfs(ctx):
    bases = _owned_kernels(ctx)
    if not bases:
        return na("no kernel with a pkgbase file under /usr/lib/modules (kernel not packaged by pacman)")
    missing, stale = [], []
    for base, ver in bases.items():
        for f in (f"/boot/vmlinuz-{base}", f"/boot/initramfs-{base}.img"):
            if not ctx.p(f).is_file() or ctx.p(f).stat().st_size == 0:
                missing.append(f)
        img = _boot_version(ctx, f"/boot/vmlinuz-{base}") if f"/boot/vmlinuz-{base}" not in missing else ""
        if img and img != ver:
            stale.append(f"/boot/vmlinuz-{base} is {img}, the installed modules are {ver}")
        ird = _initramfs_version(ctx, f"/boot/initramfs-{base}.img") if f"/boot/initramfs-{base}.img" not in missing else ""
        if ird and ird != ver:
            stale.append(f"/boot/initramfs-{base}.img was built for {ird}, the installed kernel is {ver}: the disks would not be found at boot")
    if missing or stale:
        pkgs = sorted({b for b, v in bases.items() if any(b in x for x in missing + stale) and ctx.pkg_version(b)})
        return issue("critical" if missing else "high", f"{len(missing) + len(stale)} boot file problem(s): kernel image or initramfs missing, or not the installed version",
                     "an interrupted kernel update, or /boot not mounted", "mount /boot, then reinstall the kernel package and run mkinitcpio -P",
                     *missing, *stale, auto=True, pkgs=pkgs)
    return ok(f"vmlinuz and initramfs exist for all {len(bases)} installed kernel(s): {', '.join(sorted(bases))}")


@check("running-kernel", "Running kernel matches installed modules", "boot",
       "that /usr/lib/modules has the modules of the kernel that is running",
       "after a kernel update without reboot, new hardware, USB storage and VMs may fail to load modules", 3, installed_system)
def running_kernel(ctx):
    rel = ctx.read("/proc/sys/kernel/osrelease").strip()
    if not rel:
        return na("the running kernel version cannot be read (/proc/sys/kernel/osrelease)")
    if ctx.p(f"/usr/lib/modules/{rel}").is_dir():
        return ok(f"the running kernel {rel} has its module directory")
    return issue("low", f"the running kernel {rel} has no module directory", "the kernel package was updated since boot", "restart the computer", f"missing /usr/lib/modules/{rel}")


def _boot_applies(ctx):
    """installed system with a GRUB or systemd-boot configuration"""
    return installed_system(ctx) or (None if ctx.exists("/boot/grub/grub.cfg") or ctx.p("/boot/loader/entries").is_dir() or ctx.p("/efi/loader/entries").is_dir()
                                    else "no GRUB or systemd-boot configuration found")


@check("bootloader-entries", "Boot menu entries", "boot",
       "that every kernel and initramfs named in grub.cfg or in the systemd-boot entries exists",
       "a menu entry pointing at a file that is gone ends in 'file not found' at boot", 5, _boot_applies,
       lambda c, r: [Step(["grub-mkconfig", "-o", "/boot/grub/grub.cfg"], "regenerate the GRUB menu")])
def bootloader(ctx):
    for f in ("/boot/grub/grub.cfg",):
        if ctx.exists(f) and not os.access(ctx.p(f), os.R_OK):
            return Result(ERROR, f"{f} exists but cannot be read (run as root)")
    refs = []
    cfg = ctx.read("/boot/grub/grub.cfg")
    refs += [m.split()[0] for m in re.findall(r"^\s*(?:linux|linuxefi|initrd|initrdefi)\s+(\S+)", cfg, re.M)]
    for d in ("/boot/loader/entries", "/efi/loader/entries"):
        for f in ctx.p(d).glob("*.conf") if ctx.p(d).is_dir() else []:
            refs += re.findall(r"^\s*(?:linux|initrd)\s+(\S+)", f.read_text(errors="replace"), re.M)
    refs = sorted({r for r in refs if r.startswith("/")})
    # grub paths are relative to the boot partition: /boot is the same place when /boot is not a separate partition
    # on Btrfs GRUB names the files from the top of the filesystem: /@/boot/vmlinuz-linux is /boot/vmlinuz-linux of the root subvolume
    gone = [r for r in refs if not any(ctx.p(c).exists() for c in (r, "/boot" + r, re.sub(r"^/@[^/]*", "", r)))]
    if not refs:
        return issue("high", "the boot configuration names no kernel", "an empty or generic config", "regenerate it (grub-mkconfig -o /boot/grub/grub.cfg)")
    if gone:
        return issue("high", f"{len(gone)} of {len(refs)} referenced boot files do not exist", "kernel or initramfs removed after the menu was made",
                     "regenerate the menu: grub-mkconfig -o /boot/grub/grub.cfg", *gone[:8], auto=ctx.have("grub-mkconfig"))
    return ok(f"all {len(refs)} kernel/initramfs files named in the boot menu exist")


def _gb_applies(ctx):
    """installed system on Btrfs with grub-btrfs"""
    if why := installed_system(ctx):
        return why
    if root_fstype(ctx) != "btrfs":
        return f"the root filesystem is {root_fstype(ctx) or 'unknown'}, not Btrfs"
    return None if ctx.exists("/usr/bin/grub-btrfsd") or ctx.pkg_version("grub-btrfs") else "grub-btrfs is not installed"


@check("grub-btrfs", "Snapshots in the boot menu", "boot",
       "that grub-btrfs has generated its snapshot menu and its watcher is enabled",
       "this is what lets you boot an older snapshot when an update breaks the system", 5, _gb_applies,
       lambda c, r: [Step(["systemctl", "enable", "--now", "grub-btrfsd.service"], "watch for new snapshots"),
                     Step(["/etc/grub.d/41_snapshots-btrfs"], "generate the snapshot menu")])
def grub_btrfs(ctx):
    menu = ctx.p("/boot/grub/grub-btrfs.cfg").is_file()
    en = ctx.run(["systemctl", "is-enabled", "grub-btrfsd.service"], 5).out.strip() in ("enabled", "static") or \
        ctx.run(["systemctl", "is-enabled", "grub-btrfs.path"], 5).out.strip() == "enabled"
    if not menu or not en:
        return issue("low", "grub-btrfs is installed but incomplete", "never configured or its menu was deleted",
                     "enable grub-btrfsd.service and regenerate the menu", f"snapshot menu file present: {menu}", f"watcher enabled: {en}", auto=True)
    return ok("grub-btrfs menu file exists and its watcher service is enabled")


def _bootguard_applies(ctx):
    """installed system with sunshine-bootguard"""
    return installed_system(ctx) or (None if ctx.have("sunshine-bootguard") else "sunshine-bootguard is not installed")


@check("bootguard", "Boot guard", "boot",
       "the state reported by sunshine-bootguard status",
       "the guard undoes an update that does not boot; it works on UEFI + Btrfs only, so 'off' there is a notice, not a fault", 8, _bootguard_applies)
def bootguard(ctx):
    r = ctx.run(["sunshine-bootguard", "status"], 8)
    if r.rc != 0:
        return issue("low", f"sunshine-bootguard status failed (exit {r.rc})", "its state or GRUB environment is unreadable", "run sunshine-bootguard status by hand", r.err.strip()[:200])
    why = re.search(r"^This system: (.+)$", r.out, re.M)
    if why:
        return ok(f"the guard is off here and cannot be on: {why.group(1)}", r.out.strip().splitlines()[0] if r.out.strip() else "")
    return ok("sunshine-bootguard status works", *r.out.strip().splitlines()[:3])


def _esp_applies(ctx):
    """installed UEFI system"""
    return installed_system(ctx) or (None if uefi(ctx) else "the system booted in BIOS mode: there is no EFI system partition")


@check("esp", "EFI system partition", "boot",
       "that the EFI system partition is mounted (/boot/efi, /efi or /boot), is FAT, and is writable",
       "kernel and bootloader updates write there; a read-only or missing ESP makes them fail silently", 3, _esp_applies)
def esp(ctx):
    for m in ctx.mounts():
        if m["target"] in ("/boot/efi", "/efi", "/boot") and m["fstype"] in ("vfat", "fat", "msdos"):
            if "ro" in m["options"]:
                return issue("high", f"{m['target']} is mounted read-only", "the kernel remounted it after an error",
                             "check it with fsck.vfat from the rescue system", f"{m['source']} {m['options']}")
            return ok(f"{m['target']} is {m['fstype']} on {m['source']} and writable")
    return issue("high", "no FAT partition is mounted at /boot/efi, /efi or /boot", "the ESP is not in fstab or not mounted",
                 "mount it and add it to /etc/fstab")


@check("secure-boot", "Secure Boot state", "boot",
       "the SecureBoot EFI variable",
       "an enabled Secure Boot refuses an unsigned kernel or bootloader; knowing the state explains boot refusals", 3, _esp_applies)
def secure_boot(ctx):
    for f in glob.glob(str(ctx.p("/sys/firmware/efi/efivars/SecureBoot-*"))):
        try:
            v = open(f, "rb").read()[-1]
        except OSError as e:
            return issue("low", f"cannot read the SecureBoot variable: {e}", "efivarfs not readable", "run as root")
        return ok("Secure Boot is " + ("enabled" if v == 1 else "disabled"), f"{os.path.basename(f)} last byte = {v}")
    return na("the firmware has no SecureBoot variable (Secure Boot not supported by this firmware)")


def _ucode_applies(ctx):
    """installed physical machine"""
    return installed_system(ctx) or ("a virtual machine: the host updates the CPU microcode" if ctx.virtual() else None)


@check("microcode", "CPU microcode", "boot",
       "that the microcode package for this CPU vendor (intel-ucode or amd-ucode) is installed",
       "microcode updates fix CPU security and stability errors; they load from the initramfs or bootloader", 5, _ucode_applies,
       lambda c, r: [Step(["pacman", "-S", "--noconfirm", "--needed", r.data.get("pkg", "")], "install the microcode package")])
def microcode(ctx):
    v = re.search(r"^vendor_id\s*:\s*(\S+)", ctx.read("/proc/cpuinfo"), re.M)
    pkg = {"GenuineIntel": "intel-ucode", "AuthenticAMD": "amd-ucode"}.get(v.group(1) if v else "")
    if not pkg:
        return na(f"CPU vendor '{v.group(1) if v else 'unknown'}' has no microcode package")
    if not ctx.pkg_version(pkg):
        return issue("low", f"{pkg} is not installed", "left out at installation", f"pacman -S {pkg}", auto=True, pkg=pkg)
    return ok(f"{pkg} {ctx.pkg_version(pkg)} installed for a {v.group(1)} CPU")


@check("fstab", "fstab entries", "boot",
       "that every UUID/LABEL in /etc/fstab resolves to a device, unless the entry is noauto or nofail",
       "a missing device in fstab drops the boot into emergency mode", 5,
       lambda c: installed_system(c) or (None if c.read("/etc/fstab").strip() else "/etc/fstab is missing or empty"))
def fstab(ctx):
    bad, specs = [], []
    for line in ctx.read("/etc/fstab").splitlines():
        f = line.split()
        if len(f) < 4 or f[0].startswith("#"):
            continue
        m = re.match(r"(UUID|LABEL|PARTUUID|PARTLABEL)=(.+)", f[0])
        if m and not (set(f[3].split(",")) & {"noauto", "nofail"}):
            d = {"UUID": "by-uuid", "LABEL": "by-label", "PARTUUID": "by-partuuid", "PARTLABEL": "by-partlabel"}[m.group(1)]
            if not ctx.p(f"/dev/disk/{d}/{m.group(2).strip(chr(34))}").exists():
                bad.append(f"{f[0]} (mount point {f[1]})")
                specs.append(f[0])
    if bad:
        return issue("high", f"{len(bad)} fstab device(s) not found", "a disk was replaced, reformatted or is unplugged",
                     "correct the UUID (blkid) or add nofail", *bad, specs=specs)
    return ok("every UUID/LABEL entry in /etc/fstab resolves to a present device")


# ---------------------------------------------------------------- storage space
def _df(ctx, inodes=False):
    r = ctx.run(["df", "-P", "-T"] + (["-i"] if inodes else ["-B1"]), 8)
    rows = []
    for l in r.out.splitlines()[1:]:
        f = l.split()
        # The source column may contain spaces (for example "<missing disk>").
        # The type, three numbers, percentage and mount point are the last six fields.
        if len(f) >= 7:
            fs, size, used, _avail, pcent, target = f[-6:]
            if fs not in ("tmpfs", "devtmpfs", "squashfs", "overlay", "efivarfs", "ramfs") and " ".join(f[:-6]) != "none":
                rows.append((target, fs, int(size) if size.isdigit() else 0, int(used) if used.isdigit() else 0, pcent.rstrip("%")))
    return rows


@check("disk-space", "Free disk space", "storage",
       "used space of every mounted real filesystem (df)",
       "a full root filesystem breaks updates, logins and databases; Btrfs needs room for metadata too", 8, installed_system)
def disk_space(ctx):
    rows = [r for r in _df(ctx) if r[1] != "iso9660"]
    if not rows:
        return na("df lists no real filesystem")
    full = [f"{t} ({fs}): {p}% used, {r_avail(sz, used) / 2**30:.1f} GiB free" for t, fs, sz, used, p in rows
            if p.isdigit() and int(p) >= 90]
    crit = [t for t, fs, sz, used, p in rows if p.isdigit() and int(p) >= 97]
    if full:
        return issue("critical" if crit else "medium", f"{len(full)} filesystem(s) are 90% or more full", "data, caches or snapshots filled it",
                     "free space: sunshine-cleanup, paccache -rk2, delete old restore points", *full)
    return ok(f"all {len(rows)} filesystems are below 90% used", *[f"{t}: {p}%" for t, _fs, _s, _u, p in rows])


def r_avail(size, used):
    return max(size - used, 0)


@check("inodes", "Free inodes", "storage",
       "inode usage of every mounted real filesystem (df -i)",
       "running out of inodes stops file creation even when there are free gigabytes", 8, installed_system)
def inodes(ctx):
    rows = [r for r in _df(ctx, True) if r[1] not in ("btrfs", "vfat", "iso9660", "fuse")]
    if not rows:
        return na("no filesystem with a fixed inode table (Btrfs and FAT have none)")
    full = [f"{t}: {p}% of inodes used" for t, _fs, _s, _u, p in rows if p.isdigit() and int(p) >= 90]
    if full:
        return issue("medium", "an inode table is almost full", "very many small files", "delete the directory with the most small files (cache, mail, build trees)", *full)
    return ok(f"inode usage is below 90% on all {len(rows)} filesystem(s)")


@check("readonly-root", "Root filesystem writable", "storage",
       "the mount options of /",
       "a root that turned read-only after an error blocks all updates and logins", 3, installed_system)
def readonly_root(ctx):
    for m in ctx.mounts():
        if m["target"] == "/":
            if "ro" in m["options"]:
                return issue("critical", "/ is mounted read-only", "the kernel remounted it after a filesystem error, or it is an immutable sun in its locked state",
                             "check dmesg for the error; on immutable suns use the unlock tool; otherwise run fsck from rescue", f"{m['source']} {','.join(m['options'])}")
            return ok(f"/ is mounted read-write ({m['fstype']} on {m['source']})")
    return na("/ is not in /proc/self/mounts (not a real mount, e.g. a chroot)")


def _snap_applies(ctx):
    """installed system on Btrfs with snapper"""
    if why := installed_system(ctx):
        return why
    if root_fstype(ctx) != "btrfs":
        return f"the root filesystem is {root_fstype(ctx) or 'unknown'}, not Btrfs"
    return None if ctx.have("snapper") and ctx.exists("/etc/snapper/configs/root") else "snapper has no 'root' configuration"


@check("restore-points", "Restore points", "storage",
       "that the snapper 'root' configuration lists at least one snapshot",
       "restore points are the way back from a bad update", 10, _snap_applies,
       lambda c, r: [Step(["sunshine-snapshot", "create", "sunshine-health: first restore point"], "make a restore point now")])
def restore_points(ctx):
    r = ctx.run(["snapper", "-c", "root", "list", "--columns", "number"], 10)
    if r.rc != 0:
        return Result(ERROR, f"snapper list failed (exit {r.rc}): {r.err.strip()[:150]} (needs root, or the snapper configuration is broken)")
    n = len([l for l in r.out.splitlines()[2:] if l.strip() and l.strip() != "0"])
    if n == 0:
        return issue("low", "no restore point exists", "snapshots were never taken or all were removed", "sunshine-snapshot create", auto=ctx.have("sunshine-snapshot"))
    return ok(f"{n} restore point(s) exist in the snapper 'root' configuration")


# ---------------------------------------------------------------- memory
def _meminfo(ctx):
    return {k: int(v) for k, v in re.findall(r"^(\w+):\s+(\d+)", ctx.read("/proc/meminfo"), re.M)}


@check("memory", "Available memory", "memory",
       "MemAvailable against MemTotal in /proc/meminfo",
       "very little available memory means the system is swapping or about to kill programs", 3,
       lambda c: None if c.exists("/proc/meminfo") else "/proc/meminfo is not readable")
def memory(ctx):
    m = _meminfo(ctx)
    if not m.get("MemTotal"):
        return na("MemTotal is not reported")
    pct = 100 * m.get("MemAvailable", 0) / m["MemTotal"]
    ev = f"MemAvailable {m.get('MemAvailable', 0) // 1024} MiB of {m['MemTotal'] // 1024} MiB = {pct:.0f}%"
    if pct < 8:
        return issue("medium", f"only {pct:.0f}% of memory is available", "a program uses most of the memory", "close programs or add swap/zram", ev)
    return ok(f"{pct:.0f}% of memory is available", ev)


@check("swap", "Swap and zram", "memory",
       "that some swap space exists (zram or a swap file) and zram is configured when the generator config is present",
       "without swap, a memory spike kills programs instead of slowing them", 3, lambda c: None if c.exists("/proc/meminfo") else "/proc/meminfo is not readable")
def swap(ctx):
    m = _meminfo(ctx)
    total = m.get("SwapTotal", 0)
    zconf = ctx.exists("/etc/systemd/zram-generator.conf") or ctx.p("/etc/systemd/zram-generator.conf.d").is_dir()
    if zconf and not ctx.exists("/sys/block/zram0"):
        return issue("low", "zram is configured but /dev/zram0 does not exist", "the generator did not run or the module is missing",
                     "systemctl restart systemd-zram-setup@zram0.service", "zram-generator.conf present")
    if total == 0 and m.get("MemTotal", 0) < 8 * 1024 * 1024:
        return issue("low", f"no swap on a machine with {m.get('MemTotal', 0) // 1024} MiB RAM", "none was set up", "sunshine-swap or install zram-generator",
                     f"SwapTotal {total} kB")
    return ok(f"SwapTotal is {total // 1024} MiB" + ("; zram configured" if zconf else ""))


def _hib_applies(ctx):
    """installed system whose kernel command line has resume="""
    return installed_system(ctx) or (None if "resume=" in ctx.read("/proc/cmdline") else "hibernation is not configured (no resume= on the kernel command line)")


@check("hibernation", "Hibernation consistency", "memory",
       "that resume= (and resume_offset= for swap files) matches a real swap and that the swap is at least as big as RAM",
       "a wrong resume device makes hibernation lose the session; too small a swap makes it fail", 4, _hib_applies)
def hibernation(ctx):
    cmd = ctx.read("/proc/cmdline")
    res = re.search(r"\bresume=(\S+)", cmd).group(1)
    off = re.search(r"\bresume_offset=(\d+)", cmd)
    swaps = [l.split() for l in ctx.read("/proc/swaps").splitlines()[1:] if l.split()]
    disk = [s for s in swaps if not s[0].startswith("/dev/zram")]
    ram = _meminfo(ctx).get("MemTotal", 0)
    if not disk:
        return issue("high", "resume= is set but no disk swap is active", "the swap file/partition is not enabled", "enable it (swapon) or remove resume= from the kernel line", f"resume={res}")
    size = sum(int(s[2]) for s in disk)
    if size < ram:
        return issue("medium", f"disk swap ({size // 1024} MiB) is smaller than RAM ({ram // 1024} MiB)", "swap was sized for plain swapping", "enlarge it with sunshine-swap", f"resume={res}")
    if any(s[1] == "file" for s in disk) and not off:
        return issue("high", "swap is a file but resume_offset= is missing", "the offset was not computed", "set resume_offset (btrfs inspect-internal map-swapfile -r <file>)", f"resume={res}")
    return ok(f"resume={res}{' offset ' + off.group(1) if off else ''} matches active disk swap of {size // 1024} MiB (RAM {ram // 1024} MiB)")


# ---------------------------------------------------------------- system
@check("failed-units", "Failed services", "system",
       "systemctl --failed",
       "a failed unit is a service or mount that did not start; some are harmless, others are the first sign of a real fault", 8, systemd_up)
def failed_units(ctx):
    r = ctx.run(["systemctl", "--failed", "--no-legend", "--plain"], 8)
    if r.rc not in (0, 1):
        return issue("low", f"systemctl --failed exited {r.rc}", "systemd not answering", "run systemctl --failed by hand", r.err.strip()[:200])
    units = [l.split()[0] for l in r.out.splitlines() if l.strip()]
    if units:
        return issue("medium", f"{len(units)} unit(s) failed", "see journalctl -u <unit>", "systemctl status <unit>; restart it or disable it", *units[:10], units=units)
    return ok("no failed units")


@check("journal-errors", "Errors in the journal", "system",
       "priority 'error' and worse messages since boot (journalctl -p 3 -b)",
       "repeated errors show hardware, driver or service trouble even when nothing visibly fails", 10,
       lambda c: systemd_up(c) or (None if c.have("journalctl") else "journalctl is not installed"))
def journal_errors(ctx):
    r = ctx.run(["journalctl", "-p", "3", "-b", "--no-pager", "-q", "-o", "cat", "-n", "500"], 10)
    lines = [l for l in r.out.splitlines() if l.strip()]
    if len(lines) >= 50:
        top = {}
        for l in lines:
            k = re.sub(r"[0-9a-f]{6,}|\d+", "#", l)[:90]
            top[k] = top.get(k, 0) + 1
        return issue("low", f"{len(lines)}+ error messages since boot", "one or more services or drivers keep failing", "read the most frequent ones below, then journalctl -p 3 -b",
                     *[f"{n}x {k}" for k, n in sorted(top.items(), key=lambda x: -x[1])[:5]])
    return ok(f"{len(lines)} error message(s) since boot (reporting threshold: 50)")


@check("journal-size", "Journal size", "system", "the disk space used by /var/log/journal",
       "an unbounded journal can fill the disk", 8, lambda c: installed_system(c) or (None if c.p("/var/log/journal").is_dir() else "the journal is not persistent (no /var/log/journal)"),
       lambda c, r: [Step(["journalctl", "--vacuum-size=500M"], "keep the newest 500 MiB of the journal")])
def journal_size(ctx):
    total = sum(os.path.getsize(os.path.join(dp, f)) for dp, _d, fs in os.walk(ctx.p("/var/log/journal")) for f in fs if os.path.exists(os.path.join(dp, f)))
    gib = total / 2**30
    if gib > 4:
        return issue("low", f"the journal uses {gib:.1f} GiB (limit 4 GiB)", "no SystemMaxUse limit", "journalctl --vacuum-size=500M and set SystemMaxUse in journald.conf", auto=True)
    return ok(f"the journal uses {gib:.2f} GiB (limit 4 GiB)")


@check("time-sync", "Clock synchronisation", "system",
       "timedatectl: whether the clock is synchronised over the network",
       "a wrong clock breaks TLS, signature checks of packages and log order", 6, lambda c: systemd_up(c) or (None if c.have("timedatectl") else "timedatectl is not installed"),
       lambda c, r: [Step(["timedatectl", "set-ntp", "true"], "turn network time on")])
def time_sync(ctx):
    r = ctx.run(["timedatectl", "show", "-p", "NTP", "-p", "NTPSynchronized"], 6)
    v = dict(l.split("=", 1) for l in r.out.splitlines() if "=" in l)
    if v.get("NTPSynchronized") == "yes":
        return ok("the clock is synchronised", r.out.strip().replace("\n", ", "))
    if v.get("NTP") != "yes":
        return issue("medium", "network time is switched off", "NTP was disabled", "timedatectl set-ntp true", r.out.strip().replace("\n", ", "), auto=True)
    return issue("low", "network time is on but not synchronised yet", "no network, or the time server is unreachable", "check the network; wait a minute", r.out.strip().replace("\n", ", "))


def _dm_applies(ctx):
    """installed system with a graphical default target"""
    if why := installed_system(ctx):
        return why
    target = os.path.realpath(ctx.p("/etc/systemd/system/default.target")) if ctx.p("/etc/systemd/system/default.target").exists() else ""
    return None if "graphical" in target or ctx.p("/etc/systemd/system/display-manager.service").is_symlink() else "no graphical default target and no display manager enabled (a text-only system)"


@check("display-manager", "Display manager", "system",
       "that display-manager.service points at an installed unit",
       "a dangling display-manager link leaves you at a text console after boot", 3, _dm_applies)
def display_manager(ctx):
    link = ctx.p("/etc/systemd/system/display-manager.service")
    if not link.is_symlink():
        return issue("medium", "graphical target but no display manager is enabled", "none installed or enabled", "systemctl enable sddm (or gdm, lightdm)")
    tgt = os.readlink(link)
    real = link.parent / tgt if not tgt.startswith("/") else ctx.p(tgt)
    if not real.exists():
        return issue("high", f"display-manager.service points to {tgt}, which does not exist", "the display manager package was removed", "install it again or enable another one", f"{link} -> {tgt}")
    return ok(f"display-manager.service -> {os.path.basename(tgt)} exists")


@check("sessions", "Desktop session files", "system",
       "that at least one session in /usr/share/{wayland-,x}sessions has an Exec program that exists",
       "the login screen can only start sessions that are installed", 4,
       lambda c: _dm_applies(c))
def sessions(ctx):
    good, bad = [], []
    for d in ("/usr/share/wayland-sessions", "/usr/share/xsessions"):
        for f in sorted(ctx.p(d).glob("*.desktop")) if ctx.p(d).is_dir() else []:
            m = re.search(r"^Exec=(\S+)", f.read_text(errors="replace"), re.M)
            exe = m.group(1) if m else ""
            found = exe and (ctx.p(exe).exists() if exe.startswith("/") else ctx.have(exe) or ctx.have(os.path.basename(exe)))
            (good if found else bad).append(f.name)
    if not good:
        return issue("high", "no usable desktop session", "all session files point at missing programs" if bad else "no session file exists", "install a desktop or window manager", *bad[:6])
    if bad:
        return issue("low", f"{len(bad)} session file(s) point at a missing program", "a desktop was removed without its session file", "remove the stale .desktop files", *bad[:6])
    return ok(f"{len(good)} session(s) usable: {', '.join(good[:5])}")


@check("user-files", "User session files", "system",
       "for each human user (UID 1000-59999): the home exists, is theirs, and ~/.Xauthority and ~/.ICEauthority are not owned by root",
       "root-owned session files are the classic reason a user cannot log in to a graphical session", 4, installed_system)
def user_files(ctx):
    bad = []
    n = 0
    for line in ctx.read("/etc/passwd").splitlines():
        f = line.split(":")
        if len(f) < 6 or not f[2].isdigit() or not (1000 <= int(f[2]) < 60000):
            continue
        n += 1
        h = ctx.p(f[5])
        if not h.is_dir():
            bad.append(f"{f[0]}: home {f[5]} does not exist")
            continue
        for name in ("", ".Xauthority", ".ICEauthority"):
            p = h / name
            if p.exists() and p.stat().st_uid != int(f[2]) and (name or ctx.fake is False):
                bad.append(f"{f[0]}: {p.name or f[5]} is owned by uid {p.stat().st_uid}")
    if n == 0:
        return na("no human user account (UID 1000-59999) exists")
    if bad:
        return issue("medium", f"{len(bad)} problem(s) in user files", "a tool was run with sudo in the user's home", "chown the files back (chown USER: FILE)", *bad)
    return ok(f"{n} user account(s): homes exist and session files have the right owner")


@check("locale-host", "Locale and hostname", "system",
       "that the hostname is set and listed in /etc/hosts, and that LANG's locale is generated",
       "a missing locale breaks terminals and sudo warnings; a missing hostname entry slows sudo", 4, installed_system)
def locale_host(ctx):
    host = ctx.read("/etc/hostname").strip()
    probs = []
    if not host:
        probs.append("/etc/hostname is empty")
    elif host not in ctx.read("/etc/hosts"):
        probs.append(f"{host} is not in /etc/hosts")
    lang = re.search(r"^LANG=(\S+)", ctx.read("/etc/locale.conf"), re.M)
    if lang and ctx.have("locale"):
        gen = {re.sub(r"utf-?8", "utf8", l.strip().lower()) for l in ctx.run(["locale", "-a"], 5).out.splitlines()}
        want = re.sub(r"utf-?8", "utf8", lang.group(1).lower())
        if want not in gen and lang.group(1) not in ("C", "POSIX"):
            probs.append(f"locale {lang.group(1)} is not generated")
    if probs:
        return issue("low", "; ".join(probs), "installation steps skipped", "edit the file / run locale-gen", *probs)
    return ok(f"hostname '{host}' is in /etc/hosts" + (f"; locale {lang.group(1)} is generated" if lang else "; no LANG set"))


@check("coredumps", "Recent crashes", "system",
       "coredumpctl: crashes of programs in the last 7 days",
       "repeated crashes of the same program point to a broken package or hardware", 8, needs("coredumpctl", base=systemd_up))
def coredumps(ctx):
    r = ctx.run(["coredumpctl", "list", "--since=-7d", "--no-legend", "--no-pager"], 8)
    lines = [l for l in r.out.splitlines() if l.strip()]
    if len(lines) >= 5:
        return issue("low", f"{len(lines)} crashes in 7 days", "a program or library is broken", "coredumpctl list; update or reinstall the program", *lines[-3:])
    return ok(f"{len(lines)} crash(es) in the last 7 days (reporting threshold: 5)")


# ---------------------------------------------------------------- graphics
def _gpus(ctx):
    def load():
        gpus = []
        for l in re.split(r"\n(?=\S)", ctx.run(["lspci", "-nnk"], 8).out or ""):   # a device block starts at each non-indented line
            if l.strip() and re.search(r"\[03(00|02|80)\]", l):
                head = l.strip().splitlines()[0]
                drv = re.search(r"Kernel driver in use:\s*(\S+)", l)
                gpus.append({"line": head, "driver": drv.group(1) if drv else "",
                             "vendor": "nvidia" if re.search(r"nvidia", head, re.I) else "amd" if re.search(r"AMD|ATI|Advanced Micro", head) else "intel" if re.search(r"Intel", head) else "other"})
        return gpus
    return ctx.fact("gpus", load)


def _gpu_applies(ctx):
    """installed system with lspci and a PCI GPU"""
    return needs("lspci")(ctx) or (None if _gpus(ctx) else "no PCI display controller detected (lspci lists none)")


@check("gpu-driver", "Graphics driver in use", "graphics",
       "that every GPU found by lspci has a kernel driver bound",
       "a GPU without a driver runs on a slow software renderer and may not show the desktop", 10, _gpu_applies)
def gpu_driver(ctx):
    g = _gpus(ctx)
    missing = [x["line"] for x in g if not x["driver"]]
    if missing:
        return issue("medium", f"{len(missing)} GPU(s) without a kernel driver", "driver not installed or blacklisted", "install the driver (sunshine-drivers) and reboot", *missing)
    return ok(f"{len(g)} GPU(s), all bound to a driver", *[f"{x['line'][:70]} -> {x['driver']}" for x in g])


def _nv_applies(ctx):
    """installed system with an NVIDIA GPU"""
    return _gpu_applies(ctx) or (None if any(x["vendor"] == "nvidia" for x in _gpus(ctx)) else "no NVIDIA GPU detected")


@check("nvidia", "NVIDIA driver", "graphics",
       "that the NVIDIA driver package is installed, nvidia-smi answers, and DRM modesetting is on (needed for Wayland)",
       "a mismatched NVIDIA module and library is the most common cause of a black screen after an update", 10, _nv_applies)
def nvidia(ctx):
    drv = next((p for p in ("nvidia-open", "nvidia-open-dkms", "nvidia", "nvidia-dkms", "nvidia-580xx-dkms", "nvidia-lts") if ctx.pkg_version(p)), "")
    used = next(x["driver"] for x in _gpus(ctx) if x["vendor"] == "nvidia")
    probs = []
    if not drv:
        probs.append("no nvidia driver package is installed")
    if used == "nouveau":
        probs.append("the open nouveau driver is in use instead of the NVIDIA one")
    if ctx.have("nvidia-smi") and ctx.run(["nvidia-smi", "-L"], 8).rc != 0:
        probs.append("nvidia-smi cannot talk to the driver (module and library versions differ, reboot needed)")
    mod = ctx.read("/sys/module/nvidia_drm/parameters/modeset").strip()
    if mod == "N":
        probs.append("nvidia_drm.modeset is off (Wayland needs it: nvidia_drm.modeset=1)")
    if probs:
        return issue("medium", "; ".join(probs), "driver and kernel out of step", "install the matching driver, reboot", *probs)
    return ok(f"driver package {drv} installed, module in use: {used}, modeset {mod or 'n/a'}")


def _hybrid_applies(ctx):
    """installed system with two GPUs"""
    return _gpu_applies(ctx) or (None if len(_gpus(ctx)) > 1 else f"only one GPU detected ({len(_gpus(ctx))}): no hybrid graphics")


@check("hybrid-graphics", "Hybrid graphics", "graphics",
       "that a laptop with two GPUs has a switching tool (switcheroo-control, nvidia-prime or envycontrol)",
       "without one, the powerful GPU is either always on (battery) or never used", 5, _hybrid_applies)
def hybrid(ctx):
    tool = next((p for p in ("switcheroo-control", "nvidia-prime", "envycontrol", "optimus-manager") if ctx.pkg_version(p)), "")
    if not tool:
        return issue("low", "two GPUs but no switching tool installed", "hybrid graphics never set up", "pacman -S switcheroo-control", *[x["line"][:80] for x in _gpus(ctx)])
    return ok(f"two GPUs and {tool} is installed")


@check("dkms", "DKMS modules", "graphics",
       "dkms status: every module is installed for the installed kernels",
       "a DKMS module that failed to build means missing drivers (NVIDIA, VirtualBox, Wi-Fi) after a kernel update", 30, needs("dkms"),
       lambda c, r: [Step(["dkms", "autoinstall"], "build the missing modules")])
def dkms(ctx):
    r = ctx.run(["dkms", "status"], 30)
    lines = [l for l in r.out.splitlines() if l.strip()]
    bad = [l for l in lines if not re.search(r": installed", l) and not re.search(r"\binstalled\b", l)]
    if bad:
        return issue("medium", f"{len(bad)} of {len(lines)} DKMS entries are not installed", "the build failed against the new kernel", "dkms autoinstall; read /var/lib/dkms/*/build/make.log", *bad[:6], auto=True)
    return ok(f"all {len(lines)} DKMS entries are installed" if lines else "dkms has no modules registered")


# ---------------------------------------------------------------- network
@check("network", "Network route and DNS", "network",
       "a default route exists and archlinux.org resolves",
       "no route or DNS means no updates, and a wrong resolv.conf is a very common breakage", 8, installed_system)
def network(ctx):
    route = ctx.run(["ip", "route", "show", "default"], 4)
    if route.rc == 127:
        return na("the 'ip' tool is not installed")
    if not route.out.strip():
        return issue("medium", "no default route", "no connection is up", "connect (nmcli, iwctl) and check the cable/Wi-Fi", "ip route show default printed nothing")
    ns = re.findall(r"^nameserver\s+(\S+)", ctx.read("/etc/resolv.conf"), re.M)
    if not ns:
        return issue("medium", "/etc/resolv.conf has no nameserver", "overwritten, or systemd-resolved link missing", "systemctl enable --now systemd-resolved and link /etc/resolv.conf")
    d = ctx.run(["getent", "hosts", "archlinux.org"], 6)
    if d.rc != 0:
        return issue("medium", "archlinux.org does not resolve", "the nameserver does not answer", "try another DNS server", f"nameserver(s): {', '.join(ns)}", f"getent exit {d.rc}")
    return ok("a default route exists and archlinux.org resolves", route.out.strip().splitlines()[0], f"nameserver {ns[0]}")
