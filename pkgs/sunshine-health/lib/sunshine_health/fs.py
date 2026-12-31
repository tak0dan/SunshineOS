# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""FILESYSTEM category: corruption, fragmentation, drive health and the repairs for them.

Quick checks only read status (cheap). The checks marked deep need --deep (they read a lot, or start a background scrub).
Repairs are never silent: they are Steps that --fix shows, confirms and logs. Nothing here runs a repair on a mounted
filesystem except what the tool of that filesystem supports online (scrub, balance, defrag, e4defrag, tune2fs).
"""
import json
import math
import os
import re
import time

from .core import ERROR, SEVERITIES, Result, Step, check, installed_system, issue, na, ok

REAL = {"btrfs", "ext2", "ext3", "ext4", "xfs", "vfat"}
EXT = {"ext2", "ext3", "ext4"}
RESCUE_HOWTO = ("boot the Sunshine live medium, choose 'Repair an installed system' (sunshine-rescue); "
                "it leaves the installed system unmounted so the offline check can run")
SAMPLE_DIRS = ("/var/lib/libvirt/images", "/var/lib/containers", "/var/lib/mysql", "/var/lib/postgres", "/var/lib/mongodb",
               "/var/log/journal", "/var/lib/docker")
SAMPLE_HOME = (".mozilla", ".config/chromium", ".config/google-chrome", ".local/share/libvirt/images", ".local/share/Steam")
MIN_SAMPLE_BYTES = 16 * 2**20


def worst(severities):
    return min(severities, key=SEVERITIES.index)


def fs_applies(*types):
    def pred(ctx):
        if why := installed_system(ctx):
            return why
        if not [f for f in mounted(ctx) if f["fstype"] in types]:
            return f"no mounted {'/'.join(types)} filesystem on a real device"
        return None
    pred.__doc__ = f"installed system with a mounted {'/'.join(types)} filesystem"
    return pred


TEMP_TARGETS = ("/tmp", "/var/tmp", "/run")


def temporary(m):
    """a mount that is not part of the system: a loop device or a mount under /tmp, /var/tmp or /run (a test image, a scratch mount, a snapshot browse).
    It is neither the system's storage nor its to repair, so no check looks at it."""
    return m["source"].startswith("/dev/loop") or any(m["target"] == t or m["target"].startswith(t + "/") for t in TEMP_TARGETS)


def mounted(ctx):
    """One entry per device (a Btrfs device mounted several times as subvolumes counts once, with its shortest mount point)."""
    def load():
        seen = {}
        for m in ctx.mounts():
            if m["fstype"] in REAL and m["source"].startswith("/dev/") and not temporary(m):
                cur = seen.get(m["source"])
                if cur is None or len(m["target"]) < len(cur["target"]):
                    seen[m["source"]] = {"dev": m["source"], "target": m["target"], "fstype": m["fstype"], "ro": "ro" in m["options"]}
        return list(seen.values())
    return ctx.fact("realfs", load)


def blk(ctx):
    def load():
        rows = []
        r = ctx.run(["lsblk", "-P", "-b", "-o", "NAME,PATH,TYPE,PKNAME,FSTYPE,ROTA,DISC-GRAN,MOUNTPOINT,MODEL"], 8)
        for line in r.out.splitlines():
            d = dict(re.findall(r'(\S+?)="([^"]*)"', line))
            if d:
                rows.append(d)
        return rows
    return ctx.fact("lsblk", load)


def top_disk(ctx, dev):
    """the physical disk row under a device, following PKNAME upwards"""
    rows = {r.get("NAME"): r for r in blk(ctx)}
    byp = {r.get("PATH"): r for r in blk(ctx)}
    cur = byp.get(dev) or byp.get(os.path.realpath(dev)) or rows.get(os.path.basename(dev))
    for _ in range(8):
        if cur is None or not cur.get("PKNAME"):
            return cur
        cur = rows.get(cur["PKNAME"])
    return cur


def rotational(ctx, dev):
    d = top_disk(ctx, dev)
    return None if d is None or d.get("ROTA", "") == "" else d["ROTA"] == "1"


def human(n):
    n = float(n)
    for u in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or u == "TiB":
            return f"{n:.1f} {u}"
        n /= 1024


def read_dev(ctx, dev, off, n):
    with open(ctx.p(dev) if ctx.fake else dev, "rb") as f:
        f.seek(off)
        return f.read(n)


# ------------------------------------------------------------------ inventory
@check("fs-inventory", "Filesystems and layers under them", "filesystem",
       "every mounted real filesystem with its device, type, mount point and the layers below it (LUKS, LVM, partition, disk)",
       "all other filesystem checks work per filesystem; this shows what was found, so a missing one is visible", 10,
       fs_applies(*REAL))
def inventory(ctx):
    rows = {r.get("PATH"): r for r in blk(ctx)}
    names = {r.get("NAME"): r for r in blk(ctx)}
    lines = []
    for f in mounted(ctx):
        chain, cur = [], rows.get(f["dev"]) or rows.get(os.path.realpath(f["dev"]))
        for _ in range(8):
            if cur is None:
                break
            chain.append(f"{cur.get('NAME')} ({cur.get('TYPE')})")
            cur = names.get(cur.get("PKNAME"))
        rot = rotational(ctx, f["dev"])
        lines.append(f"{f['target']}: {f['fstype']} on {f['dev']}{' [read-only]' if f['ro'] else ''}"
                     + (" <- " + " <- ".join(chain[1:]) if len(chain) > 1 else "")
                     + ("" if rot is None else " (rotational disk)" if rot else " (SSD/NVMe)"))
    ro = [f["target"] for f in mounted(ctx) if f["ro"] and f["target"] not in ("/boot", "/boot/efi", "/efi")]
    if ro:
        return issue("high", f"{', '.join(ro)} mounted read-only", "the kernel remounts a filesystem read-only after an error", "check the kernel log (fs-kernel-log) and run the offline check from rescue", *lines)
    return ok(f"{len(lines)} filesystem(s) found", *lines)


