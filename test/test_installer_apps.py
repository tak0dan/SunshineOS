#!/usr/bin/env python3
"""The apps ticked in the installer are what the first update installs: the Calamares job, the generated list and sunshine-apps."""
import importlib.util, json, os, pathlib, re, shutil, stat, subprocess, tempfile, tomllib, unittest
from unittest import mock

SRC = pathlib.Path(__file__).resolve().parent.parent
APPS = SRC / "profile/airootfs/usr/local/bin/sunshine-apps"
spec = importlib.util.spec_from_file_location("sunshineapps", SRC / "profile/airootfs/usr/lib/calamares/modules/sunshineapps/main.py")
job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(job)

PACMAN = r'''#!/bin/sh
S=$SUNSHINE_APPS_ROOT/fake
case "$1" in
  -Qq) grep -qx -- "$2" $S/installed ;;
  -S) shift; for p in "$@"; do case "$p" in -*) ;; *) grep -qx -- "$p" $S/broken && exit 1;; esac; done
      for p in "$@"; do case "$p" in -*) ;; *) echo "$p" >> $S/installed; echo "$p" >> $S/log;; esac; done ;;
  *) exit 0 ;;
esac
'''


class Job(unittest.TestCase):
    def test_reads_both_kinds_of_entries_and_ignores_the_rest(self):
        # no wrapper packages: an app is ticked when ALL of its (upstream-named) packages are in the operations
        apps = [{"id": "zen", "aur": ["zen-browser-bin"]}, {"id": "vlc", "pacman": ["vlc"]}, {"id": "steam", "pacman": ["steam"]},
                {"id": "desktop-gnome", "pacman": ["gnome-shell", "nautilus"]}, {"id": "empty"}]
        ops = [{"source": "netinstall@netinstall", "try_install": ["zen-browser-bin", {"name": "vlc"}, {"package": "steam"}, "firefox", "gnome-shell", "../x"]},
               {"install": ["zen-browser-bin"]}]
        self.assertEqual(job.chosen(ops, apps), ["zen", "vlc", "steam"])

    def test_the_real_catalogue_maps_a_web_app_and_an_aur_only_app(self):
        apps = job.load_apps(str(SRC / "catalogue/apps.toml"))
        ops = [{"try_install": ["sunshine-webapp-outlook", "zen-browser-bin"]}]
        self.assertEqual(job.chosen(ops, apps), ["zen", "outlook"])

    def test_nothing_ticked(self):
        with tempfile.TemporaryDirectory() as t:
            with open(job.record(t, None)) as f:
                self.assertEqual(json.load(f), {"selected": []})


class Netinstall(unittest.TestCase):
    def test_first_update_apps_start_ticked_and_the_committed_list_is_current(self):
        with tempfile.TemporaryDirectory() as t:
            out = pathlib.Path(t) / "n.yaml"
            subprocess.run(["python3", str(SRC / "tools/catalogue.py"), "netinstall", str(out)], check=True, capture_output=True)
            text = out.read_text()
        self.assertEqual(text, (SRC / "profile/airootfs/usr/share/sunshine/netinstall.yaml").read_text())
        for app in tomllib.loads((SRC / "catalogue/apps.toml").read_text())["app"]:
            if app.get("first_update"):
                block = text.split(f"    - name: {json.dumps(app['name'], ensure_ascii=False)}\n", 1)[1].split("\n    - name:", 1)[0].split("\n- name:", 1)[0]
                self.assertIn("selected: true", block, app["id"])
                self.assertNotIn("sunshine-app-", block, app["id"])

    def test_desktop_choices_are_the_five_iso_bundles(self):
        text = (SRC / "profile/airootfs/usr/share/sunshine/netinstall.yaml").read_text()
        block = text.split('- name: "Desktops"', 1)[1].split('\n- name:', 1)[0]
        apps = {a["id"]: a for a in tomllib.loads((SRC / "catalogue/apps.toml").read_text())["app"]}
        offered = {i for i, a in apps.items() if i.startswith("desktop-") and json.dumps(a["name"], ensure_ascii=False) in block}
        self.assertEqual(offered, {"desktop-gnome", "desktop-xfce", "desktop-cosmic", "desktop-sway", "desktop-niri"})


