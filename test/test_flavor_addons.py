"""The add-on descriptions of the flavors (used by sunshine-migration) name members of the sun's own lists and lose nothing:
the one add-on marked "rest" takes whatever the others do not name, so a sun is the union of its add-ons by construction."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAVORS = ROOT / "pkgs/sunshine-starmap/flavors"
SPEC = importlib.util.spec_from_loader("sunshine_flavor", importlib.machinery.SourceFileLoader("sunshine_flavor", str(ROOT / "pkgs/sunshine-starmap/bin/sunshine-flavor")))
flavor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flavor)


def suns():
    return {p.stem: json.loads(p.read_text()) for p in sorted(FLAVORS.glob("*.json"))}


class Addons(unittest.TestCase):
    def test_every_arch_sun_with_content_has_addons_and_one_rest(self):
        for sid, s in suns().items():
            if s.get("base", s.get("package_backend", "arch")) != "arch" or not s.get("available"):
                continue
            has_content = [p for k in ("packages", "sunshine") for p in s.get(k, []) if not p.startswith("sunshine-art-")] or s.get("apps") or [f for f in (FLAVORS / sid / "root").rglob("*") if (f.is_file() or f.is_symlink()) and not f.name.startswith("edition")]
            ad = s.get("addons", [])
            if not has_content:
                continue
            self.assertTrue(ad, sid)
            self.assertEqual(sum(1 for a in ad if a.get("rest")), 1, sid)
            self.assertEqual(len({a["id"] for a in ad}), len(ad), sid)

    def test_addons_only_name_members_of_the_suns_lists(self):
        for sid, s in suns().items():
            for a in s.get("addons", []):
                for k in ("packages", "sunshine", "apps"):
                    for name in a.get(k, []):
                        self.assertIn(name, s.get(k, []), f"{sid}/{a['id']}: {name} is not in the {k} list of the sun")
                for u in a.get("services", {}).get("enable", []) + a.get("services", {}).get("disable", []):
                    self.assertRegex(u, r"^[A-Za-z0-9@._-]+\.(service|socket|path|timer)$")
                for cmd in sum((v for v in a.get("commands", {}).values()), []):
                    self.assertTrue(all(isinstance(x, str) for x in cmd))

    def test_conflicts_and_requires_name_real_addons(self):
        ids = {a["id"] for s in suns().values() for a in s.get("addons", [])}
        for sid, s in suns().items():
            for a in s.get("addons", []):
                for r in a.get("requires", []):
                    self.assertIn(r, ids)
                for c, why in a.get("conflicts", {}).items():
                    self.assertIn(c, ids)
                    self.assertTrue(why)

    def test_not_arch_suns_say_so(self):
        s = suns()
        self.assertEqual((s["midra"]["base"], s["temple"]["base"], s["eirwen"]["base"]), ("gentoo", "templeos", "nixos"))

    def test_flavor_still_validates_with_addons(self):
        with mock_dir(flavor):
            self.assertEqual(set(flavor.flavors()), {p.stem for p in FLAVORS.glob("*.json")})

    def test_overlay_copies_only_the_listed_files(self):
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ, SUNSHINE_FLAVORS=str(FLAVORS))
            r = subprocess.run([str(ROOT / "pkgs/sunshine-starmap/bin/sunshine-flavor"), "overlay", "sirius", "--root", t, "--only", "etc/nix/nix.conf"],
                               env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(sorted(str(p.relative_to(t)) for p in Path(t).rglob("*") if p.is_file() or p.is_symlink()), ["etc/nix/nix.conf"])
            bad = subprocess.run([str(ROOT / "pkgs/sunshine-starmap/bin/sunshine-flavor"), "overlay", "sirius", "--root", t, "--only", "../x"],
                                 env=env, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)


class mock_dir:
    def __init__(self, mod):
        self.mod = mod

    def __enter__(self):
        self.old = self.mod.DIR
        self.mod.DIR = str(FLAVORS)

    def __exit__(self, *a):
        self.mod.DIR = self.old


if __name__ == "__main__":
    unittest.main()
