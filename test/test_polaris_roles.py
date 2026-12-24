#!/usr/bin/env python3
"""Polaris role bundles (research/580): web, network, forensics and osint are Moons of Polaris, so the Starmap, `sunshine-flavor` and the
estimate treat them like Betelgeuse's. Static: reads the flavor JSON and the edition package only."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLAVOR = json.loads((ROOT / "pkgs/sunshine-starmap/flavors/polaris.json").read_text())
EDITION = ROOT / "pkgs/sunshine-edition-polaris"
ROLES = ["web", "network", "forensics", "osint"]


class PolarisRoles(unittest.TestCase):
    def test_the_four_roles_are_moons_of_polaris(self):
        self.assertEqual([m["id"] for m in FLAVOR["moons"]], ROLES)

    def test_every_role_has_a_description_and_unique_plain_package_names(self):
        for m in FLAVOR["moons"]:
            self.assertTrue(m["name"] and m["description"], m["id"])
            self.assertEqual(len(m["packages"]), len(set(m["packages"])), m["id"])
            for pkg in m["packages"]:
                self.assertRegex(pkg, r"^[a-z0-9][a-z0-9@._+-]*$", pkg)

    def test_roles_need_nothing_outside_the_official_repositories(self):
        # BlackArch and the AUR are not on a fresh install: a role must not fail the whole transaction for one missing name
        for m in FLAVOR["moons"]:
            for pkg in m["packages"]:
                self.assertFalse(re.search(r"(-git|-bin)$", pkg), f"{m['id']}: {pkg} is an AUR-style name")

    def test_the_role_sets_differ(self):
        sets = [set(m["packages"]) for m in FLAVOR["moons"]]
        for i, a in enumerate(sets):
            for b in sets[i + 1:]:
                self.assertLess(len(a & b) / min(len(a), len(b)), 0.5)

    def test_polaris_is_hardened_by_its_package(self):
        pkgbuild = (EDITION / "PKGBUILD").read_text()
        self.assertRegex(pkgbuild, r"(?m)^depends=\(.*'sunshine-crypto-profile'")
        self.assertEqual(FLAVOR["packages"], ["apparmor", "audit"])      # upstream packages are not metapackage dependencies
        self.assertIn("install=polaris.install", pkgbuild)
        self.assertIn("harden on", (EDITION / "polaris.install").read_text())


if __name__ == "__main__":
    unittest.main()
