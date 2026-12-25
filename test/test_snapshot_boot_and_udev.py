"""2026-12-25 snapshot boot (read-only root, grub-btrfs): units that need a writable root must say why they do nothing instead of failing,
and 60-sunshine-ioschedulers.rules must match disks only (a partition has no queue/scheduler: udev logged an error for every nvme partition).
No VM, no root."""
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

OV = ROOT / "overlay/system"
PERF = (OV / "usr/local/bin/sunshine-performance").read_text()
MIG = OV / "usr/share/sunshine/migrations/0028-ioscheduler-rule-disks-only.sh"
OLD_RULES = '''ACTION=="add|change", KERNEL=="nvme[0-9]*n[0-9]*", ATTR{queue/scheduler}="none"
ACTION=="add|change", KERNEL=="sd[a-z]*|mmcblk[0-9]*", ATTR{queue/rotational}=="0", ATTR{queue/scheduler}="mq-deadline"
ACTION=="add|change", KERNEL=="sd[a-z]*", ATTR{queue/rotational}=="1", ATTR{queue/scheduler}="bfq"
'''


def heredoc_rules(var):
    m = re.search(r'cat > "\$%s" <<\'(\w+)\'\n(.*?)\n\1\n' % var, PERF, re.S)
    return m.group(2).splitlines()


class UdevRules(StubCase):
    def test_every_rule_that_sets_a_queue_attribute_is_limited_to_disks(self):
        for var in ("F_UDEV", "F_WB", "F_ZRAM_RULE"):
            for line in heredoc_rules(var):
                if "ATTR{queue/" in line.split("==")[-1] or 'ATTR{queue/scheduler}=' in line or "bdi/" in line:
                    self.assertIn('ENV{DEVTYPE}=="disk"', line, f"{var}: {line}")

    def test_the_scheduler_rules_name_the_block_subsystem(self):
        for line in heredoc_rules("F_UDEV"):
            self.assertIn('SUBSYSTEM=="block"', line)

    def test_migration_rewrites_exactly_the_old_text(self):
        f = self.write("root/etc/udev/rules.d/60-sunshine-ioschedulers.rules", OLD_RULES)
        r = self.bash(str(MIG), SUNSHINE_ROOT=str(self.d / "root"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(f.read_text().splitlines(), [ln for ln in heredoc_rules("F_UDEV")])

    def test_migration_leaves_an_edited_file_and_is_idempotent(self):
        f = self.write("root/etc/udev/rules.d/60-sunshine-ioschedulers.rules", OLD_RULES + "# mine\n")
        self.bash(str(MIG), SUNSHINE_ROOT=str(self.d / "root"))
        self.assertTrue(f.read_text().endswith("# mine\n") and 'DEVTYPE' not in f.read_text())
        f.write_text(OLD_RULES)
        self.bash(str(MIG), SUNSHINE_ROOT=str(self.d / "root"))
        once = f.read_text()
        self.bash(str(MIG), SUNSHINE_ROOT=str(self.d / "root"))
        self.assertEqual(f.read_text(), once)


class HookRun(StubCase):
    def run_hook(self, opts):
        self.write("root/var/lib/sunshine/flavor", "sunshine\n")
        marker = self.d / "ran"
        r = subprocess.run(["sh", str(OV / "usr/local/lib/sunshine/hook-run"), "care-boot-ok", "--", "touch", str(marker)],
                           env={"PATH": "/usr/bin:/bin", "SUN_ROOT": str(self.d / "root"), "SUN_ROOT_OPTIONS": opts}, capture_output=True, text=True)
        return r, marker

    def test_a_read_only_snapshot_boot_skips_with_a_note_and_succeeds(self):
        r, marker = self.run_hook("ro,relatime,subvol=/@/.snapshots/7/snapshot")
        self.assertEqual(r.returncode, 0)
        self.assertFalse(marker.exists())
        self.assertIn("read-only", r.stderr)
        self.assertIn("snapshot", r.stderr)

    def test_a_writable_system_runs_the_command(self):
        r, marker = self.run_hook("rw,relatime,subvol=/@")
        self.assertEqual(r.returncode, 0)
        self.assertTrue(marker.exists())


class BootGuard(StubCase):
    def guard(self, cmd, fsroot):
        self.write("root/boot/efi/sunshine/bootstate", "")
        self.stub("grub-editenv", 'echo "sun_state=try1"; echo "sun_bootid=old"')
        self.stub("findmnt", f'case "$*" in *FSROOT*) echo {fsroot};; *OPTIONS*) echo ro,relatime;; esac')
        return self.bash(str(OV / "usr/local/bin/sunshine-bootguard"), cmd, SUNSHINE_ROOT=str(self.d / "root"))

    def test_confirm_on_a_snapshot_explains_and_succeeds(self):
        r = self.guard("confirm", "/@/.snapshots/7/snapshot")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("snapshot", r.stdout)

    def test_deadline_on_a_snapshot_explains_and_succeeds(self):
        r = self.guard("deadline", "/@/.snapshots/7/snapshot")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("snapshot", r.stdout)
