"""sunshine-rescue: a modules directory without a kernel is not a kernel, fstab escapes are decoded, and the boot loader step
keeps another system's fallback loader. Its functions run in bash against a fake installed system."""
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

TEXT = (ROOT / "overlay/system/usr/local/bin/sunshine-rescue").read_text()


def functions(*names):
    found = [re.search(rf"^{n}\(\) *\{{(?:[^\n]*\}}[^\n]*$|.*?^\}})", TEXT, re.M | re.S) for n in names]
    return "\n".join(m.group(0) for m in found if m)


class Rescue(StubCase):
    def run_functions(self, names, body):
        script = (f'set -u\nM={self.d}/m STATE={self.d} LOG={self.d}/log fails=0 CLEANED=0\n'
                  'sec() { :; }; ok() { echo "ok $*"; }; bad() { echo "bad $*"; }; fail() { echo "FAIL $*"; }; die() { echo "DIE $*"; exit 1; }\n'
                  f'sc_need() {{ :; }}; SC_DIR={ROOT}/overlay/system/usr/local/lib/sunshine\n'
                  'loc() { printf "%s" "$*"; }; inchroot() { echo "$*" >> ' + f'{self.d}/calls.log; "$@"; }}\n'
                  + functions(*names) + "\n" + body)
        r = self.bash("-c", script)
        return r.stdout + r.stderr

    def test_leftover_module_directory_is_not_a_kernel(self):
        self.write("m/usr/lib/modules/6.0-old/modules.dep")
        self.stub("pacman")
        self.stub("mkinitcpio")
        out = self.run_functions(["step_kernel"], "step_kernel")
        self.assertIn("pacman -S --noconfirm linux linux-firmware", self.calls(), out)
        self.assertNotIn("FAIL vmlinuz-linux", out)

    def test_a_leftover_next_to_a_kernel_is_ignored(self):
        self.write("m/usr/lib/modules/6.0-old/modules.dep")
        self.write("m/usr/lib/modules/6.1/vmlinuz", "k")
        self.write("m/usr/lib/modules/6.1/pkgbase", "linux-lts")
        self.write("m/boot/x")
        self.stub("pacman")
        self.stub("mkinitcpio")
        out = self.run_functions(["step_kernel"], "step_kernel")
        self.assertFalse((self.d / "m/boot/vmlinuz-linux").exists())
        self.assertTrue((self.d / "m/boot/vmlinuz-linux-lts").exists(), out)
        self.assertNotIn("FAIL", out)

    def fstab(self):
        self.write("m/etc/os-release")
        self.write("m/etc/fstab", "LABEL=My\\040Data /mnt/my\\040data ext4 defaults 0 2\n")

    def test_mounting_decodes_fstab_escapes(self):
        self.fstab()
        for name in ("mount", "umount"):
            self.stub(name)
        self.stub("mountpoint", "exit 1")
        out = self.run_functions(["is_mounted", "unfstab", "crypt_source", "do_mount"], 'do_mount "/dev/sdz2\text4\tx"')
        self.assertTrue((self.d / "m/mnt/my data").is_dir(), out)
        self.assertIn(f"mount -t ext4 -o defaults LABEL=My Data {self.d}/m/mnt/my data", self.calls())

    def test_checking_decodes_fstab_escapes(self):
        self.fstab()
        self.stub("blkid", '[ "$1" = -L ] && [ "$2" = "My Data" ]')
        out = self.run_functions(["unfstab", "step_fstab"], "step_fstab")
        self.assertIn("ok every fstab entry", out)

    def test_a_foreign_fallback_loader_is_not_overwritten(self):
        self.assertIn("sunshine-esp-fallback", functions("step_boot"))
        self.stub("sunshine-esp-fallback", "exit 1")
        self.stub("grub-install")
        self.stub("grub-mkconfig")
        self.write("m/boot/grub/grub.cfg", "menuentry x\n")
        self.write("sys/firmware/efi/x")
        out = self.run_functions(["step_boot"], f"SUNSHINE_ROOT={self.d}\nefi_dir() {{ echo /boot/efi; }}\nstep_boot")
        self.assertIn("ok boot menu", out)
        self.assertEqual([c for c in self.calls() if c.startswith("grub-install") and "--removable" in c], [])

    def test_a_fallback_helper_that_cannot_run_is_reported_as_such(self):
        self.stub("sunshine-esp-fallback", "exit 127")
        self.stub("grub-install")
        self.stub("grub-mkconfig")
        self.write("m/boot/grub/grub.cfg", "menuentry x\n")
        self.write("sys/firmware/efi/x")
        out = self.run_functions(["step_boot"], f"SUNSHINE_ROOT={self.d}\nefi_dir() {{ echo /boot/efi; }}\nstep_boot")
        self.assertIn("FAIL", out)
        self.assertNotIn("another system", out)

    def test_a_partly_copied_kernel_is_removed(self):
        self.write("m/usr/lib/modules/6.1/vmlinuz", "k")
        self.write("m/boot/x")
        self.stub("cp", 'printf half > "${@: -1}"; exit 1')
        self.stub("mkinitcpio")
        self.stub("pacman")
        out = self.run_functions(["step_kernel"], "step_kernel")
        self.assertIn("FAIL vmlinuz-linux", out)
        self.assertFalse((self.d / "m/boot/vmlinuz-linux").exists())


class Ukrainian(unittest.TestCase):
    def test_every_message_of_the_boot_tools_is_translated(self):
        known = {line.split("\t")[0] for line in (ROOT / "overlay/system/usr/share/sunshine/i18n/uk.tsv").read_text().splitlines()}
        repair = (ROOT / "profile/airootfs/usr/local/bin/sunshine-boot-repair").read_text()
        used = re.findall(r'\$\(loc "((?:[^"\\]|\\.)*)"\)', TEXT + repair)
        self.assertEqual(sorted(set(used) - known), [])


if __name__ == "__main__":
    unittest.main()
