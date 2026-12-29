"""docs/REPOSITORIES.md derives the repository set of a sun from the flavor's `base` and `tools_repo`: a new base or tools repository must be decided there first."""
import glob, json, os, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BASES = {None: "sunshine-repo", "gentoo": "sunshine-repo-gentoo", "nixos": "sunshine-repo-nix", "templeos": None}
TOOLS = {None, "sunshine-tools-gentoo", "sunshine-tools-nixos"}


class RepoFamily(unittest.TestCase):
    def flavors(self):
        for p in sorted(glob.glob(f"{HERE}/../flavors/*.json")):
            with open(p) as f:
                yield os.path.basename(p), json.load(f)

    def test_every_flavor_base_and_tools_repo_is_in_the_family_table(self):
        n = 0
        for name, d in self.flavors():
            n += 1
            self.assertIn(d.get("base"), BASES, f"{name}: base {d.get('base')!r} has no repository in docs/REPOSITORIES.md")
            self.assertIn(d.get("tools_repo"), TOOLS, f"{name}: tools_repo {d.get('tools_repo')!r} is not in docs/REPOSITORIES.md")
        self.assertGreaterEqual(n, 10)

    def test_the_testing_repository_is_never_part_of_a_flavor(self):
        for name, d in self.flavors():
            self.assertNotIn("testing", json.dumps(d.get("repos", [])), name)
            self.assertNotIn("sunshine-testing", json.dumps(d), name)


if __name__ == "__main__":
    unittest.main()
