"""Differential tests of the Ferruginea Rust tools against the shell originals (exit code, stdout, stderr, commands run).
The scenarios are the ones of test_blood_tools.py (same fixtures, same random seeds) with the Blood twin swapped for the Rust build through
portdiff; the Blood-specific tests (ensure not ported, missing table message) are replaced below. Skipped without cargo or a prebuilt binary."""
import importlib.util
import shutil
import unittest
from pathlib import Path

import pytest

import portdiff
from stubs import put

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("blood_scenarios", HERE / "test_blood_tools.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

pytestmark = pytest.mark.skipif(not (portdiff.rust_binary("sunshine-clock") or shutil.which("cargo")), reason="no cargo and no prebuilt Rust tools")


def rust_twin(tool, setup, args=(), env=None):
    return portdiff.pair(tool, setup, args, env, port="rust")


S.twin = rust_twin   # the scenario classes look `twin` up in their module at call time


class Same(S.Twin):
    def same(self, tool, setup, args=(), env=None):
        a, b = rust_twin(tool, setup, args, env)
        self.assertEqual(a, b, f"{tool} {args}: shell {a!r} != rust {b!r}")
        return a


def derive(base, drop=()):
    return type(base.__name__, (Same, base), {n: None for n in drop})


class Clock(derive(S.Clock, ("test_ensure_is_not_ported",))):
    __test__ = True

    def test_ensure(self):
        # ensure is ported: with a stub timedatectl that is already synchronised, or one that becomes synchronised after set-ntp
        for wait in ("1", "2"):
            for kw in (dict(synced="yes", now=S.Y2000), dict(synced="no", now=S.BUILT + 3600), dict(synced="no", now=S.Y2000)):
                with self.subTest(kw=kw, wait=wait):
                    self.same("sunshine-clock", self.fixture(**kw), ("ensure", "--wait", wait))

    def test_ensure_turns_sync_on(self):
        def setup(d):
            self.fixture(now=S.Y2000)(d)
            from stubs import stub
            stub(d, "timedatectl", f'echo "$@" >> {d}/calls\n[ "$1" = set-ntp ] && touch {d}/on\n[ "$1" = show ] && {{ [ -e {d}/on ] && echo yes || echo no; }}; exit 0')
        self.same("sunshine-clock", setup, ("ensure", "--wait", "3"))


class Conflicts(derive(S.Conflicts, ("test_missing_table_is_all_unknown",))):
    def test_missing_table_is_all_unknown(self):
        # the shell original also prints bash's "No such file" for the table on stderr; the Rust build stays silent
        a, b = rust_twin("sunshine-conflicts", self.fixture(out=S.CONFLICT.format(a="new-pkg", b="old-pkg"), no_table=True))
        self.assertEqual((a[0], a[1], a[3]), (b[0], b[1], b[3]))
        self.assertEqual(b[2], "")


class Space(derive(S.Space)):
    pass




class Prompt(Same):
    """sunshine-prompt: same exit code, stdout, stderr (success paths) and the same resulting files (content and mode)."""

    def snapshot(self, args, files, env=None):
        import tempfile
        from stubs import BIN, run
        out = []
        for exe in (BIN / "sunshine-prompt", portdiff.rust_binary("sunshine-prompt")):
            with tempfile.TemporaryDirectory() as d:
                for rel, text in files.items():
                    put(f"{d}/{rel}", text)
                (Path(d) / "home").mkdir(exist_ok=True)
                r = run(d, [exe, *args], env={"HOME": f"{d}/home", **{k: v.replace("@D", d) for k, v in (env or {}).items()}})
                tree = {str(p.relative_to(d)): (p.read_text(), p.stat().st_mode & 0o777) for p in sorted(Path(d).rglob("*"))
                        if p.is_file() and not str(p.relative_to(d)).startswith("bin/")}
                out.append((r.returncode, r.stdout, r.stderr, tree))
        return out

    def same_prompt(self, args, files, env=None, stderr=True):
        a, b = self.snapshot(args, files, env)
        if not stderr:
            a, b = a[:2] + a[3:], b[:2] + b[3:]
        self.assertEqual(a, b, f"{args}: shell {a!r} != rust {b!r}")
        return a

    def test_styles_and_fallbacks(self):
        mine = {"home/.config/sunshine/prompts/tokyo.toml": "mine\n"}
        skel = {"etc/skel/.config/sunshine/prompts/pastel.toml": "skel\n"}
        xdg = {"cfg/sunshine/prompts/tokyo.toml": "xdg\n"}
        for args, files, env in [(("tokyo",), mine, None), (("pastel",), skel, None), (("tokyo",), {**mine, **skel}, None),
                                 (("pastel",), {**mine, **skel}, None), (("tokyo", "extra"), mine, None),
                                 (("tokyo",), xdg, {"XDG_CONFIG_HOME": "@D/cfg"}), (("tokyo",), xdg, {"XDG_CONFIG_HOME": ""}),
                                 (("tokyo",), {**mine, "home/.config/starship.toml": "old\n"}, None)]:
            with self.subTest(args=args, files=list(files), env=env):
                self.same_prompt(args, files, env)

    def test_failures_and_usage(self):
        for args in ((), ("bogus",), ("Tokyo",), ("",), ("tokyo ",), ("-h",)):
            with self.subTest(args=args):
                self.same_prompt(args, {})
        self.assertEqual(self.same_prompt(("tokyo",), {})[0], 1)   # style missing everywhere
        # an unwritable target: the exit code is the same (the tools' own error text differs)
        self.same_prompt(("tokyo",), {"etc/skel/.config/sunshine/prompts/tokyo.toml": "x\n", "cfg": "a file, not a directory\n"},
                         {"XDG_CONFIG_HOME": "@D/cfg"}, stderr=False)


class GpuOrder(Same):
    """sunshine-gpu-order: same stdout and exit code for fake sysfs trees (card numbers, vendors, connectors, nothing at all)."""

    def machine(self, cards, dri="/dev/dri/by-path", extra=None):
        def setup(d):
            for i, (slot, vendor) in enumerate(cards):
                dev = d / f"sys/devices/pci0000:00/{slot}"
                dev.mkdir(parents=True)
                (dev / "vendor").write_text(vendor)
                (d / f"sys/class/drm/card{i}").mkdir(parents=True)
                (d / f"sys/class/drm/card{i}/device").symlink_to(dev)
                (d / f"sys/class/drm/card{i}-eDP-1").mkdir()
            (d / "sys/class/drm").mkdir(parents=True, exist_ok=True)
            return {"SUNSHINE_SYS": f"{d}/sys", "SUNSHINE_DRI": dri, **(extra or {})}
        return self.same("sunshine-gpu-order", setup)

    def test_machines(self):
        nv, intel, amd = "0x10de\n", "0x8086\n", "0x1002\n"
        for cards in ([("0000:01:00.0", nv), ("0000:00:02.0", intel)], [("0000:05:00.0", amd), ("0000:01:00.0", nv)],
                      [("0000:01:00.0", nv)], [("0000:00:02.0", intel), ("0000:03:00.0", amd)], [], [("0000:01:00.0", "0x10de\n\n"), ("0000:00:02.0", intel)],
                      [("0000:01:00.0", nv), ("0000:02:00.0", nv), ("0000:00:02.0", intel), ("0000:03:00.0", amd)]):
            with self.subTest(cards=cards):
                self.machine(cards)

    def test_empty_dri_override_means_the_default(self):
        out = self.machine([("0000:00:02.0", "0x8086\n"), ("0000:01:00.0", "0x10de\n")], dri="")[1]
        self.assertTrue(out.startswith("/dev/dri/by-path/pci-0000:00:02.0-card:"), out)