# ------------------------------------------------------------------ btrfs
def _btrfs(ctx):
    return [f for f in mounted(ctx) if f["fstype"] == "btrfs"]


@check("fs-btrfs-devstats", "Btrfs device error counters", "filesystem",
       "btrfs device stats: write, read, flush, corruption and generation errors the kernel counted per device",
       "non-zero counters are the earliest sign of a failing disk or cable, before files visibly break", 15, fs_applies("btrfs"),
       lambda c, r: [Step(["btrfs", "scrub", "start", i["target"]], f"repairing scrub of {i['target']}: rewrites bad copies from good ones where a copy exists")
                     for i in r.data.get("items", [])])
def btrfs_devstats(ctx):
    bad, items, lines = [], [], []
    for f in _btrfs(ctx):
        r = ctx.run(["btrfs", "device", "stats", f["target"]], 10)
        if r.rc != 0:
            return Result(ERROR, f"btrfs device stats {f['target']} failed (exit {r.rc}): {r.err.strip()[:120]} (needs root)")
        nz = [l.strip() for l in r.out.splitlines() if re.search(r"\s[1-9]\d*$", l)]
        lines.append(f"{f['target']}: " + (f"{len(nz)} non-zero counter(s)" if nz else "all counters 0"))
        if nz:
            bad += nz
            items.append(f)
    if bad:
        sev = "high" if any(re.search(r"corruption|generation|write_io", b) for b in bad) else "medium"
        return issue(sev, f"{len(bad)} error counter(s) are not zero", "the kernel saw failed I/O or checksum mismatches on the device",
                     "run a scrub, check the drive (fs-drive-health), back up important data", *bad[:8], auto=True, items=items)
    return ok("all device error counters are 0", *lines)


def _balance(r, *flags):
    """balance rungs from the smallest: usage=0 drops only completely empty chunks (needs no scratch space), then data chunks up to 10% and 30% full"""
    return [Step(["btrfs", "balance", "start", *flags, i["target"]], f"balance chunks ({' '.join(flags)}) on {i['target']} to give allocated space back")
            for i in r.data.get("items", [])]


@check("fs-btrfs-allocation", "Btrfs space allocation", "filesystem",
       "btrfs filesystem usage: unallocated space, data and metadata chunk fill, and the redundancy profiles",
       "Btrfs can say 'no space left' with free gigabytes when all of the disk is allocated to chunks; metadata full is the worst case", 15, fs_applies("btrfs"),
       lambda c, r: _balance(r, "-dusage=0", "-musage=0"))
def btrfs_allocation(ctx):
    lines, probs, items, sev = [], [], [], []
    for f in _btrfs(ctx):
        r = ctx.run(["btrfs", "filesystem", "usage", "-b", f["target"]], 12)
        if r.rc != 0:
            return Result(ERROR, f"btrfs filesystem usage {f['target']} failed (exit {r.rc}): {r.err.strip()[:120]}")
        g = lambda k: int((re.search(rf"^\s*{k}:\s+(\d+)", r.out, re.M) or [0, 0])[1])
        size, unalloc = g("Device size"), g("Device unallocated")
        chunks = {m[0] + "," + m[1]: (int(m[2]), int(m[3])) for m in re.findall(r"^(Data|Metadata|System),(\w+): Size:(\d+).*?Used:(\d+)", r.out, re.M)}
        lines.append(f"{f['target']}: size {human(size)}, unallocated {human(unalloc)} ({100 * unalloc / size:.0f}%)" if size else f"{f['target']}: no size reported")
        lines += [f"  {k}: chunks {human(a)}, used {human(u)} ({100 * u / a:.0f}%)" for k, (a, u) in chunks.items() if a]
        meta = [(a, u) for k, (a, u) in chunks.items() if k.startswith("Metadata")]
        single_meta = any(k.startswith("Metadata,single") for k in chunks)
        slack = sum(a - u for k, (a, u) in chunks.items() if k.startswith("Data"))
        if size and unalloc < max(2**30, size * 0.05):
            tight = unalloc < 2**28 or any(u > 0.9 * a for a, u in meta)
            sev.append("high" if tight else "medium")
            probs.append(f"{f['target']}: only {human(unalloc)} is unallocated" + (" and metadata is nearly full" if tight else ""))
            if slack > 2**30:
                items.append(f)
        if single_meta:
            sev.append("low")
            probs.append(f"{f['target']}: metadata has the 'single' profile: one damaged copy cannot be repaired from another")
    if probs:
        return issue(worst(sev), "; ".join(probs), "chunks allocated to data that are mostly empty, or a nearly full disk",
                     "balance near-empty chunks (frees allocation); if the disk is really full, free space first", *lines, auto=bool(items), items=items)
    return ok("every Btrfs filesystem has enough unallocated space", *lines)


def _scrub(out):
    st = re.search(r"^Status:\s+(\w+)", out, re.M)
    pct = re.search(r"^Total to scrub:.*", out, re.M)
    errs = re.search(r"^Error summary:\s*(.*)$", out, re.M)
    corr = re.search(r"Corrected:\s*(\d+)", out)
    unc = re.search(r"Uncorrectable:\s*(\d+)", out)
    when = re.search(r"^Scrub (?:started|resumed):\s+(.+)$", out, re.M)
    return {"status": st.group(1) if st else "", "errors": (errs.group(1).strip() if errs else ""),
            "corrected": int(corr.group(1)) if corr else 0, "uncorrectable": int(unc.group(1)) if unc else 0,
            "started": when.group(1).strip() if when else "", "never": "no stats available" in out}


