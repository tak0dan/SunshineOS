#!/usr/bin/env python3
"""The apps ticked in the installer are what the first update installs: the Calamares job, the generated list and sunshine-apps."""
import importlib.util, json, os, pathlib, re, shutil, stat, subprocess, tempfile, tomllib, unittest
import itertools, random
from unittest import mock

SRC = pathlib.Path(__file__).resolve().parent.parent
APPS = SRC / "profile/airootfs/usr/local/bin/sunshine-apps"
spec = importlib.util.spec_from_file_location("sunshineapps", SRC / "profile/airootfs/usr/lib/calamares/modules/sunshineapps/main.py")
job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(job)
cat_spec = importlib.util.spec_from_file_location("sunshine_catalogue", SRC / "tools/catalogue.py")
catalogue = importlib.util.module_from_spec(cat_spec)
cat_spec.loader.exec_module(catalogue)
preflight_path = SRC / "profile/airootfs/usr/local/bin/sunshine-apps-preflight"
preflight_loader = importlib.machinery.SourceFileLoader("sunshine_apps_preflight", str(preflight_path))
preflight_spec = importlib.util.spec_from_loader("sunshine_apps_preflight", preflight_loader)
preflight = importlib.util.module_from_spec(preflight_spec)
preflight_spec.loader.exec_module(preflight)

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

    def test_all_supported_desktop_choices_are_offered(self):
        text = (SRC / "profile/airootfs/usr/share/sunshine/netinstall.yaml").read_text()
        block = text.split('- name: "Desktops"', 1)[1].split('\n- name:', 1)[0]
        apps = {a["id"]: a for a in tomllib.loads((SRC / "catalogue/apps.toml").read_text())["app"]}
        offered = {i for i, a in apps.items() if i.startswith("desktop-") and json.dumps(a["name"], ensure_ascii=False) in block}
        self.assertEqual(offered, {
            "desktop-plasma", "desktop-gnome", "desktop-xfce", "desktop-cinnamon",
            "desktop-mate", "desktop-lxqt", "desktop-i3", "desktop-sway",
            "desktop-niri", "desktop-cosmic", "desktop-hyprland",
        })


