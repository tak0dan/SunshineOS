import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = f"{HERE}/../bin/sunshine-flavor"


class Flavors(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.w, True)
        shutil.copytree(f"{HERE}/../flavors", f"{self.w}/flavors", symlinks=True); shutil.rmtree(f"{self.w}/flavors/sirius/root")  # the test builds its own small overlay
        os.makedirs(f"{self.w}/flavors/sirius/root/etc/sunshine"); os.makedirs(f"{self.w}/flavors/sirius/root/usr/local/bin"); os.makedirs(f"{self.w}/flavors/sirius/root/etc/systemd/system")
        for p, t in (("etc/sunshine/edition", "Sirius\n"), ("usr/local/bin/sunshine-declare", "#!/bin/sh\n")):
            with open(f"{self.w}/flavors/sirius/root/{p}", "w") as f: f.write(t)
        os.makedirs(f"{self.w}/flavors/sirius/root/etc/nix")
        with open(f"{self.w}/flavors/sirius/root/etc/nix/nix.conf", "w") as f: f.write("ours\n")
        os.makedirs(f"{self.w}/bin")
        with open(f"{self.w}/bin/pacman", "w") as f: f.write(f"#!/bin/sh\n[ -f {self.w}/nix-installed ]\n")
        os.chmod(f"{self.w}/bin/pacman", 0o755)
        os.symlink("/usr/lib/systemd/system/x.service", f"{self.w}/flavors/sirius/root/etc/systemd/system/x.service")
        self.root = f"{self.w}/target"; os.makedirs(self.root)

    def run_(self, *a):
        return subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVORS=f"{self.w}/flavors", PATH=f"{self.w}/bin:/usr/bin:/bin"))

    def read(self, p):
        with open(f"{self.root}/{p}") as f: return f.read()

    def test_offline_sirius_copies_files_and_postpones_nix(self):
        r = self.run_("apply", "sirius", "--root", self.root, "--offline"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("etc/sunshine/edition"), "Sirius\n")
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\n")
        self.assertTrue(os.access(f"{self.root}/usr/local/bin/sunshine-declare", os.X_OK))
        self.assertTrue(os.path.islink(f"{self.root}/etc/systemd/system/x.service"))
        self.assertEqual(self.run_("current", "--root", self.root).stdout, "sirius\n")
        self.run_("apply", "sirius", "--root", self.root, "--offline")
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\n")

    def test_package_configuration_waits_for_the_package(self):
        self.run_("apply", "sirius", "--root", self.root, "--offline")
        self.assertFalse(os.path.exists(f"{self.root}/etc/nix/nix.conf"))
        self.run_("finish", "--root", self.root)
        self.assertFalse(os.path.exists(f"{self.root}/etc/nix/nix.conf"))
        open(f"{self.w}/nix-installed", "w").close()
        self.assertIn("finished", self.run_("finish", "--root", self.root).stdout)
        self.assertEqual(self.read("etc/nix/nix.conf"), "ours\n")

    def test_sol_is_default_and_future_stars_cannot_be_installed(self):
        self.assertEqual(self.run_("current", "--root", self.root).stdout, "sol\n")
        self.assertEqual(self.run_("apply", "sol", "--root", self.root, "--offline").returncode, 0)
        self.assertNotEqual(self.run_("apply", "vega", "--root", self.root, "--offline").returncode, 0)
        self.assertNotEqual(self.run_("apply", "../etc", "--root", self.root).returncode, 0)

    def test_every_star_is_on_the_map(self):
        for name in (n for n in os.listdir(f"{HERE}/../flavors") if n.endswith(".json")):
            with open(f"{HERE}/../flavors/{name}") as f: d = json.load(f)
            for key in ("id", "name", "color", "x", "y", "available", "description"): self.assertIn(key, d, name)
            self.assertTrue(0 < d["x"] < 1 and 0 < d["y"] < 1)


if __name__ == "__main__":
    unittest.main()
