"""Any edition can wear any sun, "default" leaves no trace, and no package-owned file is edited."""
import hashlib, json, os, pathlib, shutil, stat, subprocess, sys, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOL = REPO / "overlay/system/usr/local/bin/sunshine-visuals"


class Visuals(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        flavors = self.root / "usr/share/sunshine/flavors"
        flavors.mkdir(parents=True)
        for flavor in (REPO / "pkgs/sunshine-starmap/flavors").glob("*.json"):
            shutil.copy(flavor, flavors / flavor.name)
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

    def test_session_gate_keeps_one_desktop_out_of_another(self):
        home = self.root / "home/gate-user"
        (home / ".config").mkdir(parents=True)
        env = {**os.environ, "SUNSHINE_VISUALS_ROOT": str(self.root), "HOME": str(home),
               "XDG_CONFIG_HOME": str(home / ".config"), "XDG_CURRENT_DESKTOP": "LXQt"}
        run = subprocess.run([sys.executable, str(TOOL), "apply-user"], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        for other in ("sway", "i3", "waybar", "niri", "hypr"):
            self.assertFalse((home / ".config" / other).exists(), other)

    def test_theme_palette_uses_starmap_color_and_preserves_user_css(self):
        home = self.root / "home/palette-user"
        gtk = home / ".config/gtk-3.0/gtk.css"
        gtk.parent.mkdir(parents=True)
        gtk.write_text("/* personal rules */\nbutton { padding: 9px; }\n")
        gtk.chmod(0o600)
        env = {**os.environ, "SUNSHINE_VISUALS_ROOT": str(self.root), "HOME": str(home),
               "XDG_CONFIG_HOME": str(home / ".config")}
        # a waybar that has no style.css of its own must keep the packaged one: the palette is never the only content
        run = subprocess.run([sys.executable, str(TOOL), "apply-user"], capture_output=True, text=True, env=env)
        self.assertFalse((home / ".config/waybar/style.css").exists())
        (home / ".config/waybar").mkdir()
        (home / ".config/waybar/style.css").write_text("* { color: white; }\n")
        run = subprocess.run([sys.executable, str(TOOL), "apply-user"], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        first = gtk.read_text()
        self.assertIn("/* personal rules */", first)
        self.assertIn("button { padding: 9px; }", first)
        self.assertIn("@define-color sunshine_accent #ffc46b;", first)
        self.assertIn("#ffc46b", (home / ".config/waybar/style.css").read_text())
        self.run_tool("set", "sirius")
        (self.root / "etc/sunshine/visuals").write_text("sirius\n")
        run = subprocess.run([sys.executable, str(TOOL), "apply-user"], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        second = gtk.read_text()
        self.assertIn("@define-color sunshine_accent #4d8bff;", second)
        self.assertEqual(second.count("sunshine-palette:begin"), 1)
        self.assertEqual(second.count("sunshine-palette:end"), 1)
        self.assertIn("button { padding: 9px; }", second)
        self.assertEqual(gtk.stat().st_mode & 0o777, 0o600)

    def test_selected_color_reaches_native_wm_theme_fragments(self):
        home = self.root / "home/wm-user"
        config = home / "custom-config"
        for directory in ("sway", "i3", "hypr", "niri", "bspwm", "awesome"):
            (config / directory).mkdir(parents=True)
        (config / "sway/config").write_text("# my sway config\n")
        (config / "i3/config").write_text("# my i3 config\n")
        (config / "hypr/hyprland.conf").write_text("# my hyprland config\n")
        (config / "niri/config.kdl").write_text('include optional=true "custom.kdl"\n')
        (config / "bspwm/bspwmrc").write_text("#!/bin/sh\n")
        (config / "awesome/rc.lua").write_text("-- my awesome config\n")
        cosmic = config / "cosmic/com.system76.CosmicTheme.Dark/v2"
        cosmic.mkdir(parents=True)
        (cosmic / "accent").write_text('(base: "#E1A361FF", hover: "#C99660FF")\n')
        (self.root / "etc/sunshine").mkdir(parents=True)
        (self.root / "etc/sunshine/visuals").write_text("eirwen\n")
        env = {**os.environ, "SUNSHINE_VISUALS_ROOT": str(self.root), "HOME": str(home),
               "XDG_CONFIG_HOME": str(config)}
        run = subprocess.run([sys.executable, str(TOOL), "apply-user"], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        expected = {"sway/config": "#39cbed", "i3/config": "#39cbed",
                    "hypr/hyprland.conf": "rgba(39cbedff)", "niri/custom.kdl": "#39cbed",
                    "bspwm/bspwmrc": "#39cbed", "awesome/rc.lua": "#39cbed"}
        for relative, color in expected.items():
            value = (config / relative).read_text().lower()
            self.assertIn(color, value, relative)
            self.assertIn("sunshine-palette:begin", value, relative)
        self.assertIn("#39cbedff", (cosmic / "accent").read_text().lower())
        (config / "sway/config").write_text((config / "sway/config").read_text() + "# manual after palette\n")
        run = subprocess.run([sys.executable, str(TOOL), "apply-user"], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        sway = (config / "sway/config").read_text()
        self.assertIn("# my sway config", sway)
        self.assertIn("# manual after palette", sway)
        self.assertEqual(sway.count("sunshine-palette:begin"), 1)

    def test_choice_comes_back_after_an_update(self):
        self.run_tool("set", "canopus")
        (self.root / "etc/sunshine/edition-logo.png").unlink()
        (self.root / "etc/sunshine/edition-logo.png").write_text("packaged default logo")
        self.run_tool("reapply")
        self.assertEqual(os.readlink(self.root / "etc/sunshine/edition-logo.png"), "/usr/share/sunshine/editions/canopus/logo.png")

    def test_someone_elses_boot_theme_is_left_alone(self):
        (self.root / "etc/default/grub").write_text('GRUB_THEME="/boot/mine/theme.txt"\n')
        self.run_tool("set", "sirius")
        self.assertEqual(self.text("etc/default/grub"), 'GRUB_THEME="/boot/mine/theme.txt"\n')

    def test_unknown_or_missing_sun_changes_nothing(self):
        self.run_tool("set", "../../etc", code=1)
        self.run_tool("set", "polaris", code=1)
        self.assertFalse((self.root / "etc/sunshine/visuals").exists())


class PerUser(unittest.TestCase):
    """The terminal logo and the wallpaper of one person: ~/.config/fastfetch/logo/current and the Gate wallpapers."""

    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.home = self.root / "home"
        self.home.mkdir()
        shutil.copytree(REPO / "overlay/system/usr/share/sunshine/logos", self.root / "usr/share/sunshine/logos")
        (self.root / "etc/sunshine").mkdir(parents=True)
        shutil.copy(REPO / "overlay/system/usr/share/sunshine/editions/sol/logo.png", self.root / "etc/sunshine/edition-logo.png")
        editions = self.root / "usr/share/sunshine/editions"
        shutil.copytree(REPO / "overlay/system/usr/share/sunshine/editions/sol", editions / "sol")
        for sun in ("sirius", "betelgeuse", "capella", "polaris", "canopus"):
            folder = editions / sun
            folder.mkdir(parents=True)
            shutil.copy(REPO / f"branding/editions/{sun}/logo.png", folder / "logo.png")
        wall = self.root / "usr/share/sunshine"
        (wall / "wallpaper.png").write_bytes(b"png")
        for sun in ("sirius", "canopus"):
            folder = self.root / f"usr/share/backgrounds/sunshine-{sun}"
            folder.mkdir(parents=True)
            for n in range(1, 6):
                (folder / f"sunshine-{sun}-{n}-3840x2160.jpg").write_bytes(b"jpg")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.flavor("sirius")

    def flavor(self, sun):
        stub = self.bin / "sunshine-flavor"
        stub.write_text(f"#!/bin/sh\necho {sun}\n")
        stub.chmod(0o755)

    def run_tool(self, *args, code=0, base=None):
        env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP")}
        env.update(SUNSHINE_VISUALS_ROOT=str(self.root), HOME=str(self.home), PATH=f"{self.bin}:{os.environ['PATH']}")
        if base:
            env["SUNSHINE_VISUALS_FETCH_BASE"] = base
        run = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout, run.stderr

    def link(self):
        return self.home / ".config/fastfetch/logo/current"

    def test_every_sun_has_its_own_shipped_logo(self):
        suns = ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus")
        ids = {row["id"]: row for row in json.loads(self.run_tool("list", "logos", "--json")[0])}
        for sun in suns:
            self.assertIn(sun, ids)
            self.assertTrue((self.root / "usr/share/sunshine/editions" / sun / "logo.png").stat().st_size > 100)
        self.assertIn("default", ids)
        self.assertIn("img-main", ids)

    def test_choose_a_shipped_logo_and_go_back(self):
        self.assertEqual(self.run_tool("current-logo")[0].strip(), "none")
        self.run_tool("set-logo", "canopus")
        self.assertEqual(self.run_tool("current-logo")[0].strip(), "canopus")
        self.assertEqual(os.path.realpath(self.link()), str(self.root / "usr/share/sunshine/editions/canopus/logo.png"))
        self.assertTrue(self.link().is_symlink())
        self.run_tool("reset-logo")
        self.assertEqual(self.run_tool("current-logo")[0].strip(), "default")
        self.run_tool("set-logo", "nope", code=1)
        self.assertEqual(self.run_tool("current-logo")[0].strip(), "default")

    def test_a_hand_made_logo_file_is_kept(self):
        self.link().parent.mkdir(parents=True)
        self.link().write_text("mine")
        self.run_tool("set-logo", "sol")
        self.assertEqual((self.link().parent / "current.bak").read_text(), "mine")

    def test_upload_png_and_reject_text_and_garbage(self):
        picture = REPO / "overlay/system/usr/share/sunshine/logos/main.png"
        self.run_tool("set-logo", "--file", str(picture))
        custom = self.home / ".config/fastfetch/logo/custom/main.png"
        self.assertEqual(self.link().resolve(), custom.resolve())
        self.assertEqual(custom.read_bytes(), picture.read_bytes())
        art = self.root / "own.txt"
        art.write_text("\x1b[38;2;255;0;0mred\x1b[0m\n")
        self.run_tool("set-logo", "--file", str(art), "--name", "Red One", code=1)
        bad = self.root / "bad.txt"
        bad.write_bytes(b"title\x1b]0;x\x07\n")
        self.run_tool("set-logo", "--file", str(bad), code=1)
        self.assertEqual(self.link().resolve(), custom.resolve())

    def test_a_missing_logo_is_said_clearly(self):
        (self.root / "usr/share/sunshine/editions/capella/logo.png").unlink()
        out, err = self.run_tool("set-logo", "capella", code=1)
        self.assertIn("sunshine-art-capella", err)

    def test_gate_wallpapers(self):
        self.assertTrue(self.run_tool("gate-wallpaper", "canopus")[0].strip().endswith("sunshine-canopus-2-3840x2160.jpg"))
        self.assertTrue(self.run_tool("gate-wallpaper", "sol")[0].strip().endswith("usr/share/sunshine/wallpaper.png"))
        self.assertTrue(self.run_tool("gate-wallpaper")[0].strip().endswith("sunshine-sirius-2-3840x2160.jpg"))
        self.run_tool("gate-wallpaper", "betelgeuse", code=1)
        rows = json.loads(self.run_tool("list", "wallpapers", "--json")[0])
        self.assertEqual([r["id"] for r in rows if r["gate"]], ["sol-gate", "sirius-gate", "canopus-gate"])
        self.assertIn("canopus-hands", [r["id"] for r in rows])

    def test_first_login_sets_the_gate_of_the_edition_once(self):
        self.run_tool("apply-default-wallpaper")
        self.assertTrue(self.run_tool("current-wallpaper")[0].strip().endswith("sunshine-sirius-2-3840x2160.jpg"))
        self.run_tool("set-wallpaper", "canopus-orbit")
        self.run_tool("apply-default-wallpaper")
        self.assertTrue(self.run_tool("current-wallpaper")[0].strip().endswith("sunshine-canopus-3-3840x2160.jpg"))
        picture = self.root / "mine.jpg"
        picture.write_bytes(b"jpg")
        self.run_tool("set-wallpaper", "--file", str(picture))
        self.assertEqual(self.run_tool("current-wallpaper")[0].strip(), str(picture))
        self.run_tool("set-wallpaper", "../x", code=1)
        self.run_tool("set-wallpaper", "--file", str(self.root / "nothing.png"), code=1)

    def test_default_look_of_a_sun_wears_its_gate_on_the_login_screen(self):
        theme = self.root / "usr/share/sddm/themes/sunshine-sunrise"
        theme.mkdir(parents=True)
        editions = self.root / "usr/share/sunshine/editions"
        shutil.copytree(REPO / "branding/editions/sirius", editions / "sirius", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("wallpaper*", "classic"))
        self.run_tool("default")
        user = (theme / "theme.conf.user").read_text()
        self.assertIn("background=/usr/share/backgrounds/sunshine-sirius/sunshine-sirius-2-3840x2160.jpg", user)
        self.assertIn("logo=/usr/share/sunshine/editions/sirius/logo.png", user)
        self.flavor("sol")
        self.run_tool("default")
        self.assertFalse((theme / "theme.conf.user").exists())

    def serve(self, tree):
        base = self.root / "remote"
        shutil.copytree(tree, base / "overlay/system/usr/share/sunshine/logos")
        return "file://" + str(base)

    def test_fetch_logos_gets_back_what_was_deleted(self):
        base = self.serve(REPO / "overlay/system/usr/share/sunshine/logos")
        shutil.rmtree(self.root / "usr/share/sunshine/logos/fastfetch")
        out, _ = self.run_tool("fetch-logos", base=base)
        fetched = self.home / ".local/share/sunshine/logos/fastfetch"
        self.assertEqual(sorted(f.name for f in fetched.iterdir()), ["sol.txt"])
        self.assertEqual(stat.S_IMODE((fetched / "sol.txt").stat().st_mode), 0o644)
        self.run_tool("set-logo", "sirius", base=base)
        self.assertEqual(self.run_tool("current-logo")[0].strip(), "sirius")
        self.assertIn("nothing to fetch", self.run_tool("fetch-logos", base=base)[0])

    def test_fetch_logos_refuses_damaged_or_unreachable(self):
        base = self.serve(REPO / "overlay/system/usr/share/sunshine/logos")
        (self.root / "remote/overlay/system/usr/share/sunshine/logos/fastfetch/sol.txt").write_text("tampered\n")
        shutil.rmtree(self.root / "usr/share/sunshine/logos/fastfetch")
        out, err = self.run_tool("fetch-logos", base=base, code=1)
        self.assertIn("checksum", err)
        self.assertFalse((self.home / ".local/share/sunshine/logos/fastfetch/sol.txt").exists())
        self.assertFalse((self.home / ".local/share/sunshine/logos/fastfetch/sirius.txt").exists())
        out, err = self.run_tool("fetch-logos", base="file://" + str(self.root / "nowhere"), code=1)
        self.assertIn("internet connection", err)

    def test_manifest_matches_the_shipped_logos_and_the_branding(self):
        logos = REPO / "overlay/system/usr/share/sunshine/logos"
        listed = {}
        for line in (logos / "MANIFEST").read_text().splitlines():
            digest, name = line.split("  ", 1)
            listed[name] = digest
            self.assertEqual(hashlib.sha256((logos / name).read_bytes()).hexdigest(), digest, name)
        for file in list(logos.glob("*.png")) + list(logos.glob("fastfetch/*.txt")):
            self.assertIn(str(file.relative_to(logos)), listed)
        self.assertEqual({name for name in listed if name.startswith("fastfetch/")}, {"fastfetch/sol.txt"})
        self.assertEqual((logos / "fastfetch/sol.txt").read_bytes(), (REPO / "overlay/system/usr/share/sunshine/editions/sol/fastfetch.txt").read_bytes())

    def test_the_system_config_reads_the_logo_the_tool_sets(self):
        config = (REPO / "profile/airootfs/etc/xdg/fastfetch/config.jsonc").read_text()
        self.assertIn('"type": "auto"', config)
        self.assertIn('"source": "~/.config/fastfetch/logo/current"', config)
        skel = REPO / "overlay/skel/.config/fastfetch/logo/current"
        # A plain account starts with its Sun's PNG logo; shells repair a
        # missing PNG link to Sol's text logo for offline/partial installs.
        self.assertEqual(os.readlink(skel), "/etc/sunshine/edition-logo.png")


if __name__ == "__main__":
    unittest.main()
