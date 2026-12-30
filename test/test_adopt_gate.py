"""sunshine-base acts only on a Sunshine system (marker /var/lib/sunshine/flavor) or the live medium: hooks, grub.d scripts, autostart, login drop-ins.
The staged package tree is checked here; test/docker-adopt-gate.sh installs the built package into a clean Arch container."""
import os, pathlib, re, shutil, subprocess, tarfile, tempfile, unittest

R = pathlib.Path(__file__).resolve().parent.parent
TAR = R / "pkgs/sunshine-base/sunshine-base-src.tar.zst"
GATE = "/usr/lib/sunshine/if-sunshine"


class Staged(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ, SUNSHINE_REPO_SRC=os.environ.get("SUNSHINE_REPO_SRC", str(R.parent / "sunshineos-repo")))
        subprocess.run(["bash", "tools/sync-overlay.sh"], cwd=R, env=env, check=True, capture_output=True)
        subprocess.run(["bash", "tools/stage-base.sh"], cwd=R, env=env, check=True, capture_output=True)
        cls.t = pathlib.Path(tempfile.mkdtemp())
        subprocess.run(["tar", "--zstd", "-xf", str(TAR), "-C", str(cls.t), "--no-same-owner"], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.t, True)

    def test_every_install_time_hook_goes_through_the_gate(self):
        """A hook is fine without the gate only when it starts hook-run (which has the same gate) or only syncs the disk."""
        for h in sorted((self.t / "usr/share/libalpm/hooks").glob("*.hook")):
            execs = re.findall(r"(?m)^Exec\s*=\s*(.*)$", h.read_text())
            for e in execs:
                with self.subTest(hook=h.name):
                    # the kernel-modules save/restore hooks (folded in from kernel-modules-hook) are deliberately ungated: they only rsync /usr/lib/modules
                    self.assertTrue(e.startswith((GATE, "/usr/lib/sunshine/hook-run")) or e == "/usr/bin/sync"
                                    or (h.name.startswith("10-sunshine-modules-") and "rsync" in e and "/usr/lib/modules" in e), e)

    def test_no_system_wide_drop_in_is_owned_by_the_package(self):
        with tarfile.open(fileobj=subprocess.Popen(["zstd", "-dc", str(TAR)], stdout=subprocess.PIPE).stdout, mode="r|") as tf:
            names = {m.name.removeprefix("./") for m in tf}
        for path in ("etc/sddm.conf.d/10-sunshine.conf", "etc/sddm.conf.d/20-sunshine-sessions.conf", "etc/systemd/system.conf.d/50-sunshine-watchdog.conf"):
            self.assertNotIn(path, names)
            self.assertIn("usr/share/sunshine/adopt/" + path, names)
        self.assertIn("usr/lib/sunshine/if-sunshine", names)

    def test_autostart_and_grub_scripts_are_gated(self):
        self.assertIn(f"Exec={GATE} ", (self.t / "etc/xdg/autostart/sunshine-user-palette.desktop").read_text())
        for g in ("11_sunshine_modes", "42_nixos", "90_sunshine_power"):
            self.assertIn("/var/lib/sunshine/flavor", (self.t / "etc/grub.d" / g).read_text())

    def test_gate_script(self):
        gate = R / "overlay/system/usr/local/lib/sunshine/if-sunshine"
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        run = lambda: subprocess.run([str(gate), "sh", "-c", "echo ran"], env=dict(os.environ, SUN_ROOT=str(root)), capture_output=True, text=True)
        self.assertEqual(run().stdout, "" if not pathlib.Path("/run/archiso").is_dir() else "ran\n")
        (root / "var/lib/sunshine").mkdir(parents=True)
        (root / "var/lib/sunshine/flavor").write_text("sirius\n")
        self.assertEqual(run().stdout, "ran\n")


class Identity(unittest.TestCase):
    """sunshine-identity apply adopts a system: marker and drop-ins; check sees a missing drop-in."""
    def test_apply_writes_marker_and_drop_ins(self):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        src = R / "profile/airootfs/usr/share/sunshine/identity"
        shutil.copytree(src, root / "usr/share/sunshine/identity")
        ad = root / "usr/share/sunshine/adopt/etc/sddm.conf.d"
        ad.mkdir(parents=True)
        (root / "etc").mkdir()
        (ad / "10-sunshine.conf").write_text("[Theme]\nCurrent=sunshine-sunrise\n")
        # the real tool needs root; fakeroot-less: run it in a user namespace
        if subprocess.run(["unshare", "-r", "true"], capture_output=True).returncode:
            self.skipTest("no user namespaces")
        cmd = ["unshare", "-r", "bash", str(R / "profile/airootfs/usr/local/bin/sunshine-identity"), "apply", "--quiet", "--root", str(root)]
        out = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual((root / "var/lib/sunshine/flavor").read_text(), "sol\n")
        self.assertEqual((root / "etc/sddm.conf.d/10-sunshine.conf").read_text(), "[Theme]\nCurrent=sunshine-sunrise\n")
        self.assertIn('ID=sunshineos', (root / "usr/lib/os-release").read_text())


class Migration(unittest.TestCase):
    def test_marker_only_for_a_sunshine_os_release(self):
        script = (R / "overlay/system/usr/share/sunshine/migrations/0026-sunshine-marker.sh").read_text()
        self.assertIn("= sunshineos ]", script)
        self.assertIn("exit 0   # not a Sunshine system", script)
        inst = (R / "pkgs/sunshine-base/sunshine-base.install").read_text()
        self.assertIn("_adopt_existing", inst)
        self.assertRegex(inst, r"post_upgrade\(\) \{[^}]*_adopt_existing;")


if __name__ == "__main__":
    unittest.main()
