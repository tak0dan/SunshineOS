"""Tests of sunshine-dev (not shipped). Run: python3 -m unittest discover -s tests   inside the package source directory."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
TOOL = SRC / "bin" / "sunshine-dev"
DATA = SRC / "data"   # holds dev-templates and dev-defaults like /usr/share/sunshine does


class Env:
    """A temp HOME, a fake PROC and a bin directory with stub tools; PATH holds only that bin."""

    def __init__(self, tools=(), watches=524288, maps=2147483642):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"; self.home.mkdir()
        self.bin = self.tmp / "bin"; self.bin.mkdir()
        self.proc = self.tmp / "proc"
        for rel, v in (("fs/inotify/max_user_watches", watches), ("fs/inotify/max_user_instances", 1024), ("vm/max_map_count", maps)):
            p = self.proc / "sys" / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(f"{v}\n")
        self.log = self.tmp / "calls.log"
        for t in tools:
            self.stub(t)

    def stub(self, name, body=None):
        f = self.bin / name
        f.write_text(body or f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\n')
        f.chmod(0o755)

    def run(self, *args, cwd=None):
        env = {"HOME": str(self.home), "PATH": str(self.bin), "SUNSHINE_DEV_DATA": str(DATA_ROOT),
               "SUNSHINE_DEV_PROC": str(self.proc), "XDG_RUNTIME_DIR": str(self.tmp / "run"), "LANG": "C"}
        return subprocess.run([sys.executable, "-I", str(TOOL), *args], capture_output=True, text=True, env=env, cwd=cwd or self.tmp)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""


# the tool reads <root>/dev-templates and <root>/dev-defaults
DATA_ROOT = DATA


class Help(unittest.TestCase):
    def test_help_everywhere(self):
        e = Env()
        for sub in ([], ["new"], ["doctor"], ["cluster"], ["optimise"], ["editors"]):
            r = e.run(*sub, "--help")
            self.assertEqual(r.returncode, 0, (sub, r.stderr))
            self.assertIn("usage", r.stdout)


class New(unittest.TestCase):
    def test_every_stack(self):
        e = Env()
        for stack in ("python", "node", "rust", "go", "c", "web"):
            d = e.tmp / f"proj-{stack}"
            r = e.run("new", stack, str(d))
            self.assertEqual(r.returncode, 0, r.stderr)
            for f in (".envrc", "mise.toml", "justfile", ".pre-commit-config.yaml", ".gitignore", ".devcontainer/devcontainer.json"):
                self.assertTrue((d / f).is_file(), f"{stack}: {f}")
            json.loads((d / ".devcontainer/devcontainer.json").read_text())
            for p in d.rglob("*"):
                if p.is_file() and ".git" not in p.parts:
                    self.assertNotIn("@NAME@", p.read_text(errors="ignore"), p)
                    self.assertNotIn("@PKG@", str(p))
            self.assertIn(f"proj-{stack}", (d / ".devcontainer/devcontainer.json").read_text())

    def test_python_package_name(self):
        e = Env(); d = e.tmp / "My-App"
        self.assertEqual(e.run("new", "python", str(d)).returncode, 0)
        self.assertTrue((d / "src/my_app/__main__.py").is_file())
        r = subprocess.run([sys.executable, "-m", "my_app"], cwd=d / "src", capture_output=True, text=True)
        self.assertIn("my-app", r.stdout)

    def test_refuses_nonempty_and_keeps_files(self):
        e = Env(); d = e.tmp / "x"; d.mkdir(); (d / "justfile").write_text("mine")
        self.assertEqual(e.run("new", "go", str(d)).returncode, 1)
        self.assertEqual(e.run("new", "go", str(d), "--force").returncode, 0)
        self.assertEqual((d / "justfile").read_text(), "mine")
        self.assertTrue((d / "go.mod").exists())

    def test_dry_run_writes_nothing(self):
        e = Env(); d = e.tmp / "dry"
        r = e.run("new", "rust", str(d), "--dry-run")
        self.assertEqual(r.returncode, 0); self.assertIn("would create", r.stdout); self.assertFalse(d.exists())

    def test_bad_stack(self):
        self.assertNotEqual(Env().run("new", "cobol", "x").returncode, 0)

    def test_python_template_tests_run(self):
        e = Env(); d = e.tmp / "pt"
        e.run("new", "python", str(d))
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class Doctor(unittest.TestCase):
    def test_bare(self):
        r = Env().run("doctor")
        self.assertEqual(r.returncode, 0); self.assertIn("WARN  direnv", r.stdout); self.assertIn("warning(s)", r.stdout)
        self.assertEqual(Env().run("doctor", "--strict").returncode, 1)

    def test_low_limits_and_good_tools(self):
        e = Env(tools=("direnv", "mise", "just", "ccache", "mold", "docker"), watches=8192)
        sock = e.tmp / "run/podman"; sock.mkdir(parents=True); (sock / "podman.sock").write_text("")
        r = e.run("doctor")
        self.assertIn("fs.inotify.max_user_watches", r.stdout)
        self.assertRegex(r.stdout, r"WARN\s+fs.inotify.max_user_watches\s+8192, wanted 524288")
        self.assertRegex(r.stdout, r"ok\s+vm.max_map_count")
        self.assertRegex(r.stdout, r"ok\s+direnv"); self.assertRegex(r.stdout, r"ok\s+container runtime")


class Cluster(unittest.TestCase):
    def test_missing_tool(self):
        r = Env().run("cluster", "status")
        self.assertEqual(r.returncode, 2); self.assertIn("k3d is not installed", r.stderr)

    def test_k3d_calls(self):
        e = Env(tools=("k3d", "docker")); (e.tmp / "run").mkdir(); (e.tmp / "run/podman").mkdir(); (e.tmp / "run/podman/podman.sock").write_text("")
        self.assertEqual(e.run("cluster", "status").returncode, 0)
        self.assertEqual(e.run("cluster", "up", "--name", "t1").returncode, 0)
        self.assertEqual(e.run("cluster", "down", "--name", "t1").returncode, 0)
        c = e.calls()
        self.assertIn("k3d cluster list", c); self.assertIn("k3d cluster create t1 --config", c); self.assertIn("k3d cluster delete t1", c)

    def test_kind_and_dry_run(self):
        e = Env(tools=("kind",))
        r = e.run("cluster", "up", "--dry-run")
        self.assertIn("$ kind create cluster --name sunshine --config", r.stdout)
        self.assertIn("kind.yaml", r.stdout); self.assertEqual(e.calls(), "")

    def test_shipped_configs(self):
        k3d = (DATA / "dev-defaults/cluster/k3d.yaml").read_text(); kind = (DATA / "dev-defaults/cluster/kind.yaml").read_text()
        self.assertIn("k3d.io/v1alpha5", k3d); self.assertIn("kind.x-k8s.io/v1alpha4", kind)


class Optimise(unittest.TestCase):
    def test_dry_run_changes_nothing(self):
        e = Env(tools=("ccache", "sccache", "clang", "mold"), watches=100)
        r = e.run("optimise", "--dry-run")
        self.assertEqual(r.returncode, 0); self.assertIn("dry run", r.stdout); self.assertIn("TODO", r.stdout)
        self.assertEqual(list(e.home.iterdir()), [])

    def test_apply_writes_user_files_once(self):
        e = Env(tools=("ccache", "sccache", "clang", "mold"))
        r = e.run("optimise")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("max_size", (e.home / ".config/ccache/ccache.conf").read_text())
        self.assertTrue((e.home / ".config/sccache/config").exists())
        cargo = (e.home / ".cargo/config.toml").read_text()
        self.assertIn("-fuse-ld=mold", cargo); self.assertIn('rustc-wrapper = "sccache"', cargo); self.assertNotIn("@", cargo)
        (e.home / ".config/ccache/ccache.conf").write_text("mine")
        e.run("optimise"); self.assertEqual((e.home / ".config/ccache/ccache.conf").read_text(), "mine")

    def test_lld_without_sccache_and_skips(self):
        e = Env(tools=("clang", "ld.lld"))
        r = e.run("optimise")
        self.assertIn("-fuse-ld=lld", (e.home / ".cargo/config.toml").read_text())
        self.assertNotIn("rustc-wrapper", (e.home / ".cargo/config.toml").read_text())
        self.assertIn("ccache not installed", r.stdout)
        import tomllib; tomllib.loads((e.home / ".cargo/config.toml").read_text())

    def test_root_step_is_printed(self):
        e = Env(watches=1)
        r = e.run("optimise")
        if os.geteuid() != 0:
            self.assertIn("needs root: sudo sysctl -w fs.inotify.max_user_watches=524288", r.stdout)


class Editors(unittest.TestCase):
    def test_nothing_installed(self):
        r = Env().run("editors")
        self.assertEqual(r.returncode, 0); self.assertIn("neovim: not installed", r.stdout); self.assertIn("vscodium: not installed", r.stdout)

    def test_nvim_and_codium(self):
        e = Env(tools=("nvim",))
        e.stub("codium", f'#!/bin/sh\nif [ "$1" = --list-extensions ]; then echo EditorConfig.EditorConfig; else echo "codium $*" >> "{e.log}"; fi\n')
        cfg = e.home / ".config/VSCodium/User"; cfg.mkdir(parents=True)
        (cfg / "settings.json").write_text('{"editor.rulers": [80]}')
        r = e.run("editors")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((e.home / ".config/nvim/init.lua").exists())
        s = json.loads((cfg / "settings.json").read_text())
        self.assertEqual(s["editor.rulers"], [80]); self.assertIn("telemetry.telemetryLevel", s)
        c = e.calls()
        self.assertIn("--install-extension mkhl.direnv", c); self.assertNotIn("--install-extension EditorConfig.EditorConfig", c)
        (e.home / ".config/nvim/init.lua").write_text("mine")
        e.run("editors", "--only", "nvim"); self.assertEqual((e.home / ".config/nvim/init.lua").read_text(), "mine")
        e.run("editors", "--only", "nvim", "--force"); self.assertTrue((e.home / ".config/nvim/init.lua.sunshine-bak").exists())

    def test_jsonc_left_alone(self):
        e = Env(); e.stub("codium")
        cfg = e.home / ".config/VSCodium/User"; cfg.mkdir(parents=True); (cfg / "settings.json").write_text('{ // c\n}')
        r = e.run("editors", "--only", "vscodium")
        self.assertIn("left alone", r.stdout); self.assertEqual((cfg / "settings.json").read_text(), '{ // c\n}')

    def test_extension_list_format(self):
        for l in (DATA / "dev-defaults/vscodium/extensions.txt").read_text().splitlines():
            if l and not l.startswith("#"):
                self.assertRegex(l, r"^[A-Za-z0-9-]+\.[A-Za-z0-9._-]+$")
        json.loads((DATA / "dev-defaults/vscodium/settings.json").read_text())


class Shell(unittest.TestCase):
    def test_profile_hook_syntax_and_noninteractive(self):
        f = DATA / "profile.d/sunshine-dev.sh"
        self.assertEqual(subprocess.run(["bash", "-n", str(f)]).returncode, 0)
        r = subprocess.run(["bash", "-c", f". {f}; echo done"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "done")


if __name__ == "__main__":
    unittest.main()
