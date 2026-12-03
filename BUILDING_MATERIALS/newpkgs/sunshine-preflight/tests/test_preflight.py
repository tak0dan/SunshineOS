import json, os, stat, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = os.path.join(HERE, "..", "bin", "sunshine-preflight")


class Preflight(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(); self.root = f"{self.w}/r"; self.bin = f"{self.w}/bin"
        for d in (self.bin, f"{self.root}/proc", f"{self.root}/var/lib/pacman"):
            os.makedirs(d)
        open(f"{self.root}/proc/cmdline", "w").write("root=UUID=1 rootflags=subvol=@ rw\n")
        self.fake("pacman", 'case "$1" in -Dk) exit 0;; -Qi) echo "Build Date      : $(date)";; -Qq) [ -f %s/has-$2 ];; esac' % self.w)
        self.fake("pgrep", "exit 1"); self.fake("curl", "[ ! -f %s/offline ]" % self.w); self.fake("checkupdates", "cat %s/updates 2>/dev/null" % self.w)
        self.fake("faillock", "exit 0"); self.fake("systemd-inhibit", 'echo inhibit >> %s/log; while case "$1" in --*) true;; *) false;; esac; do shift; done; exec "$@"' % self.w)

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
        open(f"{self.w}/has-nvidia-open", "w").close()
        open(f"{self.w}/updates", "w").write("linux 7.1 -> 7.2\n")
        self.assertEqual(self.state("nvidia-kernel")[0], "block")
        open(f"{self.w}/updates", "w").write("linux 7.1 -> 7.2\nnvidia-open 600 -> 601\n")
        self.assertEqual(self.state("nvidia-kernel")[0], "ok")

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