def _age_days(text):
    for fmt in ("%a %b %d %H:%M:%S %Y", "%a %b  %d %H:%M:%S %Y"):
        try:
            return (time.time() - time.mktime(time.strptime(text, fmt))) / 86400
        except ValueError:
            pass
    return None


@check("fs-btrfs-scrub", "Btrfs scrub (data and metadata checksums)", "filesystem",
       "btrfs scrub status: result of the last scrub; with --deep a scrub is started in the background when none ran for 30 days",
       "a scrub reads every block, verifies its checksum and, where a good second copy exists, repairs the bad one: it is the real corruption test", 20, fs_applies("btrfs"),
       lambda c, r: [Step(["btrfs", "scrub", "start", i["target"]], f"start a repairing scrub of {i['target']} in the background (follow with: btrfs scrub status {i['target']})")
                     for i in r.data.get("items", [])])
def btrfs_scrub(ctx):
    lines, probs, items, sev, started = [], [], [], [], []
    for f in _btrfs(ctx):
        r = ctx.run(["btrfs", "scrub", "status", f["target"]], 10)
        if r.rc != 0:
            return Result(ERROR, f"btrfs scrub status {f['target']} failed (exit {r.rc}): {r.err.strip()[:120]}")
        s = _scrub(r.out)
        age = _age_days(s["started"])
        if s["status"] == "running":
            lines.append(f"{f['target']}: scrub running ({s['errors'] or 'no error line yet'}); follow with: btrfs scrub status {f['target']}")
        elif s["never"]:
            lines.append(f"{f['target']}: no scrub has ever run")
        else:
            lines.append(f"{f['target']}: last scrub {s['status']} {s['started']}: {s['errors'] or 'no summary'}")
        bad = s["uncorrectable"] or (s["errors"] and "no errors" not in s["errors"] and s["status"] != "running")
        if s["uncorrectable"]:
            sev.append("critical")
            probs.append(f"{f['target']}: {s['uncorrectable']} uncorrectable error(s): data that cannot be rebuilt from a second copy (see fs-kernel-log for the file names)")
        elif bad:
            sev.append("medium")
            probs.append(f"{f['target']}: last scrub found errors ({s['errors']}); corrected {s['corrected']}")
        if s["status"] != "running" and not bad and (s["never"] or (age is not None and age > 30)):
            if ctx.deep:
                if ctx.run(["btrfs", "scrub", "start", f["target"]], 10).rc == 0:
                    started.append(f["target"])
            else:
                sev.append("info")
                probs.append(f"{f['target']}: the last scrub is {'missing' if s['never'] else f'{age:.0f} days old'} (run with --deep to start one)")
            items.append(f)
        elif bad:
            items.append(f)
    if probs:
        return issue(worst(sev), "; ".join(probs), "silent corruption, a failing disk, or a scrub that was never scheduled",
                     "start a repairing scrub (--fix); restore uncorrectable files from a restore point or backup", *lines,
                     *[f"started a background scrub on {t}" for t in started], auto=True, items=items)
    return ok("scrub status is clean" + (f"; started a background scrub on {', '.join(started)}" if started else ""), *lines,
              *[f"started a background scrub on {t}: look at the result later with btrfs scrub status" for t in started])


@check("fs-btrfs-qgroup", "Btrfs quota groups", "filesystem",
       "btrfs qgroup show: whether quota accounting is on and consistent",
       "an inconsistent qgroup table gives wrong space numbers and can slow every snapshot deletion", 12, fs_applies("btrfs"),
       lambda c, r: [Step(["btrfs", "quota", "rescan", i["target"]], f"rebuild the quota accounting of {i['target']}") for i in r.data.get("items", [])])
def btrfs_qgroup(ctx):
    on, bad = [], []
    for f in _btrfs(ctx):
        r = ctx.run(["btrfs", "qgroup", "show", f["target"]], 10)
        text = r.out + r.err
        if "quotas not enabled" in text or "quota not enabled" in text:
            continue
        on.append(f)
        if "inconsistent" in text or "rescan" in text.lower():
            bad.append(f)
    if not on:
        return na("quotas are not enabled on any Btrfs filesystem (enable with btrfs quota enable if you want per-snapshot space numbers)")
    if bad:
        return issue("low", "the qgroup data is inconsistent", "an interrupted quota rescan or an unclean shutdown", "btrfs quota rescan", *[b["target"] for b in bad], auto=True, items=bad)
    return ok(f"quotas are enabled and consistent on {', '.join(f['target'] for f in on)}")


def _timer_on(ctx, unit):
    return ctx.run(["systemctl", "is-enabled", unit], 4).out.strip() in ("enabled", "static")


@check("fs-btrfs-timers", "Btrfs maintenance timers", "filesystem",
       "that a monthly scrub timer and the quarterly light balance timer are enabled (btrfs-scrub@-.timer / sunshine-btrfs-balance.timer; the btrfsmaintenance names count too)",
       "scrub finds silent corruption early and balance keeps unallocated space; there is deliberately no defragmentation timer, because defragmenting un-shares snapshot data and makes restore points grow", 8,
       lambda c: fs_applies("btrfs")(c) or (None if c.exists("/run/systemd/system") else "systemd is not the running init system"),
       lambda c, r: [Step(["systemctl", "enable", "--now", u], f"enable {u}") for u in r.data.get("units", [])])
def btrfs_timers(ctx):
    wanted = (("btrfs-scrub@-.timer", "btrfs-scrub.timer"), ("sunshine-btrfs-balance.timer", "btrfs-balance.timer"))
    missing = [names[0] for names in wanted if not any(_timer_on(ctx, u) for u in names)]
    if missing:
        return issue("low", "Btrfs maintenance timers are not enabled: " + ", ".join(missing), "the timers were never switched on", "systemctl enable --now " + " ".join(missing),
                     auto=True, units=missing)
    return ok("a scrub timer and a balance timer are enabled; no defragmentation timer is wanted")


