#!/usr/bin/env python3
"""Order of the Sunshine family sections per Sun ([sunshine], [sunshine-ferum], [sunshine-sangvine]): the order is DATA (flavor `repo_order`, inherited
through `parent`), matrix over every shipped Sun and the two family Suns, plus the `sunshine-repo ensure` hook path (idempotence)."""
import importlib.util, itertools, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
LIB = SRC / "overlay/system/usr/local/lib/sunshine/repo_order.py"
TOOL = SRC / "profile/airootfs/usr/local/bin/sunshine-repo"
TOML = SRC / "overlay/system/usr/share/sunshine/repos.toml"
SHIPPED = SRC / "pkgs/sunshine-starmap/flavors"
spec = importlib.util.spec_from_file_location("repo_order", LIB)
ro = importlib.util.module_from_spec(spec); spec.loader.exec_module(ro)

DEFAULT = ["sunshine", "sunshine-ferum", "sunshine-sangvine"]
# the table of docs/REPOSITORIES.md, written out independently of the code under test
EXPECT = {"ferruginea": ["sunshine-ferum", "sunshine-sangvine", "sunshine"], "sangvinius": ["sunshine-sangvine", "sunshine-ferum", "sunshine"]}
FAKE = {  # Suns that may not be shipped yet: written into the scratch flavors folder (a shipped file of the same id is replaced by it)
    "ferruginea": {"id": "ferruginea", "repos": ["ferum"], "repo_order": EXPECT["ferruginea"]},
    "sangvinius": {"id": "sangvinius", "parent": "ferruginea", "repos": ["sangvine"]},        # no repo_order of its own: the test below gives it one
}
ARCH = "".join(f"[{n}]\nInclude = m\n\n" for n in ("core", "extra", "multilib"))
CHA = "[chaotic-aur]\nInclude = c\n\n"


def sec(n):
    return f"[{n}]\nServer = https://example.invalid/{n}\n\n"


class Scratch(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.t)
        self.fl = self.t / "flavors"; self.fl.mkdir()
        for p in SHIPPED.glob("*.json"):
            shutil.copy(p, self.fl / p.name)
        self.suns = sorted(p.stem for p in SHIPPED.glob("*.json"))
        if not (self.fl / "ferruginea.json").exists():         # the shipped Sun is used when it is there
            self.write("ferruginea", FAKE["ferruginea"])
        if not (self.fl / "sangvinius.json").exists():
            self.write("sangvinius", {**FAKE["sangvinius"], "repo_order": EXPECT["sangvinius"]})
        self.conf = self.t / "pacman.conf"

    def write(self, sun, data):
        (self.fl / f"{sun}.json").write_text(json.dumps(data))

    def env(self, sun):
        flag = self.t / "flavor"; flag.write_text(sun + "\n")
        return dict(os.environ, SUNSHINE_FLAVORS_DIR=str(self.fl), SUNSHINE_FLAVORS_D=str(self.t / "none"), SUNSHINE_FLAVOR_FILE=str(flag))

    def cli(self, sun, *a):
        return subprocess.run([sys.executable, "-I", str(LIB), *a, "--conf", str(self.conf)], capture_output=True, text=True, env=self.env(sun))

    def names(self):
        return ro.repo_names(self.conf.read_text())


