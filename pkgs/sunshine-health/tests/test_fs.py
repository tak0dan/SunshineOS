# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""FILESYSTEM checks against command stubs (healthy, corrupt, fragmented, SSD vs HDD, mounted vs unmounted).
The real tools on real loop images are exercised by test_real_images.py; this file proves the parsing and the decisions."""
import json
import os
import time
import unittest

from helpers import Fake, engine
from sunshine_health.core import Result

ROOT_BTRFS = "/dev/sda2 / btrfs rw,relatime,subvol=/@ 0 0"


def lsblk(rota="1", disc="0", extra=""):
    return (f'NAME="sda" PATH="/dev/sda" TYPE="disk" PKNAME="" FSTYPE="" ROTA="{rota}" DISC-GRAN="{disc}" MOUNTPOINT="" MODEL="TestDisk"\n'
            f'NAME="sda2" PATH="/dev/sda2" TYPE="part" PKNAME="sda" FSTYPE="btrfs" ROTA="{rota}" DISC-GRAN="{disc}" MOUNTPOINT="/" MODEL=""\n' + extra)


def btrfs_stub(f, **outs):
    """one `btrfs` stub that answers by subcommand words: key 'device stats', 'scrub status' ..."""
    arms = []
    for key, (text, rc) in outs.items():
        data = f.bin / ("btrfs." + key.replace(" ", "_"))
        data.write_text(text + "\n")
        words = key.split()
        arms.append(f'[ "$1" = {words[0]} ] && [ "$2" = {words[1]} ] && {{ while IFS= read -r l; do echo "$l"; done < "{data}"; exit {rc}; }}')
    f.tool("btrfs", "\n".join(arms) + '\necho "$@" >> "' + str(f.bin / "btrfs.calls") + '"; exit 0')


class Btrfs(unittest.TestCase):
    def test_not_applicable_when_not_btrfs(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            for cid in ("fs-btrfs-devstats", "fs-btrfs-allocation", "fs-btrfs-scrub", "fs-btrfs-qgroup"):
                self.assertEqual(f.run(cid).reason, "no mounted btrfs filesystem on a real device", cid)

    def test_devstats(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            btrfs_stub(f, **{"device stats": ("[/dev/sda2].write_io_errs    0\n[/dev/sda2].corruption_errs  3\n[/dev/sda2].generation_errs  0", 0)})
            r = f.run("fs-btrfs-devstats")
            self.assertEqual((r.status, r.severity, r.auto), ("issue", "high", True))
            self.assertEqual(r.evidence, ["[/dev/sda2].corruption_errs  3"])
            self.assertEqual(f.run("fs-btrfs-devstats").status, "issue")
            btrfs_stub(f, **{"device stats": ("[/dev/sda2].write_io_errs    0\n[/dev/sda2].corruption_errs  0", 0)})
            self.assertEqual(f.run("fs-btrfs-devstats").reason, "all device error counters are 0")

    def test_devstats_needs_root_is_could_not_run_not_ok(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            btrfs_stub(f, **{"device stats": ("ERROR: cannot open /dev/sda2: Permission denied", 1)})
            self.assertEqual(f.run("fs-btrfs-devstats").status, "could-not-run")

    USAGE = ("Overall:\n    Device size:\t\t 100000000000\n    Device allocated:\t\t 99500000000\n    Device unallocated:\t\t 500000000\n"
             "Data,single: Size:80000000000, Used:20000000000 (25.00%)\nMetadata,single: Size:5000000000, Used:4800000000 (96.00%)\nSystem,single: Size:32000000, Used:16000 (0.05%)")

    def test_allocation_tight(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            f.put("/dev/sda2")
            btrfs_stub(f, **{"filesystem usage": (self.USAGE, 0)})
            r = f.run("fs-btrfs-allocation")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            self.assertIn("metadata is nearly full", r.reason)
            self.assertTrue(any("'single' profile" in x for x in [r.reason]))
            plan = engine.select(only=["fs-btrfs-allocation"])[0].plan(f.ctx(), r)
            self.assertEqual(plan[0].argv, ["btrfs", "balance", "start", "-dusage=0", "-musage=0", "/"])

    def test_allocation_ladder_starts_with_the_smallest_balance(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            f.put("/dev/sda2")
            btrfs_stub(f, **{"filesystem usage": (self.USAGE.replace("Used:4800000000", "Used:100000000"), 0)})
            ch = engine.select(only=["fs-btrfs-allocation"])[0]
            r = f.run("fs-btrfs-allocation")
            from sunshine_health import fixes
            rungs = [s for s in fixes.automatic(fixes.ladder(ch, r))]
            flags = [s.steps(f.ctx(), r)[0].argv[3:-1] for s in rungs]
            self.assertEqual(flags, [["-dusage=0", "-musage=0"], ["-dusage=10"], ["-dusage=30"]])

    def test_temporary_and_loop_mounts_are_not_the_system(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0", "/dev/loop3 /tmp/tmp.VcPmnFSMaS ext4 ro 0 0", "/dev/sdb1 /var/tmp/x ext4 ro 0 0", "/dev/loop4 /mnt/img ext4 ro 0 0")
            f.tool("lsblk", "exit 0")
            r = f.run("fs-inventory")
            self.assertEqual(r.status, "ok", r.reason)
            self.assertEqual(r.reason, "1 filesystem(s) found")

    def test_a_real_read_only_filesystem_is_still_high(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0", "/dev/sdb1 /data ext4 ro 0 0")
            f.tool("lsblk", "exit 0")
            r = f.run("fs-inventory")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            self.assertIn("/data", r.reason)

    def test_allocation_ok(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            healthy = ("Device size: 100000000000\nDevice allocated: 20000000000\nDevice unallocated: 80000000000\n"
                       "Data,single: Size:15000000000, Used:12000000000 (80.00%)\nMetadata,DUP: Size:5000000000, Used:1000000000 (20.00%)")
            btrfs_stub(f, **{"filesystem usage": (healthy, 0)})
            r = f.run("fs-btrfs-allocation")
            self.assertEqual(r.status, "ok")
            self.assertTrue(any("unallocated" in e for e in r.evidence))

    SCRUB_BAD = ("UUID: abc\nScrub started:    Mon Dec  1 10:00:00 2026\nStatus:           finished\nError summary:    csum=2\n  Corrected:      1\n  Uncorrectable:  1\n  Unverified:     0")
    SCRUB_OK = "UUID: abc\nScrub started:    Mon Dec  1 10:00:00 2026\nStatus:           finished\nError summary:    no errors found"

    def test_scrub_uncorrectable_is_critical(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            btrfs_stub(f, **{"scrub status": (self.SCRUB_BAD, 0)})
            r = f.run("fs-btrfs-scrub")
            self.assertEqual((r.status, r.severity), ("issue", "critical"))
            self.assertIn("1 uncorrectable", r.reason)

    def test_scrub_never_ran(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            btrfs_stub(f, **{"scrub status": ("UUID: abc\nno stats available", 0)})
            r = f.run("fs-btrfs-scrub")
            self.assertEqual((r.severity, "--deep" in r.reason), ("info", True))
            self.assertFalse((f.bin / "btrfs.calls").exists())          # without --deep nothing was started
            r = f.run("fs-btrfs-scrub", deep=True)
            self.assertIn("started a background scrub", " ".join(r.evidence))
            self.assertIn("scrub start /", (f.bin / "btrfs.calls").read_text())

    def test_scrub_clean_and_running(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            fresh = self.SCRUB_OK.replace("Mon Dec  1 10:00:00 2026", time.strftime("%a %b %e %H:%M:%S %Y"))
            btrfs_stub(f, **{"scrub status": (fresh, 0)})
            self.assertEqual(f.run("fs-btrfs-scrub").status, "ok")
            btrfs_stub(f, **{"scrub status": (fresh.replace("finished", "running"), 0)})
            self.assertIn("scrub running", f.run("fs-btrfs-scrub").evidence[0])

    def test_qgroup(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            btrfs_stub(f, **{"qgroup show": ("ERROR: can't list qgroups: quotas not enabled", 1)})
            self.assertIn("quotas are not enabled", f.run("fs-btrfs-qgroup").reason)
            btrfs_stub(f, **{"qgroup show": ("WARNING: qgroup data inconsistent, rescan recommended\nqgroupid rfer excl", 0)})
            self.assertEqual(f.run("fs-btrfs-qgroup").status, "issue")

    def test_timers(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            f.put("/run/systemd/system/.k")
            f.says("systemctl", "disabled", 1)
            r = f.run("fs-btrfs-timers")
            self.assertEqual((r.status, r.data["units"]), ("issue", ["btrfs-scrub@-.timer", "sunshine-btrfs-balance.timer"]))
            f.says("systemctl", "enabled", 0)
            self.assertEqual(f.run("fs-btrfs-timers").status, "ok")

    def test_snapshots(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            btrfs_stub(f, **{"subvolume list": ("ID 258 gen 9 top level 5 path .snapshots/1/snapshot\nID 259 gen 10 top level 5 path .snapshots/2/snapshot", 0)})
            self.assertEqual(f.run("fs-btrfs-snapshots").evidence, ["/: 2 snapshot(s)"])


class Frag(unittest.TestCase):
    def setup(self, f, rota, snaps):
        f.mounts(ROOT_BTRFS)
        f.put("/proc/self/mounts", ROOT_BTRFS + "\n")
        f.put("/dev/sda2")
        f.says("lsblk", lsblk(rota))
        img = f.root / "var/lib/libvirt/images"
        img.mkdir(parents=True)
        for i in range(4):
            with open(img / f"vm{i}.qcow2", "wb") as h:
                h.truncate(2 * 2**30)
        f.tool("filefrag", 'for f; do echo "$f: 900 extents found"; done')
        btrfs_stub(f, **{"subvolume list": ("\n".join(f"ID {i} gen 1 top level 5 path s{i}" for i in range(snaps)), 0)})

    def test_hdd_with_snapshots_warns_and_needs_confirmation(self):
        with Fake() as f:
            self.setup(f, "1", 3)
            r = f.run("fs-fragmentation")
            self.assertEqual(r.status, "issue")
            self.assertIn("4 of 4 sampled large files are fragmented (100%)", r.reason)
            steps = engine.select(only=["fs-fragmentation"])[0].plan(f.ctx(), r)
            self.assertEqual(steps[0].argv[:3], ["btrfs", "filesystem", "defragment"])
            self.assertTrue(steps[0].risky)
            self.assertIn("3 snapshot(s) exist", steps[0].why)
            self.assertIn("un-shares extents", steps[0].why)

    def test_ssd_is_not_offered_defrag(self):
        with Fake() as f:
            self.setup(f, "0", 0)
            r = f.run("fs-fragmentation")
            self.assertEqual((r.status, r.auto), ("issue", False))
            self.assertTrue(any("SSD/NVMe" in e for e in r.evidence))

    def test_few_fragmented_is_ok(self):
        with Fake() as f:
            self.setup(f, "1", 0)
            f.tool("filefrag", 'for f; do echo "$f: 3 extents found"; done')
            self.assertEqual(f.run("fs-fragmentation").status, "ok")


class ExtVfat(unittest.TestCase):
    DUMP = ("Filesystem state:         not clean\nFS Error count:           4\nLast checked:             Mon Dec  1 10:00:00 2026\nMount count:              12\nMaximum mount count:      -1")

    def test_ext_not_clean_schedules_a_check(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            f.says("dumpe2fs", self.DUMP)
            r = f.run("fs-ext-state")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            steps = engine.select(only=["fs-ext-state"])[0].plan(f.ctx(), r)
            self.assertEqual(steps[0].argv, ["tune2fs", "-c", "1", "-C", "1", "/dev/sda2"])
            self.assertTrue(steps[0].risky)
            self.assertEqual(steps[0].record["maxmount"], "-1")

    def test_ext_clean(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            f.says("dumpe2fs", self.DUMP.replace("not clean", "clean").replace("4", "0", 1))
            self.assertEqual(f.run("fs-ext-state").status, "ok")

    def test_scheduled_check_has_run_restore(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            f.put("/var/lib/sunshine/health/fsck-scheduled.json", json.dumps({"/dev/sda2": {"maxmount": "-1", "time": time.time() - 86400 * 400}}))
            f.says("dumpe2fs", self.DUMP.replace("not clean", "clean").replace("Dec  1 10:00:00 2026", time.strftime("%b %e %H:%M:%S %Y")).replace("Mon", time.strftime("%a")).replace("4", "0", 1))
            r = f.run("fs-ext-state")
            self.assertEqual((r.status, r.severity), ("issue", "info"))
            self.assertEqual(engine.select(only=["fs-ext-state"])[0].plan(f.ctx(), r)[0].argv, ["tune2fs", "-c", "-1", "/dev/sda2"])

    def test_vfat_dirty_bit_read_from_the_boot_sector(self):
        with Fake() as f:
            f.mounts("/dev/sdb1 /boot/efi vfat ro 0 0")
            sector = bytearray(512)
            sector[0x52:0x5A] = b"FAT32   "
            f.put("/dev/sdb1")
            (f.root / "dev/sdb1").write_bytes(bytes(sector))
            self.assertEqual(f.run("fs-vfat-dirty").status, "ok")
            sector[0x41] = 1
            (f.root / "dev/sdb1").write_bytes(bytes(sector))
            r = f.run("fs-vfat-dirty")
            self.assertEqual(r.status, "issue")
            self.assertIn("dirty bit SET", r.evidence[0])
            steps = engine.select(only=["fs-vfat-dirty"])[0].plan(f.ctx(), r)
            self.assertEqual([s.argv[0] for s in steps], ["umount", "fsck.vfat", "mount"])
            self.assertEqual(steps[1].device, "/dev/sdb1")
            f.mounts("/dev/sdb1 /boot/efi vfat rw 0 0")   # mounted read-write: the kernel's own flag, not a finding
            self.assertEqual(f.run("fs-vfat-dirty").status, "ok")

    def test_xfs(self):
        with Fake() as f:
            f.mounts("/dev/sda2 /data xfs rw 0 0")
            f.says("xfs_db", "actual 900, ideal 100, fragmentation factor 88.89%")
            r = f.run("fs-xfs")
            self.assertEqual(r.status, "issue")
            self.assertIn("88.89%", r.evidence[0])
            f.says("xfs_db", "actual 100, ideal 100, fragmentation factor 1.00%")
            self.assertEqual(f.run("fs-xfs").status, "ok")

    def test_e4defrag_is_deep(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            f.tool("e4defrag")
            self.assertIn("--deep", f.run("fs-ext-fragmentation").reason)


class Drives(unittest.TestCase):
    NVME = {"smart_status": {"passed": True}, "nvme_smart_health_information_log": {"media_errors": 2, "percentage_used": 95, "available_spare": 100, "critical_warning": 0}}

    def test_nvme_media_errors(self):
        with Fake() as f:
            f.says("lsblk", 'NAME="nvme0n1" PATH="/dev/nvme0n1" TYPE="disk" PKNAME="" FSTYPE="" ROTA="0" DISC-GRAN="512" MOUNTPOINT="" MODEL="X"')
            f.says("smartctl", json.dumps(self.NVME))
            r = f.run("fs-drive-health")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            self.assertIn("2 media error(s)", r.reason)
            self.assertIn("95% of rated life used", r.reason)

    def test_ata_pending_sectors_and_failed(self):
        with Fake() as f:
            f.says("lsblk", 'NAME="sda" PATH="/dev/sda" TYPE="disk" PKNAME="" FSTYPE="" ROTA="1" DISC-GRAN="0" MOUNTPOINT="" MODEL="HDD"')
            f.says("smartctl", json.dumps({"smart_status": {"passed": False}, "ata_smart_attributes": {"table": [{"id": 197, "name": "Current_Pending_Sector", "raw": {"value": 8}}]}}))
            r = f.run("fs-drive-health")
            self.assertEqual(r.severity, "critical")
            self.assertIn("Current_Pending_Sector = 8", r.reason)

    def test_vm_and_no_tool(self):
        with Fake() as f:
            self.assertIn("smartctl", f.run("fs-drive-health").reason)
            f.tool("smartctl")
            f.put("/proc/cpuinfo", "flags : hypervisor\n")
            self.assertIn("virtual disks have no SMART", f.run("fs-drive-health").reason)

    def test_unreadable_smart_is_could_not_run_class_not_ok(self):
        with Fake() as f:
            f.says("lsblk", 'NAME="sda" PATH="/dev/sda" TYPE="disk" PKNAME="" FSTYPE="" ROTA="1" DISC-GRAN="0" MOUNTPOINT="" MODEL="HDD"')
            f.says("smartctl", "Smartctl open device: /dev/sda failed: Permission denied", 2)
            r = f.run("fs-drive-health")
            self.assertEqual(r.status, "issue")
            self.assertEqual(r.severity, "info")
            self.assertIn("could not be read", r.reason)

    def test_kernel_log_names_files(self):
        with Fake() as f:
            f.says("journalctl", "BTRFS warning (device sda2): csum failed root 5 ino 257 off 0 csum 0x1 expected csum 0x2 mirror 1\n"
                                 "BTRFS warning (device sda2): checksum error at logical 123 on dev /dev/sda2, physical 4, root 5, inode 257, offset 0, length 4096, links 1 (path: home/ana/vm.img)")
            r = f.run("fs-kernel-log")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            self.assertIn("affected file: home/ana/vm.img", r.evidence)
            f.says("journalctl", "systemd[1]: Started something.")
            self.assertEqual(f.run("fs-kernel-log").status, "ok")

    def test_trim(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS)
            f.says("lsblk", lsblk("1", "0"))
            self.assertIn("rotating disk", f.run("fs-trim").reason)
            f.says("lsblk", lsblk("0", "512"))
            f.says("systemctl", "disabled", 1)
            self.assertEqual(f.run("fs-trim").status, "issue")
            f.says("systemctl", "enabled", 0)
            self.assertEqual(f.run("fs-trim").status, "ok")

    def test_stack_not_applicable(self):
        with Fake() as f:
            f.says("lsblk", lsblk())
            self.assertEqual(f.run("fs-stack").reason, "no LUKS or LVM layer under any device")


class Offline(unittest.TestCase):
    def test_everything_mounted_is_not_applicable_and_says_how(self):
        with Fake(deep=True) as f:
            f.mounts(ROOT_BTRFS)
            f.says("lsblk", lsblk())
            r = f.run("fs-offline-check")
            self.assertEqual(r.status, "not-applicable")
            self.assertIn("every filesystem is mounted", r.reason)
            self.assertIn("sunshine-rescue", r.reason)

    def test_not_deep_says_so(self):
        with Fake() as f:
            self.assertIn("only runs with --deep", f.run("fs-offline-check").reason)

    def unmounted(self, f, fstype="btrfs"):
        f.mounts(ROOT_BTRFS)
        f.says("lsblk", lsblk() + f'NAME="sdb1" PATH="/dev/sdb1" TYPE="part" PKNAME="sdb" FSTYPE="{fstype}" ROTA="1" DISC-GRAN="0" MOUNTPOINT="" MODEL=""')

    def test_unmounted_btrfs_check_readonly_finds_errors(self):
        with Fake(deep=True) as f:
            self.unmounted(f)
            f.says("btrfs", "root 5 inode 257 errors 200, dir isize wrong", 1)
            r = f.run("fs-offline-check")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            self.assertIn("btrfs check --readonly /dev/sdb1", r.evidence[0])
            steps = engine.select(only=["fs-offline-check"])[0].plan(f.ctx(), r)
            self.assertEqual(steps[0].argv, ["btrfs", "check", "--repair", "/dev/sdb1"])
            self.assertEqual((steps[0].typed, steps[0].device, steps[0].risky), ("repair /dev/sdb1", "/dev/sdb1", True))

    def test_unmounted_ext_clean(self):
        with Fake(deep=True) as f:
            self.unmounted(f, "ext4")
            f.tool("e2fsck")
            r = f.run("fs-offline-check")
            self.assertEqual(r.status, "ok")
            self.assertIn("e2fsck -fn /dev/sdb1 found no errors", r.evidence[0])

    def test_repair_refused_on_mounted_device_and_needs_typed_text(self):
        with Fake() as f:
            f.mounts(ROOT_BTRFS, "/dev/sdb1 /mnt btrfs rw 0 0")
            f.tool("btrfs")
            from sunshine_health.core import Step
            rep = type("R", (), {})()
            chk = engine.select(only=["fs-offline-check"])[0]
            res = Result("issue", "x", severity="high", auto=True, data={"items": [{"FSTYPE": "btrfs", "PATH": "/dev/sdb1"}]})
            rep.checks, rep.results = [chk], {chk.id: res}
            out = engine.apply_fixes(f.ctx(), rep, {"yes": True}, lambda *_: None, None, "repair /dev/sdb1")
            self.assertEqual(out[-1]["result"], "skipped")
            self.assertIn("is mounted", out[-1]["why"])
            self.assertFalse((f.bin / "btrfs.calls").exists())
            f.mounts(ROOT_BTRFS)
            out = engine.apply_fixes(f.ctx(), rep, {"yes": True}, lambda *_: None, None, "wrong text")
            self.assertIn("confirmation text", out[-1]["why"])
            out = engine.apply_fixes(f.ctx(), rep, {"yes": True}, lambda *_: None, None, "repair /dev/sdb1")
            self.assertEqual(out[-1]["result"], "fixed")


if __name__ == "__main__":
    unittest.main()
