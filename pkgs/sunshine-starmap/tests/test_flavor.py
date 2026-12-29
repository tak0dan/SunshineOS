import json, os, random, re, shutil, subprocess, sys, tempfile, tomllib, unittest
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

    def test_offline_sirius_copies_files_and_postpones_nix(self):
        r = self.run_("apply", "sirius", "--root", self.root, "--offline"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("etc/sunshine/edition"), "Sirius\n")
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\nsunshine-art-sirius\n")
        self.assertTrue(os.access(f"{self.root}/usr/local/bin/sunshine-declare", os.X_OK))
        self.assertTrue(os.path.islink(f"{self.root}/etc/systemd/system/x.service"))
        self.assertEqual(self.run_("current", "--root", self.root).stdout, "sirius\n")
        self.run_("apply", "sirius", "--root", self.root, "--offline")
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\nsunshine-art-sirius\n")

    def test_offline_what_the_image_already_carries_is_installed_and_only_the_rest_waits(self):
        """Offline install: the unpacked image has some of the sun's packages (pacman -T lists what is still missing); only those are left for later."""
        with open(f"{self.w}/bin/pacman", "w") as f:
            f.write("#!/bin/sh\nfor a; do [ \"$a\" = nix ] && n=nix; [ \"$a\" = -T ] && t=1; done\n[ -n \"$t\" ] && { echo $n; exit 127; }\nexit 1\n")
        r = self.run_("apply", "sirius", "--root", self.root, "--offline"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("var/lib/sunshine/wanted-packages"), "nix\n")
        with open(f"{self.w}/bin/pacman", "w") as f:
            f.write("#!/bin/sh\nexit 0\n")      # -T: everything is there
        shutil.rmtree(f"{self.root}/var")
        r = self.run_("apply", "sirius", "--root", self.root, "--offline"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("installed from the image", r.stdout)
        self.assertFalse(os.path.exists(f"{self.root}/var/lib/sunshine/wanted-packages"))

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
        self.assertTrue(flavors["midra"]["available"])
        self.assertEqual(flavors["midra"]["stability"], "beta")
        temple = flavors["temple"]
        self.assertTrue(temple["available"] and temple["network_required"] and temple["stability"] == "beta")
        self.assertIn("qemu-system-x86", temple["packages"])
        asm = flavors["asmodeus"]   # beta until it passes the install matrix; same host packages as Temple
        self.assertTrue(asm["available"] and asm["network_required"] and asm["stability"] == "beta" and asm["base"] == "templeos")
        self.assertEqual(asm["connected_to"], ["sol", "temple"])
        self.assertEqual((asm["color"], asm["accent"]), ("#b8196f", "#5e218f"))
        self.assertEqual(asm["packages"], temple["packages"])
        self.assertTrue(flavors["midra"]["network_required"])
        priorus = flavors["priorus"]
        self.assertTrue(priorus["available"] and priorus["network_required"])
        self.assertEqual(priorus["stability"], "stable")
        self.assertEqual(priorus["connected_to"], ["sol", "midra"])
        self.assertEqual(priorus["desktop_selection"], {"primary": "desktop-plasma", "additional": ["desktop-hyprland"]})
        self.assertIn("sunshine-portage", priorus["sunshine"])
        self.assertIn("sunshine-art-priorus", priorus["sunshine"])
        fe = flavors["ferruginea"]   # alpha, online-only, child-ready: Sangvinius connects to it later
        self.assertTrue(fe["available"] and fe["network_required"] and fe["stability"] == "alpha")
        self.assertEqual(fe["connected_to"], ["sol"])
        self.assertIn("sunshine-art-ferruginea", fe["sunshine"])
        sa = flavors["sangvinius"]   # alpha, online-only, child of Ferruginea
        self.assertTrue(sa["available"] and sa["network_required"] and sa["stability"] == "alpha")
        self.assertEqual((sa["parent"], sa["connected_to"]), ("ferruginea", ["ferruginea"]))

    def test_every_arch_sun_preselects_one_primary_desktop(self):
        # the Calamares apps page refuses to go on without it ("This Sun needs exactly one preselected primary desktop")
        for name in os.listdir(FLAVORS):
            if not name.endswith('.json'): continue
            with open(os.path.join(FLAVORS, name)) as stream: flavor = json.load(stream)
            if flavor['id'] in ('eirwen', 'midra'): continue
            self.assertRegex(flavor.get('desktop_selection', {}).get('primary', ''), r'^desktop-[a-z0-9-]+$', flavor['id'])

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

    def test_every_available_sun_moon_and_option_combination_applies(self):
        flavors = {}
        for name in os.listdir(f"{HERE}/../flavors"):
            if name.endswith(".json"):
                with open(f"{HERE}/../flavors/{name}") as stream:
                    flavor = json.load(stream)
                if flavor.get("available"):
                    flavors[flavor["id"]] = flavor

        checked = 0
        for sun, flavor in flavors.items():
            moons = [moon["id"] for moon in flavor.get("moons", [])]
            options = [option["id"] for option in flavor.get("options", [])]
            for moon_mask in range(1 << len(moons)):
                selected = tuple(moon for bit, moon in enumerate(moons) if moon_mask & (1 << bit))
                for option_mask in range(1 << len(options)):
                    selected_options = tuple(option for bit, option in enumerate(options) if option_mask & (1 << bit))
                    target = f"{self.w}/matrix-{checked}"
                    os.makedirs(target)
                    args = ["apply", sun, "--root", target, "--offline"]
                    if selected:
                        args += ["--moons", ",".join(selected)]
                    if selected_options:
                        args += ["--options", ",".join(selected_options)]
                    result = self.run_(*args)
                    self.assertEqual(result.returncode, 0, f"{sun} moons={selected} options={selected_options}: {result.stderr}")
                    with open(f"{target}/var/lib/sunshine/flavor") as stream:
                        self.assertEqual(stream.read(), sun + "\n")
                    with open(f"{target}/var/lib/sunshine/moons") as stream:
                        self.assertEqual(stream.read().splitlines(), list(selected))
                    with open(f"{target}/var/lib/sunshine/options") as stream:
                        self.assertEqual(stream.read().splitlines(), list(selected_options))
                    checked += 1
        self.assertGreaterEqual(checked, 130, f"only {checked} exhaustive Sun/Moon/option states were checked")
        print(f"\nChecked {checked} exhaustive available Sun/Moon/option selections")

    def test_seeded_randomized_sun_moon_and_option_combinations(self):
        rng = random.Random(7141)
        flavors = {}
        for name in os.listdir(f"{HERE}/../flavors"):
            if name.endswith(".json"):
                with open(f"{HERE}/../flavors/{name}") as stream: flavor = json.load(stream)
                if flavor.get("available"): flavors[flavor["id"]] = flavor
        for case in range(1024):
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
        print("\nChecked 1024 seeded randomized Sun/Moon/option selections")

    def test_seeded_randomized_unknown_moons_never_mutate_the_target(self):
        self.moon_flavor()
        rng = random.Random(99217)
        alphabet = "abcdefghijklmnopqrstuvwxyz0123456789-"
        for case in range(512):
            while True:
                moon = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 24)))
                if moon not in ("one", "two"):
                    break
            target = f"{self.w}/invalid-{case}"
            result = self.run_("apply", "demo", "--root", target, "--offline", "--moons", moon)
            self.assertEqual(result.returncode, 2, f"case={case} moon={moon}: {result.stderr}")
            self.assertFalse(os.path.exists(target), f"case={case} moon={moon} created target state")
        print("\nChecked 512 seeded randomized unknown Moon selections leave targets untouched")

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

    def test_explicit_app_selection_rejects_ids_missing_from_catalogue(self):
        self.moon_flavor()
        target = f"{self.w}/explicit-apps"
        result = self.run_("apply", "demo", "--root", target, "--offline", "--apps", "not-in-catalogue")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("unknown selected app", result.stderr)
        self.assertFalse(os.path.exists(target), "invalid app selection mutated the target")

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
            for key in ("packages", "sunshine", "apps", "after_packages"): self.assertTrue(key not in d or strings(d[key]), (name, key))
            if d["available"]: self.assertIn("tagline", d, name); self.assertTrue(2 <= len(d["features"]) <= 5, name)
            if "moons" in d:
                self.assertIsInstance(d["moons"], list); seen = set()
                for m in d["moons"]:
                    self.assertRegex(m["id"], MOONID); self.assertNotIn(m["id"], seen); seen.add(m["id"])
                    self.assertTrue(m["name"] and m["description"], (name, m["id"]))
                    for key in ("packages", "sunshine", "apps"): self.assertTrue(strings(m.get(key, [])), (name, m["id"], key))
        self.assertTrue({"sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "priorus", "midra"} <= ids)
        midra = next(d for _, d in self.all_flavors() if d["id"] == "midra")
        self.assertTrue(midra["available"] and midra["stability"] == "beta")
        self.assertEqual(midra["connected_to"], ["priorus"])
        priorus = next(d for _, d in self.all_flavors() if d["id"] == "priorus")
        self.assertEqual(priorus["stability"], "stable")
        self.assertEqual(priorus["connected_to"], ["sol", "midra"])
        self.assertEqual(len({d["order"] for _, d in self.all_flavors()}), len(ids), "orders are unique")
        stars = [(d["id"], d["x"], d["y"]) for _, d in self.all_flavors()]
        for i, a in enumerate(stars):
            for b in stars[i + 1:]: self.assertGreater(((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** .5, 0.12, (a[0], b[0]))
        betelgeuse = next(d for _, d in self.all_flavors() if d["id"] == "betelgeuse")
        self.assertEqual([m["id"] for m in betelgeuse["moons"]], ["luna", "io", "titan", "europa", "ganymede", "triton", "antares"])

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
        allowed = {"sunshine-ferum-tools"}   # names that may lack a PKGBUILD directory: sunshine-ferum-tools is the Rust tool meta-package built in its own change; drop it here when that lands
        for name, p in self.parts():
            for pkg in p.get("sunshine", []):
                if pkg not in allowed: self.assertTrue(os.path.isfile(f"{REPO}/pkgs/{pkg}/PKGBUILD"), f"{name}: pkgs/{pkg}/PKGBUILD is missing")


if __name__ == "__main__":
    unittest.main()