class Matrix(Scratch):
    def test_every_sun_and_every_start_order(self):
        """6 permutations of the three sections x every Sun: the result is the Sun's order, then the foreign repository, and a second run changes nothing."""
        n = 0
        for sun in sorted(set(self.suns) | set(EXPECT)):
            want = EXPECT.get(sun, DEFAULT)
            self.assertEqual(list(ro.repo_order_for_sun(sun, TOML, (str(self.fl),))), want, sun)
            for perm in itertools.permutations(DEFAULT):
                with self.subTest(sun=sun, start=perm):
                    self.conf.write_text("[options]\n\n" + sec("garuda") + "".join(sec(p) for p in perm) + ARCH + CHA)
                    self.assertEqual(self.cli(sun, "fix").returncode, 0)
                    self.assertEqual(self.names(), ["core", "extra", "multilib", "chaotic-aur", *want, "garuda"])
                    self.assertEqual(self.cli(sun, "check").returncode, 0)
                    before = self.conf.read_text()
                    self.assertEqual(self.cli(sun, "fix").stdout.strip(), "")
                    self.assertEqual(self.conf.read_text(), before)
                    n += 1
        self.assertGreaterEqual(n, 6 * 13)

    def test_a_system_without_the_optional_sections_is_unchanged_on_every_sun(self):
        for sun in sorted(set(self.suns) | set(EXPECT)):
            self.conf.write_text("[options]\n\n" + ARCH + CHA + sec("sunshine"))
            before = self.conf.read_text()
            self.assertEqual(self.cli(sun, "check").returncode, 0, sun)
            self.cli(sun, "fix"); self.assertEqual(self.conf.read_text(), before, sun)

    def test_nothing_is_enabled_by_default_for_the_existing_suns(self):
        for sun in self.suns:
            if sun in FAKE:
                continue
            self.assertEqual(ro.sun_repos(sun, (str(self.fl),)), [], sun)
            self.assertEqual(json.loads((SHIPPED / f"{sun}.json").read_text()).get("repo_order", DEFAULT), DEFAULT)


class Shipped(unittest.TestCase):
    def test_ferruginea_is_in_the_data(self):
        d = json.loads((SHIPPED / "ferruginea.json").read_text())
        self.assertEqual(d["repo_order"], EXPECT["ferruginea"])
        self.assertEqual(d["repos"], ["ferum"])
        self.assertEqual(d["parent"], "sol")
        self.assertEqual(list(ro.repo_order_for_sun("ferruginea", TOML, (str(SHIPPED),))), EXPECT["ferruginea"])
        orders = {json.loads(p.read_text())["order"] for p in SHIPPED.glob("*.json")}
        self.assertEqual(json.loads((SHIPPED / "sangvinius.json").read_text())["order"], 14)   # the slot that was reserved for the child of Ferruginea
        self.assertEqual(orders, set(range(1, 15)))


class Inheritance(Scratch):
    def setUp(self):
        super().setUp()
        self.write("ferruginea", FAKE["ferruginea"]); self.write("sangvinius", {**FAKE["sangvinius"], "repo_order": EXPECT["sangvinius"]})   # the tests below rewrite them

    def d(self, sun):
        return ro.repo_order_for_sun(sun, TOML, (str(self.fl),))

    def test_a_child_without_its_own_order_takes_the_parents(self):
        self.write("sangvinius", FAKE["sangvinius"])
        self.assertEqual(list(self.d("sangvinius")), EXPECT["ferruginea"])
        self.assertEqual(ro.sun_chain("sangvinius", (str(self.fl),)), ["sangvinius", "ferruginea"])
        self.assertEqual(ro.sun_repos("sangvinius", (str(self.fl),)), ["sangvine", "ferum"])      # each repository once, the child's first

    def test_the_childs_own_order_wins_and_a_bad_one_is_ignored(self):
        self.assertEqual(list(self.d("sangvinius")), EXPECT["sangvinius"])
        for bad in (["sunshine"], ["sunshine", "sunshine", "sunshine-ferum"], ["sunshine", "sunshine-ferum", "nope"], "sunshine", None, []):
            self.write("sangvinius", {**FAKE["sangvinius"], "repo_order": bad})
            self.assertEqual(list(self.d("sangvinius")), EXPECT["ferruginea"], bad)           # falls through to the parent's
            self.write("ferruginea", {**FAKE["ferruginea"], "repo_order": bad})
            self.assertEqual(list(self.d("sangvinius")), DEFAULT, bad)                         # and then to repos.toml
            self.write("ferruginea", FAKE["ferruginea"])

    def test_cycles_and_unknown_suns_never_raise(self):
        self.write("ferruginea", {**FAKE["ferruginea"], "parent": "sangvinius"})
        self.assertEqual(ro.sun_chain("sangvinius", (str(self.fl),)), ["sangvinius", "ferruginea"])
        self.assertEqual(list(self.d("no-such-sun")), DEFAULT)
        self.assertEqual(list(self.d("custom")), DEFAULT)
        self.assertEqual(list(ro.repo_order_for_sun(None, TOML, (str(self.fl),))), DEFAULT if ro.current_sun() is None else list(ro.repo_order_for_sun(ro.current_sun(), TOML, (str(self.fl),))))

    def test_the_family_list_itself_is_data(self):
        toml = self.t / "r.toml"; toml.write_text('[family]\nsections = ["sunshine", "sunshine-zzz"]\n')
        self.assertEqual(ro.family_sections(str(toml)), ("sunshine", "sunshine-zzz"))
        self.assertEqual(ro.family_sections(str(self.t / "missing.toml")), tuple(DEFAULT))
        self.assertEqual(list(ro.repo_order_for_sun("ferruginea", str(toml), (str(self.fl),))), ["sunshine", "sunshine-zzz"])   # an order that is not a permutation of it is ignored


