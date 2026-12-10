"""One package that no repository has must not leave the new system without the others."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class MissingPackage(unittest.TestCase):
    def test_the_rest_is_installed_and_only_the_missing_one_waits(self):
        with tempfile.TemporaryDirectory() as work:
            root, bin_dir = f"{work}/root", f"{work}/bin"
            os.makedirs(root), os.makedirs(bin_dir)
            fake = f"{bin_dir}/arch-chroot"
            # arch-chroot ROOT pacman ...: refuses any transaction that names the package nobody has
            with open(fake, "w") as f:
                f.write(f'#!/bin/sh\nshift\necho "$*" >> {work}/calls\ncase " $* " in *" sunshine-art-sirius "*) exit 1;; esac\n')
            os.chmod(fake, 0o755)
            env = dict(os.environ, SUNSHINE_FLAVORS=f"{HERE}/../flavors", PATH=f"{bin_dir}:{os.environ['PATH']}")
            run = subprocess.run([sys.executable, f"{HERE}/../bin/sunshine-flavor", "apply", "sirius", "--root", root, "--online"],
                                 capture_output=True, text=True, env=env)
            self.assertEqual(run.returncode, 0, run.stderr)
            with open(f"{work}/calls") as f:
                self.assertIn("pacman -S --needed --noconfirm nix\n", f.read())
            with open(f"{root}/var/lib/sunshine/wanted-packages") as f:
                self.assertEqual(f.read().split(), ["sunshine-art-sirius"])
            self.assertTrue(os.path.exists(f"{root}/var/lib/sunshine/flavor-finished"))


if __name__ == "__main__":
    unittest.main()
