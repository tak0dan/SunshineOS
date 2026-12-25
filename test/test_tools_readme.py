"""The README of the tools repository is generated from docs/TOOLS-README*.md by tools/publish-tools.sh:
all four languages must be copied (the script wipes the clone first), and the owner's TODO notes must not be published."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANGS = ("", ".uk", ".es", ".fr")


class ToolsReadme(unittest.TestCase):
    def test_publish_copies_every_language(self):
        script = (ROOT / "tools/publish-tools.sh").read_text(encoding="utf-8")
        self.assertIn('for l in "" .uk .es .fr', script)
        self.assertIn('docs/TOOLS-README$l.md', script)

    def test_sources_exist_without_todo_notes_or_duplicate_rows(self):
        for l in LANGS:
            text = (ROOT / f"docs/TOOLS-README{l}.md").read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?m)^#+ TODO", l)
            self.assertNotIn("garuda-health", text, l)
            rows = [r for r in text.splitlines() if r.startswith("| `")]
            self.assertEqual(len(rows), len(set(rows)), f"duplicate table row in TOOLS-README{l}.md")
            self.assertTrue(text.startswith("[English](README.md)"), l)


if __name__ == "__main__":
    unittest.main()