def _snap_count(ctx, f):
    def load():
        r = ctx.run(["btrfs", "subvolume", "list", "-s", f["target"]], 10)
        return len([l for l in r.out.splitlines() if l.strip()]) if r.rc == 0 else None
    return ctx.fact("snaps:" + f["target"], load)


@check("fs-btrfs-snapshots", "Btrfs snapshots", "filesystem",
       "the number of snapshots on each Btrfs filesystem",
       "snapshots keep old data blocks alive: many of them hold disk space, slow balance and make defragmentation grow space use", 12, fs_applies("btrfs"))
def btrfs_snapshots(ctx):
    lines, many = [], []
    for f in _btrfs(ctx):
        n = _snap_count(ctx, f)
        if n is None:
            return Result(ERROR, f"btrfs subvolume list on {f['target']} failed (needs root)")
        lines.append(f"{f['target']}: {n} snapshot(s)")
        if n > 50:
            many.append(f"{f['target']}: {n}")
    if many:
        return issue("low", f"many snapshots ({', '.join(many)})", "automatic snapshots are not being cleaned", "delete old restore points (sunshine-snapshot, sunshine-doctor --fix)", *lines)
    return ok("snapshot counts are reasonable (limit 50)", *lines)


# ------------------------------------------------------------------ fragmentation
def _sample(ctx, mounts):
    """A bounded list of the largest files in the places that fragment (VM images, databases, journal, browser profiles)."""
    roots = [ctx.p(d) for d in SAMPLE_DIRS]
    homes = ctx.p("/home")
    if homes.is_dir():
        for h in homes.iterdir():
            roots += [h / d for d in SAMPLE_HOME]
    found, scanned = [], 0
    for root in roots:
        for dp, dn, fn in os.walk(root):
            for f in fn:
                scanned += 1
                if scanned > 6000:
                    break
                p = os.path.join(dp, f)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if st.st_size >= MIN_SAMPLE_BYTES and os.path.isfile(p) and not os.path.islink(p):
                    found.append((st.st_size, p))
            if scanned > 6000:
                break
    found.sort(reverse=True)
    return found[:40]


def _owner(ctx, path, mounts):
    rel = "/" + os.path.relpath(path, ctx.root) if ctx.fake else path
    best = None
    for f in mounts:
        t = f["target"].rstrip("/") or "/"
        if (rel == t or rel.startswith(t.rstrip("/") + "/") or t == "/") and (best is None or len(t) > len(best["target"])):
            best = f
    return best, rel


def _defrag_plan(ctx, r):
    steps = []
    for it in r.data.get("defrag", []):
        if it["fstype"] == "btrfs":
            steps.append(Step(["btrfs", "filesystem", "defragment", "-r", "-t", "32M", it["dir"]],
                              f"defragment {it['dir']} ({human(it['bytes'])} in fragmented files){'; ' + it['warn'] if it['warn'] else ''}", risky=bool(it["warn"])))
        elif it["fstype"] in EXT:
            steps.append(Step(["e4defrag", it["dir"]], f"online defragmentation of {it['dir']}"))
    return steps


@check("fs-fragmentation", "File fragmentation", "filesystem",
       "filefrag on up to 40 of the largest files from VM image, database, journal and browser-profile folders: the share that is split into many extents",
       "a heavily fragmented file is slow on a rotating disk; on an SSD it matters little, and defragmenting has costs (wear, and on Btrfs it can break sharing with snapshots and grow space use)", 25,
       lambda c: installed_system(c) or (None if (c.have("filefrag") and [f for f in mounted(c) if f["fstype"] in EXT | {"btrfs", "xfs"}]) else "filefrag is not installed or no ext4/Btrfs/XFS filesystem is mounted"),
       _defrag_plan)
def fragmentation(ctx):
    mounts = [f for f in mounted(ctx) if f["fstype"] in EXT | {"btrfs", "xfs"}]
    files = _sample(ctx, mounts)
    if not files:
        return ok(f"no file of {human(MIN_SAMPLE_BYTES)} or more in the usual places (VM images, databases, journal, browser profiles): nothing to measure")
    r = ctx.run(["filefrag"] + [p for _s, p in files], 20)
    sizes = dict((p, s) for s, p in files)
    frag, per = [], {}
    for m in re.finditer(r"^(.+): (\d+) extents? found", r.out, re.M):
        p, n = m.group(1), int(m.group(2))
        size = sizes.get(p) or sizes.get(os.path.join(str(ctx.root), p.lstrip("/")))
        if size is None:
            continue
        need = max(1, math.ceil(size / (128 * 2**20)))
        if n >= 32 and n > 4 * need:
            fs, rel = _owner(ctx, p, mounts)
            frag.append((rel, n, size))
            if fs:
                d = per.setdefault(os.path.dirname(rel), {"dir": os.path.dirname(rel), "fstype": fs["fstype"], "dev": fs["dev"], "bytes": 0})
                d["bytes"] += size
    measured = len(re.findall(r"extents? found", r.out))
    if not measured:
        return Result(ERROR, f"filefrag gave no result for {len(files)} sampled file(s): {(r.err or r.out).strip()[:120]}")
    share = 100 * len(frag) / measured
    ev = [f"{rel}: {n} extents, {human(sz)}" for rel, n, sz in sorted(frag, key=lambda x: -x[1])[:6]]
    if share < 20 or not frag:
        return ok(f"{len(frag)} of {measured} sampled large files are fragmented ({share:.0f}%): below the 20% threshold", *ev)
    defrag, notes = [], []
    for d in per.values():
        fs = next(f for f in mounts if f["dev"] == d["dev"])
        rot = rotational(ctx, d["dev"])
        if rot is not True:
            notes.append(f"{d['dir']}: no defragmentation offered: {'an SSD/NVMe (extra wear, little gain)' if rot is False else 'rotation type unknown'}")
            continue
        warn = ""
        if d["fstype"] == "btrfs":
            n = _snap_count(ctx, fs) or 0
            if n:
                warn = (f"{n} snapshot(s) exist: defragmenting un-shares extents, so up to {human(d['bytes'])} per snapshot generation of extra space can be used "
                        f"(upper bound for this folder: {human(d['bytes'] * n)})")
        if d["fstype"] in EXT | {"btrfs"}:
            d["warn"] = warn
            defrag.append(d)
    return issue("low", f"{len(frag)} of {measured} sampled large files are fragmented ({share:.0f}%)", "copy-on-write or append-heavy files (VM disks, databases) split into many pieces",
                 "on a rotating disk: defragment those folders (offered below with the space warning); on an SSD: leave it", *ev, *notes,
                 auto=bool(defrag), defrag=defrag)


