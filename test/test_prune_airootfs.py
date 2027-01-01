"""One owner per file in the live image: tools/prune-airootfs.sh removes from the build copy of profile/airootfs every file that a package of
the image ships (archiso lays airootfs down before pacstrap, which then fails with 'exists in filesystem'), and keeps everything else.
tools/profile-package-files.sh names those packages from the profile list. The real check, a build, needs docker and is not run here."""
import io
import os
import pathlib
import subprocess
import tarfile
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
PRUNE = REPO / "tools/prune-airootfs.sh"
LISTER = REPO / "tools/profile-package-files.sh"


def package(path, files, links=()):
    with tarfile.open(path, "w") as t:
        for name, data in {".PKGINFO": b"pkgname = x\n", **files}.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
        for name, target in links:
            info = tarfile.TarInfo(name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            t.addfile(info)


class Prune(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = pathlib.Path(self.tmp.name)
        self.root = self.t / "airootfs"
        for rel, data in {"usr/local/bin/sunshine-update-run": "a", "usr/share/sunshine/catalogue.toml": "c", "etc/skel/.bashrc": "b",
                          "etc/only-in-the-profile.conf": "p", "usr/share/sunshine/apps.json": "j"}.items():
            f = self.root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(data)
        os.symlink("/usr/bin/true", self.root / "usr/local/bin/link-owned")
        self.base = self.t / "sunshine-base.pkg.tar"
        package(self.base, {"usr/local/bin/sunshine-update-run": b"x", "usr/share/sunshine/catalogue.toml": b"x", "etc/skel/.bashrc": b"x",
                            "usr/share/sunshine/not-in-the-profile": b"x"}, links=[("usr/local/bin/link-owned", "/usr/bin/false")])

    def run_tool(self, *args):
        return subprocess.run(["bash", str(PRUNE), *map(str, args)], capture_output=True, text=True)

    def test_files_and_links_a_package_ships_are_removed_and_the_rest_stays(self):
        r = self.run_tool(self.root, self.base)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 file(s)", r.stdout)
        for gone in ("usr/local/bin/sunshine-update-run", "usr/share/sunshine/catalogue.toml", "etc/skel/.bashrc", "usr/local/bin/link-owned"):
            self.assertFalse((self.root / gone).exists() or (self.root / gone).is_symlink(), gone)
        self.assertTrue((self.root / "etc/only-in-the-profile.conf").is_file())
        self.assertTrue((self.root / "usr/share/sunshine/apps.json").is_file())
        self.assertTrue((self.root / "usr/share/sunshine").is_dir())        # directories stay

    def test_catalogue_toml_goes_when_base_ships_it_and_stays_when_nothing_does(self):
        other = self.t / "other.pkg.tar"
        package(other, {"usr/bin/other": b"x"})
        self.assertEqual(self.run_tool(self.root, other).returncode, 0)
        self.assertTrue((self.root / "usr/share/sunshine/catalogue.toml").is_file())
        self.assertEqual(self.run_tool(self.root, self.base).returncode, 0)
        self.assertFalse((self.root / "usr/share/sunshine/catalogue.toml").exists())

    def test_check_mode_fails_while_an_owned_file_is_left_and_passes_after_pruning(self):
        r = self.run_tool("--check", self.root, self.base)
        self.assertEqual(r.returncode, 1)
        self.assertIn("etc/skel/.bashrc (sunshine-base.pkg.tar)", r.stdout)
        self.assertTrue((self.root / "etc/skel/.bashrc").exists())           # --check removes nothing
        self.assertEqual(self.run_tool(self.root, self.base).returncode, 0)
        self.assertEqual(self.run_tool("--check", self.root, self.base).returncode, 0)

    def test_a_missing_package_is_an_error_not_a_silent_success(self):
        self.assertEqual(self.run_tool(self.root, self.t / "nope.pkg.tar").returncode, 2)

    def test_the_checkout_airootfs_is_never_the_target(self):
        text = (REPO / "build.sh").read_text()
        self.assertIn("prune-airootfs.sh /profile/airootfs", text)          # the container's copy, not ./profile
        self.assertNotIn("prune-airootfs.sh profile/", text)


class Lister(unittest.TestCase):
    def test_only_project_repository_packages_are_listed_once(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "packages.x86_64").write_text("# a comment\nbase\n\nsunshine-base\nsunshine-edition-eliz\n")
            (d / "pacman.conf").write_text("")
            bin_ = d / "bin"
            bin_.mkdir()
            (bin_ / "pacman").write_text("#!/bin/bash\ncat <<'X'\ncore file:///core/base.pkg.tar.zst\nsunshine file:///repo/sunshine-base-1.pkg.tar.zst\n"
                                         "sunshine file:///repo/sunshine-edition-eliz-1.pkg.tar.zst\nsunshine file:///repo/sunshine-base-1.pkg.tar.zst\n"
                                         "extra https://mirror/x.pkg.tar.zst\nX\n")
            (bin_ / "pacman").chmod(0o755)
            r = subprocess.run(["bash", str(LISTER), str(d)], capture_output=True, text=True, env={"PATH": f"{bin_}:/usr/bin:/bin"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split(), ["/repo/sunshine-base-1.pkg.tar.zst", "/repo/sunshine-edition-eliz-1.pkg.tar.zst"])


class Wiring(unittest.TestCase):
    def test_build_prunes_after_prefetch_and_before_mkarchiso_and_refuses_on_failure(self):
        text = (REPO / "build.sh").read_text()
        i_fetch, i_prune, i_check, i_make = (text.index(x) for x in ("bash /tools/prefetch.sh", "prune-airootfs.sh /profile/airootfs $own",
                                                                     "prune-airootfs.sh --check", "mkarchiso -v -w /work"))
        self.assertLess(i_fetch, i_prune)
        self.assertLess(i_prune, i_check)
        self.assertLess(i_check, i_make)
        self.assertIn("refusing to build an ISO that fails in pacstrap", text)
        self.assertIn("could not list the Sunshine packages", text)        # an empty list must not pass as "nothing to prune"

    def test_catalogue_toml_is_still_written_for_the_package_that_ships_it(self):
        # base is staged from profile/airootfs (tools/stage-base.sh), so the file must exist there; the ISO copy is pruned, not the checkout
        text = (REPO / "build.sh").read_text()
        self.assertIn("profile/airootfs/usr/share/sunshine/catalogue.toml", text)
        self.assertIn("/usr/share/sunshine/", (REPO / "tools/stage-base.sh").read_text())


if __name__ == "__main__":
    unittest.main()
