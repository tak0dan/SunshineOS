import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from unison.catalogue import UnisonError
from unison.engine import Engine


def read(path):
    with open(path) as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.w, True)
        os.makedirs(f"{self.w}/bin")
        os.makedirs(f"{self.w}/config/hypr")
        for name in ("kreadconfig6", "kwriteconfig6", "xfconf-query", "gsettings", "plasma-apply-colorscheme", "plasma-apply-wallpaperimage", "qdbus6"):
            shutil.copy(f"{HERE}/fakes.py", f"{self.w}/bin/{name}")
            os.chmod(f"{self.w}/bin/{name}", 0o755)
        for name in ("plasmashell", "xfwm4", "Hyprland", "hyprctl", "thunar"):
            with open(f"{self.w}/bin/{name}", "w") as f:
                f.write("#!/bin/sh\n")
            os.chmod(f"{self.w}/bin/{name}", 0o755)
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ.update(HOME=self.w, XDG_CONFIG_HOME=f"{self.w}/config", XDG_STATE_HOME=f"{self.w}/state", FAKE_STORE=f"{self.w}/store.json",
                          PATH=f"{self.w}/bin:/usr/bin:/bin")
        for name in ("HYPRLAND_INSTANCE_SIGNATURE", "DBUS_SESSION_BUS_ADDRESS", "WAYLAND_DISPLAY", "DISPLAY"):
            os.environ.pop(name, None)
        with open(f"{self.w}/config/hypr/hyprland.lua", "w") as f:
            f.write('-- my config\nrequire("custom.general")\n')
        self.e = Engine()

    def store(self):
        try:
            return json.loads(read(f"{self.w}/store.json"))
        except FileNotFoundError:
            return {}


class Stacks(Base):
    def test_default_stack_changes_nothing(self):
        self.assertEqual(self.e.stacks[0]["members"], ["hyprland", "plasma", "xfce"])
        self.assertEqual(self.e.plan(), ([], []))
        self.assertEqual(read(f"{self.w}/config/hypr/hyprland.lua"), '-- my config\nrequire("custom.general")\n')

    def test_higher_stack_wins_and_dragging_changes_it(self):
        self.e.add_stack("Files", ["thunar", "plasma"])
        self.e.set("Desktops", "files.single_click", "on")
        self.e.set("Files", "files.single_click", "off")
        r = self.e.resolve()
        self.assertEqual((r["plasma", "files.single_click"]["stack"], r["thunar", "files.single_click"]["stack"]), ("Desktops", "Files"))
        self.assertEqual([(c["member"], c["winner"]) for c in self.e.conflicts()], [("plasma", "Desktops")])
        self.e.move_stack("Files", 0)
        self.assertEqual(self.e.resolve()["plasma", "files.single_click"]["value"], False)
        self.e.enable_stack("Files", False)
        self.assertEqual(self.e.resolve()["plasma", "files.single_click"]["value"], True)
        self.assertEqual([s["name"] for s in Engine().stacks], ["Files", "Desktops"])      # saved

    def test_moving_a_program_between_stacks(self):
        self.e.add_stack("Files", ["thunar"])
        self.e.move_member("plasma", "Desktops", "Files")
        self.assertEqual([s["members"] for s in self.e.stacks], [["hyprland", "xfce"], ["thunar", "plasma"]])

    def test_dangerous_values_are_refused(self):
        for key, value in (("appearance.font", 'x"; os.execute("rm") --'), ("appearance.font", "a\nexec = evil"), ("appearance.gtk_theme", "--help"),
                           ("appearance.accent_color", "red"), ("windows.gaps", 999), ("windows.gaps", "2.5"), ("input.keyboard_layouts", "us;x"),
                           ("appearance.color_scheme", "pink"), ("appearance.wallpaper", "relative.png"), ("no.such", 1)):
            with self.assertRaises(UnisonError, msg=(key, value)):
                self.e.set("Desktops", key, value)


