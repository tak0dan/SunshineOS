"""Sunshine's NVIDIA settings leave with the driver, and both pacman hooks know every NVIDIA module package."""
import fnmatch, os, pathlib, re, subprocess, tempfile, tomllib, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SYSTEM = ROOT / "overlay/system"
DRIVERS = SYSTEM / "usr/local/bin/sunshine-drivers"
HOOK_RUN = SYSTEM / "usr/local/bin/sunshine-nvidia-initramfs"
LIB = SYSTEM / "usr/local/lib/sunshine/nvidia.sh"
MODPROBE = "options nvidia_drm modeset=1 fbdev=1\noptions nvidia NVreg_PreserveVideoMemoryAllocations=1\n"
FILES = {
    "etc/modprobe.d/sunshine-nvidia.conf": MODPROBE,
    "etc/modprobe.d/sunshine-nouveau.conf": "blacklist nouveau\n",
    "etc/modprobe.d/sunshine-nvidia-pm.conf": "options nvidia NVreg_DynamicPowerManagement=0x02\n",
    "etc/mkinitcpio.conf.d/sunshine-nvidia.conf": "MODULES+=(nvidia nvidia_modeset nvidia_uvm nvidia_drm)\n",
}
MODULE_PACKAGES = """nvidia nvidia-lts nvidia-open nvidia-open-lts nvidia-open-dkms nvidia-dkms nvidia-open-zen nvidia-beta-dkms
nvidia-580xx-dkms nvidia-470xx-dkms nvidia-390xx-dkms nvidia-340xx nvidia-340xx-lts-dkms linux-cachyos-nvidia
linux-cachyos-nvidia-open linux-cachyos-lts-nvidia-580xx""".split()
OTHER_PACKAGES = """linux-firmware-nvidia nvidia-utils nvidia-580xx-utils nvidia-580xx-settings lib32-nvidia-utils
nvidia-settings nvidia-prime opencl-nvidia libva-nvidia-driver egl-wayland xf86-video-nouveau vulkan-nouveau mesa""".split()


class FakeRoot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.bin = pathlib.Path(tmp.name, "root"), pathlib.Path(tmp.name, "bin")
        self.bin.mkdir()
        self.calls = pathlib.Path(tmp.name, "calls")
        self.calls.touch()
        self.installed("base mesa")
        self.stub("sudo", "echo 'tests never use sudo' >&2; exit 97")
        self.stub("modinfo", "exit 1")
        self.stub("mkinitcpio", f'echo "mkinitcpio $*" >>{self.calls}')
        self.stub("sunshine-drivers", f'exec bash {DRIVERS} "$@"')

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f"#!/bin/bash\n{body}\n")
        path.chmod(0o755)

    def installed(self, packages):
        self.stub("pacman", "printf '%s\\n' " + packages)

    def write(self, rel, text):
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_text(text)

    def configure(self):
        for rel, text in FILES.items():
            self.write(rel, text)

    def left(self):
        return sorted(rel for rel in FILES if (self.root / rel).exists())

    def run_script(self, *argv):
        env = {**os.environ, "SUNSHINE_ROOT": str(self.root), "PATH": f"{self.bin}:/usr/bin"}
        return subprocess.run(["bash", *map(str, argv)], env=env, capture_output=True, text=True, timeout=60)

    def rebuilds(self):
        return self.calls.read_text().count("mkinitcpio -P")