# ------------------------------------------------------------------ ext / xfs / vfat
def _scheduled(ctx):
    try:
        return json.loads(ctx.read("/var/lib/sunshine/health/fsck-scheduled.json") or "{}")
    except ValueError:
        return {}


def _ext_plan(ctx, r):
    steps = []
    for it in r.data.get("schedule", []):
        steps.append(Step(["tune2fs", "-c", "1", "-C", "1", it["dev"]], f"force a check of {it['dev']} at the next boot (maximum mount count was {it['maxmount']}; "
                          f"it is restored after the check)", risky=True, record={"dev": it["dev"], "maxmount": it["maxmount"]}))
    for it in r.data.get("restore", []):
        steps.append(Step(["tune2fs", "-c", str(it["maxmount"]), it["dev"]], f"the scheduled check of {it['dev']} has run: restore the maximum mount count {it['maxmount']}", record={"dev": it["dev"], "forget": True}))
    return steps


@check("fs-ext-state", "ext2/3/4 state and error counts", "filesystem",
       "dumpe2fs -h: the 'clean/not clean' state, recorded errors, last check; a scheduled boot-time check is tracked and its settings restored",
       "ext4 records errors in its superblock; 'not clean' or an error count means the kernel found corruption and a check is due. A mounted ext4 cannot be checked, so the fix schedules the check for the next boot", 15,
       fs_applies(*EXT), _ext_plan)
def ext_state(ctx):
    probs, lines, sched, restore, sev = [], [], [], [], []
    rec = _scheduled(ctx)
    for f in [f for f in mounted(ctx) if f["fstype"] in EXT]:
        r = ctx.run(["dumpe2fs", "-h", f["dev"]], 10)
        if r.rc != 0:
            return Result(ERROR, f"dumpe2fs -h {f['dev']} failed (exit {r.rc}): {r.err.strip()[:120]} (needs root)")
        g = lambda k: (re.search(rf"^{k}:\s*(.*)$", r.out, re.M) or [0, ""])[1].strip()
        state, errs, last, mc, mx = g("Filesystem state"), g("FS Error count"), g("Last checked"), g("Mount count"), g("Maximum mount count")
        lines.append(f"{f['target']} ({f['dev']}): state {state}, error count {errs or 0}, last checked {last}, mount count {mc}/{mx}")
        old = rec.get(f["dev"])
        if old:
            age = _age_days(last)
            if age is not None and old["time"] < time.time() - age * 86400 + 1:
                restore.append({"dev": f["dev"], "maxmount": old["maxmount"]})
                lines.append("  the check scheduled earlier has run")
            else:
                lines.append("  a boot-time check is scheduled and has not run yet: restart the computer")
        unclean = state and "clean" not in state.split()[:1] or "not clean" in state or "errors" in state
        if unclean or (errs and errs != "0"):
            probs.append(f"{f['target']}: state '{state}', {errs or 0} recorded error(s)")
            sev.append("high")
            if f["dev"] not in rec and mx.lstrip("-").isdigit():
                sched.append({"dev": f["dev"], "maxmount": mx})
    if probs:
        return issue(worst(sev), "; ".join(probs), "the kernel recorded filesystem errors, or the system stopped without unmounting",
                     "schedule a check for the next boot (--fix, with confirmation), or run e2fsck -p from the rescue system", *lines, auto=bool(sched), schedule=sched, restore=restore)
    if restore:
        return issue("info", "the scheduled check has run: the mount-count setting can be restored", "tune2fs -c was changed to force the check", "restore it (--fix)", *lines, auto=True, restore=restore, schedule=[])
    return ok("every ext filesystem reports 'clean' and no recorded errors", *lines)


@check("fs-ext-fragmentation", "ext4 fragmentation score", "filesystem",
       "e4defrag -c on the sampled folders: the fragmentation score (0-30 fine, 31-55 some, 56+ defragment)",
       "e4defrag is the supported online defragmenter of ext4; the score says whether running it is worth it", 25,
       lambda c: fs_applies("ext4")(c) or (None if c.have("e4defrag") else "e4defrag is not installed (e2fsprogs)"), _defrag_plan, deep=True)
