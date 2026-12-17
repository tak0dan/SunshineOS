"""sunshine-boot-repair rebuilds the fallback initramfs too, and EFI/BOOT/BOOTX64.EFI of another system is left alone.
Runs against a fake root (SUNSHINE_ROOT) with stub grub and mkinitcpio; `id` reports root so nothing calls sudo."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

BIN = ROOT / "profile/airootfs/usr/local/bin"
OURS, NEWER, OTHER = "MZ sunshine", "MZ sunshine 2", "MZ windows"


class Base(StubCase):
    def esp(self, fallback=None, ours=None, other=None):
        for name, text in (("BOOT/BOOTX64.EFI", fallback), ("SunshineOS/grubx64.efi", ours), ("Microsoft/bootmgfw.efi", other)):
            if text is not None:
                self.write(f"root/boot/efi/EFI/{name}", text)
        return str(self.d / "root/boot/efi")


class Fallback(Base):
    def helper(self, *args, **env):
        return self.bash(str(BIN / "sunshine-esp-fallback"), *args, **env)

    def may_write(self, **esp):
        return self.helper(self.esp(**esp)).returncode == 0

    def test_free_or_a_copy_of_ours(self):
        self.assertTrue(self.may_write())
        self.assertTrue(self.may_write(fallback=OURS, ours=OURS, other=OTHER))

    def test_a_file_that_is_no_efi_program_is_repaired(self):
        self.assertTrue(self.may_write(fallback="garbage", ours=OURS))

    def test_another_system_keeps_its_loader_even_without_a_folder_of_its_own(self):
        self.assertFalse(self.may_write(fallback=OTHER))                      # installed with --removable only
        self.assertFalse(self.may_write(fallback=OTHER, ours=OURS))
        self.assertFalse(self.may_write(fallback=OTHER, ours=OURS, other=OTHER))

    def test_a_recorded_loader_stays_ours_when_grub_changes(self):
        esp = self.esp(fallback=OURS, ours=OURS, other=OTHER)
        self.assertEqual(self.helper("--record", esp).returncode, 0)
        self.esp(ours=NEWER)
        self.assertEqual(self.helper(esp).returncode, 0)
        self.esp(fallback=OTHER)                                             # another system took the path since
        self.assertEqual(self.helper(esp).returncode, 1)

    def test_only_a_copy_of_our_loader_is_recorded(self):
        esp = self.esp(fallback=OTHER, ours=OURS)
        self.helper("--record", esp)
        self.assertEqual(self.helper(esp).returncode, 1)

    def test_install_copies_our_loader_where_allowed(self):
        path = self.d / "root/boot/efi/EFI/BOOT/BOOTX64.EFI"
        self.assertEqual(self.helper("--install", self.esp(ours=OURS)).returncode, 0)
        self.assertEqual(path.read_text(), OURS)
        self.esp(ours=NEWER)
        self.assertEqual(self.helper("--install", self.esp()).returncode, 0)
        self.assertEqual(path.read_text(), NEWER)
        path.write_text(OTHER)
        self.assertEqual(self.helper("--install", self.esp()).returncode, 0)
        self.assertEqual(path.read_text(), OTHER)

    def test_without_our_loader_there_is_nothing_to_do(self):
        self.assertEqual(self.helper("--install", str(self.d / "nothing")).returncode, 0)
        self.assertEqual(self.helper("--record", str(self.d / "nothing")).returncode, 0)

    def test_override(self):
        self.assertEqual(self.helper(self.esp(fallback=OTHER, other=OTHER), SUNSHINE_REMOVABLE="1").returncode, 0)


class Repair(Base):
    def setUp(self):
        super().setUp()
        self.root = self.d / "root"
        self.write("root/usr/lib/modules/6.1/vmlinuz", "kernel")
        self.write("root/usr/lib/modules/6.1/pkgbase", "linux")
        self.write("root/boot/initramfs-linux-fallback.img", "stale")
        self.write("root/boot/grub/grub.cfg", "menuentry x\n")
        self.write("root/sys/firmware/efi/x")
        self.write("root/tmp/x")
        for name in ("mountpoint", "grub-mkconfig"):
            self.stub(name)
        self.stub("id", "echo 0")
        self.stub("mkinitcpio", 'while [ $# -gt 0 ]; do [ "$1" = -g ] && out=$2; [ "$1" = -S ] && kind=fallback; shift; done; echo "new ${kind:-default}" > "$out"')
        self.stub("grub-install")
        (self.d / "bin/sunshine-esp-fallback").symlink_to(BIN / "sunshine-esp-fallback")

    def repair(self):
        return self.bash(str(BIN / "sunshine-boot-repair"), stdin="y\n", SUNSHINE_ROOT=str(self.root))

    def removable(self):
        return [c for c in self.calls() if c.startswith("grub-install") and "--removable" in c]

    def test_both_images_are_rebuilt(self):
        r = self.repair()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.root / "boot/initramfs-linux.img").read_text(), "new default\n")
        self.assertEqual((self.root / "boot/initramfs-linux-fallback.img").read_text(), "new fallback\n")
        self.assertEqual(len(self.removable()), 1)

    def test_a_foreign_fallback_loader_is_not_overwritten(self):
        self.esp(fallback=OTHER, ours=OURS)
        r = self.repair()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.removable(), [])
        self.assertIn("BOOTX64.EFI", r.stdout)

    def test_no_nvram_and_a_foreign_fallback_is_an_error(self):
        self.esp(fallback=OTHER, other=OTHER)
        self.stub("grub-install", "exit 1")
        r = self.repair()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("SUNSHINE_REMOVABLE=1", r.stdout)

    def test_a_kernel_that_cannot_be_copied_keeps_the_old_one(self):
        for body in ('printf half > "${@: -1}"; exit 1', ': > "${@: -1}"'):   # a full /boot, a silently short copy
            with self.subTest(body):
                self.write("root/boot/vmlinuz-linux", "old kernel")
                self.stub("cp", body)
                r = self.repair()
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertNotIn("Done.", r.stdout)
                self.assertEqual((self.root / "boot/vmlinuz-linux").read_text(), "old kernel")
                self.assertEqual(sorted(p.name for p in (self.root / "boot").glob(".vmlinuz*")), [])

    def test_an_empty_kernel_never_replaces_the_installed_one(self):
        self.write("root/usr/lib/modules/6.1/vmlinuz", "")
        self.write("root/boot/vmlinuz-linux", "old kernel")
        self.write("root/boot/initramfs-linux.img", "old image")
        r = self.repair()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual((self.root / "boot/vmlinuz-linux").read_text(), "old kernel")
        self.assertEqual((self.root / "boot/initramfs-linux.img").read_text(), "old image")

    def test_a_failed_image_leaves_kernel_and_images_as_they_were(self):
        self.write("root/boot/vmlinuz-linux", "old kernel")
        self.write("root/boot/initramfs-linux.img", "old image")
        self.stub("mkinitcpio", "exit 1")
        r = self.repair()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual((self.root / "boot/vmlinuz-linux").read_text(), "old kernel")
        self.assertEqual((self.root / "boot/initramfs-linux.img").read_text(), "old image")

    def test_a_failed_fallback_does_not_stop_the_repair(self):
        self.stub("mkinitcpio", 'case "$*" in *autodetect*) exit 1 ;; esac; while [ $# -gt 0 ]; do [ "$1" = -g ] && echo new > "$2"; shift; done')
        r = self.repair()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual((self.root / "boot/initramfs-linux-fallback.img").read_text(), "stale")
        self.assertEqual(len(self.removable()), 1)

    def test_the_newest_kernel_directory_wins(self):
        self.write("root/usr/lib/modules/6.9.1/vmlinuz", "k69"); self.write("root/usr/lib/modules/6.9.1/pkgbase", "linux")
        self.write("root/usr/lib/modules/6.10.2/vmlinuz", "k610"); self.write("root/usr/lib/modules/6.10.2/pkgbase", "linux")
        self.assertEqual(self.repair().returncode, 0)
        self.assertEqual((self.root / "boot/vmlinuz-linux").read_text(), "k610")

    def test_a_helper_that_cannot_run_is_not_another_system(self):
        (self.d / "bin/sunshine-esp-fallback").unlink()
        self.stub("sunshine-esp-fallback", "exit 127")
        r = self.repair()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertNotIn("another system", r.stdout)
        self.assertIn("sunshine-esp-fallback", r.stdout)
        self.assertEqual(self.removable(), [])

    def test_the_written_fallback_is_recorded(self):
        esp = self.esp()
        self.stub("grub-install", f'mkdir -p {esp}/EFI/SunshineOS {esp}/EFI/BOOT; for f in SunshineOS/grubx64.efi BOOT/BOOTX64.EFI; do echo MZ > {esp}/EFI/$f; done')
        self.assertEqual(self.repair().returncode, 0)
        self.assertTrue((self.root / "boot/efi/EFI/SunshineOS/fallback.sha256").is_file())



class NoTerminal(Repair):
    """B9 of research/240: without a terminal the question read EOF and the tool exited 0 without a word; callers thought it had worked."""
    def test_end_of_input_is_an_answer_of_no_with_a_message_and_a_failing_status(self):
        r = self.bash(str(BIN / "sunshine-boot-repair"), stdin="", SUNSHINE_ROOT=str(self.root))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("nothing was changed", r.stdout + r.stderr)
        self.assertIn("--yes", r.stdout + r.stderr)

    def test_yes_flag_answers_for_a_script(self):
        r = self.bash(str(BIN / "sunshine-boot-repair") + " --yes", stdin="", SUNSHINE_ROOT=str(self.root))
        self.assertNotIn("nothing was changed", r.stdout + r.stderr)

    def test_an_explicit_no_stays_a_quiet_exit_zero(self):
        r = self.bash(str(BIN / "sunshine-boot-repair"), stdin="n\n", SUNSHINE_ROOT=str(self.root))
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
