"""sunshine-rescue-boot: the image is found by the boot loader (btrfs subvolume prefix), files are replaced safely, snapshots are refused."""
import os
import pathlib
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOL = REPO / "profile/airootfs/usr/local/bin/sunshine-rescue-boot"


class Rescue(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = pathlib.Path(self.tmp.name)
        for sub in ("bin", "grub.d", "boot/grub", "esp/EFI/systemd", "esp/loader/entries", "iso-content/sunshine/boot/x86_64"):
            (self.d / sub).mkdir(parents=True)
        self.iso = self.d / "usr/share/sunshine/rescue/sunshineos-rescue.iso"
        self.iso.parent.mkdir(parents=True)
        self.iso.write_text("iso")
        (self.d / "iso-content/sunshine/boot/x86_64/vmlinuz-linux").write_text("kernel-new")
        (self.d / "iso-content/sunshine/boot/x86_64/initramfs-linux.img").write_text("initrd-new")
        self.stub("findmnt", '''for a; do last=$a; done
if [ "$last" = / ]; then echo "${FM_ROOT:-btrfs /@ / /dev/sda2[/@]}"; else echo "${FM_ISO:-btrfs /@ / /dev/sda2[/@]}"; fi''')
        self.stub("blkid", 'dev=$5; case "$dev" in /dev/sda3) echo LUKSUUID;; /dev/mapper/*) echo FSUUID-crypt;; *) echo FSUUID;; esac')
        self.stub("cryptsetup", 'echo "  device:  /dev/sda3"')
        self.stub("grub-script-check", 'grep -q BADSYNTAX "$1" && exit 1; exit 0')
        self.stub("grub-mkconfig", '[ -n "$MK_FAIL" ] && exit 1; [ "$1" = -o ] || exit 2; printf "menuentry \'Arch\' {\\n}\\n" > "$2"; [ -r "%s/grub.d/41_sunshine_rescue" ] && sh "%s/grub.d/41_sunshine_rescue" >> "$2"; exit 0' % (self.d, self.d))
        self.stub("mount", 'cp -a "%s/iso-content/." "$4"' % self.d)
        self.stub("umount", 'find "$1" -mindepth 1 -delete')
        self.stub("bootctl", "[ \"$1\" = is-installed ] && exit 0; echo %s/esp" % self.d)
        real = subprocess.run(["which", "install"], capture_output=True, text=True).stdout.strip()
        self.stub("install", 'case "$*" in *initramfs-linux.img.new*) [ -n "$FAIL_INITRD" ] && exit 1;; esac; exec %s "$@"' % real)
        self.env = {"PATH": f"{self.d}/bin:/usr/bin:/bin", "LANG": "C", "SUNSHINE_RESCUE_ISO_PATH": str(self.iso),
                    "SUNSHINE_RESCUE_GRUB_SNIPPET": str(self.d / "grub.d/41_sunshine_rescue"),
                    "SUNSHINE_RESCUE_GRUB_MKCONFIG": str(self.d / "bin/grub-mkconfig"), "SUNSHINE_RESCUE_GRUB_CONFIG": str(self.d / "boot/grub/grub.cfg"),
                    "SUNSHINE_RESCUE_ESP": str(self.d / "esp"), "SUNSHINE_RESCUE_BOOTCTL": str(self.d / "bin/bootctl")}

    def stub(self, name, body):
        p = self.d / "bin" / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)

    def run_tool(self, *args, **env):
        return subprocess.run(["bash", str(TOOL), *args], capture_output=True, text=True, env={**self.env, **env}, timeout=60)

    def snippet(self):
        p = self.d / "grub.d/41_sunshine_rescue"
        return p.read_text() if p.exists() else None

    def entry(self):
        p = self.d / "esp/loader/entries/sunshine-rescue.conf"
        return p.read_text() if p.exists() else None

    def test_btrfs_root_subvolume_prefix_is_used_everywhere(self):
        r = self.run_tool(FM_ISO="btrfs /@ / /dev/sda2[/@]")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        want = f"/@{self.iso}"
        self.assertIn(f"set isofile='{want}'", self.snippet())
        self.assertIn(f"img_loop='{want}'", self.snippet())
        self.assertIn(f"img_loop={want} ", self.entry())
        self.assertIn("--fs-uuid --set=isodev 'FSUUID'", self.snippet())

    def test_an_image_on_its_own_subvolume_is_relative_to_that_one(self):
        r = self.run_tool(FM_ISO=f"btrfs /@rescue {self.d}/usr/share/sunshine/rescue /dev/sdb1[/@rescue]")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("set isofile='/@rescue/sunshineos-rescue.iso'", self.snippet())

    def test_ext4_keeps_the_plain_path(self):
        r = self.run_tool(FM_ISO="ext4 / / /dev/sda2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"set isofile='{self.iso}'", self.snippet())

    def test_a_separate_usr_mount_is_relative_to_that_mount(self):
        r = self.run_tool(FM_ISO=f"ext4 / {self.d}/usr /dev/sdc1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("set isofile='/share/sunshine/rescue/sunshineos-rescue.iso'", self.snippet())
        self.assertIn("--set=isodev 'FSUUID'", self.snippet())

    def test_luks_names_the_backing_device_and_keeps_the_prefix(self):
        r = self.run_tool(FM_ISO="btrfs /@ / /dev/mapper/cryptroot[/@]")
        self.assertEqual(r.returncode, 0, r.stderr)
        s = self.snippet()
        self.assertIn("cryptomount -u 'LUKSUUID'", s)
        self.assertIn("cryptdevice=UUID=LUKSUUID:sunshine_rescue_root", s)
        self.assertIn(f"set isofile='/@{self.iso}'", s)

    def test_an_invalid_generated_menu_keeps_the_old_entry_and_grub_cfg(self):
        self.assertEqual(self.run_tool().returncode, 0)
        old_snippet, old_cfg = self.snippet(), (self.d / "boot/grub/grub.cfg").read_text()
        r = self.run_tool(FM_ISO="ext4 / / /dev/sda2", MK_FAIL="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual((self.snippet(), (self.d / "boot/grub/grub.cfg").read_text()), (old_snippet, old_cfg))
        self.assertFalse(list((self.d / "boot/grub").glob("*.sunshine-new")))
        self.assertFalse([p for p in (self.d / "grub.d").iterdir() if p.name != "41_sunshine_rescue"])

    def test_a_first_install_that_fails_leaves_no_entry(self):
        r = self.run_tool(MK_FAIL="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIsNone(self.snippet())

    def test_a_failing_second_esp_copy_leaves_the_old_pair_intact(self):
        self.assertEqual(self.run_tool().returncode, 0)
        k, i = (self.d / "esp/EFI/sunshine-rescue" / n for n in ("vmlinuz-linux", "initramfs-linux.img"))
        k.write_text("kernel-old")
        i.write_text("initrd-old")
        r = self.run_tool(FAIL_INITRD="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((k.read_text(), i.read_text()), ("kernel-old", "initrd-old"))
        self.assertEqual([p.name for p in k.parent.iterdir() if p.name.endswith((".new", ".old"))], [])

    def test_running_twice_changes_nothing(self):
        self.assertEqual(self.run_tool().returncode, 0)
        files = [self.d / "grub.d/41_sunshine_rescue", self.d / "esp/loader/entries/sunshine-rescue.conf", self.d / "esp/EFI/sunshine-rescue/vmlinuz-linux"]
        before = [(f.read_bytes(), f.stat().st_mtime_ns) for f in files]
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("up to date", r.stdout)
        self.assertEqual([(f.read_bytes(), f.stat().st_mtime_ns) for f in files], before)

    def test_a_snapshot_boot_changes_nothing(self):
        r = self.run_tool(FM_ROOT="btrfs /@/.snapshots/12/snapshot / /dev/sda2[/@/.snapshots/12/snapshot]")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("snapshot", r.stdout + r.stderr)
        self.assertIsNone(self.snippet())
        self.assertIsNone(self.entry())

    def test_an_overlay_root_changes_nothing(self):
        r = self.run_tool(FM_ROOT="overlay / / overlay")
        self.assertNotEqual(r.returncode, 0)
        self.assertIsNone(self.snippet())

    def test_a_syntax_error_in_the_generated_entry_is_caught_before_it_is_installed(self):
        self.stub("grub-script-check", "exit 1")
        r = self.run_tool()
        self.assertNotEqual(r.returncode, 0)
        self.assertIsNone(self.snippet())


if __name__ == "__main__":
    unittest.main()