def ext_frag(ctx):
    ext = [f for f in mounted(ctx) if f["fstype"] == "ext4"]
    dirs = [d for d in SAMPLE_DIRS + tuple(f"/home/{u}" for u in (os.listdir(ctx.p("/home")) if ctx.p("/home").is_dir() else [])[:3]) if ctx.p(d).is_dir()]
    if not dirs:
        return na("none of the usual large-file folders exists")
    lines, high, defrag = [], [], []
    for d in dirs[:4]:
        r = ctx.run(["e4defrag", "-c", str(ctx.p(d))], 15)
        m = re.search(r"Fragmentation score\s+(\d+)", r.out)
        if not m:
            continue
        score = int(m.group(1))
        lines.append(f"{d}: score {score}")
        if score > 55:
            fs, _ = _owner(ctx, str(ctx.p(d)), ext)
            high.append(d)
            if fs and rotational(ctx, fs["dev"]) is True:
                defrag.append({"dir": d, "fstype": "ext4", "dev": fs["dev"], "bytes": 0, "warn": ""})
            else:
                lines.append(f"  {d}: no defragmentation offered on an SSD/NVMe or unknown disk")
    if not lines:
        return Result(ERROR, "e4defrag -c gave no score for the sampled folders (needs root, or the folders are not on ext4)")
    if high:
        return issue("low", f"fragmentation score above 55 in {', '.join(high)}", "files grown over time on a nearly full disk", "run e4defrag on those folders (rotating disks only)", *lines, auto=bool(defrag), defrag=defrag)
    return ok("fragmentation scores are 55 or lower", *lines)


@check("fs-xfs", "XFS fragmentation", "filesystem",
       "xfs_db -r -c frag: the fragmentation factor of each mounted XFS filesystem (read-only)",
       "xfs_fsr can reorganise a badly fragmented XFS online; the factor says whether it is worth doing", 20, lambda c: fs_applies("xfs")(c) or (None if c.have("xfs_db") else "xfs_db is not installed (xfsprogs)"),
       lambda c, r: [Step(["xfs_fsr", i["target"]], f"reorganise {i['target']} online (bounded by xfs_fsr's own time limit)") for i in r.data.get("items", []) if rotational(c, i["dev"]) is True])
def xfs(ctx):
    lines, bad = [], []
    for f in [f for f in mounted(ctx) if f["fstype"] == "xfs"]:
        r = ctx.run(["xfs_db", "-r", "-c", "frag", f["dev"]], 15)
        m = re.search(r"fragmentation factor\s+([\d.]+)%", r.out)
        if not m:
            return Result(ERROR, f"xfs_db could not read {f['dev']} (needs root): {r.err.strip()[:100]}")
        lines.append(f"{f['target']}: fragmentation factor {m.group(1)}%")
        if float(m.group(1)) > 30:
            bad.append(f)
    if bad:
        return issue("low", f"fragmentation factor above 30% on {', '.join(b['target'] for b in bad)}", "many writes and deletions over time", "xfs_fsr on a rotating disk; on SSD leave it", *lines,
                     auto=any(rotational(ctx, b["dev"]) is True for b in bad), items=bad)
    return ok("XFS fragmentation factors are 30% or lower", *lines)


@check("fs-vfat-dirty", "FAT (EFI partition) dirty flag", "filesystem",
       "the 'volume dirty' bit in the boot sector of every mounted FAT filesystem",
       "a dirty ESP means it was not unmounted cleanly; firmware and Windows then may refuse to write to it", 6, fs_applies("vfat"),
       lambda c, r: [s for i in r.data.get("items", []) for s in (
           Step(["umount", i["target"]], f"unmount {i['target']} (the machine boots from the firmware, not from this mount)", risky=True),
           Step(["fsck.vfat", "-a", i["dev"]], f"repair {i['dev']}; refused if it is still mounted", risky=True, device=i["dev"]),
           Step(["mount", i["target"]], f"mount {i['target']} again"))])
def vfat(ctx):
    lines, bad = [], []
    # the kernel sets the dirty bit itself while a FAT filesystem is mounted read-write and clears it at unmount: only a read-only mount shows the state it was left in
    for f in [f for f in mounted(ctx) if f["fstype"] == "vfat" and f["ro"]]:
        try:
            boot = read_dev(ctx, f["dev"], 0, 0x5A)
        except OSError as e:
            return Result(ERROR, f"cannot read {f['dev']}: {e} (needs root)")
        fat32 = boot[0x52:0x5A] == b"FAT32   "
        flag = boot[0x41] if fat32 else boot[0x25]
        dirty = bool(flag & 1)
        lines.append(f"{f['target']} ({f['dev']}): FAT{'32' if fat32 else '12/16'}, dirty bit {'SET' if dirty else 'clear'}")
        if dirty:
            bad.append(f)
    if bad:
        return issue("medium", f"dirty bit set on {', '.join(b['target'] for b in bad)}", "power loss or removal before the data was written out", "unmount, fsck.vfat -a, mount (offered by --fix; needs the partition not to be busy)", *lines, auto=True, items=bad)
    return ok("the dirty bit is clear on every read-only FAT filesystem (a read-write one is always flagged by the kernel while mounted)", *lines)


# ------------------------------------------------------------------ offline
def _unmounted(ctx):
    mounted_devs = {m["source"] for m in ctx.mounts()}
    out = []
    for r in blk(ctx):
        if r.get("FSTYPE") in REAL and not r.get("MOUNTPOINT") and r.get("PATH") not in mounted_devs:
            out.append(r)
    return out


def _offline_plan(ctx, r):
    steps = []
    for it in r.data.get("items", []):
        t, dev = it["FSTYPE"], it["PATH"]
        if t == "btrfs":
            steps.append(Step(["btrfs", "check", "--repair", dev], f"btrfs check --repair {dev}: LAST RESORT, can make things worse; back up (btrfs restore, dd) first; read-only check found errors",
                              risky=True, device=dev, typed=f"repair {dev}"))
        elif t in EXT:
            steps.append(Step(["e2fsck", "-p", dev], f"preen-mode check of {dev} (fixes only what is safe; stops and says so otherwise)", device=dev))
        elif t == "xfs":
            steps.append(Step(["xfs_repair", dev], f"xfs_repair {dev}", risky=True, device=dev))
        elif t == "vfat":
            steps.append(Step(["fsck.vfat", "-a", dev], f"fsck.vfat -a {dev}", device=dev))
    return steps


