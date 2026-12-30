# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Per-check tests on fake roots: the ok, issue and not-applicable paths, with the reasoning text asserted."""
import json
import os
import unittest

from helpers import Fake


class Packages(unittest.TestCase):
    def test_lock(self):
        with Fake() as f:
            f.says("pacman", "x")
            self.assertIn("no lock file", f.run("pacman-lock").reason)
            f.put("/var/lib/pacman/db.lck")
            f.tool("pgrep", "exit 1")
            r = f.run("pacman-lock")
            self.assertEqual((r.status, r.severity, r.auto), ("issue", "high", True))
            self.assertIn("no pacman process is running", r.reason)
            f.tool("pgrep", "exit 0")
            self.assertEqual(f.run("pacman-lock").status, "ok")

    def test_pacman_missing_is_not_applicable_with_reason(self):
        with Fake() as f:
            r = f.run("pacman-lock")
            self.assertEqual(r.status, "not-applicable")
            self.assertIn("pacman is not installed", r.reason)

    def test_conf_holdpkg(self):
        with Fake() as f:
            f.tool("pacman"); f.tool("pacman-conf")
            f.put("/etc/pacman.conf", "[options]\nHoldPkg = pacman glibc\n")
            r = f.run("pacman-conf")
            self.assertEqual(r.status, "issue")
            self.assertIn("grub", r.reason)
            f.put("/etc/pacman.conf", "[options]\nHoldPkg = pacman glibc mkinitcpio grub btrfs-progs sunshine-base\n")
            self.assertEqual(f.run("pacman-conf").status, "ok")

    def test_deps_success_message_is_not_a_problem(self):
        with Fake() as f:
            f.says("pacman", "No database errors have been found!")
            self.assertEqual(f.run("pacman-deps").status, "ok")
            f.says("pacman", "error: missing dependency foo of bar", 1)
            r = f.run("pacman-deps")
            self.assertEqual((r.status, r.evidence), ("issue", ["error: missing dependency foo of bar"]))

    def test_mirrors(self):
        with Fake() as f:
            f.tool("pacman")
            f.put("/etc/pacman.d/mirrorlist", "#Server = https://a/$repo\n")
            self.assertIn("no active Server", f.run("mirrors").reason)
            f.put("/etc/pacman.d/mirrorlist", "Server = https://a/$repo\nServer = https://b\n")
            self.assertIn("2 active", f.run("mirrors").reason)

    def test_pacnew_and_partial(self):
        with Fake() as f:
            f.tool("pacman")
            f.put("/etc/ssh/sshd_config.pacnew")
            r = f.run("pacnew")
            self.assertEqual(r.status, "issue")
            self.assertTrue(any("sshd_config.pacnew" in e for e in r.evidence))
            f.put("/var/lib/sunshine/partial_upgrade")
            self.assertEqual(f.run("partial-upgrade").severity, "high")

    def test_orphans_ignore_held(self):
        with Fake() as f:
            f.says("pacman", "grub\nleftover")
            r = f.run("orphans")
            self.assertEqual(r.status, "issue")
            self.assertIn("leftover", r.evidence[0])
            self.assertNotIn("grub", r.evidence[0])

    def test_repo_order_runs_the_shared_module(self):
        with Fake() as f:
            f.tool("pacman")
            self.assertIn("not installed", f.run("repo-order").reason)
            f.put("/usr/lib/sunshine/repo_order.py")
            f.tool("python3", "exit 1")
            self.assertEqual(f.run("repo-order").status, "issue")
            f.tool("python3", "exit 0")
            self.assertEqual(f.run("repo-order").status, "ok")

    def test_family_repos_names_what_the_sun_wants_and_pacman_conf_lacks(self):
        with Fake() as f:
            f.tool("pacman")
            f.put("/usr/lib/sunshine/repo_order.py")
            f.put("/etc/pacman.conf", "[core]\nInclude = m\n[sunshine]\nServer = s\n")
            f.tool("python3", "printf 'sunshine-ferum sunshine-sangvine sunshine\\tferum'")
            r = f.run("family-repos")
            self.assertEqual(r.status, "issue"); self.assertIn("sunshine-ferum", r.reason)
            f.put("/etc/pacman.conf", "[core]\nInclude = m\n[sunshine-ferum]\nServer = s\n[sunshine]\nServer = s\n")
            self.assertEqual(f.run("family-repos").status, "ok")
            f.tool("python3", "printf 'sunshine sunshine-ferum sunshine-sangvine\\t'")
            f.put("/etc/pacman.conf", "[core]\nInclude = m\n[sunshine]\nServer = s\n")
            self.assertEqual(f.run("family-repos").status, "ok")      # a Sun that names nothing needs nothing

    def test_changed_files_is_deep_only(self):
        with Fake() as f:
            f.tool("pacman")
            r = f.run("changed-files")
            self.assertEqual(r.status, "not-applicable")
            self.assertIn("--deep", r.reason)
            f.says("pacman", "warning: glibc: /usr/lib/libc.so.6 (No such file or directory)")
            r = f.run("changed-files", deep=True)
            self.assertEqual((r.status, r.data["pkgs"]), ("issue", ["glibc"]))


