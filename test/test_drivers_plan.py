"""sunshine-drivers built-in plan (used while sunshine-hwdetect is missing): NVIDIA, AMD, Intel and virtual machines get the right stack."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))   # pytest runs with --import-mode=importlib
from shell_stubs import ROOT, StubCase  # noqa: E402

TOOL = ROOT / "overlay/system/usr/local/bin/sunshine-drivers"
NV_TURING = "01:00.0 VGA compatible controller [0300]: NVIDIA Corporation TU106 [GeForce RTX 2060] [10de:1f08]"
NV_OLD = "01:00.0 VGA compatible controller [0300]: NVIDIA Corporation GP107 [GeForce GTX 1050] [10de:1c81]"
AMD = "06:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Navi 23 [1002:73ff]"
INTEL = "00:02.0 VGA compatible controller [0300]: Intel Corporation UHD Graphics 620 [8086:5917]"


class Plan(StubCase):
    def detect(self, lspci, virt="none", kernels="linux"):
        self.stub("lspci", f"cat <<'E'\n{lspci}\nE")
        self.stub("systemd-detect-virt", f"echo {virt}")
        self.stub("pacman", f'[ "$*" = "-Qq" ] && {{ printf "%s\\n" {kernels}; exit 0; }}; exit 1')
        self.stub("lsusb")
        self.stub("snapper")
        for t in ("bash", "grep", "awk", "sed", "ls", "cat", "head", "tr", "sort", "id", "dirname", "findmnt", "mkdir", "env", "tail", "cut", "uniq", "basename", "tput", "date", "wc"):
            src = pathlib.Path("/usr/bin") / t
            if src.exists() and not (self.d / "bin" / t).exists():
                (self.d / "bin" / t).symlink_to(src)   # a PATH without the host's own sunshine-hwdetect: the built-in plan is what runs
        r = self.bash(str(TOOL), "detect", SUNSHINE_ROOT=str(self.d), PATH=f"{self.d}/bin")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_nvidia_turing_gets_open_modules(self):
        out = self.detect(NV_TURING)
        for p in ("nvidia-open", "nvidia-utils", "egl-wayland"):
            self.assertIn(p, out)

    def test_nvidia_with_zen_kernel_gets_dkms(self):
        self.assertIn("nvidia-open-dkms", self.detect(NV_TURING, kernels="linux linux-zen"))

    def test_old_nvidia_gets_the_open_stack(self):
        out = self.detect(NV_OLD)
        self.assertIn("vulkan-nouveau", out)
        self.assertNotIn("nvidia-open", out)

    def test_hybrid_gets_prime(self):
        self.assertIn("nvidia-prime", self.detect(INTEL + "\n" + NV_TURING))

    def test_amd_gets_radeon_vulkan(self):
        out = self.detect(AMD)
        self.assertIn("vulkan-radeon", out)
        self.assertNotIn("nvidia", out)

    def test_intel_alone_needs_no_gpu_package(self):
        out = self.detect(INTEL)
        self.assertNotIn("nvidia", out)
        self.assertNotIn("vulkan-radeon", out)

    def test_vm_gets_guest_tools_and_no_gpu_driver(self):
        out = self.detect(NV_TURING, virt="kvm")
        self.assertIn("qemu-guest-agent", out)
        self.assertNotIn("nvidia", out)


if __name__ == "__main__":
    unittest.main()
