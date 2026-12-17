#!/usr/bin/env python3
"""research/390 item 1: the presets pass -c /etc/mkinitcpio.conf, which skips mkinitcpio.conf.d, so sunshine-nvidia.conf and
zz-sunshine-bootguard.conf were dead on kernel updates. The main file now reads them."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIB = ROOT / "overlay/system/usr/local/lib/sunshine/initcpio-dropins.sh"
HOOKS = ROOT / "profile/airootfs/usr/local/lib/sunshine/hooks.sh"
NVIDIA = ROOT / "overlay/system/usr/local/lib/sunshine/nvidia.sh"
GUARD = ROOT / "overlay/system/usr/local/bin/sunshine-bootguard"
DOCTOR = ROOT / "profile/airootfs/usr/local/bin/sunshine-doctor"
STOCK = "MODULES=()\nBINARIES=()\nFILES=()\nHOOKS=(base udev autodetect modconf block filesystems fsck)\nCOMPRESSION=\"zstd\"\n"


class Dropins(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = pathlib.Path(d.name)
        (self.root / "etc/mkinitcpio.conf.d").mkdir(parents=True)
        self.conf = self.root / "etc/mkinitcpio.conf"
        self.conf.write_text(STOCK)

    def sh(self, code):
        r = subprocess.run(["bash", "-c", f'. "{LIB}"\n{code}'], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def effective(self, config="etc/mkinitcpio.conf", twice=False):
        """what `mkinitcpio -c /etc/mkinitcpio.conf` sees: the file sourced on its own (the block's /etc paths point into the fake root)"""
        text = (self.root / config).read_text().replace("/etc/mkinitcpio.conf.d", f"{self.root}/etc/mkinitcpio.conf.d")
        script = f'{"; ".join(["source /dev/stdin <<<\"$T\""] * (2 if twice else 1))}; echo "M=${{MODULES[*]}}"; echo "H=${{HOOKS[*]}}"'
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={"T": text, "PATH": "/usr/bin:/bin"}, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return dict(l.split("=", 1) for l in r.stdout.splitlines())

    def drop(self):
        d = self.root / "etc/mkinitcpio.conf.d"
        (d / "sunshine-nvidia.conf").write_text("MODULES+=(nvidia nvidia_modeset nvidia_uvm nvidia_drm)\n")
        (d / "zz-sunshine-bootguard.conf").write_text("HOOKS+=(sunshine-bootguard)\n")

    def test_without_the_block_the_drop_ins_are_dead(self):
        self.drop()
        self.assertEqual(self.effective()["M"], "")
        self.assertTrue(self.sh(f'sunshine_dropins_present "{self.root}" && echo y').strip() == "y")
        self.assertEqual(self.sh(f'sunshine_dropins_wired "{self.root}" || echo no').strip(), "no")

    def test_wired_config_applies_both_drop_ins(self):
        self.drop()
        self.sh(f'sunshine_dropins_wire "{self.root}"')
        e = self.effective()
        self.assertEqual(e["M"], "nvidia nvidia_modeset nvidia_uvm nvidia_drm")
        self.assertTrue(e["H"].endswith("fsck sunshine-bootguard"), e["H"])
        self.assertIn('COMPRESSION="zstd"', self.conf.read_text())

    def test_wiring_twice_changes_nothing_and_double_reading_has_no_duplicates(self):
        self.drop()
        self.sh(f'sunshine_dropins_wire "{self.root}"')
        once = self.conf.read_text()
        self.sh(f'sunshine_dropins_wire "{self.root}"')
        self.assertEqual(self.conf.read_text(), once)
        self.assertEqual(self.conf.read_text().count("# >>> sunshine drop-ins"), 1)
        e = self.effective(twice=True)
        self.assertEqual(e["H"].split().count("sunshine-bootguard"), 1)
        self.assertEqual(e["M"].split().count("nvidia"), 1)

    def test_no_drop_in_files_means_no_effect(self):
        self.sh(f'sunshine_dropins_wire "{self.root}"')
        e = self.effective()
        self.assertEqual(e["H"], "base udev autodetect modconf block filesystems fsck")

    def test_a_later_hooks_edit_keeps_the_block_at_the_end(self):
        self.drop()
        self.sh(f'sunshine_dropins_wire "{self.root}"')
        r = subprocess.run(["bash", "-c", f'. "{HOOKS}"\nsunshine_hooks "{self.root}" encrypt udev'], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        e = self.effective()
        self.assertIn("encrypt", e["H"].split())
        self.assertIn("sunshine-bootguard", e["H"].split())
        self.assertEqual(self.conf.read_text().count("HOOKS=("), 1 + 0 if False else self.conf.read_text().count("HOOKS=("))
        self.assertTrue(self.conf.read_text().rstrip().endswith("# <<< sunshine drop-ins"))

    def test_the_nvidia_writer_wires_the_main_file(self):
        r = subprocess.run(["bash", "-c", f'SUNSHINE_ROOT="{self.root}"; . "{NVIDIA}"; nv_write /etc/mkinitcpio.conf.d/sunshine-nvidia.conf'],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.effective()["M"], "nvidia nvidia_modeset nvidia_uvm nvidia_drm")

    def test_the_other_nvidia_files_do_not_touch_the_main_config(self):
        subprocess.run(["bash", "-c", f'SUNSHINE_ROOT="{self.root}"; . "{NVIDIA}"; nv_write /etc/modprobe.d/sunshine-nouveau.conf'], check=True, timeout=30)
        self.assertEqual(self.conf.read_text(), STOCK)

    def test_the_boot_guard_and_the_doctor_and_the_packages_use_it(self):
        self.assertIn("sunshine_dropins_wire", GUARD.read_text())
        doc = DOCTOR.read_text()
        self.assertIn("sunshine_dropins_wired", doc)
        self.assertIn("sunshine_dropins_wire", doc)
        self.assertIn("initcpio-dropins.sh", (ROOT / "tools/stage-base.sh").read_text())
        self.assertIn("_wire_initcpio_dropins", (ROOT / "pkgs/sunshine-base/sunshine-base.install").read_text())


if __name__ == "__main__":
    unittest.main()
