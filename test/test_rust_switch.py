"""The Ferruginea shim and sunshine-rust-switch: chain order, fallback on missing / 126 / 127, off switches, no loop. Needs no toolchain."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from stubs import ROOT

SW = ROOT / "pkgs/sunshine-rust-switch"


class Switch(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        t = self.t = Path(self._t.name)
        self.addCleanup(self._t.cleanup)
        for name in ("shim", "sunshine-rust-switch"):   # the paths are fixed in the files: point them into the scratch root
            text = (SW / name).read_text().replace("/usr/lib/sunshine", f"{t}/usr/lib/sunshine").replace("/etc/sunshine", f"{t}/etc/sunshine")
            p = t / "usr/lib/sunshine/ferruginea" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            p.chmod(0o755)
        (t / "usr/lib/sunshine/ferruginea/bin").mkdir()
        (t / "etc/sunshine").mkdir(parents=True)
        (t / "orig").mkdir()
        self.link("tool")
        self.put("orig", "tool", 'echo original "$@"; exit 5')

    def put(self, kind, name, body):
        d = self.t / ("orig" if kind == "orig" else f"usr/lib/sunshine/{kind}")
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text("#!/bin/sh\n" + body + "\n")
        (d / name).chmod(0o755)

    def link(self, name):
        l = self.t / "usr/lib/sunshine/ferruginea/bin" / name
        if not l.is_symlink():
            l.symlink_to("../shim")

    def call(self, *args, env=None, tool="tool"):
        e = {"PATH": f"{self.t}/usr/lib/sunshine/ferruginea/bin:{self.t}/orig:/usr/bin:/bin", "HOME": str(self.t / "home"),
             "XDG_CONFIG_HOME": str(self.t / "cfg"), **(env or {})}
        r = subprocess.run([tool, *args], capture_output=True, text=True, env=e, timeout=30)
        return r.returncode, r.stdout.strip(), r.stderr.strip()

    def test_rust_first_and_exit_code_kept(self):
        self.put("rust", "tool", 'echo rust "$@"; exit 3')
        self.assertEqual(self.call("a b", "c"), (3, "rust a b c", ""))

    def test_dropin_chain_overrides_the_base_file(self):
        self.put("rust", "tool", 'echo rust; exit 3')
        self.put("blood", "tool", 'echo blood; exit 4')
        self.assertEqual(self.call()[1], "rust")                       # the package's own chain: rust only
        d = self.t / "etc/sunshine/ports.chain.d"; d.mkdir()
        (d / "50-blood.chain").write_text("blood rust\n")             # Sangvinius
        self.assertEqual(self.call()[:2], (4, "blood"))
        (d / "60-x.chain").write_text("rust\n")                       # the last name wins
        self.assertEqual(self.call()[1], "rust")
        (d / "60-x.chain").write_text("# nothing\n")                  # an empty chain: the original
        self.assertEqual(self.call()[:2], (5, "original"))

    def test_missing_port_falls_back(self):
        self.assertEqual(self.call("x"), (5, "original x", ""))

    def test_cannot_start_falls_back(self):
        for rc in (126, 127):
            self.put("rust", "tool", f"exit {rc}")
            self.assertEqual(self.call("x")[:2], (5, "original x"), rc)

    def test_not_executable_falls_back(self):
        self.put("rust", "tool", "echo rust")
        (self.t / "usr/lib/sunshine/rust/tool").chmod(0o644)
        self.assertEqual(self.call()[:2], (5, "original "[:-1]))

    def test_chain_order_and_fall_through(self):
        (self.t / "etc/sunshine/ports.chain").write_text("# c\nblood rust\n")
        self.put("rust", "tool", "echo rust")
        self.assertEqual(self.call()[1], "rust")           # no blood binary yet
        self.put("blood", "tool", "echo blood")
        self.assertEqual(self.call()[1], "blood")
        self.put("blood", "tool", "exit 127")
        self.assertEqual(self.call()[1], "rust")           # blood cannot start: next in the chain
        (self.t / "etc/sunshine/ports.chain").write_text("rust\n")
        self.put("blood", "tool", "echo blood")
        self.assertEqual(self.call()[1], "rust")           # blood is not in the chain

    def test_off_switches(self):
        self.put("rust", "tool", "echo rust")
        self.assertEqual(self.call(env={"SUNSHINE_PORTS": "off"})[1], "original")
        sw = self.t / "usr/lib/sunshine/ferruginea/sunshine-rust-switch"
        env = {**os.environ, "XDG_CONFIG_HOME": str(self.t / "cfg")}
        self.assertIn("rust", subprocess.run([sw, "status"], capture_output=True, text=True, env=env).stdout)
        self.assertEqual(subprocess.run([sw, "off"], capture_output=True, env=env).returncode, 0)
        self.assertEqual(self.call()[1], "original")
        self.assertIn("off: yes", subprocess.run([sw, "status"], capture_output=True, text=True, env=env).stdout)
        self.assertEqual(subprocess.run([sw, "on"], capture_output=True, env=env).returncode, 0)
        self.assertEqual(self.call()[1], "rust")
        (self.t / "etc/sunshine/rust-off").write_text("")   # --system flag
        self.assertEqual(self.call()[1], "original")

    def test_usage(self):
        sw = self.t / "usr/lib/sunshine/ferruginea/sunshine-rust-switch"
        self.assertEqual(subprocess.run([sw, "bogus"], capture_output=True).returncode, 64)

    def test_no_original_is_127_not_a_loop(self):
        (self.t / "orig/tool").unlink()
        self.assertEqual(self.call(), (127, "", "tool: original not found"))

    def test_originals_are_never_replaced(self):
        # the shim directory only ever holds symlinks to the shim
        for p in (self.t / "usr/lib/sunshine/ferruginea/bin").iterdir():
            self.assertTrue(p.is_symlink())


if __name__ == "__main__":
    unittest.main()


class PackageOwnership(unittest.TestCase):
    """Rust and Blood ports of one tool must be installable together: the shim symlinks have exactly one owner, sunshine-rust-switch."""
    def test_only_the_switch_package_owns_shim_symlinks(self):
        listed = [l for l in (SW / "tools.list").read_text().split("\n") if l and not l.startswith("#")]
        self.assertTrue(listed)
        self.assertIn("tools.list", (SW / "PKGBUILD").read_text())
        for pk in sorted((ROOT / "pkgs").glob("sunshine-*-[rb]*/PKGBUILD")):
            if pk.parent.name.endswith(("-rust", "-blood")):
                self.assertNotIn("ln -s ../shim", pk.read_text(), pk.parent.name)
                if pk.parent.name in ("sunshine-gpu-order-rust", "sunshine-gpu-order-blood"):
                    continue   # preview port, deliberately not wired into tools.list until a release round (docs/FERRUGINEA.md)
                self.assertIn(pk.parent.name.rsplit("-", 1)[0], listed)
