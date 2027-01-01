#!/usr/bin/env python3
"""Owner rule (2026-12-23): with internet the installer fetches current packages; without it every Arch-based sun must install from the image,
so optional apps and desktops are listed in offline-payload.txt for the first update while the image carries the base scope
(SunshineOS/Sun tools, minimal XFCE, full KDE and Hyprland, Firefox, Kate, Dolphin, Okular, Tor Browser). What is derived
(tools/offline-required.py: catalogue Desktops, default apps, and each offline sun's packages/apps/desktop_selection) must live in one
of the two lists, never be dropped. Static: reads the package list, the catalogue, the payload map and the flavor files only."""
import importlib.util
import json
import pathlib
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("offline_required", ROOT / "tools/offline-required.py")
req = importlib.util.module_from_spec(spec)
spec.loader.exec_module(req)
# Named by nothing (no sun, desktop or default app): they stay off the image. nix: Sirius and Eirwen need the internet by design.
# Polaris edition: its /etc/skel files collide with the live skeleton during pacstrap, so it is not in the image yet (see profile/packages.x86_64)
EDITION_NOT_ON_IMAGE = {"sunshine-edition-polaris"}
NOT_ON_IMAGE = {"nix", "yt-dlp", "ttf-fantasque-nerd"}
MAX_LISTED = 700        # explicit packages in profile/packages.x86_64 with the offline payload (611 now); raise only with a measured reason


def live():
    return [l.split("#")[0].strip() for l in (ROOT / "profile/packages.x86_64").read_text().splitlines() if l.split("#")[0].strip()]


class IsoSizeBudget(unittest.TestCase):
    def test_everything_an_arch_sun_needs_is_on_the_image_or_deferred_to_first_update(self):
        have = set(live())
        deferred = dict(line.split() for line in req.PAYLOAD.read_text().splitlines() if line.strip())
        missing = {p: sorted(w) for p, w in req.required().items() if p not in have and p not in deferred}
        self.assertEqual(missing, {}, "run tools/offline-required.py --write")

    def test_the_required_set_covers_every_offline_sun_and_all_desktops(self):
        why = {x.split(":")[0] for w in req.required().values() for x in w}
        offline = {s for s, m in json.loads((ROOT / "pkgs/sunshine-starmap/install-methods.json").read_text())["suns"].items() if "offline" in m}
        with_packages = {s for s in offline if json.loads((ROOT / f"pkgs/sunshine-starmap/flavors/{s}.json").read_text()).get("packages")}
        self.assertTrue(with_packages <= why, with_packages - why)
        apps = tomllib.loads((ROOT / "catalogue/apps.toml").read_text())["app"]
        self.assertTrue({a["id"] for a in apps if a["group"] == "Desktops" and a.get("pacman")} <= why)

    def test_the_payload_map_the_installer_prunes_with_matches_the_list(self):
        payload = dict(l.split() for l in req.PAYLOAD.read_text().splitlines())
        extras = req.payload_map()
        self.assertEqual(sorted(payload), sorted(extras))
        self.assertTrue(all(payload[n] == ",".join(sorted(w)) for n, w in extras.items()))

    def test_internet_only_and_unneeded_packages_are_not_on_the_image(self):
        self.assertEqual(sorted(NOT_ON_IMAGE & set(live())), [])
        self.assertTrue(NOT_ON_IMAGE.isdisjoint(req.required()), "a sun or desktop now names it: move it into the image list")

    def test_no_sun_identity_package_is_preinstalled_on_every_target(self):
        # a Sun's own packages are in the image (owner decision, PR #85/#87); only these, exactly as the flavors list them, carry an identity
        own = set(req.ecosystem())
        self.assertEqual(sorted(p for p in live() if p.startswith(("sunshine-edition-", "sunshine-moon-")) and p not in own), [])
        self.assertTrue({p for p in own if p.startswith("sunshine-edition-")} - EDITION_NOT_ON_IMAGE <= set(live()))

    def test_no_package_is_listed_twice(self):
        names = live()
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [])

    def test_the_package_count_stays_in_budget(self):
        self.assertLessEqual(len(live()), MAX_LISTED)

    def test_the_release_size_budget_covers_the_offline_payload(self):
        for name, p in json.loads((ROOT / "tools/release-budget.json").read_text())["profiles"].items():
            self.assertGreaterEqual(p["max_bytes"], p["measured_bytes"] + p["offline_payload_estimate_bytes"], name)

    def test_the_desktops_are_still_offered_by_the_catalogue(self):
        apps = tomllib.loads((ROOT / "catalogue/apps.toml").read_text())["app"]
        self.assertTrue({"desktop-cosmic", "desktop-gnome", "desktop-plasma"} <= {a["id"] for a in apps})


if __name__ == "__main__":
    unittest.main()
