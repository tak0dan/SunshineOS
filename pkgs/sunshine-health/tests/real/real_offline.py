# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Real tools on real filesystem IMAGE FILES (no mount, no loop device, no root): mkfs on a file in a scratch folder, real corruption by
overwriting bytes in that file, then the real engine: detection by the read-only check, the repair step, and the verdict.
Stubs: `lsblk` (lists the image files as unmounted partitions) and `sunshine-snapshot` (so no restore point of the host is ever made).
Run: python3 real_offline.py"""
import os
import re
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "..", "lib"))
sys.path.insert(0, here)
from sunshine_health import engine  # noqa: E402
from sunshine_health.core import Ctx  # noqa: E402

fails = []
tmp = tempfile.mkdtemp(prefix="health-real-")
wrap = os.path.join(tmp, "wrap")
os.makedirs(wrap)
os.environ["SUNSHINE_HEALTH_PATH"] = f"{wrap}:/usr/bin:/bin"        # /usr/local/bin left out on purpose
open(f"{wrap}/sunshine-snapshot", "w").write("#!/bin/sh\necho snapshot guard: not allowed in tests >&2\nexit 1\n")
os.chmod(f"{wrap}/sunshine-snapshot", 0o755)


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def verdict(ok, text):
    print(("PASS " if ok else "FAIL ") + text, flush=True)
    if not ok:
        fails.append(text)


def note(t):
    print("NOTE " + t, flush=True)


def lsblk(*imgs):
    rows = "".join(f'NAME="{os.path.basename(p)}" PATH="{p}" TYPE="part" PKNAME="" FSTYPE="{t}" ROTA="1" DISC-GRAN="0" MOUNTPOINT="" MODEL=""\n' for p, t in imgs)
    open(f"{wrap}/rows", "w").write(rows)
    open(f"{wrap}/lsblk", "w").write(f"#!/bin/sh\ncat {wrap}/rows\n")
    os.chmod(f"{wrap}/lsblk", 0o755)


def img(name, mib, mkfs):
    p = f"{tmp}/{name}.img"
    sh(f"truncate -s {mib}M {p} && {mkfs} {p}")
    return p


def offline(image, fstype):
    lsblk((image, fstype))
    ctx = Ctx("/", deep=True)
    rep = engine.run(ctx, engine.select(only=["fs-offline-check"]))
    r = rep.results["fs-offline-check"]
    note(f"fs-offline-check: {r.status}/{r.severity}: {r.reason}")
    for e in r.evidence:
        note("     " + e)
    return ctx, rep, r


def repair(ctx, rep, typed=None):
    out = engine.apply_fixes(ctx, rep, {"yes": True}, lambda *a: print("   >", *a), None, typed)
    return engine.verify(ctx, rep, out)


# ---- ext4
p = img("ext4", 64, "mkfs.ext4 -q -F")
ctx, rep, r = offline(p, "ext4")
verdict(r.status == "ok" and "e2fsck -fn" in r.evidence[0], "healthy ext4 image: read-only e2fsck reports no errors")
dump = sh(f"dumpe2fs {p}").stdout
it, bs = int(re.search(r"Inode table at (\d+)", dump).group(1)), int(re.search(r"Block size:\s+(\d+)", dump).group(1))
with open(p, "r+b") as f:                 # the first inode-table block holds the root directory inode: zeroed here
    f.seek(it * bs)
    f.write(b"\x00" * bs)
note(f"zeroed the first inode-table block {it} (root directory inode) of the ext4 image")
ctx, rep, r = offline(p, "ext4")
verdict(r.status == "issue" and r.severity == "high", "corrupt ext4 image: read-only e2fsck finds it (issue, high)")
out = repair(ctx, rep)
note("repair outcome: " + str([(o["result"], o["why"][:140]) for o in out if o["id"] == "fs-offline-check"]))
rc = sh(f"e2fsck -fn {p}").returncode
note(f"e2fsck -fn after the preen-mode repair: exit {rc}")
verdict(rc == 0 or any(o["why"] for o in out if o["result"] == "failed"), "after repair: image is clean, or the failure is reported with its reason")

# ---- Btrfs: healthy, then a destroyed tree root
p = img("btrfs", 256, "mkfs.btrfs -q -f")
ctx, rep, r = offline(p, "btrfs")
verdict(r.status == "ok", "healthy Btrfs image: `btrfs check --readonly` finds nothing")
sup = sh(f"btrfs inspect-internal dump-super {p}").stdout
root = int(re.search(r"^root\s+(\d+)", sup, re.M).group(1))
maps = sh(f"btrfs-map-logical -l {root} -b 16384 -o {tmp}/m.out {p}").stdout
offs = [int(x) for x in re.findall(r"physical (\d+)", maps)]
with open(p, "r+b") as f:
    for o in offs:
        f.seek(o)
        f.write(b"\x00" * 16384)
note(f"zeroed the tree root block (logical {root}) at device offsets {offs}")
ctx, rep, r = offline(p, "btrfs")
verdict(r.status == "issue", "Btrfs with a destroyed tree root: the read-only check reports an issue")
steps = engine.select(only=["fs-offline-check"])[0].plan(ctx, r)
verdict(bool(steps) and steps[0].argv[:3] == ["btrfs", "check", "--repair"] and steps[0].typed == f"repair {p}", "repair = btrfs check --repair, behind a typed confirmation")
out = repair(ctx, rep, "wrong")
verdict(out[-1]["result"] == "skipped" and "confirmation text" in out[-1]["why"], "wrong typed text: nothing was run")
out = repair(ctx, rep, f"repair {p}")
note("repair outcome: " + str([(o["result"], o["why"][:160]) for o in out if o["id"] == "fs-offline-check"]))
rc = sh(f"btrfs check --readonly {p}").returncode
note(f"btrfs check --readonly after the repair attempt: exit {rc}")
verdict(rc == 0 or any(o["result"] == "failed" and o["why"] for o in out), "after repair: image is clean, or the failure is reported honestly")

# ---- XFS
p = img("xfs", 300, "mkfs.xfs -q -f")
ctx, rep, r = offline(p, "xfs")
verdict(r.status == "ok", "healthy XFS image: xfs_repair -n finds nothing")

# ---- FAT dirty bit on a real mkfs.vfat image
from helpers_real import vfat_check  # noqa: E402
p = img("esp", 64, "mkfs.vfat -F 32")
verdict(vfat_check(p)[0] == "ok", "clean FAT32 image: dirty bit clear (real boot sector)")
with open(p, "r+b") as f:
    f.seek(0x41)
    f.write(b"\x01")
st, evi = vfat_check(p)
verdict(st == "issue" and "SET" in evi, "FAT32 image with the dirty bit set: found")
sh(f"fsck.vfat -a {p}")
verdict(vfat_check(p)[0] == "ok", "after `fsck.vfat -a` (the repair step, run after unmounting) the bit is clear")

sh(f"rm -rf {tmp}")
print(f"\n{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