class Boot(unittest.TestCase):
    def test_initramfs(self):
        with Fake() as f:
            f.put("/usr/lib/modules/6.10.1/pkgbase", "linux\n")
            r = f.run("initramfs")
            self.assertEqual((r.status, r.severity), ("issue", "critical"))
            self.assertIn("/boot/initramfs-linux.img", r.evidence)
            f.put("/boot/vmlinuz-linux", "k"); f.put("/boot/initramfs-linux.img", "i")
            self.assertEqual(f.run("initramfs").status, "ok")

    def test_stale_kernel_image_is_reinstalled_then_initramfs_rebuilt(self):
        from sunshine_health import engine
        with Fake() as f:
            f.put("/usr/lib/modules/6.10.1/pkgbase", "linux\n")
            f.put("/boot/vmlinuz-linux", "k"); f.put("/boot/initramfs-linux.img", "i")
            f.tool("pacman", 'echo "linux 6.10.1-1"')
            f.tool("file", 'echo "Linux kernel x86 boot executable bzImage, version 6.9.0-arch1-1 (x) #1"')
            r = f.run("initramfs")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            steps = engine.select(only=["initramfs"])[0].plan(f.ctx(), r)
            self.assertEqual([s.argv[:3] for s in steps], [["pacman", "-S", "--noconfirm"], ["mkinitcpio", "-P"]])
            self.assertEqual(steps[0].argv[3:], ["linux"])
            f.tool("file", 'echo "Linux kernel x86 boot executable bzImage, version 6.10.1 (x) #1"')
            self.assertEqual(f.run("initramfs").status, "ok")

    def test_orphaned_module_directory_does_not_decide_which_kernel_is_installed(self):
        """2026-12-25: 7.3.9 (no package owns it) sorted after 7.3.10, so it won and a stale /boot kernel looked healthy"""
        with Fake() as f:
            for v in ("7.3.10-zen1-1-zen", "7.3.9-zen1-1-zen"):
                f.put(f"/usr/lib/modules/{v}/pkgbase", "linux-zen\n")
                f.put(f"/usr/lib/modules/{v}/vmlinuz", "k")
            f.put("/boot/vmlinuz-linux-zen", "k"); f.put("/boot/initramfs-linux-zen.img", "i")
            f.tool("pacman", '[ "$1" = -Qqo ] && case "$2" in *7.3.10*) echo linux-zen;; *) exit 1;; esac')
            f.tool("file", 'echo "Linux kernel x86 boot executable bzImage, version 7.3.9-zen1-1-zen (x) #1"')
            r = f.run("initramfs")
            self.assertEqual((r.status, r.severity), ("issue", "high"))
            self.assertTrue(any("7.3.10-zen1-1-zen" in e for e in r.evidence), r.evidence)

    def test_initramfs_built_for_another_kernel_version_is_an_issue(self):
        with Fake() as f:
            f.put("/usr/lib/modules/7.3.10-zen1-1-zen/pkgbase", "linux-zen\n")
            f.put("/boot/vmlinuz-linux-zen", "k"); f.put("/boot/initramfs-linux-zen.img", "i")
            f.tool("file", 'echo "Linux kernel x86 boot executable bzImage, version 7.3.10-zen1-1-zen (x) #1"')
            f.tool("lsinitcpio", 'echo "==> Kernel: 7.3.9-zen1-1-zen"')
            r = f.run("initramfs")
            self.assertEqual(r.status, "issue")
            self.assertTrue(any("built for 7.3.9-zen1-1-zen" in e for e in r.evidence), r.evidence)
            f.tool("lsinitcpio", 'echo "==> Kernel: 7.3.10-zen1-1-zen"')
            self.assertEqual(f.run("initramfs").status, "ok")

    def test_fstab(self):
        with Fake() as f:
            f.put("/etc/fstab", "UUID=abc / ext4 defaults 0 1\nUUID=zzz /data ext4 nofail 0 2\n")
            r = f.run("fstab")
            self.assertEqual(r.status, "issue")
            self.assertIn("UUID=abc", r.evidence[0])
            f.put("/dev/disk/by-uuid/abc")
            self.assertEqual(f.run("fstab").status, "ok")

    def test_secure_boot_and_esp_not_applicable_on_bios(self):
        with Fake() as f:
            for cid in ("esp", "secure-boot"):
                r = f.run(cid)
                self.assertEqual(r.status, "not-applicable")
                self.assertIn("BIOS", r.reason)

    def test_microcode_vm_and_missing(self):
        with Fake() as f:
            f.tool("pacman", "exit 1")
            self.assertEqual(f.run("microcode").status, "issue")
            f.put("/proc/cpuinfo", "vendor_id : GenuineIntel\nflags : hypervisor\n")
            self.assertIn("virtual machine", f.run("microcode").reason)

    def test_grub_btrfs_not_btrfs(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / ext4 rw 0 0")
            self.assertEqual(f.run("grub-btrfs").reason, "the root filesystem is ext4, not Btrfs")


class System(unittest.TestCase):
    def test_disk_space(self):
        with Fake() as f:
            f.says("df", "Filesystem Type 1-blocks Used Available Capacity Mounted on\n/dev/sda2 ext4 100000000000 96000000000 4000000000 96% /")
            r = f.run("disk-space")
            self.assertEqual((r.status, r.severity), ("issue", "medium"))
            self.assertIn("96% used", r.evidence[0])
            f.says("df", "Filesystem Type 1-blocks Used Available Capacity Mounted on\n/dev/sda2 ext4 100 10 90 10% /")
            self.assertEqual(f.run("disk-space").status, "ok")
            # A source name with spaces (external drives report "<missing disk>") must not shift the columns.
            f.says("df", "Filesystem Type 1-blocks Used Available Capacity Mounted on\n/dev/sda2 ext4 100 10 90 10% /\n<missing disk> btrfs 230854492160 37801119744 191833321472 17% /run/media/sunshine/disk")
            r = f.run("disk-space")
            self.assertEqual(r.status, "ok")
            self.assertIn("/run/media/sunshine/disk: 17%", " ".join(r.evidence))

    def test_memory_and_hibernation(self):
        with Fake() as f:
            f.put("/proc/meminfo", "MemTotal: 8000000 kB\nMemAvailable: 200000 kB\nSwapTotal: 0 kB\n")
            self.assertEqual(f.run("memory").status, "issue")
            self.assertEqual(f.run("hibernation").status, "not-applicable")
            f.put("/proc/cmdline", "root=/dev/sda2 resume=/dev/sda3\n")
            f.put("/proc/swaps", "Filename Type Size Used Priority\n/dev/sda3 partition 4000000 0 -2\n")
            r = f.run("hibernation")
            self.assertEqual(r.status, "issue")
            self.assertIn("smaller than RAM", r.reason)

    def test_failed_units_and_time(self):
        with Fake() as f:
            f.put("/run/systemd/system/.keep")
            f.says("systemctl", "foo.service loaded failed failed Foo", 0)
            r = f.run("failed-units")
            self.assertEqual((r.status, r.evidence), ("issue", ["foo.service"]))
            f.tool("timedatectl", "echo NTP=yes; echo NTPSynchronized=no")
            self.assertEqual(f.run("time-sync").severity, "low")
            f.tool("timedatectl", "echo NTP=yes; echo NTPSynchronized=yes")
            self.assertEqual(f.run("time-sync").status, "ok")

    def test_systemd_not_running(self):
        with Fake() as f:
            r = f.run("failed-units")
            self.assertEqual(r.status, "not-applicable")
            self.assertIn("systemd is not the running init system", r.reason)

    def test_display_manager(self):
        with Fake() as f:
            self.assertIn("text-only", f.run("display-manager").reason)
            (f.root / "etc/systemd/system").mkdir(parents=True)
            os.symlink("/usr/lib/systemd/system/sddm.service", f.root / "etc/systemd/system/display-manager.service")
            r = f.run("display-manager")
            self.assertEqual((r.status, r.severity), ("issue", "high"))

    def test_readonly_root(self):
        with Fake() as f:
            f.mounts("/dev/sda2 / btrfs ro,relatime 0 0")
            self.assertEqual(f.run("readonly-root").severity, "critical")
            f.mounts("/dev/sda2 / btrfs rw,relatime 0 0")
            self.assertEqual(f.run("readonly-root").status, "ok")

    def test_user_files(self):
        with Fake() as f:
            self.assertIn("no human user", f.run("user-files").reason)
            f.put("/etc/passwd", "root:x:0:0::/root:/bin/bash\nana:x:1000:1000::/home/ana:/bin/bash\n")
            self.assertEqual(f.run("user-files").status, "issue")
            (f.root / "home/ana").mkdir(parents=True)
            self.assertEqual(f.run("user-files").status, "ok")


class Graphics(unittest.TestCase):
    LSPCI = ("00:02.0 VGA compatible controller [0300]: Intel Corporation UHD [8086:3e9b]\n\tKernel driver in use: i915\n\n"
             "01:00.0 3D controller [0302]: NVIDIA Corporation GP107M [10de:1c8c]\n\tKernel driver in use: nouveau")

    def test_nvidia_not_applicable_reason(self):
        with Fake() as f:
            f.says("lspci", "00:02.0 VGA compatible controller [0300]: Intel Corporation UHD [8086:3e9b]\n\tKernel driver in use: i915")
            r = f.run("nvidia")
            self.assertEqual((r.status, r.reason), ("not-applicable", "no NVIDIA GPU detected"))
            self.assertEqual(f.run("hybrid-graphics").status, "not-applicable")

    def test_real_lspci_nnk_hybrid_gtx1650ti(self):
        real = ("00:02.0 VGA compatible controller [0300]: Intel Corporation CometLake-H GT2 [UHD Graphics] [8086:9bc4] (rev 05)\n"
                "\tSubsystem: Lenovo Device [17aa:22c0]\n\tKernel driver in use: i915\n\tKernel modules: i915\n"
                "01:00.0 3D controller [0302]: NVIDIA Corporation TU117M [GeForce GTX 1650 Ti Mobile] [10de:1f95] (rev a1)\n"
                "\tSubsystem: Lenovo Device [17aa:22c0]\n\tKernel driver in use: nouveau\n\tKernel modules: nouveau\n")
        with Fake() as f:
            f.says("lspci", real)
            f.tool("pacman", "exit 1")
            r = f.run("nvidia")
            self.assertNotEqual(r.status, "not-applicable")
            self.assertIn("nouveau", r.reason)
            self.assertIn("2 GPU(s)", f.run("gpu-driver").reason)

    def test_no_lspci(self):
        with Fake() as f:
            self.assertIn("lspci is not installed", f.run("gpu-driver").reason)

    def test_hybrid_with_nouveau(self):
        with Fake() as f:
            f.says("lspci", self.LSPCI)
            f.tool("pacman", "exit 1")
            r = f.run("nvidia")
            self.assertEqual(r.status, "issue")
            self.assertIn("nouveau", r.reason)
            self.assertEqual(f.run("hybrid-graphics").status, "issue")
            self.assertIn("2 GPU(s)", f.run("gpu-driver").reason)

    def test_gpu_without_driver(self):
        with Fake() as f:
            f.says("lspci", "00:02.0 VGA compatible controller [0300]: Intel Corporation UHD [8086:3e9b]")
            self.assertEqual(f.run("gpu-driver").status, "issue")


class Sun(unittest.TestCase):
    def test_sun_checks(self):
        with Fake() as f:
            r = f.run("sirius-nix")
            self.assertEqual(r.status, "not-applicable")
            self.assertIn("no sun recorded", r.reason)
            f.put("/var/lib/sunshine/flavor", "priorus\n")
            self.assertIn("'priorus', these checks are for sirius", f.run("sirius-nix").reason)
            f.put("/etc/os-release", 'VARIANT_ID=sirius\n')
            r = f.run("sun-identity")
            self.assertEqual(r.status, "issue")
            f.put("/etc/os-release", 'VARIANT_ID=priorus\n')
            self.assertEqual(f.run("sun-identity").status, "ok")

    def test_sirius_nix(self):
        with Fake() as f:
            f.put("/var/lib/sunshine/flavor", "sirius\n")
            f.says("systemctl", "inactive", 3)
            r = f.run("sirius-nix")
            self.assertEqual(r.status, "issue")
            self.assertEqual(len(r.evidence), 2)


if __name__ == "__main__":
    unittest.main()


class BootloaderEntries(unittest.TestCase):
    def test_btrfs_grub_paths_from_the_top_of_the_filesystem_exist(self):
        with Fake() as f:
            f.put("/boot/grub/grub.cfg", "linux /@/boot/vmlinuz-linux root=x\ninitrd /@/boot/amd-ucode.img /@/boot/initramfs-linux.img\n")
            f.put("/boot/vmlinuz-linux")
            f.put("/boot/amd-ucode.img")
            f.put("/boot/initramfs-linux.img")
            self.assertEqual(f.run("bootloader-entries").status, "ok")
            (f.root / "boot/vmlinuz-linux").unlink()
            self.assertEqual(f.run("bootloader-entries").status, "issue")


class KeyringExpiry(unittest.TestCase):
    def run_with(self, expired, total):
        with Fake() as f:
            f.tool("pacman", 'echo "archlinux-keyring 20260101-1"')
            f.put("/etc/pacman.d/gnupg/pubring.gpg", "k")
            f.tool("gpg", "printf '" + "pub:e:\\n" * expired + "pub:u:\\n" * (total - expired) + "'")
            return f.run("keyring")

    def test_a_few_retired_keys_are_fine_a_stale_ring_is_not(self):
        self.assertEqual(self.run_with(17, 189).status, "ok")
        self.assertEqual(self.run_with(120, 189).status, "issue")
