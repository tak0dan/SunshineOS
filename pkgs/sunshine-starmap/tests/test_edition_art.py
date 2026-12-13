import os, shutil, subprocess, sys, tempfile, unittest
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = f"{HERE}/../bin/sunshine-flavor"
REPO = os.path.normpath(f"{HERE}/../../..")
FLAVORS = f"{HERE}/../flavors"
SUNS = ["sirius", "betelgeuse", "capella", "polaris", "canopus"]
ART = f"{REPO}/branding/editions"


class EditionArt(unittest.TestCase):
    def test_every_sun_but_sol_links_its_logo_into_etc_sunshine(self):
        for s in SUNS:
            for name, target in (("edition-logo.txt", "fastfetch.txt"), ("edition-logo.png", "logo.png")):
                p = f"{FLAVORS}/{s}/root/etc/sunshine/{name}"
                self.assertTrue(os.path.islink(p), p)
                self.assertEqual(os.readlink(p), f"/usr/share/sunshine/editions/{s}/{target}")
        self.assertFalse(os.path.exists(f"{FLAVORS}/sol/root/etc/sunshine/edition-logo.txt"))

    def test_every_sun_lists_its_art_package_and_it_exists(self):
        import json
        for s in SUNS:
            with open(f"{FLAVORS}/{s}.json") as f: self.assertIn(f"sunshine-art-{s}", json.load(f)["sunshine"])
            self.assertTrue(os.path.isfile(f"{REPO}/pkgs/sunshine-art-{s}/PKGBUILD"))

    def test_default_logo_is_the_overlay_copy_of_sunshine_os(self):
        with open(f"{REPO}/overlay/system/etc/sunshine/edition-logo.txt", "rb") as a, open(f"{REPO}/profile/airootfs/usr/share/sunshine/fastfetch/sunshine_os.txt", "rb") as b:
            self.assertEqual(a.read(), b.read())
        with open(f"{REPO}/profile/airootfs/etc/xdg/fastfetch/config.jsonc") as f:
            config = f.read()
        self.assertIn('"source": "~/.config/fastfetch/logo/current"', config)
        self.assertEqual(os.readlink(f"{REPO}/overlay/skel/.config/fastfetch/logo/current"), "/etc/sunshine/edition-logo.txt")
        for path in ("etc/profile.d/sunshine-fastfetch-logo.sh", "etc/fish/conf.d/sunshine-fastfetch-logo.fish"):
            with open(f"{REPO}/profile/airootfs/{path}") as f:
                script = f.read()
            self.assertIn("/usr/share/sunshine/logos/fastfetch/sol.txt", script)
            self.assertIn("/etc/sunshine/edition-logo.png", script)

    def test_art_files_have_the_right_sizes(self):
        for s in SUNS:
            d = f"{ART}/{s}"; total = 0
            for name, size in (("logo.png", (512, 512)), ("logo-256.png", (256, 256)), ("logo-mono.png", (512, 512))):
                im = Image.open(f"{d}/{name}"); self.assertEqual((im.size, im.mode), (size, "RGBA"), f"{s}/{name}")
            for n in range(1, 6):
                for size in ((3840, 2160), (1920, 1080)):
                    p = f"{d}/wallpaper-{n}-{size[0]}x{size[1]}.jpg"
                    self.assertEqual(Image.open(p).size, size, p)
            for f in os.listdir(d): total += os.path.getsize(f"{d}/{f}")
            self.assertLess(total, 12 * 1024 * 1024, f"{s} art is {total} bytes")
            with open(f"{d}/fastfetch.txt", encoding="utf-8") as f: lines = f.read().split("\n")
            self.assertTrue(12 <= len(lines) - 1 <= 20)


class LinkSafety(unittest.TestCase):
    def test_unsafe_symlinks_are_not_copied(self):
        w = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, w, True)
        shutil.copytree(FLAVORS, f"{w}/flavors", symlinks=True)
        d = f"{w}/flavors/sirius/root/etc/sunshine"
        for n, t in (("edition-logo.txt", "/etc/shadow"), ("edition-logo.png", "/usr/share/sunshine/editions/../../../../etc/passwd"), ("rel", "../../x"), ("ok.txt", "/usr/share/sunshine/editions/sirius/fastfetch.txt")):
            if os.path.lexists(f"{d}/{n}"): os.remove(f"{d}/{n}")
            os.symlink(t, f"{d}/{n}")
        root = f"{w}/target"; os.makedirs(root)
        r = subprocess.run([sys.executable, TOOL, "apply", "sirius", "--root", root, "--offline"], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVORS=f"{w}/flavors"))
        self.assertEqual(r.returncode, 0, r.stderr)
        for n in ("edition-logo.txt", "edition-logo.png", "rel"): self.assertFalse(os.path.lexists(f"{root}/etc/sunshine/{n}"), n)
        self.assertEqual(os.readlink(f"{root}/etc/sunshine/ok.txt"), "/usr/share/sunshine/editions/sirius/fastfetch.txt")
        self.assertTrue(os.path.islink(f"{root}/etc/systemd/system/multi-user.target.wants/sunshine-declare.path"))  # ordinary links still copied
        self.assertIn("not allowed", r.stderr)

    def test_good_flavor_links_are_copied_as_links(self):
        w = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, w, True)
        root = f"{w}/target"; os.makedirs(root)
        r = subprocess.run([sys.executable, TOOL, "apply", "capella", "--root", root, "--offline"], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVORS=FLAVORS))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.readlink(f"{root}/etc/sunshine/edition-logo.txt"), "/usr/share/sunshine/editions/capella/fastfetch.txt")


if __name__ == "__main__":
    unittest.main()