class SunPackageSelection(unittest.TestCase):
    def test_sun_and_moon_bundles_are_selected_by_default_and_can_be_removed(self):
        selected, locked = catalogue.sun_defaults("betelgeuse", ["io"], "arch")
        self.assertTrue({"steam", "protonge", "heroic", "wine", "bottles", "piper", "discord"} <= selected)
        self.assertFalse(locked)  # these app bundles have no cross-app hard dependencies
        remaining, _ = catalogue.deselect("bottles", selected, "arch")
        self.assertNotIn("bottles", remaining)
        self.assertIn("steam", remaining)
        sol_defaults, _ = catalogue.sun_defaults("sol", (), "arch")
        self.assertTrue({"firefox", "okular", "gwenview", "zen", "libreoffice"} <= sol_defaults)

    def test_pure_eirwen_only_offers_explicit_nixpkgs_apps_and_never_zen(self):
        nix_apps = {a["id"] for a in catalogue.compatible_apps("nixos")}
        self.assertIn("firefox", nix_apps)
        self.assertNotIn("zen", nix_apps)
        self.assertEqual(catalogue.app_packages(next(a for a in catalogue.apps if a["id"] == "firefox"), "nixos"), ["firefox"])
        with self.assertRaisesRegex(ValueError, "incompatible"):
            catalogue.resolve_selection(["zen"], "nixos")

    def test_unknown_platform_and_unavailable_sun_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "unknown package platform"):
            catalogue.compatible_apps("unknown")
        with self.assertRaisesRegex(ValueError, "unknown"):
            catalogue.sun_defaults("vega", (), "gentoo")

    def test_every_available_sun_and_moon_combo_resolves_only_to_compatible_apps(self):
        rng = random.Random(20261215)
        for sun, flavor in catalogue._flavors().items():
            if not flavor.get("available", True):
                continue
            platform = {"eirwen": "nixos", "midra": "gentoo"}.get(sun, "arch")
            moon_ids = [m["id"] for m in flavor.get("moons", [])]
            samples = [()] + [(m,) for m in moon_ids]
            samples += [tuple(m for m in moon_ids if rng.choice((True, False))) for _ in range(100)]
            if len(moon_ids) <= 7:
                samples += list(itertools.chain.from_iterable(itertools.combinations(moon_ids, n) for n in range(2, len(moon_ids) + 1)))
            allowed = {a["id"] for a in catalogue.compatible_apps(platform)}
            for moons in samples:
                selected, _ = catalogue.sun_defaults(sun, moons, platform)
                self.assertLessEqual(selected, allowed, (sun, moons, selected - allowed))

    def test_native_app_list_cannot_be_misgenerated_as_pacman_netinstall_data(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(ValueError, "native installer backend"):
                catalogue.netinstall(str(pathlib.Path(t) / "nix.yaml"), "nixos", "eirwen")

    def test_dependency_is_added_and_cannot_be_deselected_while_required(self):
        fake = [
            {"id": "base", "name": "Base", "group": "System", "desc": "base", "pacman": ["base"]},
            {"id": "consumer", "name": "Consumer", "group": "System", "desc": "consumer", "pacman": ["consumer"], "depends_on": ["base"]},
        ]
        with mock.patch.object(catalogue, "apps", fake), mock.patch.object(catalogue, "apps_by_id", {a["id"]: a for a in fake}):
            with mock.patch.object(catalogue, "compatible_apps", return_value=fake):
                selected, locked = catalogue.resolve_selection(["consumer"], "arch")
                self.assertEqual(selected, {"base", "consumer"})
                self.assertEqual(locked, {"base"})
                with self.assertRaisesRegex(ValueError, "required by: consumer"):
                    catalogue.deselect("base", selected, "arch")
                remaining, _ = catalogue.deselect("consumer", selected, "arch")
                self.assertEqual(remaining, {"base"})

    def test_sun_selection_export_lists_compatible_packages_and_default_flags(self):
        with tempfile.TemporaryDirectory() as t:
            out = pathlib.Path(t) / "selection.json"
            catalogue.selection(str(out), "arch", "betelgeuse", ["io"])
            data = json.loads(out.read_text())
        self.assertIn("steam", {item["id"] for item in data["selected"]})
        self.assertIn("heroic", {item["id"] for item in data["selected"]})
        self.assertIn("zen", {item["id"] for item in data["selected"]})  # catalogue first-update default
        self.assertTrue(all("packages" in item for item in data["available"]))


class CalamaresAppsView(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.choice = self.root / "sunshine-flavor"
        self.selection = self.root / "apps.json"
        self.catalogue = self.root / "catalogue.json"
        self.choice.write_text("sol\n\n\n")
        catalogue.app_data(str(self.catalogue))

    def preflight(self, platform="arch", sun="sol", selected=None):
        selected = selected or []
        catalogue_data = json.loads(self.catalogue.read_text())
        by_id = {app["id"]: app for app in catalogue_data["apps"]}
        packages = sorted({package for app_id in selected if app_id in by_id for package in by_id[app_id]["packages"].get(platform, [])})
        self.selection.write_text(json.dumps({"sun": sun, "platform": platform, "moons": [], "selected": selected, "packages": packages}))
        return preflight.validate_app_selection(str(self.choice), str(self.selection), str(self.catalogue), require_root=False)

    def test_arch_selection_passes_and_non_arch_apps_fail_closed(self):
        self.assertEqual(self.preflight(selected=["firefox"]), ("sol", "arch"))
        self.choice.write_text("eirwen\n\n\n")
        self.assertEqual(self.preflight("nixos", "eirwen"), ("eirwen", "nixos"))
        self.assertEqual(self.preflight("nixos", "eirwen", ["firefox"]), ("eirwen", "nixos"))
        self.choice.write_text("midra\n\n\n")
        with self.assertRaisesRegex(ValueError, "installs apps after the first boot"):
            self.preflight("gentoo", "midra", ["firefox"])
        self.assertEqual(self.preflight("gentoo", "midra", []), ("midra", "gentoo"))

    def test_platform_sun_moon_and_unknown_app_mismatches_fail(self):
        with self.assertRaisesRegex(ValueError, "selected Sun"):
            self.preflight("nixos", "sol")
        self.choice.write_text("betelgeuse\nio\n\n")
        with self.assertRaisesRegex(ValueError, "selected Sun"):
            self.preflight("arch", "betelgeuse", ["steam"])
        self.choice.write_text("sol\n\n\n")
        with self.assertRaisesRegex(ValueError, "unknown app IDs"):
            self.preflight(selected=["not-an-app"])

    def test_calamares_sequence_uses_native_app_page_after_starmap(self):
        text = (SRC / "profile/airootfs/etc/calamares/settings.conf").read_text()
        pages = text.split("sequence:\n- show:\n", 1)[1].split("\n- exec:", 1)[0].splitlines()
        names = [line.strip().removeprefix("- ") for line in pages if line.strip().startswith("-")]
        self.assertLess(names.index("sunshinestars"), names.index("sunshineappsview"))
        self.assertNotIn("netinstall", names)
        self.assertIn("shellprocess@apps-preflight", text)
        self.assertLess(text.index("shellprocess@apps-preflight"), text.index("shellprocess@eirwen-preflight"))

    def test_selection_job_requires_root_only_selection_and_matches_operations(self):
        self.choice.write_text("sol\n\n\n")
        self.selection.write_text(json.dumps({"sun": "sol", "platform": "arch", "primary_desktop": "desktop-plasma", "moons": [], "selected": ["firefox", "desktop-plasma"], "packages": ["firefox", "plasma-desktop"]}))
        st = type("Stat", (), {"st_mode": stat.S_IFREG | 0o600, "st_uid": 0})()
        apps = [{"id": "firefox", "pacman": ["firefox"]}, {"id": "desktop-plasma", "group": "Desktops", "pacman": ["plasma-desktop"]}]
        with mock.patch.object(job.os, "stat", return_value=st), mock.patch.object(job, "chosen", return_value=["firefox", "desktop-plasma"]), mock.patch.object(job, "load_apps", return_value=apps):
            result = job.read_app_selection([{"try_install": ["firefox", "plasma-desktop"]}], str(self.selection), str(self.choice))
        self.assertEqual(result, {"platform": "arch", "sun": "sol", "moons": [], "selected": ["firefox", "desktop-plasma"], "packages": ["firefox", "plasma-desktop"], "primary_desktop": "desktop-plasma"})
        with mock.patch.object(job.os, "stat", return_value=st), mock.patch.object(job, "chosen", return_value=[]), mock.patch.object(job, "load_apps", return_value=[{"id": "firefox", "pacman": ["firefox"]}]):
            with self.assertRaisesRegex(ValueError, "do not match Calamares"):
                job.read_app_selection([], str(self.selection), str(self.choice))

    def test_arch_selection_requires_a_selected_primary_desktop(self):
        self.choice.write_text("sol\n\n\n")
        self.selection.write_text(json.dumps({"sun": "sol", "platform": "arch", "moons": [], "selected": ["firefox"], "packages": ["firefox"]}))
        st = type("Stat", (), {"st_mode": stat.S_IFREG | 0o600, "st_uid": 0})()
        with mock.patch.object(job.os, "stat", return_value=st), \
             mock.patch.object(job, "chosen", return_value=["firefox"]), \
             mock.patch.object(job, "load_apps", return_value=[{"id": "firefox", "pacman": ["firefox"]}]):
            with self.assertRaisesRegex(ValueError, "primary desktop"):
                job.read_app_selection([{"try_install": ["firefox"]}], str(self.selection), str(self.choice))

    def test_nix_attributes_are_validated_without_entering_arch_package_operations(self):
        self.choice.write_text("eirwen\n\n\n")
        self.selection.write_text(json.dumps({"sun": "eirwen", "platform": "nixos", "moons": [], "selected": ["firefox"], "packages": ["firefox"]}))
        st = type("Stat", (), {"st_mode": stat.S_IFREG | 0o600, "st_uid": 0})()
        apps = [{"id": "firefox", "nix": ["firefox"], "depends_on": []}]
        with mock.patch.object(job.os, "stat", return_value=st), mock.patch.object(job, "chosen", return_value=[]), mock.patch.object(job, "load_apps", return_value=apps):
            data = job.read_app_selection([], str(self.selection), str(self.choice))
        self.assertEqual(data["platform"], "nixos")
        self.assertEqual(data["packages"], ["firefox"])
        target = self.root / "target"
        target.mkdir()
        job.record_backend(str(target), data)
        self.assertEqual((target / "var/lib/sunshine/installer-backend").read_text(), "nixos\n")
        with mock.patch.object(job.os, "stat", return_value=st), mock.patch.object(job, "chosen", return_value=["firefox"]), mock.patch.object(job, "load_apps", return_value=apps):
            with self.assertRaisesRegex(ValueError, "must not be sent through Calamares Arch"):
                job.read_app_selection([{"try_install": ["firefox"]}], str(self.selection), str(self.choice))

    def test_preflight_rejects_missing_hard_dependency(self):
        data = json.loads(self.catalogue.read_text())
        firefox = next(app for app in data["apps"] if app["id"] == "firefox")
        firefox["depends_on"] = ["okular"]
        self.catalogue.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "missing required app"):
            self.preflight(selected=["firefox"])

    def test_preflight_requires_a_root_owned_private_live_selection(self):
        self.selection.write_text(json.dumps({"sun": "sol", "platform": "arch", "moons": [], "selected": []}))
        st = type("Stat", (), {"st_mode": stat.S_IFREG | 0o600, "st_uid": os.getuid()})()
        with mock.patch.object(preflight.os, "stat", return_value=st):
            with self.assertRaisesRegex(ValueError, "root-owned mode-0600"):
                preflight.validate_app_selection(str(self.choice), str(self.selection), str(self.catalogue), require_root=True)

    def test_generated_view_data_keeps_backend_mappings_and_excludes_zen_from_nix(self):
        data = json.loads(self.catalogue.read_text())
        by_id = {app["id"]: app for app in data["apps"]}
        self.assertEqual(by_id["firefox"]["packages"]["nixos"], ["firefox"])
        self.assertEqual(by_id["zen"]["packages"]["nixos"], [])
        self.assertIn("www-client/firefox", by_id["firefox"]["packages"]["gentoo"])


class DesktopPruning(unittest.TestCase):
    def test_offline_install_keeps_selected_stack_and_prunes_the_other_iso_bundles(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            (root / "etc").mkdir(parents=True)
            (root / "etc/pacman.conf").write_text("[core]\n")
            catalogue = pathlib.Path(t) / "catalogue.toml"
            catalogue.write_text('''[[app]]\nid="desktop-gnome"\ngroup="Desktops"\npacman=["gnome-shell", "gtk3"]\n[[app]]\nid="desktop-xfce"\ngroup="Desktops"\npacman=["xfce4-session", "gtk3"]\n[[app]]\nid="desktop-cosmic"\ngroup="Desktops"\npacman=["cosmic-session"]\n[[app]]\nid="desktop-sway"\ngroup="Desktops"\npacman=["sway"]\n''')
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), mock.patch.object(job.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "xfce4-session\ncosmic-session\ngtk3\ngnome-shell\n"   # sway is not on the ISO
                job.prune_unselected_desktops(str(root), ["desktop-gnome"])
            cmd = run.call_args.args[0]
            removed = set(cmd[cmd.index("-Rnsu") + 2:])
            self.assertEqual(removed, {"xfce4-session", "cosmic-session"})
            self.assertNotIn("gtk3", removed)  # shared with the selected GNOME stack


    def _prune(self, selected, installed, online):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            (root / "etc").mkdir(parents=True)
            (root / "etc/pacman.conf").write_text("[core]\n")
            catalogue = pathlib.Path(t) / "catalogue.toml"
            catalogue.write_text('[[app]]\nid="desktop-plasma"\ngroup="Desktops"\npacman=["plasma-desktop"]\n[[app]]\nid="desktop-xfce"\ngroup="Desktops"\npacman=["xfce4-session"]\n[[app]]\nid="desktop-cosmic"\ngroup="Desktops"\npacman=["cosmic-session"]\n')
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), mock.patch.object(job.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "\n".join(installed) + "\n"
                job.prune_unselected_desktops(str(root), selected, online)
            cmd = run.call_args.args[0]
            return set(cmd[cmd.index("-Rnsu") + 2:])

    def test_offline_a_chosen_desktop_that_is_on_the_image_is_kept_and_plasma_goes(self):
        """The image carries every desktop of the catalogue: offline COSMIC stays installed, Plasma is NOT the offline outcome."""
        removed = self._prune(["desktop-cosmic"], ["plasma-desktop", "xfce4-session", "cosmic-session"], online=False)
        self.assertEqual(removed, {"plasma-desktop", "xfce4-session"})

    def test_offline_a_desktop_the_image_does_not_carry_keeps_plasma_as_the_fallback_session(self):
        removed = self._prune(["desktop-cosmic"], ["plasma-desktop", "xfce4-session"], online=False)
        self.assertEqual(removed, {"xfce4-session"})

    def test_online_a_desktop_that_arrives_from_the_mirrors_does_not_keep_plasma(self):
        removed = self._prune(["desktop-cosmic"], ["plasma-desktop", "xfce4-session"], online=True)
        self.assertEqual(removed, {"plasma-desktop", "xfce4-session"})

    def test_a_sun_payload_leaves_the_targets_of_the_other_suns(self):
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            (d / "payload.txt").write_text("nmap polaris:polaris-pentest\nqemu-desktop polaris:x,canopus:qemu\nhyprland desktop-hyprland,sol:desktop-hyprland\ngdb canopus\n")
            (d / "flavors").mkdir()
            for sid, apps in (("polaris", ["polaris-pentest"]), ("canopus", ["qemu"]), ("sol", [])):
                (d / "flavors" / f"{sid}.json").write_text(json.dumps({"id": sid, "packages": [], "apps": apps}))
            catalogue = d / "catalogue.toml"
            catalogue.write_text('[[app]]\nid="polaris-pentest"\ngroup="Security"\npacman=["nmap"]\n[[app]]\nid="qemu"\ngroup="System"\npacman=["qemu-desktop"]\n')
            (d / "choice").write_text("canopus\n")
            (d / "target/etc").mkdir(parents=True)
            (d / "target/etc/pacman.conf").write_text("")
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), mock.patch.object(job.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "nmap\nqemu-desktop\nhyprland\ngdb\n"
                job.prune_unselected_sun_payload(str(d / "target"), [], str(d / "payload.txt"), str(d / "flavors"), str(d / "choice"))
            cmd = run.call_args.args[0]
            # canopus keeps its own (qemu-desktop, gdb); nmap only polaris wanted; hyprland belongs to a desktop (pruned by its own step)
            self.assertEqual(set(cmd[cmd.index("-Rnsu") + 2:]), {"nmap"})

    def test_a_ticked_app_keeps_its_packages_even_when_only_another_sun_listed_them(self):
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            (d / "payload.txt").write_text("nmap polaris:polaris-pentest\n")
            (d / "flavors").mkdir()
            for sid in ("polaris", "sol"):
                (d / "flavors" / f"{sid}.json").write_text(json.dumps({"id": sid, "packages": []}))
            catalogue = d / "catalogue.toml"
            catalogue.write_text('[[app]]\nid="polaris-pentest"\ngroup="Security"\npacman=["nmap"]\n')
            (d / "choice").write_text("sol\n")
            (d / "target/etc").mkdir(parents=True)
            (d / "target/etc/pacman.conf").write_text("")
            with mock.patch.object(job, "CATALOGUE", str(catalogue)), mock.patch.object(job.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "nmap\n"
                job.prune_unselected_sun_payload(str(d / "target"), ["polaris-pentest"], str(d / "payload.txt"), str(d / "flavors"), str(d / "choice"))
            self.assertTrue(all("-Rnsu" not in c.args[0] for c in run.call_args_list))

    def test_a_refused_removal_never_fails_the_installation(self):
        with tempfile.TemporaryDirectory() as t:
            catalogue = pathlib.Path(t) / "catalogue.toml"
            catalogue.write_text('[[app]]\nid="desktop-sway"\ngroup="Desktops"\npacman=["sway"]\n')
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

    def test_multiple_desktops_keep_the_primary_theme_and_login_session(self):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t) / "target"
            profiles = pathlib.Path(t) / "profiles"
            for name in ("xfce", "gnome"):
                (profiles / name / "config" / name).mkdir(parents=True)
                (profiles / name / "config" / name / name).write_text(name)
            session = root / "usr/share/xsessions/xfce.desktop"
            session.parent.mkdir(parents=True)
            session.write_text("[Desktop Entry]\nName=Xfce\n")
            with mock.patch.object(job, "VISUALS", str(profiles)):
                job.configure_desktops(str(root), ["desktop-xfce", "desktop-gnome"], "desktop-xfce")
            self.assertTrue((root / "etc/skel/.config/xfce/xfce").is_file())
            self.assertFalse((root / "etc/skel/.config/gnome/gnome").exists())
            self.assertIn("Session=/usr/share/xsessions/xfce.desktop", (root / "var/lib/sddm/state.conf").read_text())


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


class ApplyMissingSelectedPackages(unittest.TestCase):
    def setUp(self):
        self.r = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.r)
        for d in ("bin", "fake", "var/lib/sunshine/pending", "usr/share/sunshine/apps-setup"):
            (self.r / d).mkdir(parents=True)
        (self.r / "usr/share/sunshine/catalogue.toml").write_text(
            '[[app]]\nid="blackarch"\nsunshine=["sunshine-blackarch-repo"]\nsetup="blackarch"\n')
        (self.r / "usr/share/sunshine/apps-setup/blackarch.sh").write_text(
            '#!/bin/sh\necho "$*" > "$SUNSHINE_APPS_ROOT/fake/setup"\n')
        (self.r / "usr/share/sunshine/apps-setup/blackarch.sh").chmod(0o755)
        (self.r / "var/lib/sunshine/pending/blackarch").touch()
        scripts = {
            "curl": "#!/bin/sh\nexit 0\n",
            "pacman": '''#!/bin/sh
if [ "$1" = -Qq ]; then grep -qx "$2" "$SUNSHINE_APPS_ROOT/fake/installed" 2>/dev/null; exit $?; fi
if [ "$1" = -S ]; then for p in "$@"; do case "$p" in -*) ;; *) echo "$p" >> "$SUNSHINE_APPS_ROOT/fake/installed";; esac; done; exit 0; fi
exit 2
'''
        }
        for name, body in scripts.items():
            f = self.r / "bin" / name
            f.write_text(body)
            f.chmod(0o755)

    def test_apply_installs_missing_selected_repo_package_before_setup(self):
        env = dict(os.environ, SUNSHINE_APPS_ROOT=str(self.r), APPS_USER="tester",
                   PATH=f"{self.r}/bin:{os.environ['PATH']}")
        result = subprocess.run(["bash", str(APPS), "apply"], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sunshine-blackarch-repo", (self.r / "fake/installed").read_text())
        self.assertTrue((self.r / "fake/setup").exists())
        self.assertFalse((self.r / "var/lib/sunshine/pending/blackarch").exists())


class AurPassword(unittest.TestCase):
    """B5 of research/210: an update must never stop in the middle at an unexplained sudo password prompt."""
    def setUp(self):
        self.r = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.r)
        for d in ("fake", "bin", "etc", "var/lib/sunshine/pending", "usr/share/sunshine"):
            (self.r / d).mkdir(parents=True)
        (self.r / "usr/share/sunshine/catalogue.toml").write_text('[[app]]\nid="zen"\naur=["zen-browser-bin"]\n')
        (self.r / "var/lib/sunshine/pending/zen").touch()
        stubs = {"curl": "#!/bin/sh\nexit 0\n",
                 # no cached credential: sudo -n fails; a plain sudo would ask for a password (here: fail loudly, recorded)
                 "sudo": '#!/bin/sh\ncase " $* " in *" -n "*) exit 1;; esac\necho "ASKED $*" >> "$SUNSHINE_APPS_ROOT/fake/asked"; exit 1\n',
                 "paru": '#!/bin/sh\necho "$@" >> "$SUNSHINE_APPS_ROOT/fake/paru"\n'}
        for name, body in stubs.items():
            f = self.r / "bin" / name
            f.write_text(body)
            f.chmod(0o755)

    def run_apply(self, **extra):
        import pty
        master, slave = pty.openpty()                       # a terminal: the old code went on to paru, which then asked for a password
        self.addCleanup(os.close, master)
        env = dict(os.environ, SUNSHINE_APPS_ROOT=str(self.r), APPS_USER="someone", PATH=f"{self.r}/bin:{os.environ['PATH']}", **extra)
        result = subprocess.run(["bash", str(APPS), "apply"], env=env, stdin=slave, capture_output=True, text=True, timeout=60)
        os.close(slave)
        return result

    def test_an_update_without_a_cached_sudo_credential_skips_the_aur_app_and_says_why(self):
        result = self.run_apply(SUNSHINE_APPS_NOPROMPT="1")
        self.assertEqual(result.returncode, 75, result.stdout + result.stderr)       # something waits: not a failure
        self.assertFalse((self.r / "fake/paru").exists())
        self.assertFalse((self.r / "fake/asked").exists())
        self.assertIn("password", result.stdout)
        self.assertIn("sunshine-apps apply", result.stdout)
        self.assertTrue((self.r / "var/lib/sunshine/pending/zen").exists())      # still queued


if __name__ == "__main__":
    unittest.main()