class DesktopPruning(unittest.TestCase):
    def test_offline_install_keeps_selected_stack_and_prunes_the_other_iso_bundles(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            (root / "etc").mkdir(parents=True)
            (root / "etc/pacman.conf").write_text("[core]\n")
            catalogue = pathlib.Path(t) / "catalogue.toml"
            catalogue.write_text('''[[app]]\nid="desktop-gnome"\npacman=["gnome-shell", "gtk3"]\n[[app]]\nid="desktop-xfce"\npacman=["xfce4-session", "gtk3"]\n[[app]]\nid="desktop-cosmic"\npacman=["cosmic-session"]\n[[app]]\nid="desktop-sway"\npacman=["sway"]\n''')
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), mock.patch.object(job.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "xfce4-session\ncosmic-session\ngtk3\ngnome-shell\n"   # sway is not on the ISO
                job.prune_unselected_desktops(str(root), ["desktop-gnome"])
            cmd = run.call_args.args[0]
            removed = set(cmd[cmd.index("-Rnsu") + 2:])
            self.assertEqual(removed, {"xfce4-session", "cosmic-session"})
            self.assertNotIn("gtk3", removed)  # shared with the selected GNOME stack


    def test_a_refused_removal_never_fails_the_installation(self):
        with tempfile.TemporaryDirectory() as t:
            catalogue = pathlib.Path(t) / "catalogue.toml"
            catalogue.write_text('[[app]]\nid="desktop-sway"\npacman=["sway"]\n')
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), mock.patch.object(job.subprocess, "run") as run, \
                    mock.patch.object(job, "libcalamares") as lib:
                run.return_value.returncode = 1
                run.return_value.stdout = "sway\n"
                run.side_effect = lambda cmd, **kw: mock.Mock(returncode=0 if "-Qq" in cmd else 1, stdout="sway\n")
                job.prune_unselected_desktops(t, [])
            self.assertIn("sway", lib.utils.warning.call_args.args[0])


