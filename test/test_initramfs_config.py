#!/usr/bin/env python3
"""B0 of research/240-iso2-break-test.md: an encrypted Calamares install did not boot because the unlock hook was written to a drop-in that
`mkinitcpio -P` (ALL_config="/etc/mkinitcpio.conf") never reads. The hooks and the key file go into the real config now."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOKS = ROOT / "profile/airootfs/usr/local/lib/sunshine/hooks.sh"
CRYPT = ROOT / "profile/airootfs/usr/local/bin/sunshine-crypt-setup"
POST = ROOT / "profile/airootfs/usr/local/bin/sunshine-post-install"
STOCK = """# stock
MODULES=()
BINARIES=()
FILES=()
HOOKS=(base systemd autodetect microcode modconf kms keyboard sd-vconsole block filesystems fsck)
COMPRESSION="zstd"
"""


class Config(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = pathlib.Path(d.name)
        (self.root / "etc/mkinitcpio.conf.d").mkdir(parents=True)
        (self.root / "etc/mkinitcpio.conf").write_text(STOCK)

    def sh(self, code):
        r = subprocess.run(["bash", "-c", f'. "{HOOKS}"\n{code}'], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    def conf(self):
        return (self.root / "etc/mkinitcpio.conf").read_text()

    def hooks(self):
        line = next(l for l in self.conf().splitlines() if l.startswith("HOOKS="))
        return line[len("HOOKS=("):-1].split()

    def test_the_systemd_config_that_calamares_sees_gets_sd_encrypt_in_the_real_file(self):
        self.sh(f'sunshine_hooks "{self.root}" encrypt')
        hooks = self.hooks()
        self.assertEqual(hooks[:2], ["base", "systemd"])
        self.assertLess(hooks.index("block"), hooks.index("sd-encrypt"))
        self.assertLess(hooks.index("sd-encrypt"), hooks.index("filesystems"))
        self.assertIn("sd-vconsole", hooks)
        self.assertNotIn("encrypt", hooks)
        self.assertIn("systemd", [l for l in self.conf().splitlines() if l.startswith("HOOKS=")][0])   # grubcfg keeps writing rd.luks.*
        self.assertIn('COMPRESSION="zstd"', self.conf())                                                 # the rest of the file is untouched
        self.assertEqual(self.conf().count("HOOKS="), 1)

    def test_a_drop_in_from_an_earlier_version_is_removed_not_trusted(self):
        (self.root / "etc/mkinitcpio.conf.d/sunshine.conf").write_text("HOOKS=(base udev)\n")
        self.sh(f'sunshine_hooks "{self.root}" encrypt')
        self.assertFalse((self.root / "etc/mkinitcpio.conf.d/sunshine.conf").exists())

    def test_the_udev_style_can_be_forced_for_the_text_installer(self):
        self.sh(f'sunshine_hooks "{self.root}" encrypt udev')
        self.assertIn("encrypt", self.hooks())
        self.assertNotIn("systemd", self.hooks())

    def test_no_encryption_no_unlock_hook(self):
        self.sh(f'sunshine_hooks "{self.root}" ""')
        self.assertFalse({"encrypt", "sd-encrypt"} & set(self.hooks()))

    def test_key_file_goes_into_the_real_config_once(self):
        self.sh(f'sunshine_initramfs_files "{self.root}" /crypto_keyfile.bin; sunshine_initramfs_files "{self.root}" /crypto_keyfile.bin')
        self.assertEqual([l for l in self.conf().splitlines() if l.startswith("FILES=")], ["FILES=(/crypto_keyfile.bin)"])

    def test_crypt_setup_wires_the_key_file_into_the_real_config_without_a_second_kernel_syntax(self):
        (self.root / "crypto_keyfile.bin").write_bytes(b"x" * 2048)
        (self.root / "etc/default").mkdir(parents=True)
        (self.root / "etc/default/grub").write_text('GRUB_CMDLINE_LINUX=""\n')
        r = subprocess.run(["bash", str(CRYPT), str(self.root)], capture_output=True, text=True, timeout=30,
                           env={"PATH": "/usr/bin:/bin", "SUNSHINE_LIB": str(HOOKS.parent)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("FILES=(/crypto_keyfile.bin)", self.conf())
        grub = (self.root / "etc/default/grub").read_text()
        self.assertIn("GRUB_ENABLE_CRYPTODISK=y", grub)
        self.assertNotIn("cryptkey=", grub)       # sd-encrypt reads rd.luks.key= which grubcfg writes
        self.assertFalse((self.root / "etc/mkinitcpio.conf.d/sunshine.conf").exists())

    def test_the_cleanup_job_keeps_the_style_of_the_config(self):
        text = POST.read_text()
        self.assertIn("sunshine_hooks . encrypt", text)
        self.assertNotIn("sunshine_hooks . encrypt udev", text)


if __name__ == "__main__":
    unittest.main()
