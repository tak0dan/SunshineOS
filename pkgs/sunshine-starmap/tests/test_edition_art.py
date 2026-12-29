import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = f"{HERE}/../bin/sunshine-flavor"
FLAVORS = f"{HERE}/../flavors"
PNG_LINK_SUNS = ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus", "eirwen", "eliz", "ferruginea", "sangvinius")


class EditionArt(unittest.TestCase):
    def test_every_sun_links_its_png_edition_logo(self):
        for sun in PNG_LINK_SUNS:
            folder = f"{FLAVORS}/{sun}/root/etc/sunshine"
            self.assertEqual(os.readlink(f"{folder}/edition-logo.png"), f"/usr/share/sunshine/editions/{sun}/logo.png")
        for sun in os.listdir(FLAVORS):
            if not os.path.isdir(f"{FLAVORS}/{sun}"):
                continue
            root = f"{FLAVORS}/{sun}/root/etc/sunshine"
            self.assertFalse(os.path.lexists(f"{root}/edition-logo.txt"), sun)

    def test_every_art_sun_declares_an_art_package(self):
        for sun in ("sirius", "betelgeuse", "capella", "polaris", "canopus", "eliz", "ferruginea", "sangvinius"):
            with open(f"{FLAVORS}/{sun}.json") as f:
                self.assertIn(f"sunshine-art-{sun}", json.load(f)["sunshine"])


class LinkSafety(unittest.TestCase):
    def test_unsafe_edition_png_links_are_not_copied(self):
        w = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, w, True)
        shutil.copytree(FLAVORS, f"{w}/flavors", symlinks=True)
        folder = f"{w}/flavors/sirius/root/etc/sunshine"
        for name, target in (("edition-logo.png", "/usr/share/sunshine/editions/../../../../etc/passwd"),
                             ("unsafe", "/etc/shadow"), ("rel", "../../x")):
            path = f"{folder}/{name}"
            if os.path.lexists(path): os.remove(path)
            os.symlink(target, path)
        os.symlink("/usr/share/sunshine/editions/sirius/logo.png", f"{folder}/safe.png")
        root = f"{w}/target"; os.makedirs(root)
        run = subprocess.run([sys.executable, TOOL, "apply", "sirius", "--root", root, "--offline"], capture_output=True, text=True,
                             env=dict(os.environ, SUNSHINE_FLAVORS=f"{w}/flavors"))
        self.assertEqual(run.returncode, 0, run.stderr)
        for name in ("edition-logo.png", "unsafe", "rel"):
            self.assertFalse(os.path.lexists(f"{root}/etc/sunshine/{name}"), name)
        self.assertEqual(os.readlink(f"{root}/etc/sunshine/safe.png"), "/usr/share/sunshine/editions/sirius/logo.png")

    def test_good_flavor_png_link_is_copied_as_a_link(self):
        w = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, w, True)
        root = f"{w}/target"; os.makedirs(root)
        run = subprocess.run([sys.executable, TOOL, "apply", "capella", "--root", root, "--offline"], capture_output=True, text=True,
                             env=dict(os.environ, SUNSHINE_FLAVORS=FLAVORS))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(os.readlink(f"{root}/etc/sunshine/edition-logo.png"), "/usr/share/sunshine/editions/capella/logo.png")


if __name__ == "__main__":
    unittest.main()
