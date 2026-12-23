"""The installer's Apps page offers apps with a "needs" list (online, cpu-v3) only when the installer has those; everything else is unchanged.
Builds the real AppsPage.cpp against Qt (offscreen); skipped when the Qt 6 build tools are missing."""
import json
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "pkgs/calamares/sunshineappsview"


def tools():
    moc = shutil.which("qt6-moc") or ("/usr/lib/qt6/moc" if Path("/usr/lib/qt6/moc").exists() else None)
    if not (moc and shutil.which("g++") and shutil.which("pkg-config")):
        return None
    mods = subprocess.run(["pkg-config", "--cflags", "--libs", "Qt6Widgets"], text=True, capture_output=True)
    return (moc, shlex.split(mods.stdout)) if mods.returncode == 0 else None


@unittest.skipUnless(tools(), "Qt 6 build tools are unavailable")
class Needs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        moc, flags = tools()
        cls.tmp = TemporaryDirectory()
        d = Path(cls.tmp.name)
        subprocess.run([moc, str(PLUGIN / "AppsPage.h"), "-o", str(d / "moc.cpp")], check=True)
        cls.exe = d / "harness"
        subprocess.run(["g++", "-std=c++17", "-fPIC", f"-I{PLUGIN}", str(ROOT / "test/apps_page_needs.cpp"), str(PLUGIN / "AppsPage.cpp"),
                        str(d / "moc.cpp"), *flags, "-o", str(cls.exe)], check=True)
        subprocess.run([sys.executable, "-I", str(ROOT / "tools/catalogue.py"), "app-data", str(d / "apps.json")], check=True, capture_output=True)
        (d / "choice").write_text("sol\n\n")
        for mode, selected in (("primary", ["desktop-plasma"]), ("additional", [])):
            (d / f"{mode}.json").write_text(json.dumps({"sun": "sol", "mode": mode, "moons": [], "selected": selected}))
        cls.flavors = ROOT / "pkgs/sunshine-starmap/flavors"
        cls.dir = d

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def offered(self, caps):
        r = subprocess.run([str(self.exe), str(self.dir / "apps.json"), str(self.flavors), str(self.dir / "choice"), caps, str(self.dir / "primary.json"), str(self.dir / "additional.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return set(r.stdout.split())

    def test_online_and_cpu_apps_follow_what_the_installer_has(self):
        wants = {"kernel-zen": {"online"}, "kernel-cachyos": {"online"}, "cachyos-repos": {"online", "cpu-v3"}}
        apps = {a["id"]: a for a in json.loads((self.dir / "apps.json").read_text())["apps"]}
        for ident, needs in wants.items():
            self.assertEqual(set(apps[ident]["needs"]), needs)
        offline, online, online_cpu = self.offered(""), self.offered("online"), self.offered("online,cpu-v3")
        self.assertTrue({"firefox", "gaming", "kernel-lts"} <= offline, "apps without needs are always offered (gaming waits for the network by itself)")
        self.assertFalse(set(wants) & offline)
        self.assertEqual(set(wants) & online, {"kernel-zen", "kernel-cachyos"})
        self.assertEqual(set(wants) & online_cpu, set(wants))


if __name__ == "__main__":
    unittest.main()
