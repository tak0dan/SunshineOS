"""Edition packages (pkgs/sunshine-edition-*): package() is run into a scratch directory and the files it installs are checked:
none may sit in /etc/skel (the skeleton of every new user on every Sun), and none may be a file the profile (overlay/system, overlay/skel,
profile/airootfs) lays first: archiso puts the profile airootfs down before pacstrap, so a package owning the same file fails with
'exists in filesystem'."""
import pathlib
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
EDITIONS = sorted((REPO / "pkgs").glob("sunshine-edition-*/PKGBUILD"))
PROFILE = [REPO / "overlay/system", REPO / "profile/airootfs"]


def package_files(pkgbuild):
    with tempfile.TemporaryDirectory() as t:
        script = f'set -e; startdir="$PWD"; srcdir="{t}/src"; pkgdir="{t}/pkg"; mkdir -p "$srcdir" "$pkgdir"; . ./PKGBUILD; package'
        r = subprocess.run(["bash", "-c", script], cwd=pkgbuild.parent, capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(f"{pkgbuild.parent.name}: package() failed: {r.stderr[-300:]}")
        pkg = pathlib.Path(t, "pkg")
        return sorted("/" + str(p.relative_to(pkg)) for p in pkg.rglob("*") if p.is_file() or p.is_symlink())


class EditionPackaging(unittest.TestCase):
    def test_there_are_editions(self):
        self.assertGreaterEqual(len(EDITIONS), 7)

    def test_no_edition_owns_a_path_in_etc_skel(self):
        for pb in EDITIONS:
            with self.subTest(pb.parent.name):
                self.assertEqual([f for f in package_files(pb) if f.startswith("/etc/skel")], [])

    def test_no_edition_owns_a_file_the_profile_lays_first(self):
        for pb in EDITIONS:
            with self.subTest(pb.parent.name):
                clash = [f for f in package_files(pb) if any((base / f.lstrip("/")).exists() and not (base / f.lstrip("/")).is_dir() for base in PROFILE)
                         or (REPO / "overlay/skel" / f.removeprefix("/etc/skel/")).is_file() and f.startswith("/etc/skel/")]
                self.assertEqual(clash, [], "these files also come from the profile: archiso lays them first and pacstrap fails")

    def test_polaris_keeps_its_desktop_defaults_in_its_own_folder(self):
        files = package_files(REPO / "pkgs/sunshine-edition-polaris/PKGBUILD")
        self.assertIn("/usr/share/sunshine/polaris/skel/.config/gtk-3.0/settings.ini", files)
        self.assertIn("/usr/share/sunshine/polaris/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml", files)
        hook = (REPO / "pkgs/sunshine-edition-polaris/polaris.install").read_text()
        self.assertIn("sunshine-polaris desktop", hook)


if __name__ == "__main__":
    unittest.main()
