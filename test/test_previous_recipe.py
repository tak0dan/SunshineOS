"""Prepacked third-party copies are built from the recipe of the previous upstream version."""
import pathlib, subprocess, tempfile, unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "tools/previous-recipe.sh"


class PreviousRecipe(unittest.TestCase):
    def repo(self, *recipes):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        git = ["git", "-C", d.name, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(git + ["init", "-q"], check=True)
        for text in recipes:
            pathlib.Path(d.name, "PKGBUILD").write_text(text)
            subprocess.run(git + ["add", "PKGBUILD"], check=True)
            subprocess.run(git + ["commit", "-qm", "r"], check=True)
        return d.name

    def run_in(self, d):
        rc = subprocess.run(["bash", str(SCRIPT)], cwd=d, capture_output=True).returncode
        return rc, pathlib.Path(d, "PKGBUILD").read_text()

    def test_previous_upstream_version_is_checked_out(self):
        d = self.repo("pkgver=1\npkgrel=1\n", "pkgver=2\npkgrel=1\n", "pkgver=2\npkgrel=2\n")
        self.assertEqual(self.run_in(d), (0, "pkgver=1\npkgrel=1\n"))

    def test_single_version_and_vcs_recipes_stay(self):
        for recipes in (("pkgver=1\npkgrel=1\n", "pkgver=1\npkgrel=2\n"), ("pkgver=1\n", "pkgver=2\npkgver() { :; }\n")):
            self.assertEqual(self.run_in(self.repo(*recipes)), (1, recipes[-1]))


if __name__ == "__main__":
    unittest.main()
