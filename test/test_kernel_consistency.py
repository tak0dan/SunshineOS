"""2026-12-25: an orphaned /usr/lib/modules/7.3.9-zen1 (no package owns it) sat next to the owned 7.3.10-zen1. Tools that walked every modules directory
copied the 7.3.9 vmlinuz over /boot/vmlinuz-linux-zen, next to a 7.3.10 initramfs: no modules, no NVMe, "disks not found".
No VM, no root: a fake root (SUNSHINE_ROOT), stub pacman/file/lsinitcpio/mkinitcpio. Every test here failed on the code before the fix."""
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

OV = ROOT / "overlay/system"
LIB = OV / "usr/local/lib/sunshine/kernel-dirs.sh"
DOCTOR = (ROOT / "profile/airootfs/usr/local/bin/sunshine-doctor").read_text()
OLD, NEW = "7.3.9-zen1-1-zen", "7.3.10-zen1-1-zen"


class Tree(StubCase):
    def setUp(self):
        super().setUp()
        self.r = self.d / "root"
        self.owned = self.d / "owned"
        self.owned.write_text("")
        # pacman -r ROOT -Qqo PATH: owned when PATH is listed; "file" reads "KERNEL <version>"; lsinitcpio -a reads "INITRD <version>"
        self.stub("pacman", f'[ "$3" = -Qqo ] && grep -qxF -- "$4" {self.owned}')
        self.stub("file", 'echo "Linux kernel x86 boot executable bzImage, version $(awk \'{print $2}\' "${@: -1}") (linux@archlinux) #1"')
        self.stub("lsinitcpio", '[ "$1" = -a ] && echo "==> Kernel: $(awk \'{print $2}\' "$2")"; exit 0')
        self.stub("mkinitcpio", 'out=; while [ $# -gt 0 ]; do case $1 in -k) v=$2; shift;; -g) out=$2; shift;; esac; shift; done; echo "INITRD $v" > "$out"')

    def kernel(self, ver, base="linux-zen", own=True, body=None):
        d = f"root/usr/lib/modules/{ver}"
        self.write(f"{d}/pkgbase", base + "\n")
        self.write(f"{d}/vmlinuz", body or f"KERNEL {ver}\n")
        if own:
            with self.owned.open("a") as f:
                f.write(f"{self.d}/{d}/vmlinuz\n")

    def boot(self, name, text):
        self.write(f"root/boot/{name}", text)

    def incident(self):
        """the owner's laptop: owned 7.3.10, a newer-looking orphan 7.3.9, /boot kernel stale, initramfs for 7.3.10"""
        self.kernel(NEW)
        self.kernel(OLD, own=False)
        self.boot("vmlinuz-linux-zen", f"KERNEL {OLD}\n")
        self.boot("initramfs-linux-zen.img", f"INITRD {NEW}\n")

    def lib(self, code, **env):
        return self.bash("-c", f". {LIB}\n{code}", SUNSHINE_ROOT=str(self.r), **env)

    def read(self, name):
        return (self.r / "boot" / name).read_text()


class Dirs(Tree):
    def test_the_directory_pacman_owns_wins_over_an_orphan(self):
        self.incident()
        out = self.lib('sk_dirs "$SUNSHINE_ROOT"').stdout
        self.assertEqual(out, f"{NEW}\tlinux-zen\n")

    def test_not_the_newest_by_date_nor_the_last_listed(self):
        self.incident()
        import os
        os.utime(self.r / "usr/lib/modules" / OLD / "vmlinuz", (9e9 - 1, 9e9 - 1))     # the orphan is the newest file on disk
        self.assertEqual(self.lib('sk_dirs "$SUNSHINE_ROOT"').stdout, f"{NEW}\tlinux-zen\n")

    def test_a_kernel_nobody_owns_keeps_its_newest_version(self):
        self.kernel("6.1.0", base="linux-mine", own=False)
        self.kernel("6.2.0", base="linux-mine", own=False)
        self.assertEqual(self.lib('sk_dirs "$SUNSHINE_ROOT"').stdout, "6.2.0\tlinux-mine\n")

    def test_one_line_per_package_and_version_sort_not_text_sort(self):
        self.kernel("6.9.1", base="linux")
        self.kernel("6.10.2", base="linux", own=False)
        self.kernel("6.6.1", base="linux-lts")
        self.assertEqual(self.lib('sk_dirs "$SUNSHINE_ROOT"').stdout, "6.9.1\tlinux\n6.6.1\tlinux-lts\n")


