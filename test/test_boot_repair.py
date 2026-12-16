"""sunshine-boot-repair rebuilds the fallback initramfs too, and EFI/BOOT/BOOTX64.EFI of another system is left alone.
Runs against a fake root (SUNSHINE_ROOT) with stub grub and mkinitcpio; `id` reports root so nothing calls sudo."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

BIN = ROOT / "profile/airootfs/usr/local/bin"


class Base(StubCase):
    def esp(self, fallback=None, ours=None, other=None):
        for name, text in (("BOOT/BOOTX64.EFI", fallback), ("SunshineOS/grubx64.efi", ours), ("Microsoft/bootmgfw.efi", other)):
            if text is not None:
                self.write(f"root/boot/efi/EFI/{name}", text)
        return str(self.d / "root/boot/efi")


class Fallback(Base):
    def may_write(self, **esp):
        return self.bash(str(BIN / "sunshine-esp-fallback"), self.esp(**esp)).returncode == 0

    def test_free_ours_or_alone(self):
        self.assertTrue(self.may_write())
        self.assertTrue(self.may_write(fallback="a", ours="a", other="w"))

    def test_broken_fallback_of_a_single_system_is_repaired(self):
        self.assertTrue(self.may_write(fallback="garbage", ours="a"))

    def test_another_system_keeps_its_loader(self):
        self.assertFalse(self.may_write(fallback="w", ours="a", other="w"))

    def test_override(self):
        r = self.bash(str(BIN / "sunshine-esp-fallback"), self.esp(fallback="w", other="w"), SUNSHINE_REMOVABLE="1")
        self.assertEqual(r.returncode, 0)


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
        self.esp(fallback="w", ours="a", other="w")
        r = self.repair()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.removable(), [])
        self.assertIn("BOOTX64.EFI", r.stdout)

    def test_no_nvram_and_a_foreign_fallback_is_an_error(self):
        self.esp(fallback="w", other="w")
        self.stub("grub-install", "exit 1")
        r = self.repair()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("SUNSHINE_REMOVABLE=1", r.stdout)


if __name__ == "__main__":
    unittest.main()
