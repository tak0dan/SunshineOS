"""The initramfs HOOKS of an installed system must be able to open the disk layouts the installer offers."""
import unittest

from test_system_tools import Case, ISO, function, text


class PostInstallHooks(Case):
    def hooks(self, fstab, lvm2=True):
        self.put("etc/fstab", fstab)
        self.put("etc/mkinitcpio.conf.d/.keep")
        if lvm2:
            self.put("usr/lib/initcpio/install/lvm2")
        code = function(text("post-install", ISO), "write_hooks") + "\nwrite_hooks"
        self.stub("pkexec", "exit 1")   # like sudo (stubbed by Case): a test must never reach the real one
        run = self.sh(f'cd "$1"\n{code}', str(self.d))
        self.assertEqual(run.returncode, 0, run.stderr)
        line = (self.d / "etc/mkinitcpio.conf.d/sunshine.conf").read_text().strip()
        return line.removeprefix("HOOKS=(").removesuffix(")").split()

    def test_lvm_is_activated_after_unlocking_and_before_mounting(self):
        hooks = self.hooks("/dev/mapper/vg-root / ext4 defaults 0 1\n")
        self.assertLess(hooks.index("encrypt"), hooks.index("lvm2"))
        self.assertLess(hooks.index("lvm2"), hooks.index("filesystems"))

    def test_no_hook_that_the_system_does_not_have(self):
        self.assertNotIn("lvm2", self.hooks("", lvm2=False))

    def test_a_separate_usr_gets_its_hook(self):
        self.assertIn("usr", self.hooks("UUID=a / ext4 defaults 0 1\nUUID=b  /usr  ext4 defaults 0 2\n"))
        self.assertNotIn("usr", self.hooks("UUID=a / ext4 defaults 0 1\n# UUID=b /usr ext4 defaults 0 2\n"))


if __name__ == "__main__":
    unittest.main()
