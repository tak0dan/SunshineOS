"""The ISO is lightened: what it leaves out is installed right after the base system (online) or at the first update (offline/failed)."""
import json
import os
import pathlib
import re
import subprocess
import tempfile
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "profile/airootfs/usr/local/bin/sunshine-deferred-install"
LIST = ROOT / "profile/airootfs/usr/share/sunshine/deferred-packages.txt"


UNPUBLISHED = {"sunshine-edition-polaris"}   # a Sun package that cannot be in the image yet: Polaris ships /etc/skel files that collide with the live skeleton (see profile/packages.x86_64)


def names(path):
    return {l.split("#")[0].strip() for l in path.read_text().splitlines() if l.split("#")[0].strip()}


class Lists(unittest.TestCase):
    def test_three_desktops_stay_complete_in_the_image(self):
        live = names(ROOT / "profile/packages.x86_64")
        cat = {a["id"]: a for a in tomllib.loads((ROOT / "catalogue/apps.toml").read_text())["app"]}
        for ident in ("desktop-plasma", "desktop-xfce", "desktop-hyprland"):
            pk = cat[ident].get("pacman", []) + cat[ident].get("sunshine", [])
            self.assertEqual([p for p in pk if p not in live], [], ident)

    # owner: accessibility is NEEDED on the image (boot entries, sunshine-access); never deferred, never in the payload catalogue
    ACCESSIBILITY = ("orca", "espeak-ng", "espeakup", "brltty", "speech-dispatcher")

    def test_accessibility_is_in_the_image_and_never_deferred(self):
        live = names(ROOT / "profile/packages.x86_64")
        later = names(LIST) | {l.split()[0] for l in (ROOT / "profile/airootfs/usr/share/sunshine/offline-payload.txt").read_text().splitlines() if l.strip()}
        for p in self.ACCESSIBILITY:
            self.assertIn(p, live)
            self.assertNotIn(p, later)

    def test_installer_tools_are_deferred_and_the_suns_own_packages_are_in_the_image(self):
        live = names(ROOT / "profile/packages.x86_64")
        for p in ("os-prober", "ntfs-3g", "pciutils"):
            self.assertIn(p, names(LIST))
            self.assertNotIn(p, live)
        for f in (ROOT / "pkgs/sunshine-starmap/flavors").glob("*.json"):
            for p in json.loads(f.read_text()).get("sunshine", []):
                if p.startswith(("sunshine-edition-", "sunshine-art-")) and p not in UNPUBLISHED:
                    self.assertIn(p, live, p)

    def test_deferred_never_overlaps_the_image(self):
        self.assertEqual(names(LIST) & names(ROOT / "profile/packages.x86_64"), set())
        self.assertGreater(len(names(LIST)), 10)

    def test_online_step_runs_after_the_base_packages_and_before_the_network_goes_down(self):
        seq = (ROOT / "profile/airootfs/etc/calamares/settings.conf").read_text().split("\nsequence:\n", 1)[1]
        order = re.findall(r"^\s+- ([\w@-]+)\s*$", seq, re.M)
        i = order.index("shellprocess@deferred")
        self.assertLess(order.index("packages"), i)
        self.assertLess(order.index("sunshineapps"), i)
        self.assertLess(i, order.index("shellprocess@netdown"))


class Script(unittest.TestCase):
    def run_script(self, online, fail=()):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            bin_ = d / "bin"
            bin_.mkdir()
            (d / "list").write_text("alpha\nbeta\n# c\ngamma\n")
            (bin_ / "pacman").write_text('#!/bin/sh\nif [ "$1" = -Qq ]; then exit 1; fi\necho "pacman $*" >> %s/calls\nfor f in %s; do case " $* " in *" $f "*) exit 1;; esac; done\nexit 0\n' % (d, " ".join(fail) or "none"))
            (bin_ / "curl").write_text("#!/bin/sh\nexit %d\n" % (0 if online else 1))
            for f in bin_.iterdir():
                f.chmod(0o755)
            env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", SUNSHINE_DEFERRED_LIST=str(d / "list"), SUNSHINE_DEFERRED_ROOT=str(d))
            r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)
            wanted = d / "var/lib/sunshine/wanted-packages"
            calls = (d / "calls").read_text() if (d / "calls").exists() else ""
            return r.returncode, calls, wanted.read_text().split() if wanted.exists() else []

    def test_online_installs_everything_and_leaves_nothing(self):
        rc, calls, wanted = self.run_script(True)
        self.assertEqual((rc, wanted), (0, []))
        self.assertIn("pacman -S --needed --noconfirm alpha beta gamma", calls)

    def test_offline_installs_nothing_and_queues_all_for_the_first_update(self):
        rc, calls, wanted = self.run_script(False)
        self.assertEqual((rc, calls, wanted), (0, "", ["alpha", "beta", "gamma"]))

    def test_os_prober_arriving_late_marks_the_boot_menu_for_regeneration(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "bin").mkdir()
            (d / "list").write_text("os-prober\n")
            (d / "bin/pacman").write_text("#!/bin/sh\n[ \"$1\" = -Qq ] && exit 1\nexit 0\n")
            (d / "bin/curl").write_text("#!/bin/sh\nexit 1\n")
            for f in (d / "bin").iterdir():
                f.chmod(0o755)
            env = dict(os.environ, PATH=f"{d}/bin:{os.environ['PATH']}", SUNSHINE_DEFERRED_LIST=str(d / "list"), SUNSHINE_DEFERRED_ROOT=str(d))
            subprocess.run(["bash", str(SCRIPT)], env=env, check=True, capture_output=True)
            self.assertTrue((d / "var/lib/sunshine/regrub-needed").exists())

    def test_a_failed_package_is_retried_alone_and_queued_without_failing_the_install(self):
        rc, calls, wanted = self.run_script(True, fail=["beta"])
        self.assertEqual((rc, wanted), (0, ["beta"]))
        self.assertIn("pacman -S --needed --noconfirm gamma", calls)


if __name__ == "__main__":
    unittest.main()
