"""Any edition can wear any sun, "default" leaves no trace, and no package-owned file is edited."""
import os, pathlib, shutil, subprocess, sys, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOL = REPO / "overlay/system/usr/local/bin/sunshine-visuals"


class Visuals(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        editions = self.root / "usr/share/sunshine/editions"
        shutil.copytree(REPO / "overlay/system/usr/share/sunshine/editions/sol", editions / "sol")
        for sun in ("sirius", "canopus"):
            shutil.copytree(REPO / f"branding/editions/{sun}", editions / sun, ignore=shutil.ignore_patterns("wallpaper*", "classic"))
            wall = self.root / f"usr/share/backgrounds/sunshine-{sun}"
            wall.mkdir(parents=True)
            (wall / f"sunshine-{sun}-2-3840x2160.jpg").write_bytes(b"jpg")
        theme = self.root / "usr/share/grub/themes/sunshine"
        theme.mkdir(parents=True)
        (theme / "theme.txt").write_text("theme")
        shutil.copy(REPO / "overlay/system/usr/share/grub/themes/sunshine/logo.png", theme / "logo.png")
        (self.root / "usr/share/sddm/themes/sunshine-sunrise").mkdir(parents=True)
        (self.root / "etc/default").mkdir(parents=True)
        self.grub = 'GRUB_TIMEOUT=5\nGRUB_THEME="/usr/share/grub/themes/sunshine/theme.txt"\n'
        (self.root / "etc/default/grub").write_text(self.grub)

    def run_tool(self, *args, code=0):
        env = {**os.environ, "SUNSHINE_VISUALS_ROOT": str(self.root)}
        run = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout

    def text(self, p):
        return (self.root / p).read_text()

    def test_sun_then_sol_then_default(self):
        theme = "usr/share/grub/themes/sunshine/logo.png"
        owned = (self.root / theme).read_bytes()
        self.run_tool("set", "sirius")
        self.assertEqual(self.run_tool("current").strip(), "sirius")
        self.assertEqual(os.readlink(self.root / "etc/sunshine/edition-logo.png"), "/usr/share/sunshine/editions/sirius/logo.png")
        self.assertIn("accentColor=#4d8bff", self.text("usr/share/sddm/themes/sunshine-sunrise/theme.conf.user"))
        self.assertIn("themes/sunshine-visuals/theme.txt", self.text("etc/default/grub"))
        self.assertTrue((self.root / "usr/local/share/icons/hicolor/48x48/apps/start-here.png").is_file())
        self.assertEqual((self.root / theme).read_bytes(), owned)
        self.run_tool("set", "sol")
        self.assertEqual(self.run_tool("current").strip(), "sol")
        self.run_tool("default")
        self.assertEqual(self.text("etc/default/grub"), self.grub)
        for gone in ("etc/sunshine/visuals", "usr/share/grub/themes/sunshine-visuals",
                     "usr/share/sddm/themes/sunshine-sunrise/theme.conf.user",
                     "usr/local/share/icons/hicolor/48x48/apps/start-here.png"):
            self.assertFalse((self.root / gone).exists(), gone)

    def test_choice_comes_back_after_an_update(self):
        self.run_tool("set", "canopus")
        (self.root / "etc/sunshine/edition-logo.txt").unlink()
        (self.root / "etc/sunshine/edition-logo.txt").write_text("packaged Sol logo")
        self.run_tool("reapply")
        self.assertEqual(os.readlink(self.root / "etc/sunshine/edition-logo.txt"), "/usr/share/sunshine/editions/canopus/fastfetch.txt")

    def test_someone_elses_boot_theme_is_left_alone(self):
        (self.root / "etc/default/grub").write_text('GRUB_THEME="/boot/mine/theme.txt"\n')
        self.run_tool("set", "sirius")
        self.assertEqual(self.text("etc/default/grub"), 'GRUB_THEME="/boot/mine/theme.txt"\n')

    def test_unknown_or_missing_sun_changes_nothing(self):
        self.run_tool("set", "../../etc", code=1)
        self.run_tool("set", "polaris", code=1)
        self.assertFalse((self.root / "etc/sunshine/visuals").exists())


if __name__ == "__main__":
    unittest.main()
