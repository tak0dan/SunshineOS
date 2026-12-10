"""Gaming setup must not pick NVIDIA kernel modules itself: a second flavour conflicts and the whole install fails."""
import pathlib, re, subprocess, unittest

SCRIPT = (pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-gaming").read_text()
FUNCTIONS = "\n".join(re.search(rf"^{name}\(\) \{{.*?^\}}", SCRIPT, re.M | re.S).group(0) for name in ("nvidia_pkgs", "vendor_pkgs"))


def packages(installed, card="10de:2684"):
    stubs = f"""lspci() {{ echo '01:00.0 VGA compatible controller [0300]: NVIDIA Corporation Device [{card}]'; }}
pacman() {{ printf '%s\\n' {installed}; }}
"""
    run = subprocess.run(["bash", "-c", stubs + FUNCTIONS + "\nvendor_pkgs"], capture_output=True, text=True, check=True)
    return run.stdout.split()


class NvidiaPackages(unittest.TestCase):
    def test_current_card_with_the_shipped_driver(self):
        self.assertEqual(packages("nvidia-open nvidia-utils"), ["nvidia-utils", "lib32-nvidia-utils", "nvidia-settings"])

    def test_legacy_driver_gets_its_own_libraries(self):
        self.assertEqual(packages("nvidia-470xx-dkms nvidia-470xx-utils", "10de:1180"),
                         ["nvidia-470xx-utils", "lib32-nvidia-470xx-utils", "nvidia-470xx-settings"])

    def test_without_an_nvidia_driver_the_open_stack_is_used(self):
        self.assertIn("lib32-vulkan-nouveau", packages("mesa", "10de:1b80"))

    def test_no_kernel_module_is_ever_requested(self):
        for installed in ("nvidia-open nvidia-utils", "mesa"):
            self.assertFalse([p for p in packages(installed) if re.search(r"-(open|dkms|lts)\b", p)])


if __name__ == "__main__":
    unittest.main()
