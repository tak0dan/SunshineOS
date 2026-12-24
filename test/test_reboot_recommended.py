"""sunshine-reboot-recommended: a restart is recommended only when the update changes what is running."""
import time
import unittest
import tempfile
from pathlib import Path

from stubs import BIN, put, stub, run

TOOL = BIN / "sunshine-reboot-recommended"


class Reboot(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        stub(self.d, "uname", "echo 7.3.9-zen1-1-zen")

    def mark(self):
        p = Path(self.d, "var/lib/sunshine/reboot-recommended")
        return p.read_text().split() if p.exists() else []

    def hook(self, *pkgs, modules="", running_dir=True):
        Path(self.d, "proc").mkdir(exist_ok=True)
        Path(self.d, "proc/modules").write_text(modules)
        mods = Path(self.d, "usr/lib/modules/7.3.9-zen1-1-zen")
        if running_dir:
            mods.mkdir(parents=True, exist_ok=True)
        r = run(self.d, [TOOL], env={"SUNSHINE_STATE_DIR": self.d + "/var/lib/sunshine", "SUNSHINE_NO_NOTIFY": "1"},
                input="".join(p + "\n" for p in pkgs))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_other_kernel_updated_is_no_news(self):
        self.hook("linux-lts", "linux-hardened")
        self.assertEqual(self.mark(), [])

    def test_running_kernel_replaced_marks(self):
        self.hook("linux-zen", running_dir=False)
        self.assertEqual(self.mark(), ["linux-zen"])

    def test_headers_and_docs_are_not_kernels_that_matter(self):
        self.hook("linux-zen-headers", "linux-api-headers", "linux-zen-docs")
        self.assertEqual(self.mark(), [])

    def test_nvidia_only_when_loaded(self):
        self.hook("nvidia-utils", "nvidia-open")
        self.assertEqual(self.mark(), [])
        self.hook("nvidia-open", modules="nvidia 1 0 - Live 0x0\n")
        self.assertEqual(self.mark(), ["nvidia-open"])

    def test_always_relevant_packages_and_service_units_pass_through(self):
        self.hook("mesa", "systemd", "amd-ucode", "sshd.service")
        self.assertEqual(self.mark(), ["amd-ucode", "mesa", "sshd.service", "systemd"])

    def test_never_blocks_pacman_without_a_session_bus(self):
        stub(self.d, "loginctl", 'echo "1 1000 tak seat0"')
        stub(self.d, "notify-send", "sleep 30")
        t = time.time()
        r = run(self.d, [TOOL], env={"SUNSHINE_STATE_DIR": self.d + "/s"}, input="mesa\n")
        self.assertEqual(r.returncode, 0)
        self.assertLess(time.time() - t, 4)


if __name__ == "__main__":
    unittest.main()