class Verify(Tree):
    def test_stale_kernel_next_to_a_new_initramfs_is_found(self):
        self.incident()
        self.assertEqual(self.lib('sk_verify "$SUNSHINE_ROOT"').stdout, f"linux-zen\tkernel\t{OLD}\t{NEW}\n")

    def test_initramfs_of_another_version_is_found_including_the_fallback(self):
        self.kernel(NEW)
        self.boot("vmlinuz-linux-zen", f"KERNEL {NEW}\n")
        self.boot("initramfs-linux-zen.img", f"INITRD {OLD}\n")
        self.boot("initramfs-linux-zen-fallback.img", f"INITRD {OLD}\n")
        self.assertEqual(self.lib('sk_verify "$SUNSHINE_ROOT"').stdout,
                         f"linux-zen\tinitramfs\t{OLD}\t{NEW}\nlinux-zen\tfallback\t{OLD}\t{NEW}\n")

    def test_consistent_files_are_silent(self):
        self.kernel(NEW)
        self.boot("vmlinuz-linux-zen", f"KERNEL {NEW}\n")
        self.boot("initramfs-linux-zen.img", f"INITRD {NEW}\n")
        self.assertEqual(self.lib('sk_verify "$SUNSHINE_ROOT"').stdout, "")

    def test_fix_rewrites_beside_and_never_writes_the_orphan(self):
        self.incident()
        self.lib(f'sk_fix {NEW} linux-zen kernel "$SUNSHINE_ROOT"')
        self.assertEqual(self.read("vmlinuz-linux-zen"), f"KERNEL {NEW}\n")
        self.assertEqual(sorted(p.name for p in (self.r / "boot").iterdir()), ["initramfs-linux-zen.img", "vmlinuz-linux-zen"])  # no temp file left
        self.boot("initramfs-linux-zen.img", f"INITRD {OLD}\n")
        self.lib(f'sk_fix {NEW} linux-zen initramfs "$SUNSHINE_ROOT"')
        self.assertEqual(self.read("initramfs-linux-zen.img"), f"INITRD {NEW}\n")

    def test_a_failed_rebuild_keeps_the_old_file(self):
        self.incident()
        self.stub("mkinitcpio", "exit 1")
        self.boot("initramfs-linux-zen.img", f"INITRD {OLD}\n")
        self.assertNotEqual(self.lib(f'sk_fix {NEW} linux-zen initramfs "$SUNSHINE_ROOT"').returncode, 0)
        self.assertEqual(self.read("initramfs-linux-zen.img"), f"INITRD {OLD}\n")


class Doctor(Tree):
    def doctor(self, fix):
        func = re.search(r"^boot_kernels\(\) \{.*?^\}$", DOCTOR, re.M | re.S).group(0)
        code = (f'. {LIB}\nok() {{ echo "ok $*"; }}; bad() {{ echo "bad $*"; }}; fx() {{ echo "fixed $*"; }}\nFIX={fix}; nk=0\n{func}\nboot_kernels')
        return self.bash("-c", code, SUNSHINE_ROOT=str(self.r)).stdout

    def test_it_reports_the_stale_kernel_and_leaves_it_without_fix(self):
        self.incident()
        out = self.doctor(0)
        self.assertIn(f"differs from the installed kernel {NEW}", out)
        self.assertEqual(self.read("vmlinuz-linux-zen"), f"KERNEL {OLD}\n")

    def test_fix_installs_the_owned_kernel_never_the_orphan(self):
        self.incident()
        out = self.doctor(1)
        self.assertIn("fixed vmlinuz-linux-zen rewritten", out)
        self.assertEqual(self.read("vmlinuz-linux-zen"), f"KERNEL {NEW}\n")
        self.assertNotIn("bad", self.doctor(0))                     # and the next run is clean

    def test_it_reports_and_rebuilds_an_initramfs_built_for_another_version(self):
        self.kernel(NEW)
        self.boot("vmlinuz-linux-zen", f"KERNEL {NEW}\n")
        self.boot("initramfs-linux-zen.img", f"INITRD {OLD}\n")
        self.assertIn(f"was built for {OLD}, the installed kernel is {NEW}", self.doctor(0))
        self.doctor(1)
        self.assertEqual(self.read("initramfs-linux-zen.img"), f"INITRD {NEW}\n")


class Hook(Tree):
    def test_state_hook_marks_a_mismatch(self):
        self.incident()
        r = self.bash(str(OV / "usr/local/bin/sunshine-state-hook"), SUNSHINE_ROOT=str(self.r))
        self.assertIn(f"kernel-linux-zen({OLD},want:{NEW})", (self.r / "var/lib/sunshine/initramfs_error").read_text())
        self.assertEqual(r.returncode, 0)
        self.boot("vmlinuz-linux-zen", f"KERNEL {NEW}\n")
        self.bash(str(OV / "usr/local/bin/sunshine-state-hook"), SUNSHINE_ROOT=str(self.r))
        self.assertFalse((self.r / "var/lib/sunshine/initramfs_error").exists())


