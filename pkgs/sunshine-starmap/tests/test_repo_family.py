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

    FAMILY = ["sunshine", "sunshine-ferum", "sunshine-sangvine"]

    def test_family_keys_are_well_formed(self):
        """`repos` (ids of repos.toml), `repo_order` (a permutation of the family sections) and `parent` (an existing Sun, no cycle) are the only repository keys of a flavor."""
        by_id = {d["id"]: d for _, d in self.flavors()}
        for name, d in self.flavors():
            self.assertTrue(set(d.get("repos", [])) <= {"ferum", "sangvine"}, f"{name}: repos {d.get('repos')}")
            if "repo_order" in d:
                self.assertEqual(sorted(d["repo_order"]), sorted(self.FAMILY), f"{name}: repo_order must be a permutation of {self.FAMILY}")
            seen, cur = [], d
            while cur.get("parent"):
                self.assertIn(cur["parent"], by_id, f"{name}: unknown parent {cur['parent']!r}")
                self.assertNotIn(cur["parent"], seen + [d["id"]], f"{name}: parent cycle")
                seen.append(cur["parent"]); cur = by_id[cur["parent"]]

    def test_only_family_suns_change_the_default_order_or_switch_members_on(self):
        for name, d in self.flavors():
            if d["id"] not in ("ferruginea", "sangvinius"):
                self.assertNotIn("repos", d, name)
                self.assertNotIn("repo_order", d, name)


if __name__ == "__main__":
    unittest.main()
