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
        ops = [{"source": "netinstall@netinstall", "try_install": ["sunshine-app-zen", {"name": "sunshine-app-vlc"}, {"package": "sunshine-app-steam"}, "firefox", "sunshine-app-../x"]},
               {"install": ["sunshine-app-zen"]}]
        self.assertEqual(job.chosen(ops), ["zen", "vlc", "steam"])

    def test_nothing_ticked(self):
        with tempfile.TemporaryDirectory() as t:
            with open(job.record(t, None), encoding="utf-8") as f:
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
                block = text.split(f"- sunshine-app-{app['id']}\n")[0].rsplit("- name:", 1)[1]
                self.assertIn("selected: true", block, app["id"])

    def test_desktop_choices_are_the_four_iso_bundles(self):
        text = (SRC / "profile/airootfs/usr/share/sunshine/netinstall.yaml").read_text()
        block = text.split('- name: "Desktops"', 1)[1].split('\n- name:', 1)[0]
        self.assertEqual(set(re.findall(r"sunshine-app-(desktop-[a-z]+)", block)),
                         {"desktop-gnome", "desktop-xfce", "desktop-cosmic", "desktop-sway"})

    def test_every_selectable_desktop_package_is_preinstalled_in_the_iso(self):
        catalogue = tomllib.loads((SRC / "catalogue/apps.toml").read_text())["app"]
        iso_packages = {
            line.strip()
            for line in (SRC / "profile/packages.x86_64").read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        selected = {"desktop-gnome", "desktop-xfce", "desktop-cosmic", "desktop-sway"}
        bundles = {app["id"]: set(app.get("pacman", [])) for app in catalogue if app["id"] in selected}
        self.assertEqual(set(bundles), selected)
        for desktop, packages in bundles.items():
            with self.subTest(desktop=desktop):
                self.assertEqual(packages - iso_packages, set())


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
                job.prune_unselected_desktops(str(root), ["desktop-gnome"])
            cmd = run.call_args.args[0]
            removed = set(cmd[cmd.index("-Rns") + 2:])
            self.assertEqual(removed, {"xfce4-session", "cosmic-session", "sway"})
            self.assertNotIn("gtk3", removed)  # shared with the selected GNOME stack

    def test_dependency_conflict_is_logged_and_does_not_abort_installation(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            (root / "etc").mkdir(parents=True)
            (root / "etc/pacman.conf").write_text("[core]\n")
            catalogue = pathlib.Path(t) / "catalogue.toml"
            catalogue.write_text('''[[app]]\nid="desktop-gnome"\npacman=["blocked", "removable"]\n[[app]]\nid="desktop-xfce"\npacman=[]\n[[app]]\nid="desktop-cosmic"\npacman=[]\n[[app]]\nid="desktop-sway"\npacman=[]\n''')

            def pacman(args, **kwargs):
                if args[-2:] == ["blocked", "removable"]:
                    return mock.Mock(returncode=1, stdout="batch stdout", stderr="batch stderr")
                package = args[-1]
                if package == "blocked":
                    return mock.Mock(returncode=1, stdout="", stderr="blocked by retained package")
                return mock.Mock(returncode=0, stdout="removed", stderr="")

            yaml = pathlib.Path(t) / "netinstall.yaml"
            yaml.write_text("apps: []\n")
            calamares = mock.Mock()
            calamares.globalstorage.value.side_effect = [str(root), [{"install": ["sunshine-app-desktop-xfce"]}]]
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), \
                 mock.patch.object(job, "YAML", str(yaml)), \
                 mock.patch.object(job, "libcalamares", calamares), \
                 mock.patch.object(job.subprocess, "run", side_effect=pacman):
                result = job.run()

            self.assertIsNone(result)
            log = (root / "var/log/sunshine-installer.log").read_text()
            self.assertIn("batch stdout", log)
            self.assertIn("batch stderr", log)
            self.assertIn("blocked by retained package", log)


class DesktopProfiles(unittest.TestCase):
    def test_selected_gnome_profile_is_seeded_and_becomes_default_session(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            profiles = pathlib.Path(t) / "profiles"
            (root / "etc").mkdir(parents=True)
            (root / "home/tester").mkdir(parents=True)
            (root / "etc/passwd").write_text(f"root:x:0:0:root:/root:/bin/bash\ntester:x:{os.getuid()}:{os.getgid()}:Test:/home/tester:/bin/bash\n")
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
            installed = root / "home/tester/.config/gnome-shell/favorite-apps"
            self.assertEqual(installed.read_text(), "['sunshine-store.desktop']\n")
            self.assertEqual(installed.stat().st_uid, os.getuid())
            self.assertIn("system-db:local", (root / "etc/dconf/profile/user").read_text())
            self.assertTrue((root / "etc/dconf/db/local.d/00-sunshine-gnome").is_file())
            self.assertIn("Session=/usr/share/wayland-sessions/gnome.desktop", (root / "var/lib/sddm/state.conf").read_text())

    def test_selected_xfce_cosmic_and_sway_sessions_become_the_sddm_default(self):
        sessions = {
            "desktop-xfce": ("/usr/share/xsessions/xfce.desktop",),
            "desktop-cosmic": ("/usr/share/wayland-sessions/cosmic.desktop",),
            "desktop-sway": ("/usr/share/wayland-sessions/sway.desktop",),
        }
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            (root / "etc").mkdir(parents=True)
            for desktop, paths in sessions.items():
                with self.subTest(desktop=desktop):
                    for path in paths:
                        session = root / path.lstrip("/")
                        session.parent.mkdir(parents=True, exist_ok=True)
                        session.write_text("[Desktop Entry]\nName=Session\n")
                    with mock.patch.object(job, "VISUALS", str(pathlib.Path(t) / "no-profiles")), \
                         mock.patch.object(job.subprocess, "run"):
                        job.configure_desktops(str(root), [desktop])
                    state = (root / "var/lib/sddm/state.conf").read_text()
                    self.assertIn(f"Session={paths[0]}", state)

    def test_multiple_selected_desktops_do_not_choose_an_arbitrary_default(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            (root / "var/lib/sddm").mkdir(parents=True)
            state = root / "var/lib/sddm/state.conf"
            state.write_text("[Last]\nSession=/usr/share/sunshine/wayland-sessions/plasma.desktop\n")
            with mock.patch.object(job, "VISUALS", str(pathlib.Path(t) / "no-profiles")):
                job.configure_desktops(str(root), ["desktop-xfce", "desktop-cosmic"])
            self.assertIn("Session=/usr/share/sunshine/wayland-sessions/plasma.desktop", state.read_text())


class FirstUpdate(unittest.TestCase):
    def setUp(self):
        self.r = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.r)
        for d in ("fake", "bin", "etc", "var/lib/sunshine", "usr/share/sunshine"):
            (self.r / d).mkdir(parents=True)
        (self.r / "etc/pacman.conf").write_text("[multilib]\n")
        (self.r / "usr/share/sunshine/catalogue.toml").write_text('[[app]]\nid="zen"\nfirst_update=true\n[[app]]\nid="libreoffice"\nfirst_update=true\n[[app]]\nid="vlc"\n')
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
        return [x.removeprefix("sunshine-app-") for x in (self.r / "fake/log").read_text().split()]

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
        (self.r / "fake/installed").write_text("sunshine-base\nsunshine-app-vlc\n")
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
        (self.r / "fake/broken").write_text("sunshine-app-vlc\n")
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