class Cleanup(FakeRoot):
    def test_driver_removed(self):
        self.configure()
        run = self.run_script(DRIVERS, "cleanup")
        self.assertEqual((run.returncode, self.left(), self.rebuilds()), (0, [], 1), run.stderr)
        self.assertIn("sunshine-nouveau.conf", run.stdout)
        self.assertIn("estart", run.stdout)

    def test_hook_removes_then_rebuilds_once(self):
        self.configure()
        run = self.run_script(HOOK_RUN)
        self.assertEqual((run.returncode, self.left(), self.rebuilds()), (0, [], 1), run.stderr)

    def test_any_module_package_keeps_the_files(self):
        self.configure()
        for package in MODULE_PACKAGES:
            self.installed(f"base {package}")
            run = self.run_script(DRIVERS, "cleanup")
            self.assertEqual((run.returncode, self.left(), self.rebuilds()), (0, sorted(FILES), 0), package)

    def test_libraries_and_firmware_do_not_count(self):
        self.configure()
        self.installed(" ".join(OTHER_PACKAGES))
        self.run_script(DRIVERS, "cleanup")
        self.assertEqual(self.left(), [])

    def test_module_built_outside_pacman_keeps_the_files_and_names_the_kernel_without_it(self):
        self.configure()
        for version in ("6.1-good", "6.2-bare"):
            self.write(f"usr/lib/modules/{version}/pkgbase", "linux\n")
        self.stub("modinfo", '[ "$2" = 6.1-good ]')
        run = self.run_script(DRIVERS, "cleanup")
        self.assertEqual((self.left(), self.rebuilds()), (sorted(FILES), 0))
        self.assertIn("6.2-bare", run.stdout)
        self.assertNotIn("6.1-good", run.stdout)

    def test_edited_file_is_set_aside_without_overwriting_an_older_copy(self):
        self.configure()
        rel = "etc/modprobe.d/sunshine-nvidia.conf"
        self.write(rel, MODPROBE + "options nvidia mine=1\n")
        self.write(rel + ".sunshine-saved", "older\n")
        run = self.run_script(DRIVERS, "cleanup")
        self.assertEqual(self.left(), [])
        self.assertEqual((self.root / (rel + ".sunshine-saved")).read_text(), "older\n")
        self.assertIn("mine=1", (self.root / (rel + ".sunshine-saved.1")).read_text())
        self.assertIn(".sunshine-saved.1", run.stdout)

    def test_clean_system_and_second_run_are_silent(self):
        self.write("etc/modprobe.d/other.conf", "blacklist nouveau\n")
        run = self.run_script(DRIVERS, "cleanup")
        self.assertEqual((run.returncode, run.stdout, run.stderr, self.rebuilds()), (0, "", "", 0))
        self.assertTrue((self.root / "etc/modprobe.d/other.conf").exists())

    def test_nothing_is_removed_when_packages_cannot_be_listed(self):
        self.configure()
        self.stub("pacman", "exit 1")
        run = self.run_script(DRIVERS, "cleanup")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(self.left(), sorted(FILES))

    def test_live_medium_is_left_alone(self):
        self.configure()
        (self.root / "run/archiso").mkdir(parents=True)
        self.run_script(DRIVERS, "cleanup")
        self.assertEqual(self.left(), sorted(FILES))

    def test_failed_delete(self):
        self.configure()
        self.stub("rm", "exit 1")
        self.assertNotEqual(self.run_script(DRIVERS, "cleanup").returncode, 0)
        self.assertEqual(self.run_script(HOOK_RUN).returncode, 0)

    def test_failed_rebuild(self):
        self.stub("mkinitcpio", "exit 1")
        for script, code in (((HOOK_RUN,), 0), ((DRIVERS, "cleanup"), 1)):
            self.configure()
            run = self.run_script(*script)
            self.assertEqual((run.returncode, self.left()), (code, []))
            self.assertIn("sudo sunshine-boot-rebuild", run.stdout + run.stderr)

    MARKER = "var/lib/sunshine/nvidia-rebuild-pending"

    def test_a_failed_rebuild_is_retried_until_it_succeeds(self):
        self.configure()
        self.stub("mkinitcpio", "exit 1")
        self.assertEqual(self.run_script(DRIVERS, "cleanup").returncode, 1)
        self.assertEqual(self.run_script(DRIVERS, "cleanup").returncode, 1)
        self.stub("mkinitcpio", f'echo "mkinitcpio $*" >>{self.calls}')
        self.assertEqual((self.run_script(DRIVERS, "cleanup").returncode, self.rebuilds()), (0, 1))
        self.assertFalse((self.root / self.MARKER).exists())
        self.run_script(DRIVERS, "cleanup")
        self.assertEqual(self.rebuilds(), 1)

    def test_every_drivers_command_finishes_a_pending_rebuild(self):
        self.stub("sunshine-hwdetect", "exit 0")
        for command in ("install", "auto", "update"):
            self.write(self.MARKER, "")
            run = self.run_script(DRIVERS, command)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertFalse((self.root / self.MARKER).exists(), command)
        self.assertEqual(self.rebuilds(), 3)

    MIGRATION = SYSTEM / "usr/share/sunshine/migrations/0023-nvidia-leftovers.sh"

    def test_migration_cleans_up_whatever_drivers_is_installed(self):
        self.configure()
        self.stub("sunshine-drivers", "echo usage; exit 2")      # the packaged one of an older base
        run = self.run_script(self.MIGRATION)
        self.assertEqual((run.returncode, self.left(), self.rebuilds()), (0, [], 1), run.stderr)

    def test_migration_without_the_library_is_put_off(self):
        self.configure()
        alone = self.root / "a/b/c/d/0023.sh"
        alone.parent.mkdir(parents=True)
        alone.write_text(self.MIGRATION.read_text())
        self.assertEqual(self.run_script(alone).returncode, 75)
        self.assertEqual(self.left(), sorted(FILES))

    def test_a_put_off_migration_is_neither_done_nor_failed(self):
        state = self.root / "state"
        self.write("migrations/0001-later.sh", "echo not yet; exit 75\n")
        script = (SYSTEM / "usr/local/bin/sunshine-migrate").read_text()
        for old, new in (("/usr/share/sunshine/migrations", self.root / "migrations"), ("/var/lib/sunshine/migrations", state),
                         ("/var/log/sunshine/migrations.log", self.root / "log"), ("/etc/sunshine/.image-build", self.root / "no"),
                         ("/usr/local/lib/sunshine/ui.sh", "/nonexistent")):
            script = script.replace(old, str(new))
        self.write("migrate", script)
        self.stub("id", "echo 0")
        self.stub("sunshine-snapshot", "exit 1")
        run = self.run_script(self.root / "migrate")
        self.assertEqual((run.returncode, list(state.iterdir())), (0, []), run.stdout)