class Hook(Scratch):
    """`sunshine-repo ensure` is what the pacman hook 91-sunshine-repo runs."""

    def run_tool(self, sun, *a):
        for n, body in {"id": "echo 0", "pacman": "exit 0", "pacman-key": "exit 0", "hook": "exit 0"}.items():
            p = self.t / n; p.write_text("#!/bin/sh\n" + body + "\n"); p.chmod(0o755)
        (self.t / "channels.conf").write_text("SUNSHINE_REPO_URL=https://example.invalid/repo\n")
        env = dict(self.env(sun), PATH=f"{self.t}:{os.environ['PATH']}", SUNSHINE_PACMAN_CONF=str(self.conf), SUNSHINE_CHANNELS=str(self.t / "channels.conf"),
                   SUNSHINE_REPO_ORDER=str(LIB), SUNSHINE_KEY_HOOK=str(self.t / "hook"), SUNSHINE_KEYS_CHECKED="1")
        return subprocess.run(["bash", str(TOOL), *a], capture_output=True, text=True, env=env)

    def test_ensure_puts_the_family_in_the_suns_order_and_is_idempotent(self):
        start = "[options]\n\n" + ARCH + CHA + "[sunshine]\nSigLevel = PackageRequired DatabaseOptional\nServer = https://example.invalid/repo\n\n" + sec("sunshine-sangvine") + sec("sunshine-ferum")
        for sun in ("sol", "ferruginea", "sangvinius", "eliz"):
            with self.subTest(sun):
                self.conf.write_text(start)
                self.assertEqual(self.run_tool(sun, "ensure", "--quiet").returncode, 0)
                self.assertEqual(self.names(), ["core", "extra", "multilib", "chaotic-aur", *EXPECT.get(sun, DEFAULT)])
                self.assertEqual(self.run_tool(sun, "check", "--quiet").returncode, 0)
                once = self.conf.read_text()
                self.assertEqual(self.run_tool(sun, "ensure", "--quiet").returncode, 0)
                self.assertEqual(self.conf.read_text(), once)

    def test_check_fails_when_the_order_belongs_to_another_sun(self):
        self.conf.write_text("[options]\n\n" + ARCH + CHA + "[sunshine]\nSigLevel = PackageRequired DatabaseOptional\nServer = https://example.invalid/repo\n\n" + sec("sunshine-ferum"))
        self.assertEqual(self.run_tool("sol", "check", "--quiet").returncode, 0)
        self.assertEqual(self.run_tool("ferruginea", "check", "--quiet").returncode, 1)         # on Ferruginea [sunshine-ferum] must come first

    def test_sun_words_are_passed_to_sunshine_repos(self):
        fake = self.t / "sunshine-repos"; fake.write_text('#!/bin/sh\necho "repos $*"\n'); fake.chmod(0o755)
        for fam in ("ferum", "sangvine"):
            r = self.run_tool("sol", fam, "enable", "--dry-run"); self.assertEqual(r.stdout.strip(), f"repos {fam} enable --dry-run", r.stderr)
        self.assertEqual(self.run_tool("sol", "sun", "apply").stdout.strip(), "repos sun apply")
        self.assertEqual(self.run_tool("sol", "ferum", "bogus").returncode, 2)


if __name__ == "__main__":
    unittest.main()
