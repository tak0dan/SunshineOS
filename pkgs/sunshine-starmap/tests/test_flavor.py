import json, os, random, re, runpy, shutil, subprocess, sys, tempfile, tomllib, unittest, unittest.mock
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = f"{HERE}/../bin/sunshine-flavor"
REPO = os.environ.get("SUNSHINE_OS_ROOT", os.path.normpath(f"{HERE}/../../.."))
CATALOGUE = os.environ.get("SUNSHINE_CATALOGUE", f"{REPO}/catalogue/apps.toml")
FLAVORS = f"{HERE}/../flavors"
PKGNAME = re.compile(r"[a-z0-9][a-z0-9@._+-]{0,63}")
MOONID = re.compile(r"[a-z0-9-]{1,30}")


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
        shutil.copy(f"{self.w}/bin/pacman", f"{self.w}/bin/arch-chroot")   # finish --root installs what is still wanted inside the target
        os.symlink("/usr/lib/systemd/system/x.service", f"{self.w}/flavors/sirius/root/etc/systemd/system/x.service")
        self.root = f"{self.w}/target"; os.makedirs(self.root)

    def run_(self, *a):
        return subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVORS=f"{self.w}/flavors", SUNSHINE_CATALOGUE=CATALOGUE, PATH=f"{self.w}/bin:/usr/bin:/bin"))

    def read(self, p):
        with open(f"{self.root}/{p}") as f: return f.read()

    def test_package_preflight_helpers_cover_sizes_deduplication_and_apps(self):
        helpers = runpy.run_path(TOOL)
        parse_size = helpers["installed_size_bytes"]
        self.assertEqual(parse_size("Installed Size : 1.5 GiB\n"), int(1.5 * 1024**3))
        self.assertEqual(parse_size("Installed Size : 12 KiB\n"), 12 * 1024)
        self.assertEqual(parse_size("Installed Size : 0 B\n"), 0)
        self.assertIsNone(parse_size("Download Size : 12 MiB\n"))
        catalogue = os.path.join(self.w, "catalogue.toml")
        with open(catalogue, "w") as stream:
            stream.write('[[app]]\nid="demo-app"\npacman=["app-pkg", "base"]\nsunshine=["app-addon"]\n')
        flavor = {"packages": ["base"], "sunshine": ["sun-pkg"], "apps": ["demo-app"]}
        moon = {"packages": ["moon-pkg", "base"], "sunshine": ["moon-addon"], "apps": []}
        with unittest.mock.patch.dict(os.environ, {"SUNSHINE_CATALOGUE": catalogue}):
            packages = helpers["selected_packages"](flavor, [moon])
        self.assertEqual(packages, ["base", "sun-pkg", "moon-pkg", "moon-addon", "app-pkg", "app-addon"])

    def test_nixos_backend_never_queues_arch_apps_or_calls_pacman(self):
        result = self.run_("apply", "eirwen", "--root", self.root, "--online")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read("var/lib/sunshine/flavor"), "eirwen\n")
        self.assertEqual(self.read("var/lib/sunshine/moons"), "")
        self.assertFalse(os.path.exists(f"{self.root}/var/lib/sunshine/wanted-packages"))
        self.assertFalse(os.path.exists(f"{self.root}/var/lib/sunshine/pending"))
        self.assertFalse(os.path.exists(f"{self.w}/nix-installed"))
        estimate = self.run_("estimate", "eirwen")
        self.assertEqual(estimate.returncode, 0, estimate.stderr)
        self.assertEqual(estimate.stdout.strip(), "online:0")

    def test_package_estimate_online_offline_invalid_and_database_failure(self):
        self.moon_flavor(apps=[])
        with open(f"{self.w}/bin/curl", "w") as stream: stream.write("#!/bin/sh\nexit 0\n")
        os.chmod(f"{self.w}/bin/curl", 0o755)
        with open(f"{self.w}/bin/pacman", "w") as stream:
            stream.write("""#!/bin/sh
case "$1" in
  -Sy) exit 0 ;;
  -Sp) for arg in "$@"; do case "$arg" in -*) ;; *) case "$arg" in *%*) ;; *) echo "$arg 1000" ;; esac ;; esac; done; exit 0 ;;
  -Si) shift; for arg in "$@"; do case "$arg" in -*) ;; *) printf 'Name : %s\\nInstalled Size : 2 MiB\\n\\n' "$arg" ;; esac; done; exit 0 ;;
esac
exit 2
""")
        os.chmod(f"{self.w}/bin/pacman", 0o755)
        online = self.run_("estimate", "demo", "--moons", "one")
        self.assertEqual(online.returncode, 0, online.stderr)
        # Four deduplicated packages: (4 * 1000 download bytes + 4 * 2 MiB installed) + 25% headroom.
        self.assertEqual(online.stdout.strip(), f"online:{(4 * 1000 + 4 * 2 * 1024**2) * 125 // 100}")
        invalid = self.run_("estimate", "demo", "--moons", "does-not-exist")
        self.assertEqual(invalid.returncode, 2)
        with open(f"{self.w}/bin/curl", "w") as stream: stream.write("#!/bin/sh\nexit 1\n")
        os.chmod(f"{self.w}/bin/curl", 0o755)
        offline = self.run_("estimate", "demo", "--moons", "one")
        self.assertEqual(offline.returncode, 0, offline.stderr)
        self.assertEqual(offline.stdout.strip(), "offline:0")
        with open(f"{self.w}/bin/curl", "w") as stream: stream.write("#!/bin/sh\nexit 0\n")
        with open(f"{self.w}/bin/pacman", "w") as stream: stream.write("#!/bin/sh\nexit 1\n")
        failed_sync = self.run_("estimate", "demo", "--moons", "one")
        self.assertNotEqual(failed_sync.returncode, 0)
        self.assertIn("no disk changes were made", failed_sync.stderr)

    def test_offline_sirius_copies_files_and_postpones_nix(self):
        r = self.run_("apply", "sirius", "--root", self.root, "--offline"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("etc/sunshine/edition"), "Sirius\n")
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\nsunshine-art-sirius\n")
        self.assertTrue(os.access(f"{self.root}/usr/local/bin/sunshine-declare", os.X_OK))
        self.assertTrue(os.path.islink(f"{self.root}/etc/systemd/system/x.service"))
        self.assertEqual(self.run_("current", "--root", self.root).stdout, "sirius\n")
        self.run_("apply", "sirius", "--root", self.root, "--offline")
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\nsunshine-art-sirius\n")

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
        prior_flavor = self.read("var/lib/sunshine/flavor")
        self.assertNotEqual(self.run_("apply", "vega", "--root", self.root, "--offline").returncode, 0)
        future = self.run_("apply", "midra", "--root", self.root, "--offline")
        self.assertNotEqual(future.returncode, 0)
        self.assertIn("not released yet", future.stderr)
        self.assertEqual(self.read("var/lib/sunshine/flavor"), prior_flavor)
        self.assertNotEqual(self.run_("apply", "../etc", "--root", self.root).returncode, 0)

    def test_every_star_is_on_the_map(self):
        flavors = {}
        for name in (n for n in os.listdir(f"{HERE}/../flavors") if n.endswith(".json")):
            with open(f"{HERE}/../flavors/{name}") as f: d = json.load(f)
            for key in ("id", "name", "color", "x", "y", "available", "description"): self.assertIn(key, d, name)
            self.assertTrue(0 < d["x"] < 1 and 0 < d["y"] < 1)
            flavors[d["id"]] = d
        for flavor in flavors.values():
            self.assertTrue(set(flavor.get("connected_to", [])) <= set(flavors))
        self.assertEqual(flavors["eirwen"]["connected_to"], ["sirius"])
        self.assertNotIn("sol", flavors["eirwen"]["connected_to"])
        self.assertEqual(flavors["betelgeuse"]["color"], "#4cc94c")
        self.assertEqual(flavors["canopus"]["color"], "#a566ff")
        self.assertEqual({o["id"] for o in flavors["sirius"]["options"]}, {"allow-unfree", "experimental-features"})
        self.assertEqual({o["id"] for o in flavors["eirwen"]["options"]}, {"allow-unfree", "experimental-features"})

    def test_map_graph_is_valid_and_nix_relationship_is_explicit(self):
        flavors = {}
        for name in os.listdir(FLAVORS):
            if name.endswith('.json'):
                with open(os.path.join(FLAVORS, name)) as stream: flavor = json.load(stream)
                flavors[flavor['id']] = flavor
        for sun, flavor in flavors.items():
            self.assertTrue(set(flavor.get("connected_to", [])) <= set(flavors), sun)
            self.assertNotIn(sun, flavor.get("connected_to", []), sun)
        self.assertEqual(flavors["eirwen"]["connected_to"], ["sirius"])
        self.assertEqual(flavors["betelgeuse"]["color"], "#4cc94c")
        self.assertEqual(flavors["canopus"]["color"], "#a566ff")

    def test_priorus_sits_between_sol_and_midra_in_yellow_and_purple(self):
        flavors = {}
        for name in (n for n in os.listdir(FLAVORS) if n.endswith(".json")):
            with open(os.path.join(FLAVORS, name)) as stream: f = json.load(stream)
            flavors[f["id"]] = f
        p, sol, midra = flavors["priorus"], flavors["sol"], flavors["midra"]
        self.assertFalse(p["available"], "disabled until a real install is proven")
        self.assertTrue(p["network_required"] and p["needs_network"])
        self.assertEqual(p["connected_to"], ["sol", "midra"])
        self.assertEqual(midra["connected_to"], ["priorus"])
        self.assertLess(sol["order"], p["order"]); self.assertLess(p["order"], midra["order"])
        for axis in "xy":      # on the segment between Sol and Midra
            lo, hi = sorted((sol[axis], midra[axis]))
            self.assertTrue(lo < p[axis] < hi, axis)
        import colorsys
        def hue(c): return colorsys.rgb_to_hsv(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0] * 360
        self.assertTrue(255 <= hue(p["color"]) <= 335, "primary is purple")
        self.assertTrue(35 <= hue(p["accent"]) <= 65, "accent is yellow")
        self.assertIn("sunshine-portage", p["sunshine"]); self.assertIn("sunshine-art-priorus", p["sunshine"])
        self.assertTrue(os.path.islink(f"{FLAVORS}/priorus/root/etc/sunshine/edition-logo.png"))
        self.assertTrue(os.path.exists(f"{FLAVORS}/priorus/logo.png"))

    def test_sirius_opt_ins_are_off_unless_selected_and_survive_deferred_setup(self):
        r = self.run_("apply", "sirius", "--root", self.root, "--offline", "--options", "allow-unfree,experimental-features")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("var/lib/sunshine/options"), "allow-unfree\nexperimental-features\n")
        self.assertEqual(self.read("etc/nix/nixpkgs-config.nix"), "{ allowUnfree = true; }\n")
        open(f"{self.w}/nix-installed", "w").close()
        self.run_("finish", "--root", self.root)
        self.assertIn("experimental-features = nix-command\n", self.read("etc/nix/nix.conf"))
        self.assertNotIn("flakes", self.read("etc/nix/nix.conf"))
        self.assertEqual(self.read("etc/nix/nixpkgs-config.nix"), "{ allowUnfree = true; }\n")
        self.assertIn("NIXPKGS_CONFIG=/etc/nix/nixpkgs-config.nix", self.read("etc/environment"))

    def test_sirius_rejects_unknown_options_before_installing(self):
        r = self.run_("apply", "sirius", "--root", self.root, "--offline", "--options", "flakes-by-default")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(f"{self.root}/var/lib/sunshine/flavor"))

    def test_repeated_valid_options_are_idempotent(self):
        result = self.run_("apply", "sirius", "--root", self.root, "--offline", "--options", "allow-unfree,allow-unfree")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read("var/lib/sunshine/options"), "allow-unfree\n")
        self.assertEqual(self.read("etc/nix/nixpkgs-config.nix"), "{ allowUnfree = true; }\n")

    # ---- moons

    def moon_flavor(self, **extra):
        d = {"id": "demo", "name": "Demo", "available": True, "order": 50, "color": "#fff", "x": 0.5, "y": 0.5, "description": "d", "features": [],
             "packages": ["demo-base"], "sunshine": ["sunshine-edition-demo"], "apps": ["zen"],
             "moons": [{"id": "one", "name": "One", "description": "first", "packages": ["one-pkg", "demo-base"], "apps": ["kando"], "sunshine": ["sunshine-moon-one"]},
                       {"id": "two", "name": "Two", "description": "second", "packages": ["two-pkg"], "apps": [], "sunshine": []}]}
        d.update(extra)
        with open(f"{self.w}/flavors/demo.json", "w") as f: json.dump(d, f)

    def test_moons_are_listed(self):
        self.moon_flavor()
        r = self.run_("moons", "demo"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("one", r.stdout); self.assertIn("two", r.stdout); self.assertIn("second", r.stdout)
        self.assertIn("2 moons", self.run_("list").stdout)
        self.assertEqual(self.run_("moons", "sol").stdout, "")

    def test_every_available_sun_and_betelgeuse_moon_combination_applies(self):
        flavors = {}
        for name in os.listdir(f"{HERE}/../flavors"):
            if name.endswith(".json"):
                with open(f"{HERE}/../flavors/{name}") as stream:
                    flavor = json.load(stream)
                if flavor.get("available"):
                    flavors[flavor["id"]] = flavor

        cases = [(name, ()) for name in flavors]
        moons = [moon["id"] for moon in flavors["betelgeuse"].get("moons", [])]
        cases.extend(
            ("betelgeuse", tuple(moon for bit, moon in enumerate(moons) if mask & (1 << bit)))
            for mask in range(1 << len(moons))
        )
        for index, (sun, selected) in enumerate(cases):
            target = f"{self.w}/matrix-{index}"
            os.makedirs(target)
            args = ["apply", sun, "--root", target, "--offline"]
            if selected:
                args += ["--moons", ",".join(selected)]
            result = self.run_(*args)
            self.assertEqual(result.returncode, 0, f"{sun} {selected}: {result.stderr}")
            with open(f"{target}/var/lib/sunshine/flavor") as stream:
                self.assertEqual(stream.read(), sun + "\n")
            with open(f"{target}/var/lib/sunshine/moons") as stream:
                self.assertEqual(stream.read(), "".join(moon + "\n" for moon in selected))

    def test_seeded_randomized_sun_moon_and_option_combinations(self):
        rng = random.Random(7141)
        flavors = {}
        for name in os.listdir(f"{HERE}/../flavors"):
            if name.endswith(".json"):
                with open(f"{HERE}/../flavors/{name}") as stream: flavor = json.load(stream)
                if flavor.get("available"): flavors[flavor["id"]] = flavor
        for case in range(96):
            sun = rng.choice(sorted(flavors)); flavor = flavors[sun]
            moons = [m["id"] for m in flavor.get("moons", []) if rng.choice((False, True))]
            options = [o["id"] for o in flavor.get("options", []) if rng.choice((False, True))]
            target = f"{self.w}/random-{case}"; os.makedirs(target)
            args = ["apply", sun, "--root", target, "--offline"]
            if moons: args += ["--moons", ",".join(moons)]
            if options: args += ["--options", ",".join(options)]
            result = self.run_(*args)
            self.assertEqual(result.returncode, 0, f"case={case} sun={sun} moons={moons} options={options}: {result.stderr}")
            with open(f"{target}/var/lib/sunshine/moons") as stream: self.assertEqual(stream.read().splitlines(), moons)
            with open(f"{target}/var/lib/sunshine/options") as stream: self.assertEqual(stream.read().splitlines(), options)

    def test_offline_apply_with_moons_queues_everything(self):
        self.moon_flavor()
        r = self.run_("apply", "demo", "--root", self.root, "--offline", "--moons", "one"); self.assertEqual(r.returncode, 0, r.stderr)
        wanted = self.read("var/lib/sunshine/wanted-packages").split()
        # sun packages, sun sunshine list, moon packages and moon sunshine list (no duplicates); zen is AUR-only, kando AUR-only
        self.assertEqual(wanted, ["demo-base", "sunshine-edition-demo", "one-pkg", "sunshine-moon-one"])
        self.assertEqual(self.read("var/lib/sunshine/moons"), "one\n")
        self.assertEqual(self.read("var/lib/sunshine/flavor"), "demo\n")
        self.assertEqual(self.run_("moons", "--root", self.root).stdout, "one\n")
        self.assertEqual(sorted(os.listdir(f"{self.root}/var/lib/sunshine/pending")), ["kando", "zen"])

    def test_apps_of_the_catalogue_add_their_packages_and_multilib(self):
        if not os.path.isfile(CATALOGUE): self.skipTest("the app catalogue lives in the SunshineOS checkout")
        self.moon_flavor(apps=["steam", "firefox"])
        os.makedirs(f"{self.root}/etc")
        with open(f"{self.root}/etc/pacman.conf", "w") as f: f.write("[core]\nInclude = x\n#[multilib]\n#Include = /etc/pacman.d/mirrorlist\n")
        self.run_("apply", "demo", "--root", self.root, "--offline")
        wanted = self.read("var/lib/sunshine/wanted-packages").split()
        self.assertIn("steam", wanted); self.assertIn("firefox", wanted)
        self.assertIn("\n[multilib]\nInclude", self.read("etc/pacman.conf"))
        self.assertEqual(self.read("var/lib/sunshine/moons"), "")
        self.assertEqual(os.listdir(f"{self.root}/var/lib/sunshine/pending"), [])   # steam and firefox have no AUR or setup part

    def test_unknown_moon_is_rejected_and_nothing_changes(self):
        self.moon_flavor()
        for moons in ("nope", "one,nope", "../etc", "ONE"):
            r = self.run_("apply", "demo", "--root", self.root, "--offline", "--moons", moons)
            self.assertEqual(r.returncode, 2, moons); self.assertIn("moon", r.stderr)
        self.assertEqual(os.listdir(self.root), [])

    def test_one_pacman_call_installs_sun_and_moons_together(self):
        self.moon_flavor()
        with open(f"{self.w}/bin/pacman", "w") as f: f.write(f"#!/bin/sh\necho \"$@\" >> {self.w}/calls\n")
        with open(f"{self.w}/bin/arch-chroot", "w") as f: f.write("#!/bin/sh\nshift\nexec \"$@\"\n")   # no chroot in the test: just run the command
        os.chmod(f"{self.w}/bin/arch-chroot", 0o755)
        r = self.run_("apply", "demo", "--root", self.root, "--online", "--moons", "one,two"); self.assertEqual(r.returncode, 0, r.stderr)
        with open(f"{self.w}/calls") as f: calls = f.read().splitlines()
        self.assertEqual(len(calls), 1)
        for p in ("demo-base", "sunshine-edition-demo", "one-pkg", "two-pkg", "sunshine-moon-one"): self.assertIn(p, calls[0].split())
        self.assertFalse(os.path.exists(f"{self.root}/var/lib/sunshine/wanted-packages"))
        self.assertEqual(self.read("var/lib/sunshine/moons"), "one\ntwo\n")

    def test_malformed_moons_are_ignored(self):
        for bad in ("x", [{"name": "no id"}], [{"id": "Bad Id"}], [{"id": "a"}, {"id": "a"}], [{"id": "a", "packages": "str"}]):
            self.moon_flavor(moons=bad)
            r = self.run_("list"); self.assertIn("ignoring", r.stderr, bad); self.assertNotIn("demo", r.stdout)
            self.assertNotEqual(self.run_("apply", "demo", "--root", self.root, "--offline").returncode, 0)

    # ---- the data of every flavor

    def all_flavors(self):
        for name in sorted(n for n in os.listdir(FLAVORS) if n.endswith(".json")):
            with open(f"{FLAVORS}/{name}") as f: yield name, json.load(f)

    def test_every_flavor_json_matches_the_schema(self):
        strings = lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)
        ids = set()
        for name, d in self.all_flavors():
            self.assertEqual(d["id"] + ".json", name); self.assertNotIn(d["id"], ids); ids.add(d["id"])
            for key in ("name", "description", "color"): self.assertIsInstance(d[key], str, name)
            self.assertRegex(d["color"], r"^#[0-9a-fA-F]{6}$", name)
            for key in ("order", "x", "y", "magnitude"): self.assertIsInstance(d[key], (int, float), name)
            self.assertIsInstance(d["available"], bool); self.assertTrue(strings(d["features"]), name)
            if "package_backend" in d: self.assertIn(d["package_backend"], {"arch", "nixos"}, name)
            if "network_required" in d: self.assertIsInstance(d["network_required"], bool, name)
            for key in ("packages", "sunshine", "apps", "after_packages"): self.assertTrue(key not in d or strings(d[key]), (name, key))
            if d["available"]: self.assertIn("tagline", d, name); self.assertTrue(2 <= len(d["features"]) <= 5, name)
            if "moons" in d:
                self.assertIsInstance(d["moons"], list); seen = set()
                for m in d["moons"]:
                    self.assertRegex(m["id"], MOONID); self.assertNotIn(m["id"], seen); seen.add(m["id"])
                    self.assertTrue(m["name"] and m["description"], (name, m["id"]))
                    for key in ("packages", "sunshine", "apps"): self.assertTrue(strings(m.get(key, [])), (name, m["id"], key))
        self.assertTrue({"sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "midra"} <= ids)
        midra = next(d for _, d in self.all_flavors() if d["id"] == "midra")
        self.assertFalse(midra["available"])
        self.assertTrue(midra["network_required"])
        self.assertEqual(midra["connected_to"], ["priorus"])
        self.assertEqual(len({d["order"] for _, d in self.all_flavors()}), len(ids), "orders are unique")
        stars = [(d["id"], d["x"], d["y"]) for _, d in self.all_flavors()]
        for i, a in enumerate(stars):
            for b in stars[i + 1:]: self.assertGreater(((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** .5, 0.12, (a[0], b[0]))
        betelgeuse = next(d for _, d in self.all_flavors() if d["id"] == "betelgeuse")
        self.assertEqual([m["id"] for m in betelgeuse["moons"]], ["luna", "io", "titan", "europa", "ganymede", "triton", "antares"])

    def test_midra_is_future_disabled_and_network_gated_if_released(self):
        midra = next(d for _, d in self.all_flavors() if d["id"] == "midra")
        self.assertFalse(midra["available"])
        self.assertTrue(midra["network_required"])

        # Match the Starmap's release/network predicate for the future state:
        # an unreleased star stays disabled even online; after release, it only
        # becomes selectable when the Starmap's reachability check succeeds.
        def selectable(released, network_ready):
            return released and (not midra["network_required"] or network_ready)

        self.assertFalse(selectable(False, False))
        self.assertFalse(selectable(False, True))
        self.assertFalse(selectable(True, False))
        self.assertTrue(selectable(True, True))

        with open(f"{REPO}/pkgs/calamares/sunshinestars/StarMap.cpp") as source:
            starmap = source.read()
        self.assertIn('o.value( "network_required" ).toBool', starmap)
        self.assertIn("flavor.available = flavor.released && ( !flavor.networkRequired || m_networkReady );", starmap)
        self.assertIn("flavor.available = flavor.released && m_networkReady;", starmap)
        self.assertIn('!f->released ? tr( "Not released yet" )', starmap)

    def parts(self):
        for name, d in self.all_flavors():
            yield name, d
            for m in d.get("moons", []): yield f"{name}:{m['id']}", m

    def test_every_app_exists_in_the_catalogue(self):
        if not os.path.isfile(CATALOGUE): self.skipTest("the app catalogue lives in the SunshineOS checkout")
        with open(CATALOGUE, "rb") as f: known = {a["id"] for a in tomllib.load(f)["app"]}
        for name, p in self.parts():
            for a in p.get("apps", []): self.assertIn(a, known, name)

    def test_every_package_is_a_valid_package_name(self):
        for name, p in self.parts():
            for pkg in p.get("packages", []) + p.get("sunshine", []): self.assertRegex(pkg, PKGNAME, name)
            for pkg in p.get("sunshine", []): self.assertTrue(pkg.startswith("sunshine-"), name)
            self.assertEqual(len(p.get("packages", [])), len(set(p.get("packages", []))), name)

    # Run at the end (the Sunshine meta packages are written in parallel to the data): every `sunshine` name needs pkgs/<name>/PKGBUILD.
    def test_zz_sunshine_meta_packages_have_a_pkgbuild(self):
        if not os.path.isdir(f"{REPO}/pkgs"): self.skipTest("Sunshine meta package recipes live in the SunshineOS checkout")
        allowed = set()   # names that may lack a PKGBUILD directory (none: add a name here with a reason if one is built elsewhere)
        for name, p in self.parts():
            for pkg in p.get("sunshine", []):
                if pkg not in allowed: self.assertTrue(os.path.isfile(f"{REPO}/pkgs/{pkg}/PKGBUILD"), f"{name}: pkgs/{pkg}/PKGBUILD is missing")


if __name__ == "__main__":
    unittest.main()
