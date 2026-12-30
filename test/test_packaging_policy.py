#!/usr/bin/env python3
"""Packaging policy (owner, 2026-12-10): real upstream names with a lower pkgver, and metapackages never mix Sunshine and upstream.

Task 13. Known deviations are listed here on purpose: a new one must be decided, not slip in.
"""
import pathlib, re, unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
PKGS = SRC / "pkgs"
# pkgs/ entries that are copies of other people's AUR recipes: the ISO builds the upstream recipes instead (tools/end4-recipes.sh)
THIRD_PARTY = {"illogical-impulse-bibata-modern-classic-bin", "illogical-impulse-microtex-git", "illogical-impulse-quickshell-git", "librepods"}
# Sunshine-named packages that take over an upstream name. The policy wants the real name; see research/430-owner-decisions.md.
# sunshine-base ships the kernel-modules-hook function itself (provides + conflicts), so only one of them can be installed
TAKES_OVER_UPSTREAM = {"portage-unprefixed": "portage", "gentoo-sandbox": "sandbox", "sunshine-base": "kernel-modules-hook", "sunshine-repack": "apt"}
# Sunshine-only replacements of older Sunshine names are fine (not upstream)
SUNSHINE_PREDECESSORS = {"sunshine-evolution": "sunshine-migration-engine"}
# a script package may need its interpreter; that is not a mix of desktop or application packages
INTERPRETERS = {"bash", "python"}
METAPACKAGES = ("sunshine-edition-", "sunshine-moon-")


def field(text, name):
    m = re.search(r"^%s=\(([^)]*)\)" % name, text, re.M | re.S)
    return re.findall(r"""['"]([^'"]+)['"]""", m.group(1)) if m else []


def pkgbuilds():
    return {p.parent.name: p.read_text() for p in sorted(PKGS.glob("*/PKGBUILD"))}


def bare(dep):
    return re.split(r"[<>=:]", dep)[0]


class Policy(unittest.TestCase):
    def test_sunshine_metapackages_depend_only_on_sunshine_packages(self):
        everything = pkgbuilds()
        for name, text in everything.items():
            if not name.startswith(METAPACKAGES):
                continue
            for dep in map(bare, field(text, "depends")):
                if dep in INTERPRETERS:
                    continue
                self.assertIn(dep, everything, f"{name} depends on {dep}: a Sunshine metapackage must hold only Sunshine packages")
                self.assertTrue(dep.startswith("sunshine-"), f"{name} -> {dep}")

    def test_desktop_choices_use_upstream_names_only(self):
        text = (SRC / "profile/airootfs/usr/share/sunshine/netinstall.yaml").read_text()
        desktops = text.split('- name: "Desktops"', 1)[1]
        end = re.search(r"^- name: ", desktops, re.M)
        block = desktops[: end.start()] if end else desktops
        names = re.findall(r"^\s+- ([\w.+@-]+)\s*$", block, re.M)
        self.assertGreater(len(names), 20)
        self.assertEqual([n for n in names if n.startswith(("sunshine-", "illogical-impulse"))], [],
                         "installing several desktops breaks when one uses Sunshine names for upstream packages")

    def test_only_listed_packages_take_over_an_upstream_name(self):
        found = {}
        for name, text in pkgbuilds().items():
            if name in THIRD_PARTY:
                continue
            for kind in ("conflicts", "replaces"):
                for other in map(bare, field(text, kind)):
                    if other != SUNSHINE_PREDECESSORS.get(name) and other not in ("suscheck", "uni-pkg"):
                        found.setdefault(name, other)
        self.assertEqual(found, TAKES_OVER_UPSTREAM)

    def test_third_party_copies_are_not_what_the_iso_builds(self):
        script = (SRC / "tools/end4-recipes.sh").read_text()
        self.assertIn("end-4", script)
        for name in THIRD_PARTY & {p for p in pkgbuilds() if p.startswith("illogical-impulse")}:
            self.assertIn("illogical-impulse", script, name)

    def test_copied_aur_packages_would_be_replaced_by_the_aur(self):
        # a Sunshine copy of someone else's AUR package uses pkgrel 0.x so the AUR's pkgrel 1 wins (tools/check-sources.sh header)
        text = pkgbuilds()["librepods"]
        self.assertRegex(text, r"(?m)^pkgrel=0\.\d+$", "librepods")

    def test_sunshine_packages_have_a_real_version(self):
        for name, text in pkgbuilds().items():
            self.assertRegex(text, r"(?m)^pkgver=\S+", name)
            self.assertRegex(text, r"(?m)^pkgrel=[0-9.]+", name)


if __name__ == "__main__":
    unittest.main()