@check("fs-offline-check", "Offline filesystem check (btrfs check, e2fsck, xfs_repair, fsck.vfat in read-only mode)", "filesystem",
       "the read-only consistency check of each filesystem that is NOT mounted",
       "this is the only test that can find structural corruption (not just bad data blocks); it must not run on a mounted filesystem", 120,
       lambda c: installed_system(c) or (None if _unmounted(c) else f"every filesystem is mounted, including the root: a consistency check of a mounted filesystem is unsafe and is refused. To run it: {RESCUE_HOWTO}"),
       _offline_plan, deep=True)
def offline(ctx):
    cand = _unmounted(ctx)
    if not cand:
        return na("every filesystem is mounted, including the root: a consistency check of a mounted filesystem is unsafe and is refused. "
                  f"To run it: {RESCUE_HOWTO}")
    lines, bad = [], []
    cmds = {"btrfs": lambda d: ["btrfs", "check", "--readonly", d], "xfs": lambda d: ["xfs_repair", "-n", d], "vfat": lambda d: ["fsck.vfat", "-n", d]}
    for r in cand[:6]:
        t, dev = r["FSTYPE"], r["PATH"]
        argv = cmds.get(t, lambda d: ["e2fsck", "-fn", d])(dev)
        if not ctx.have(argv[0]):
            lines.append(f"{dev} ({t}): not checked, {argv[0]} is not installed")
            continue
        c = ctx.run(argv, 100)
        if c.rc == 124:
            lines.append(f"{dev} ({t}): the read-only check did not finish in time")
            continue
        if c.rc == 0:
            lines.append(f"{dev} ({t}): {' '.join(argv)} found no errors")
        else:
            lines.append(f"{dev} ({t}): {' '.join(argv)} exit {c.rc}: {(c.out + c.err).strip().splitlines()[-1][:120] if (c.out + c.err).strip() else ''}")
            bad.append(r)
    if bad:
        return issue("high", f"{len(bad)} unmounted filesystem(s) have structural errors", "interrupted writes, failing hardware or a software bug",
                     "back up what you can first; then repair: e2fsck -p / xfs_repair / fsck.vfat -a, and for Btrfs only as a last resort btrfs check --repair (typed confirmation)", *lines, auto=True, items=bad)
    return ok(f"{len(cand[:6])} unmounted filesystem(s) were checked read-only", *lines)


# ------------------------------------------------------------------ drives, kernel log, trim, stack
def _disks(ctx):
    return [r for r in blk(ctx) if r.get("TYPE") == "disk" and not re.match(r"(zram|loop|ram|sr|fd)", r.get("NAME", ""))]


def _smart_applies(ctx):
    """installed physical machine with smartctl and a disk"""
    return (installed_system(ctx) or ("a virtual machine: virtual disks have no SMART data" if ctx.virtual() else None)
            or (None if ctx.have("smartctl") else "smartmontools (smartctl) is not installed")
            or (None if _disks(ctx) else "lsblk lists no physical disk"))


@check("fs-drive-health", "Drive health (SMART / NVMe log)", "filesystem",
       "smartctl overall verdict and the key attributes: reallocated/pending sectors, CRC errors; NVMe media errors, spare, wear",
       "the disk under a filesystem decides whether corruption will keep coming back: no repair on top of a dying disk lasts", 40, _smart_applies)
def drive_health(ctx):
    lines, probs, sev = [], [], []
    for d in _disks(ctx):
        dev = d.get("PATH") or "/dev/" + d["NAME"]
        r = ctx.run(["smartctl", "-j", "-a", dev], 15)
        try:
            j = json.loads(r.out)
        except ValueError:
            lines.append(f"{dev}: SMART data could not be read (needs root; exit {r.rc})")
            probs.append(f"{dev}: SMART could not be read")
            sev.append("info")
            continue
        passed = j.get("smart_status", {}).get("passed")
        name = d.get("MODEL", "").strip() or dev
        lines.append(f"{dev} ({name}): overall {'PASSED' if passed else 'FAILED' if passed is False else 'unknown'}")
        if passed is False:
            probs.append(f"{dev}: the drive reports FAILED")
            sev.append("critical")
        n = j.get("nvme_smart_health_information_log")
        if n:
            lines.append(f"  NVMe: media errors {n.get('media_errors', 0)}, wear {n.get('percentage_used', 0)}%, spare {n.get('available_spare', 100)}%, critical warning {n.get('critical_warning', 0)}")
            if n.get("critical_warning"):
                probs.append(f"{dev}: critical warning flags {n['critical_warning']}"); sev.append("critical")
            if n.get("media_errors", 0) > 0:
                probs.append(f"{dev}: {n['media_errors']} media error(s)"); sev.append("high")
            if n.get("percentage_used", 0) >= 90:
                probs.append(f"{dev}: {n['percentage_used']}% of rated life used"); sev.append("high" if n["percentage_used"] >= 100 else "medium")
        for a in j.get("ata_smart_attributes", {}).get("table", []):
            v = a.get("raw", {}).get("value", 0)
            if a["id"] in (5, 196, 197, 198) and v > 0:
                probs.append(f"{dev}: {a['name']} = {v}"); sev.append("high" if a["id"] in (197, 198) else "medium")
            elif a["id"] == 199 and v > 0:
                probs.append(f"{dev}: UDMA_CRC_Error_Count = {v} (usually the cable)"); sev.append("low")
    if probs:
        return issue(worst(sev), "; ".join(probs), "the drive is wearing out or a cable is faulty", "back up now; replace the drive (a filesystem repair cannot fix this)", *lines)
    return ok(f"{len(_disks(ctx))} drive(s) report healthy", *lines)