class Rebuild(Tree):
    def test_boot_rebuild_copies_the_owned_kernel_whatever_the_glob_order(self):
        self.incident()
        r = self.bash(str(ROOT / "pkgs/sunshine-boot-rebuild/sunshine-boot-rebuild"), SUNSHINE_ROOT=str(self.r))
        self.assertEqual(self.read("vmlinuz-linux-zen"), f"KERNEL {NEW}\n", r.stdout + r.stderr)
        self.assertEqual(self.read("initramfs-linux-zen.img"), f"INITRD {NEW}\n")


class GrubEntries(Tree):
    SCRIPT = ROOT / "profile/airootfs/etc/grub.d/09_sunshine_kernelcheck"

    def mk(self, **env):
        self.write("flavor", "sunshine\n")
        return self.bash(str(self.SCRIPT), SUNSHINE_ROOT=str(self.r), SUNSHINE_LIB=str(LIB.parent), SUNSHINE_FLAVOR=str(self.d / "flavor"), GRUB_DEVICE_UUID="ABCD", **env)

    def test_a_wrong_kernel_is_repaired_before_grub_lists_it_and_nothing_is_printed(self):
        self.incident()
        r = self.mk()
        self.assertEqual(self.read("vmlinuz-linux-zen"), f"KERNEL {NEW}\n")
        self.assertEqual(r.stdout, "")        # stdout is pasted into grub.cfg

    def test_an_entry_that_cannot_be_repaired_is_never_the_default(self):
        self.incident()
        self.kernel("6.6.1", base="linux-lts")
        self.boot("vmlinuz-linux-lts", "KERNEL 6.6.1\n"); self.boot("initramfs-linux-lts.img", "INITRD 6.6.1\n")
        self.boot("initramfs-linux-zen.img", f"INITRD {OLD}\n")
        self.stub("mkinitcpio", "exit 1")
        r = self.mk()
        self.assertIn('set default="gnulinux-advanced-ABCD>gnulinux-6.6.1-advanced-ABCD"', r.stdout)
        self.assertIn("sunshine-doctor --fix", r.stderr)

    def test_without_submenu_the_id_has_no_prefix(self):
        self.incident()
        self.kernel("6.6.1", base="linux-lts")
        self.boot("vmlinuz-linux-lts", "KERNEL 6.6.1\n"); self.boot("initramfs-linux-lts.img", "INITRD 6.6.1\n")
        self.boot("initramfs-linux-zen.img", f"INITRD {OLD}\n")
        self.stub("mkinitcpio", "exit 1")
        self.assertIn('set default="gnulinux-6.6.1-advanced-ABCD"', self.mk(GRUB_DISABLE_SUBMENU="y").stdout)

    def test_a_plain_arch_box_is_left_alone(self):
        self.incident()
        r = self.bash(str(self.SCRIPT), SUNSHINE_ROOT=str(self.r), SUNSHINE_FLAVOR=str(self.d / "none"))
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertEqual(self.read("vmlinuz-linux-zen"), f"KERNEL {OLD}\n")


class NoMtimeGuessing(unittest.TestCase):
    def test_no_tool_picks_a_kernel_by_date_or_takes_every_modules_directory(self):
        bad = []
        for base in ("overlay", "profile/airootfs/usr/local/bin", "profile/airootfs/etc/grub.d", "pkgs/sunshine-boot-rebuild", "tools"):
            for p in (ROOT / base).rglob("*"):
                if p.is_file() and p.stat().st_size < 400_000 and "__pycache__" not in str(p):
                    try:
                        t = p.read_text()
                    except UnicodeDecodeError:
                        continue
                    if re.search(r"ls -t[a-z]* /usr/lib/modules", t):
                        bad.append(str(p.relative_to(ROOT)))
        self.assertEqual(bad, [])


class Packaging(unittest.TestCase):
    def test_the_library_and_the_grub_script_are_packaged(self):
        stage = (ROOT / "tools/stage-base.sh").read_text()
        self.assertIn("kernel-dirs.sh", stage)
        self.assertIn("09_sunshine_kernelcheck", stage)
        self.assertIn("09_sunshine_kernelcheck", (ROOT / "pkgs/sunshine-base/PKGBUILD").read_text())


if __name__ == "__main__":
    unittest.main()
