"""Community and docs files: they exist, local links resolve, issue forms are valid and carry uk/es/fr, the docs index is current."""
import pathlib
import re
import subprocess
import unittest

try:
    import yaml
except ImportError:
    yaml = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = ("SECURITY.md", "SUPPORT.md", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "docs/README.md", "docs/RELEASE-POLICY.md")


class Community(unittest.TestCase):
    def test_local_links_resolve(self):
        for f in FILES:
            text = (ROOT / f).read_text(encoding="utf-8")
            for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
                if "://" in target:
                    continue
                with self.subTest(file=f, target=target):
                    self.assertTrue((ROOT / f).parent.joinpath(target).exists())

    def test_files_have_four_languages(self):
        for f in FILES[:3] + FILES[4:]:
            text = (ROOT / f).read_text(encoding="utf-8")
            for h in ("## Українська", "## Español", "## Français"):
                with self.subTest(file=f, heading=h):
                    self.assertIn(h, text)

    def test_security_uses_private_reporting(self):
        text = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn("security/advisories/new", text)

    def test_support_names_discussions_and_devtesting(self):
        text = (ROOT / "SUPPORT.md").read_text(encoding="utf-8")
        self.assertIn("tak0dan/SunshineOS/discussions", text)
        self.assertIn("tak0dan/SunshineOS_Development-Testing", text)

    @unittest.skipIf(yaml is None, "PyYAML missing")
    def test_issue_forms(self):
        forms = sorted((ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml"))
        self.assertEqual({p.name for p in forms}, {"bug.yml", "feature.yml", "test-report.yml", "config.yml"})
        for p in forms:
            data = yaml.safe_load(p.read_text(encoding="utf-8"))
            if p.name == "config.yml":
                self.assertFalse(data["blank_issues_enabled"])
                continue
            with self.subTest(form=p.name):
                self.assertTrue(data["name"] and data["body"])
                for item in data["body"]:
                    label = item["attributes"]["label"]
                    self.assertGreaterEqual(label.count(" / "), 3, label)

    def test_docs_index_is_current(self):
        r = subprocess.run(["python3", str(ROOT / "tools/build-docs-index.py"), "--check"])
        self.assertEqual(r.returncode, 0, "run tools/build-docs-index.py")
        self.assertTrue((ROOT / "docs/.nojekyll").exists())

    def test_release_policy_is_honest_about_missing_staging(self):
        text = (ROOT / "docs/RELEASE-POLICY.md").read_text(encoding="utf-8")
        self.assertIn("**No.** There is no staging repository", text)
        self.assertIn("repo-2026d", text)


if __name__ == "__main__":
    unittest.main()
