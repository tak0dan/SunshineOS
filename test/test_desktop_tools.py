"""Desktop, user and edition tools: one regression test per bug of the 1.15 audit. Stubs on PATH, everything under tempfile."""
import contextlib, importlib.machinery, importlib.util, io, os, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

sys.dont_write_bytecode = True   # the tools are loaded from the source tree: leave no __pycache__ in it

REPO = pathlib.Path(__file__).resolve().parent.parent
OVL = REPO / "overlay/system/usr/local/bin"
AIR = REPO / "profile/airootfs/usr/local/bin"
SIRIUS = REPO / "overlay/sirius/usr/local/bin/sunshine-declare"


def load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.log = self.tmp / "calls"
        self.log.write_text("")

    def stub(self, name, body="exit 0"):
        f = self.bin / name
        f.write_text(f'#!/bin/bash\necho "{name} $*" >> "{self.log}"\n{body}\n')
        f.chmod(0o755)

    def put(self, p, text=""):
        f = self.tmp / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        return f

    def run_tool(self, tool, *args, env=None):
        e = {"PATH": f"{self.bin}:/usr/bin", "HOME": str(self.home), "SUNSHINE_ROOT": str(self.tmp), **(env or {})}
        return subprocess.run(["bash", str(tool), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={k: v for k, v in e.items() if v is not None})


class SessionSelect(Base):
    def setUp(self):
        super().setUp()
        for name in ("gnome", "plasma", "sunshine-steam-console"):
            self.put(f"usr/share/sunshine/wayland-sessions/{name}.desktop")
        self.stub("id", '[ "$1" = -u ] && { echo "${FAKE_UID:-1000}"; exit; }; echo user')
        self.stub("pkexec", 'FAKE_UID=0 exec bash "$@"')
        self.stub("sudo", 'FAKE_UID=0 exec bash "$@"')

    def session(self):
        return (self.tmp / "var/lib/sddm/state.conf").read_text().split("Session=")[1].split()[0]

    def test_a_normal_user_can_switch_and_returns_to_the_desktop_in_use(self):
        tool = OVL / "sunshine-session-select"
        r = self.run_tool(tool, "steam", env={"DESKTOP_SESSION": "plasma"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.session().endswith("sunshine-steam-console.desktop"))
        self.assertIn("pkexec", self.log.read_text())            # no terminal (menu launcher): polkit, not sudo
        r = self.run_tool(tool, "desktop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.session(), "/usr/share/sunshine/wayland-sessions/plasma.desktop")

    def test_the_elevated_copy_refuses_unknown_sessions(self):
        r = self.run_tool(OVL / "sunshine-session-select", "set", "../../x", env={"FAKE_UID": "0"})
        self.assertEqual(r.returncode, 1)

    def test_first_boot_service_without_home(self):
        r = self.run_tool(OVL / "sunshine-session-select", "steam", env={"HOME": None, "FAKE_UID": "0"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.session().endswith("sunshine-steam-console.desktop"))


class Desktops(Base):
    def setUp(self):
        super().setUp()
        self.stub("id", "echo 0")
        self.stub("pacman", 'case "$1" in -Sgq) exit 1 ;; -Rns) f="${@: -1}"; [ "$f" = sway ] && rm -f "$SUNSHINE_ROOT/usr/share/wayland-sessions/sway.desktop" ;; esac; exit 0')

    def test_remove_keeps_what_another_desktop_uses(self):
        for name in ("sway", "hyprland"):
            self.put(f"usr/share/wayland-sessions/{name}.desktop")
        self.put("usr/share/sunshine/package-lists/hyprland.txt", "# list\nfoot\ngrim\nslurp\nwaybar\nwofi\n")
        r = self.run_tool(OVL / "sunshine-desktops", "remove", "sway")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        removed = {line.split()[-1] for line in self.log.read_text().splitlines() if line.startswith("pacman -Rns")}
        self.assertIn("sway", removed)
        self.assertFalse(removed & {"foot", "grim", "slurp", "waybar", "wofi"}, removed)

    def test_default_hyprland_is_the_listed_sunshine_session(self):
        self.put("usr/share/wayland-sessions/hyprland.desktop")
        self.put("usr/share/sunshine/wayland-sessions/sunshine-hyprland.desktop")
        r = self.run_tool(OVL / "sunshine-desktops", "default", "hyprland")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Session=/usr/share/sunshine/wayland-sessions/sunshine-hyprland.desktop\n", (self.tmp / "var/lib/sddm/state.conf").read_text())


class PlasmaSetup(Base):
    def test_theme_is_applied_once_unless_asked_again(self):
        self.stub("pgrep")
        self.stub("lookandfeeltool")
        for args in ((), (), ("--reapply",)):
            self.assertEqual(self.run_tool(OVL / "sunshine-plasma-setup", *args).returncode, 0)
        self.assertEqual(self.log.read_text().count("lookandfeeltool"), 2)


class VisualsReadOnly(Base):
    def test_usr_is_opened_for_the_writes_and_closed_again(self):
        tool = load(OVL / "sunshine-visuals", "sunshine_visuals")
        for locked, calls in ((True, ["open", "close"]), (False, [])):
            seen = []
            with mock.patch.object(tool, "ROOT", str(self.tmp)), mock.patch.object(tool, "usr_read_only", lambda: locked), \
                    mock.patch.object(tool.shutil, "which", lambda n: n if n == "sunshine-readonly" else None), \
                    mock.patch.object(tool.subprocess, "run", lambda c, **k: seen.append(c[1])), \
                    contextlib.redirect_stderr(io.StringIO()):
                tool.system("sol", "")
            self.assertEqual(seen, calls)


class Packaging(unittest.TestCase):
    TEXT = (REPO / "tools/stage-base.sh").read_text()

    def test_translations_are_packaged(self):
        self.assertIn('"$A/usr/local/lib/sunshine/i18n.py" "$B/usr/lib/sunshine/"', self.TEXT)

    def test_steam_console_entry_runs_the_packaged_tool(self):
        line = next(l for l in self.TEXT.splitlines() if l.startswith("sed -i") and "sunshine-steam-session" in l)
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "usr/share/sunshine/sessions/sunshine-steam-console.desktop"
            f.parent.mkdir(parents=True)
            shutil.copy(REPO / "profile/airootfs/usr/share/sunshine/sessions/sunshine-steam-console.desktop", f)
            subprocess.run(["bash", "-c", line], check=True, env={**os.environ, "B": d})
            self.assertNotIn("/usr/local/", f.read_text())

    def test_sirius_tool_is_found_where_the_flavor_puts_it(self):
        for f in (OVL / "sunshine-update-run", OVL / "sunshine-diagnose", AIR / "sunshine-doctor"):
            text = f.read_text()
            self.assertIn("command -v sunshine-declare", text, f.name)
            self.assertNotRegex(text, r"/usr/(local/)?bin/sunshine-declare", f.name)


class Declare(Base):
    def setUp(self):
        super().setUp()
        self.tool = load(SIRIUS, "sunshine_declare")
        self.config = self.put("declarative.toml", '[packages]\npacman = [\n  "base",\n]\n')
        self.tool.CONFIG = str(self.config)
        self.tool.STATE = str(self.tmp / "state")
        self.tool.installed_pacman = lambda: {"base", "tree"}
        self.tool.QUIET = True

    def test_rollback_after_the_first_change(self):
        first = self.config.read_text()
        self.assertEqual(self.tool.edit("add", "pacman", "tree"), 0)
        self.assertEqual(self.tool.apply(self.tool.load()), 0)       # nothing to install: still a generation
        self.assertEqual(self.tool.cmd_rollback(), 0)
        self.assertEqual(self.config.read_text(), first)

    def test_removals_are_generations_too(self):
        self.tool.apply(self.tool.load())
        self.tool.edit("remove", "pacman", "base")
        self.tool.apply(self.tool.load())
        self.assertEqual(len(self.tool.generations()[1]), 2)

    def test_config_option_before_the_command(self):
        self.assertEqual(self.tool.parse(["--config", "/x.toml", "plan"]), ["plan"])
        self.assertEqual(self.tool.CONFIG, "/x.toml")
        self.assertIsNone(self.tool.parse(["plan", "--config"]))

    def test_sirius_nix_packages_use_channels_and_legacy_nix_env(self):
        self.assertNotIn("flakes", SIRIUS.read_text())
        self.assertNotIn('"nix", "profile"', SIRIUS.read_text())
        self.tool.NIX_CHANNELS = str(self.tmp / "channels")
        self.tool.NIXPKGS_CHANNEL = "https://example.invalid/nixpkgs"
        calls = []
        replies = [subprocess.CompletedProcess([], 0, "nixpkgs https://example.invalid/nixpkgs\n", ""),
                   subprocess.CompletedProcess([], 0, "", "")]
        with mock.patch.object(self.tool, "run", side_effect=lambda c, **kw: (calls.append(c), replies.pop(0))[1]):
            self.assertEqual(self.tool.ensure_nix_channel().returncode, 0)
        self.assertEqual(calls, [["nix-channel", "--list"], ["nix-channel", "--update", "nixpkgs"]])
        self.assertFalse(pathlib.Path(self.tool.NIX_CHANNELS).exists(), "nix-channel must own/create its atomic channels symlink")
        self.assertEqual(self.tool.nix_env()["NIX_PATH"], f"nixpkgs={self.tmp / 'channels'}/nixpkgs")

        calls.clear()
        replies = [subprocess.CompletedProcess([], 0, "nixpkgs https://old.invalid/nixpkgs\n", ""),
                   subprocess.CompletedProcess([], 0, "", ""), subprocess.CompletedProcess([], 0, "", ""),
                   subprocess.CompletedProcess([], 0, "", "")]
        with mock.patch.object(self.tool, "run", side_effect=lambda c, **kw: (calls.append(c), replies.pop(0))[1]):
            self.assertEqual(self.tool.ensure_nix_channel().returncode, 0)
        self.assertEqual(calls, [["nix-channel", "--list"], ["nix-channel", "--remove", "nixpkgs"],
                                 ["nix-channel", "--add", self.tool.NIXPKGS_CHANNEL, "nixpkgs"],
                                 ["nix-channel", "--update", "nixpkgs"]])

    def test_nix_declaration_installs_an_attribute_from_the_channel(self):
        self.config.write_text('[packages]\npacman = []\nnix = ["hello"]\n')
        self.tool.NIX_PROFILE = str(self.tmp / "profiles/sunshine")
        self.tool.installed_pacman = lambda: set()
        self.tool.nix_present = lambda: True
        self.tool.installed_nix = lambda: set()
        self.tool.ensure_nix_channel = lambda: subprocess.CompletedProcess([], 0, "", "")
        self.tool.unit_state = lambda _u: "disabled"
        seen = []
        def fake_run(cmd, **kwargs):
            seen.append((cmd, kwargs.get("env", {})))
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch("subprocess.run", side_effect=fake_run):
            self.assertEqual(self.tool.apply(self.tool.load()), 0)
        self.assertEqual(seen[0][0], ["nix-env", "--install", "--attr", "nixpkgs.hello", "--profile", self.tool.NIX_PROFILE])
        self.assertEqual(seen[0][1]["NIX_PATH"], f"nixpkgs={self.tool.NIX_CHANNELS}/nixpkgs")


class Apps(Base):
    def setUp(self):
        super().setUp()
        self.put("usr/share/sunshine/catalogue.toml", '[[app]]\nid = "x"\naur = ["x-bin"]\n')
        self.queued = self.put("var/lib/sunshine/pending/x")
        self.stub("paru")
        self.stub("sudo", "exit 1")                       # a password would be needed
        self.stub("curl")

    def apply(self):
        return self.run_tool(AIR / "sunshine-apps", "apply", env={"SUNSHINE_APPS_ROOT": str(self.tmp), "APPS_USER": "root"})

    def test_unreadable_catalogue_keeps_the_queue(self):
        self.put("usr/share/sunshine/catalogue.toml", "[[app")
        self.assertEqual(self.apply().returncode, 1)
        self.assertTrue(self.queued.exists())

    def test_without_a_terminal_aur_apps_wait_instead_of_building(self):
        r = self.apply()
        self.assertTrue(self.queued.exists(), r.stdout)
        self.assertIn("password", r.stdout)
        self.assertNotIn("paru", self.log.read_text())


class Small(Base):
    def test_welcome_settings_follows_the_desktop(self):
        code = (f"import runpy\ng = runpy.run_path({str(AIR / 'sunshine-welcome')!r}, run_name='w')\nprint(g['settings_command']())")
        self.stub("xfce4-settings-manager")
        self.stub("systemsettings")
        for desktop, want in (("XFCE", "xfce4-settings-manager"), ("KDE", "systemsettings")):
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
                               env={**os.environ, "PATH": f"{self.bin}:/usr/bin", "XDG_CURRENT_DESKTOP": desktop})
            self.assertEqual(r.stdout.strip(), want, r.stderr)

    def test_webapp_list_with_none(self):
        self.assertEqual(self.run_tool(AIR / "sunshine-webapp", "list").returncode, 0)

    def test_prompt_for_an_account_without_the_files(self):
        r = self.run_tool(AIR / "sunshine-prompt", "tokyo")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not on this system", r.stderr)
        self.put("etc/skel/.config/sunshine/prompts/tokyo.toml", "t")
        self.assertEqual(self.run_tool(AIR / "sunshine-prompt", "tokyo").returncode, 0)
        self.assertEqual((self.home / ".config/starship.toml").read_text(), "t")

    def test_notifier_writes_the_count_the_pet_reads(self):
        text = (AIR / "sunshine-update-notifier").read_text()
        self.assertIn('"$HOME/.cache/sunshine/updates-count"', text)


if __name__ == "__main__":
    unittest.main()