KLOG = [(r"I/O error|Buffer I/O error|blk_update_request", "I/O error", "high"),
        (r"csum failed|checksum error|BTRFS (?:error|critical)", "checksum / Btrfs error", "high"),
        (r"EXT4-fs error|EXT4-fs \(.*\): .*(?:corrupt|error)", "ext4 error", "high"),
        (r"XFS \(.*\): .*(?:Corruption|corrupt)", "XFS corruption", "high"),
        (r"critical medium error|Unrecovered read error|failed command: READ|exception Emask", "disk read failure", "high"),
        (r"remounting filesystem read-only|Remounting filesystem read-only", "remounted read-only", "critical")]


@check("fs-kernel-log", "Kernel log: I/O and filesystem errors", "filesystem",
       "this boot's kernel messages for I/O errors, checksum failures, filesystem corruption and read-only remounts; names the affected files when Btrfs gives them",
       "the kernel logs the exact file and block it could not read; this is how scrub results are turned into file names", 15,
       lambda c: installed_system(c) or (None if c.have("journalctl") or c.have("dmesg") else "neither journalctl nor dmesg is available"))
def kernel_log(ctx):
    r = ctx.run(["journalctl", "-k", "-b", "--no-pager", "-q", "-o", "cat"], 12) if ctx.have("journalctl") else ctx.run(["dmesg"], 8)
    if r.rc != 0 and not r.out:
        r = ctx.run(["dmesg"], 8)
        if r.rc != 0:
            return Result(ERROR, "the kernel log is not readable (needs root or membership of the systemd-journal group)")
    found, sev = {}, []
    for line in r.out.splitlines():
        for pat, label, s in KLOG:
            if re.search(pat, line):
                found.setdefault(label, []).append(line.strip())
                sev.append(s)
                break
    paths = sorted({m.group(1) for line in r.out.splitlines() for m in [re.search(r"\bpath: ([^\s)]+)", line)] if m and re.search(r"BTRFS|csum|checksum", line)})
    if found:
        ev = [f"{len(v)}x {k}: {v[0][:140]}" for k, v in found.items()] + [f"affected file: {p}" for p in paths[:10]]
        return issue(worst(sev), f"the kernel logged {sum(len(v) for v in found.values())} filesystem or I/O error line(s) this boot ({', '.join(found)})",
                     "failing disk, cable or controller, or filesystem corruption", "check the drive (fs-drive-health), run a scrub / offline check, restore the named files from a backup", *ev)
    return ok(f"no I/O, checksum or filesystem error in {len(r.out.splitlines())} kernel log lines of this boot")


def _trim_applies(ctx):
    """installed system with a mounted filesystem on a device that supports TRIM"""
    if why := installed_system(ctx):
        return why
    ok_devs = [f for f in mounted(ctx) if (top_disk(ctx, f["dev"]) or {}).get("DISC-GRAN", "0") not in ("", "0")]
    return None if ok_devs else "no mounted filesystem sits on a device that supports TRIM (a rotating disk, or a virtual disk without discard)"


@check("fs-trim", "TRIM / discard", "filesystem",
       "that fstrim.timer is enabled (or the filesystem mounts with discard) on SSD/NVMe",
       "without TRIM an SSD slows down and wears faster as it fills", 6, _trim_applies,
       lambda c, r: [Step(["systemctl", "enable", "--now", "fstrim.timer"], "run fstrim weekly")])
def trim(ctx):
    opts = {tuple(m["options"]) for m in ctx.mounts() if m["target"] == "/"}
    disc = any(o.startswith("discard") for t in opts for o in t)
    timer = ctx.run(["systemctl", "is-enabled", "fstrim.timer"], 4).out.strip() == "enabled"
    if disc or timer:
        return ok("TRIM is handled: " + ("fstrim.timer is enabled" if timer else "the root filesystem mounts with discard"))
    return issue("low", "neither fstrim.timer nor the discard mount option is active", "the timer was never enabled", "systemctl enable --now fstrim.timer", auto=True)


def _stack_applies(ctx):
    """installed system with a LUKS or LVM layer"""
    return installed_system(ctx) or (None if any(r.get("TYPE") in ("crypt", "lvm") for r in blk(ctx)) else "no LUKS or LVM layer under any device")


@check("fs-stack", "LUKS and LVM layers", "filesystem",
       "that LUKS mappings are active and LVM thin pools / snapshots are not nearly full",
       "a full LVM thin pool corrupts the filesystems on it; the layers under a filesystem fail first", 15, _stack_applies)
def stack(ctx):
    types = {r.get("TYPE") for r in blk(ctx)}
    lines, probs, sev = [f"{r['NAME']}: {r['TYPE']}" for r in blk(ctx) if r.get("TYPE") in ("crypt", "lvm")], [], []
    if "lvm" in types and ctx.have("lvs"):
        r = ctx.run(["lvs", "--noheadings", "--units", "b", "--nosuffix", "-o", "lv_name,vg_name,data_percent,metadata_percent,snap_percent"], 8)
        for l in r.out.splitlines():
            f = l.split()
            for label, v in zip(("data", "metadata", "snapshot"), f[2:5]):
                try:
                    if float(v) >= 85:
                        probs.append(f"{f[1]}/{f[0]}: {label} {float(v):.0f}% full"); sev.append("high" if float(v) >= 95 else "medium")
                except ValueError:
                    pass
    if "crypt" in types and ctx.have("cryptsetup"):
        for r in [r for r in blk(ctx) if r.get("TYPE") == "crypt"]:
            if ctx.run(["cryptsetup", "status", r["NAME"]], 5).rc != 0:
                probs.append(f"LUKS mapping {r['NAME']} is not active"); sev.append("high")
    if probs:
        return issue(worst(sev), "; ".join(probs), "thin pool or snapshot space ran out, or a mapping closed", "extend the volume (lvextend) or delete snapshots", *lines)
    return ok("LUKS mappings are active and no LVM volume is 85% full or more", *lines)