@unittest.skipIf(subprocess.run("command -v sunshine-hwdetect", shell=True, capture_output=True).returncode == 0,
                 "sunshine-hwdetect is installed: the built-in plan is not reachable")
class BuiltInInstall(FakeRoot):
    def install(self):
        self.stub("lspci", "echo '01:00.0 VGA compatible controller [0300]: NVIDIA Corporation TU104 [10de:1e84]'")
        self.stub("lsusb", ":")
        self.stub("systemd-detect-virt", "echo none")
        self.stub("systemctl", ":")
        self.stub("findmnt", "echo ext4")
        self.stub("pacman", 'case "$1" in -Qq) [ -z "$2" ] && echo linux || exit 1;; -Si) [[ $2 == nvidia* ]];; esac')
        return self.run_script(DRIVERS, "install")

    def test_writes_the_shared_contents(self):
        run = self.install()
        self.assertEqual((run.returncode, self.rebuilds()), (0, 1), run.stdout + run.stderr)
        written = {rel: (self.root / rel).read_text() for rel in self.left()}
        self.assertEqual(written, {rel: text for rel, text in FILES.items() if "-pm" not in rel})

    def test_failed_initramfs_is_not_reported_as_success(self):
        self.stub("mkinitcpio", "exit 1")
        run = self.install()
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("Drivers installed", run.stdout)
        self.assertIn("sudo sunshine-boot-rebuild", run.stdout + run.stderr)


def triggers(hook, package):
    hit = False
    for target in re.findall(r"^Target = (.+)$", (SYSTEM / "usr/share/libalpm/hooks" / hook).read_text(), re.M):
        if fnmatch.fnmatchcase(package, target.lstrip("!")):
            hit = not target.startswith("!")
    return hit


class Coverage(unittest.TestCase):
    HOOKS = ("92-sunshine-reboot-recommended.hook", "93-sunshine-nvidia-initramfs.hook")

    def test_hooks_match_every_module_package(self):
        for hook in self.HOOKS:
            self.assertEqual([p for p in MODULE_PACKAGES if not triggers(hook, p)], [], hook)
        self.assertEqual([p for p in OTHER_PACKAGES if triggers(self.HOOKS[1], p)], [])
        self.assertTrue(triggers(self.HOOKS[0], "nvidia-580xx-utils"))
        self.assertTrue(triggers(self.HOOKS[0], "linux-firmware-nvidia"), "firmware still recommends a restart")

    def test_the_shared_file_is_packaged(self):
        self.assertIn("usr/local/lib/sunshine/nvidia.sh", (ROOT / "tools/stage-base.sh").read_text())

    def test_hwdetect_profiles_write_the_same_contents(self):
        found = [p for p in (pathlib.Path(os.environ.get("SUNSHINE_HWDETECT_PROFILES", "")),
                             ROOT.parent.parent / "repos/sunshine-hwdetect/data/profiles.toml",
                             pathlib.Path("/usr/share/sunshine-hwdetect/profiles.toml")) if p.is_file()]
        if not found:
            self.skipTest("no sunshine-hwdetect checkout")
        for profile in tomllib.loads(found[0].read_text())["profile"]:
            for path, text in profile.get("files", {}).items():
                if "nvidia" in path:
                    self.assertEqual(FILES.get(path.lstrip("/")), text, path)


if __name__ == "__main__":
    unittest.main()
