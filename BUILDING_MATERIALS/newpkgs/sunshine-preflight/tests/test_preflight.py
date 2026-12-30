import json, os, stat, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = os.path.join(HERE, "..", "bin", "sunshine-preflight")


class Preflight(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(); self.root = f"{self.w}/r"; self.bin = f"{self.w}/bin"
        for d in (self.bin, f"{self.root}/proc", f"{self.root}/var/lib/pacman"):
            os.makedirs(d)
        open(f"{self.root}/proc/cmdline", "w").write("root=UUID=1 rootflags=subvol=@ rw\n")
        self.fake("pacman", 'case "$1" in -Dk) exit 0;; -Qi) echo "Build Date      : $(date)";; -Q) for f in %s/has-*; do [ -e "$f" ] && { n=${f##*/has-}; echo "$n 1.0-1"; }; done; exit 0;; esac' % self.w)
        self.fake("pgrep", "exit 1"); self.fake("curl", "[ ! -f %s/offline ]" % self.w); self.fake("checkupdates", "cat %s/updates 2>/dev/null" % self.w)
        self.fake("faillock", "exit 0"); self.fake("systemd-inhibit", 'echo inhibit >> %s/log; while case "$1" in --*) true;; *) false;; esac; do shift; done; exec "$@"' % self.w)

    def install(self, *names):
        for n in names:
            open(f"{self.w}/has-{n}", "w").close()

    def battery(self, cap="80", online=False):
        os.makedirs(f"{self.root}/sys/class/power_supply/BAT0", exist_ok=True)
        open(f"{self.root}/sys/class/power_supply/BAT0/capacity", "w").write(cap + "\n")

    def rootfs(self, fstype):
        os.makedirs(f"{self.root}/proc/self", exist_ok=True)
        open(f"{self.root}/proc/self/mounts", "w").write(f"/dev/sda2 / {fstype} rw 0 0\n")

    def states(self, *args):
        return {c["check"]: c["state"] for c in json.loads(self.run_tool("check", "--json", *args).stdout)["checks"]}

    def fake(self, name, body):
        path = f"{self.bin}/{name}"; open(path, "w").write(f"#!/bin/sh\n{body}\n"); os.chmod(path, 0o755)

    def run_tool(self, *args, free="9000"):
        env = dict(os.environ, SUNSHINE_ROOT=self.root, SUNSHINE_FREE_MB=free, PATH=f"{self.bin}:{os.environ['PATH']}")
        return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, env=env, timeout=60)

    def state(self, name, *args, **kw):
        r = self.run_tool("check", "--json", *args, **kw); data = json.loads(r.stdout)
        return {c["check"]: c["state"] for c in data["checks"]}[name], r.returncode

    def test_clean_system_passes(self):
        self.assertEqual(self.run_tool().returncode, 0)

    def test_snapshot_boot_blocks(self):
        open(f"{self.root}/proc/cmdline", "w").write("rootflags=subvol=@/.snapshots/3/snapshot\n")
        self.assertEqual(self.state("snapshot-boot"), ("block", 2))

    def test_low_space(self):
        self.assertEqual(self.state("disk-space", free="500"), ("block", 2))
        self.assertEqual(self.state("disk-space", free="2000"), ("warn", 1))

    def test_stale_lock_blocks(self):
        open(f"{self.root}/var/lib/pacman/db.lck", "w").close()
        self.assertEqual(self.state("pacman-lock"), ("block", 2))

    def test_offline_blocks(self):
        open(f"{self.w}/offline", "w").close()
        self.assertEqual(self.state("network"), ("block", 2))

    def test_nvidia_without_kernel_partner_blocks(self):
        self.install("linux", "nvidia-open")
        open(f"{self.w}/updates", "w").write("linux 7.1 -> 7.2\n")
        self.assertEqual(self.state("nvidia-kernel")[0], "block")
        open(f"{self.w}/updates", "w").write("linux 7.1 -> 7.2\nnvidia-open 600 -> 601\n")
        self.assertEqual(self.state("nvidia-kernel")[0], "ok")

    def test_laptop_without_nvidia_never_sees_the_nvidia_check(self):
        self.install("linux", "linux-headers", "archlinux-keyring"); self.battery("80"); self.rootfs("ext4")
        st = self.states()
        self.assertEqual(st["nvidia-kernel"], "na")
        out = self.run_tool().stdout
        self.assertNotIn("nvidia", out.lower())
        self.assertIn("nvidia-kernel", self.run_tool("-v").stdout)       # the verbose flag says what was left out, and why

    def test_nvidia_desktop_names_the_real_packages(self):
        self.install("linux", "linux-lts", "nvidia-open", "nvidia-open-lts", "archlinux-keyring"); self.rootfs("btrfs")
        out = self.run_tool().stdout
        self.assertIn("linux 1.0-1 + nvidia-open 1.0-1", out); self.assertIn("linux-lts 1.0-1 + nvidia-open-lts 1.0-1", out)
        self.assertEqual(self.states()["power"], "na")                 # a desktop has no battery

    def test_hybrid_laptop_lts_kernel_blocks_on_its_own_module(self):
        self.install("linux-lts", "nvidia-open-lts", "nvidia-utils"); self.battery("90")
        open(f"{self.w}/updates", "w").write("linux-lts 6.12 -> 6.13\n")
        self.assertEqual(self.state("nvidia-kernel")[0], "block")
        self.assertEqual(self.states()["power"], "ok")

    def test_dkms_nvidia_and_headers_do_not_trigger_the_prebuilt_check(self):
        self.install("linux", "linux-headers", "nvidia-dkms")
        self.assertEqual(self.states()["nvidia-kernel"], "na")

    def test_vm_guest_shows_only_what_exists(self):
        self.install("linux")
        shown = [l for l in self.run_tool().stdout.splitlines() if l.strip()]
        names = [l.split()[2] for l in shown]
        self.assertNotIn("nvidia-kernel", names); self.assertNotIn("power", names); self.assertNotIn("keyring", names)

    def test_restore_point_check_only_on_btrfs(self):
        self.rootfs("ext4"); self.assertEqual(self.states()["snapshot-boot"], "na")
        self.rootfs("btrfs"); self.assertEqual(self.states()["snapshot-boot"], "ok")
        self.rootfs("ext4"); open(f"{self.root}/proc/cmdline", "w").write("rootflags=subvol=@/.snapshots/3/snapshot\n")
        self.assertEqual(self.states()["snapshot-boot"], "block")

    def test_every_check_declares_what_it_applies_to(self):
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("pf", TOOL); spec = importlib.util.spec_from_loader("pf", loader)
        mod = importlib.util.module_from_spec(spec); loader.exec_module(mod)
        self.assertTrue(mod.CHECKS)
        for name, fn, applies in mod.CHECKS:
            self.assertTrue(callable(applies), name)
        with self.assertRaises(TypeError):                              # a check cannot be added without saying when it applies
            mod.registered("new-check")

    def test_low_battery(self):
        os.makedirs(f"{self.root}/sys/class/power_supply/BAT0")
        open(f"{self.root}/sys/class/power_supply/BAT0/capacity", "w").write("10\n")
        self.assertEqual(self.state("power"), ("block", 2))

    def test_run_inhibits_sleep_and_refuses_when_blocked(self):
        r = self.run_tool("run", "--", "sh", "-c", f"echo ran > {self.w}/ran")
        self.assertEqual(r.returncode, 0, r.stdout); self.assertTrue(os.path.exists(f"{self.w}/ran")); self.assertTrue(os.path.exists(f"{self.w}/log"))
        os.remove(f"{self.w}/ran"); open(f"{self.w}/offline", "w").close()
        r = self.run_tool("run", "--", "sh", "-c", f"echo ran > {self.w}/ran")
        self.assertEqual(r.returncode, 2); self.assertFalse(os.path.exists(f"{self.w}/ran"))


if __name__ == "__main__":
    unittest.main()
