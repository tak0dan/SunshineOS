"""The libalpm hooks Sunshine ships: well formed, pointing at tools that exist, and covering what EndeavourOS, CachyOS and Garuda cover."""
import configparser
import fnmatch
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
HOOKS = REPO / "overlay/system/usr/share/libalpm/hooks"
BINS = (REPO / "overlay/system/usr/local/bin", REPO / "profile/airootfs/usr/local/bin")


def parse(path):
    """Hooks repeat keys (Target, Operation): collect them as lists."""
    out, section = {}, None
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            section = line.strip("[]")
            out.setdefault(section, {})
        elif "=" in line:
            k, v = (x.strip() for x in line.split("=", 1))
            out[section].setdefault(k, []).append(v)
        else:
            out[section].setdefault(line, [])
    return out


class Lint(unittest.TestCase):
    def test_every_hook_is_well_formed_and_runs_a_tool_that_exists(self):
        for hook in sorted(HOOKS.glob("*.hook")):
            h = parse(hook)
            self.assertIn("Trigger", h, hook.name)
            self.assertIn("Action", h, hook.name)
            self.assertIn(h["Action"].get("When", [""])[0], ("PreTransaction", "PostTransaction"), hook.name)
            self.assertTrue(h["Action"].get("Description"), hook.name)
            exe = h["Action"]["Exec"][0].split()[0]
            if exe.startswith("/usr/local/bin/"):
                self.assertTrue(any((b / exe.rsplit("/", 1)[1]).exists() for b in BINS), f"{hook.name}: {exe} is not in the repo")

    def test_hooks_that_stop_a_transaction_are_pre_transaction(self):
        for hook in HOOKS.glob("*.hook"):
            h = parse(hook)
            if "AbortOnFail" in h["Action"]:
                self.assertEqual(h["Action"]["When"], ["PreTransaction"], hook.name)


class Reboot(unittest.TestCase):
    """What EndeavourOS (eos-reboot-recommended) and CachyOS (cachyos-reboot-required) ask a restart for."""
    TARGETS = parse(HOOKS / "92-sunshine-reboot-recommended.hook")["Trigger"]["Target"]

    def covered(self, pkg):
        return any(fnmatch.fnmatchcase(pkg, t) for t in self.TARGETS)

    def test_kernels_microcode_firmware_graphics_and_session_packages(self):
        for pkg in ("linux", "linux-lts", "linux-zen", "linux-hardened", "linux-rt", "linux-cachyos", "linux-cachyos-bore", "linux-cachyos-lts",
                    "linux-xanmod", "linux-lqx", "linux-tkg-bmq", "amd-ucode", "intel-ucode", "linux-firmware", "linux-firmware-nvidia",
                    "nvidia", "nvidia-open", "nvidia-open-dkms", "nvidia-utils", "nvidia-580xx-dkms", "mesa", "wayland", "egl-wayland",
                    "xorg-server", "xorg-xwayland", "systemd", "systemd-libs", "systemd-sysvcompat", "virtualbox-guest-utils",
                    "virtualbox-host-modules-arch", "xf86-video-amdgpu", "cryptsetup", "btrfs-progs", "grub", "glibc"):
            self.assertTrue(self.covered(pkg), pkg)

    def test_the_hook_only_reacts_to_upgrades(self):
        self.assertEqual(parse(HOOKS / "92-sunshine-reboot-recommended.hook")["Trigger"]["Operation"], ["Upgrade"])


class Sync(unittest.TestCase):
    """Garuda syncs the file systems after every transaction: a power cut right after an update must not leave a half-written kernel."""
    def test_a_post_transaction_sync_hook_runs_before_the_read_only_close(self):
        hook = HOOKS / "98-sunshine-sync.hook"
        h = parse(hook)
        self.assertEqual(h["Action"]["When"], ["PostTransaction"])
        self.assertEqual(h["Action"]["Exec"], ["/usr/bin/sync"])
        self.assertEqual(set(h["Trigger"]["Operation"]), {"Install", "Upgrade", "Remove"})
        self.assertLess(hook.name, "99-sunshine-readonly-close.hook")
        self.assertNotIn("AbortOnFail", h["Action"])


if __name__ == "__main__":
    unittest.main()