class Apply(Base):
    def values(self):
        for key, value in (("appearance.accent_color", "#f5a97f"), ("windows.gaps", 8), ("windows.blur", True), ("appearance.cursor_size", 32),
                           ("motion.speed", 2.0), ("appearance.color_scheme", "dark"), ("input.natural_scroll", False)):
            self.e.set("Desktops", key, value)

    def test_apply_writes_every_desktop_and_undo_restores(self):
        with open(f"{self.w}/store.json", "w") as f:
            json.dump({"k:kdeglobals:General:AccentColor": "1,2,3"}, f)
        self.values()
        result = self.e.apply()
        self.assertEqual(result["failed"], [])
        s = self.store()
        self.assertEqual(s["k:kdeglobals:General:AccentColor"], "245,169,127")
        self.assertEqual(s["k:kdeglobals:KDE:AnimationDurationFactor"], "0.5")
        self.assertEqual(s["x:xsettings:/Gtk/CursorThemeSize"], "32")
        self.assertEqual(s["x:xsettings:/Net/ThemeName"], "Adwaita-dark")
        lua = read(f"{self.w}/config/hypr/unison.lua")
        self.assertIn("hl.config({ general = { gaps_in = 8 } })", lua)
        self.assertIn('hl.env("XCURSOR_SIZE", "32")', lua)
        self.assertIn("hl.config({ input = { touchpad = { natural_scroll = false } } })", lua)
        self.assertIn('active_border = "rgba(f5a97fee)"', lua)
        main = read(f"{self.w}/config/hypr/hyprland.lua")
        self.assertTrue(main.startswith("-- my config\n"))
        self.assertEqual(main.count('require("unison")'), 1)
        self.assertEqual(self.e.plan()[0], [])                      # applying again changes nothing
        undone = self.e.undo()
        self.assertEqual(undone["failed"], [])
        s = self.store()
        # the colour scheme had no earlier value to go back to; everything else is as before
        s.pop("k:kdeglobals:General:ColorScheme", None)
        self.assertEqual(s.pop("g:org.gnome.desktop.interface:color-scheme"), "default")      # gsettings always has a value: the default is written back
        self.assertEqual(s, {"k:kdeglobals:General:AccentColor": "1,2,3"})
        self.assertNotIn("gaps_in", read(f"{self.w}/config/hypr/unison.lua"))
        with self.assertRaises(UnisonError):
            self.e.undo()

    def test_animations_off_beats_speed(self):
        self.e.set("Desktops", "motion.speed", 2)
        self.e.set("Desktops", "motion.animations", False)
        self.e.apply()
        self.assertEqual(self.store()["k:kdeglobals:KDE:AnimationDurationFactor"], "0")

    def test_missing_program_is_skipped_with_a_reason(self):
        self.e.catalogue.adapters["xfce"]["detect"] = ["xfconf-query", "no-such-window-manager"]
        self.e.set("Desktops", "windows.workspaces", 6)
        changes, skipped = self.e.plan()
        self.assertIn("XFCE is not installed", [s["reason"] for s in skipped if s["member"] == "xfce"])

    def test_gtk_ini_keeps_other_lines(self):
        os.makedirs(f"{self.w}/config/gtk-3.0")
        with open(f"{self.w}/config/gtk-3.0/settings.ini", "w") as f:
            f.write("# mine\n[Settings]\ngtk-button-images=1\ngtk-theme-name=Old\n\n[Other]\nx=1\n")
        self.e.add_stack("GTK", ["gtk"])
        self.e.set("GTK", "appearance.gtk_theme", "adw-gtk3-dark")
        self.e.set("GTK", "appearance.icon_theme", "Papirus")
        self.e.apply()
        text = read(f"{self.w}/config/gtk-3.0/settings.ini")
        for line in ("# mine", "gtk-button-images=1", "gtk-theme-name=adw-gtk3-dark", "gtk-icon-theme-name=Papirus", "[Other]"):
            self.assertIn(line, text)
        self.e.undo()
        self.assertEqual(read(f"{self.w}/config/gtk-3.0/settings.ini"), "# mine\n[Settings]\ngtk-button-images=1\ngtk-theme-name=Old\n\n[Other]\nx=1\n")

    def test_classic_hyprland_conf(self):
        os.remove(f"{self.w}/config/hypr/hyprland.lua")
        with open(f"{self.w}/config/hypr/hyprland.conf", "w") as f:
            f.write("monitor=,preferred,auto,1\n")
        self.e.set("Desktops", "windows.corner_radius", 9)
        self.e.apply()
        self.assertIn("decoration:rounding = 9", read(f"{self.w}/config/hypr/unison.conf"))
        self.assertIn("source = ~/.config/hypr/unison.conf", read(f"{self.w}/config/hypr/hyprland.conf"))

    def test_import_current_values(self):
        with open(f"{self.w}/store.json", "w") as f:
            json.dump({"k:kdeglobals:General:AccentColor": "245,169,127", "k:kdeglobals:General:font": "Inter,11,-1,5",
                       "k:kdeglobals:General:ColorScheme": "BreezeDark", "k:kcminputrc:Mouse:cursorSize": "48"}, f)
        taken = self.e.import_from("Desktops", "plasma")
        self.assertEqual((taken["appearance.accent_color"], taken["appearance.font"], taken["appearance.color_scheme"], taken["appearance.cursor_size"]),
                         ("#f5a97f", "Inter", "dark", 48))

    def test_user_adapter_extends_the_list(self):
        os.makedirs(f"{self.w}/config/sunshine-unison/adapters")
        with open(f"{self.w}/config/sunshine-unison/adapters/foo.toml", "w") as f:
            f.write('id="foo"\nname="Foo"\n[map."appearance.font"]\nwrite=[{backend="ini",file="foo/foo.ini",section="ui",key="font"}]\n')
        with open(f"{self.w}/config/sunshine-unison/adapters/bad.toml", "w") as f:
            f.write('id="bad"\nname="Bad"\n[map."appearance.font"]\nwrite=[{backend="ini",file="../../etc/x",section="a",key="b"}]\n')
        e = Engine()
        self.assertIn("foo", e.catalogue.adapters)
        self.assertNotIn("bad", e.catalogue.adapters)
        e.add_stack("Mine", ["foo"])
        e.set("Mine", "appearance.font", "Inter")
        e.apply()
        self.assertIn("font=Inter", read(f"{self.w}/config/foo/foo.ini"))

    @unittest.skipUnless(shutil.which("Hyprland", path="/usr/bin"), "no Hyprland on this machine")
    def test_hyprland_accepts_the_generated_file(self):
        for key, value in (("windows.gaps", 8), ("windows.corner_radius", 14), ("windows.border_width", 2), ("windows.inactive_opacity", 0.9),
                           ("windows.blur", True), ("windows.shadows", False), ("motion.animations", True), ("appearance.accent_color", "#f5a97f"),
                           ("input.keyboard_layouts", "us,ua"), ("input.repeat_rate", 35), ("input.repeat_delay", 300), ("input.natural_scroll", True),
                           ("input.tap_to_click", True), ("appearance.cursor_size", 24)):
            self.e.set("Desktops", key, value)
        self.e.apply()
        cfg = f"{self.w}/verify.lua"
        shutil.copy(f"{self.w}/config/hypr/unison.lua", cfg)
        os.makedirs(f"{self.w}/run", mode=0o700)
        r = subprocess.run(["/usr/bin/Hyprland", "--verify-config", "-c", cfg], capture_output=True, text=True, timeout=60,
                           env={"HOME": self.w, "XDG_RUNTIME_DIR": f"{self.w}/run", "PATH": "/usr/bin"})
        self.assertIn("config ok", r.stdout, r.stdout[-2000:] + r.stderr[-1000:])


if __name__ == "__main__":
    unittest.main()