class DesktopProfiles(unittest.TestCase):
    def test_selected_gnome_profile_is_seeded_and_becomes_default_session(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            profiles = pathlib.Path(t) / "profiles"
            config = profiles / "gnome/config/gnome-shell"
            config.mkdir(parents=True)
            (config / "favorite-apps").write_text("['sunshine-store.desktop']\n")
            (profiles / "gnome/dconf.ini").write_text("[org/gnome/desktop/interface]\ncolor-scheme='prefer-dark'\n")
            session = root / "usr/share/wayland-sessions/gnome.desktop"
            session.parent.mkdir(parents=True)
            session.write_text("[Desktop Entry]\nName=GNOME\n")
            with mock.patch.object(job, "VISUALS", str(profiles)), mock.patch.object(job.subprocess, "run"):
                job.configure_desktops(str(root), ["desktop-gnome"])
            self.assertEqual((root / "etc/skel/.config/gnome-shell/favorite-apps").read_text(), "['sunshine-store.desktop']\n")
            self.assertIn("system-db:local", (root / "etc/dconf/profile/user").read_text())
            self.assertTrue((root / "etc/dconf/db/local.d/00-sunshine-gnome").is_file())
            self.assertIn("Session=/usr/share/wayland-sessions/gnome.desktop", (root / "var/lib/sddm/state.conf").read_text())

    def test_xfce_gets_the_shared_plasma_look_underneath_its_own_profile(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            profiles = pathlib.Path(t) / "profiles"
            (profiles / "plasma-look/config/gtk-3.0").mkdir(parents=True)
            (profiles / "plasma-look/config/gtk-3.0/settings.ini").write_text("[Settings]\ngtk-theme-name=Breeze-Dark\n")
            (profiles / "plasma-look/share/color-schemes").mkdir(parents=True)
            (profiles / "plasma-look/share/color-schemes/SunshineDark.colors").write_text("[General]\n")
            (profiles / "xfce/config/xfce4").mkdir(parents=True)
            (profiles / "xfce/config/xfce4/own").write_text("x")
            with mock.patch.object(job, "VISUALS", str(profiles)), mock.patch.object(job.subprocess, "run"):
                job.configure_desktops(str(root), ["desktop-xfce"])
            self.assertIn("Breeze-Dark", (root / "etc/skel/.config/gtk-3.0/settings.ini").read_text())
            self.assertTrue((root / "etc/skel/.local/share/color-schemes/SunshineDark.colors").is_file())
            self.assertTrue((root / "etc/skel/.config/xfce4/own").is_file())

    def test_niri_is_seeded_and_becomes_default_session_without_the_plasma_look(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            profiles = pathlib.Path(t) / "profiles"
            (profiles / "plasma-look/config").mkdir(parents=True)
            (profiles / "plasma-look/config/kdeglobals").write_text("x")
            (profiles / "niri/config/niri").mkdir(parents=True)
            (profiles / "niri/config/niri/config.kdl").write_text("// niri\n")
            session = root / "usr/share/wayland-sessions/niri.desktop"
            session.parent.mkdir(parents=True)
            session.write_text("[Desktop Entry]\nName=Niri\n")
            with mock.patch.object(job, "VISUALS", str(profiles)), mock.patch.object(job.subprocess, "run"):
                job.configure_desktops(str(root), ["desktop-niri"])
            self.assertTrue((root / "etc/skel/.config/niri/config.kdl").is_file())
            self.assertFalse((root / "etc/skel/.config/kdeglobals").exists())    # Niri uses the Hyprland dotfiles' look
            self.assertIn("Session=/usr/share/wayland-sessions/niri.desktop", (root / "var/lib/sddm/state.conf").read_text())


class AutoRotation(unittest.TestCase):
    def marker(self, root):
        return root / "etc/skel/.config/autorotate/enabled"

    def test_a_yoga_gets_it_without_being_asked(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t)
            self.assertTrue(job.enable_autorotate(str(root), [], yoga=True))
            self.assertTrue(self.marker(root).is_file())

    def test_any_other_computer_defaults_to_no(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t)
            self.assertFalse(job.enable_autorotate(str(root), ["firefox"], yoga=False))
            self.assertFalse(self.marker(root).exists())

    def test_any_other_computer_can_say_yes(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t)
            self.assertTrue(job.enable_autorotate(str(root), ["firefox", "autorotate"], yoga=False))
            self.assertTrue(self.marker(root).is_file())

    def test_the_installer_item_is_not_ticked_by_default(self):
        text = (SRC / "profile/airootfs/usr/share/sunshine/netinstall.yaml").read_text()
        block = text.split('    - name: "Screen auto-rotation"\n', 1)[1].split("\n    - name:", 1)[0].split("\n- name:", 1)[0]
        self.assertIn("selected: false", block)


class FirstUpdate(unittest.TestCase):
    def setUp(self):
        self.r = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.r)
        for d in ("fake", "bin", "etc", "var/lib/sunshine", "usr/share/sunshine"):
            (self.r / d).mkdir(parents=True)
        (self.r / "etc/pacman.conf").write_text("[multilib]\n")
        (self.r / "usr/share/sunshine/catalogue.toml").write_text('[[app]]\nid="zen"\nfirst_update=true\npacman=["zen-pkg"]\n[[app]]\nid="libreoffice"\nfirst_update=true\npacman=["lo-pkg"]\n[[app]]\nid="vlc"\npacman=["vlc-pkg"]\n')
        (self.r / "fake/installed").write_text("sunshine-base\n")
        (self.r / "fake/log").write_text("")
        (self.r / "fake/broken").write_text("")
        for name, body in (("pacman", PACMAN), ("curl", '#!/bin/sh\n[ ! -e "$SUNSHINE_APPS_ROOT/fake/offline" ]\n')):
            p = self.r / "bin" / name
            p.write_text(body)
            p.chmod(p.stat().st_mode | stat.S_IXUSR)

    def run_it(self):
        env = dict(os.environ, SUNSHINE_APPS_ROOT=str(self.r), PATH=f"{self.r}/bin:{os.environ['PATH']}")
        return subprocess.run(["bash", str(APPS), "first-update"], env=env, capture_output=True, text=True, timeout=60)

    def record(self, *ids):
        (self.r / "var/lib/sunshine/installer-apps.json").write_text(json.dumps({"selected": list(ids)}))

    def installed(self):
        names = {"zen-pkg": "zen", "lo-pkg": "libreoffice", "vlc-pkg": "vlc"}     # packages carry their upstream names: there are no wrappers
        return [names[x] for x in (self.r / "fake/log").read_text().split() if x in names]

    def done(self):
        return (self.r / "var/lib/sunshine/first-update-done").exists()

    def test_without_a_record_the_catalogue_decides(self):
        self.run_it()
        self.assertEqual(self.installed(), ["zen", "libreoffice"])
        self.assertTrue(self.done())

    def test_unticked_apps_stay_away(self):
        self.record("vlc", "zen")
        self.run_it()
        self.assertEqual(self.installed(), ["vlc", "zen"])

    def test_everything_unticked(self):
        self.record()
        self.run_it()
        self.assertEqual(self.installed(), [])
        self.assertTrue(self.done())

    def test_apps_the_installer_already_installed_are_skipped(self):
        self.record("vlc", "zen")
        (self.r / "fake/installed").write_text("sunshine-base\nvlc-pkg\n")
        self.run_it()
        self.assertEqual(self.installed(), ["zen"])

    def test_offline_waits(self):
        self.record("vlc")
        (self.r / "fake/offline").touch()
        self.run_it()
        self.assertEqual(self.installed(), [])
        self.assertFalse(self.done())
        (self.r / "fake/offline").unlink()
        self.run_it()
        self.assertEqual(self.installed(), ["vlc"])

    def test_one_broken_package_does_not_hold_the_others_and_is_retried(self):
        self.record("vlc", "zen")
        (self.r / "fake/broken").write_text("vlc-pkg\n")
        self.run_it()
        self.assertEqual(self.installed(), ["zen"])
        self.assertFalse(self.done())
        (self.r / "fake/broken").write_text("")
        self.run_it()
        self.assertEqual(self.installed(), ["zen", "vlc"])
        self.assertTrue(self.done())

    def test_a_damaged_record_installs_nothing(self):
        (self.r / "var/lib/sunshine/installer-apps.json").write_text("{")
        self.assertNotEqual(self.run_it().returncode, 0)
        self.assertEqual(self.installed(), [])
        self.assertFalse(self.done())


if __name__ == "__main__":
    unittest.main()
