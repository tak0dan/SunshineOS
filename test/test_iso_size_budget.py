#!/usr/bin/env python3
"""The shared ISO was 5.0 GB (research/550). Big optional payloads stay off the live image: COSMIC and GNOME (about 660 MB packed), the
dev toolchain (clang, cmake, rust-analyzer: about 410 MB) and yt-dlp. A chosen desktop is installed from the mirrors; Plasma stays as the
fallback (see test_installer_apps). Static: reads the package list and the catalogue only."""
import pathlib
import re
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEAVY = re.compile(r"^(cosmic-.*|popsicle|xdg-desktop-portal-cosmic|gnome-(shell|session|control-center|console|text-editor|system-monitor)|nautilus|"
                   r"clang|cmake|rust|rust-analyzer|yt-dlp|ttf-fantasque-nerd)$")


def live():
    return [l.split("#")[0].strip() for l in (ROOT / "profile/packages.x86_64").read_text().splitlines() if l.split("#")[0].strip()]


class IsoSizeBudget(unittest.TestCase):
    def test_heavy_optional_payloads_are_not_on_the_live_image(self):
        self.assertEqual([p for p in live() if HEAVY.match(p)], [])

    def test_no_package_is_listed_twice(self):
        names = live()
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [])

    def test_the_dropped_desktops_are_still_offered_by_the_catalogue(self):
        apps = tomllib.loads((ROOT / "catalogue/apps.toml").read_text())["app"]
        ids = {a["id"] for a in apps}
        self.assertTrue({"desktop-cosmic", "desktop-gnome", "desktop-plasma"} <= ids)


if __name__ == "__main__":
    unittest.main()
