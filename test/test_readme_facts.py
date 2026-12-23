#!/usr/bin/env python3
"""The README tells the truth about stability and the four compression formats: its readiness table must carry the label each Sun has
in its flavor file (a Sun whose label changes must change the README in the same commit). Static."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLAVORS = {p.stem: json.loads(p.read_text()) for p in (ROOT / "pkgs/sunshine-starmap/flavors").glob("*.json")}
STARMAP = {k: v for k, v in FLAVORS.items() if k != "temple"}          # Temple is a conversion CD, not a Starmap Sun


def readiness_rows(text):
    block = text.split("| Sun | Label |")[1].split("\n\n")[0] if "| Sun | Label |" in text else ""
    return [[c.strip() for c in line.strip("|").split("|")] for line in block.splitlines()[2:]]


class ReadmeFacts(unittest.TestCase):
    def test_every_starmap_sun_is_in_the_readiness_table_with_its_label(self):
        rows = readiness_rows((ROOT / "README.md").read_text())
        self.assertTrue(rows, "README.md has no readiness table")
        for sun, flavor in STARMAP.items():
            row = next((r for r in rows if re.search(rf"\b{flavor['id'].capitalize()}", r[0])), None)
            self.assertIsNotNone(row, f"{flavor['id']} is missing from the readiness table")
            self.assertTrue(row[1].startswith(flavor["stability"]), f"{flavor['id']}: README says {row[1]!r}, flavor says {flavor['stability']!r}")

    def test_ukrainian_readme_has_the_same_labels(self):
        text = (ROOT / "README.uk.md").read_text().split("| Сонце | Позначка |")[1].split("\n\n")[0]
        for flavor in STARMAP.values():
            line = next((l for l in text.splitlines() if re.search(rf"\b{flavor['id'].capitalize()}", l.split("|")[1])), None)
            self.assertIsNotNone(line, flavor["id"])
            self.assertIn(flavor["stability"], line.split("|")[2])

    def test_the_four_compression_formats_are_named(self):
        text = (ROOT / "README.md").read_text()
        for name in ("Standard", "Compact", "Performance", "Alpha"):
            self.assertRegex(text, rf"{name}[^.\n]*Zstd (15|22|11|1)\b")

    def test_secure_boot_is_not_claimed(self):
        text = (ROOT / "README.md").read_text()
        self.assertIn("Secure Boot is not supported yet", text)

    def test_the_starmap_readme_gives_every_sun_the_label_of_its_flavor_file(self):
        text = (ROOT / "pkgs/sunshine-starmap/README.md").read_text()
        for flavor in STARMAP.values():
            for label in re.findall(rf"\b{flavor['id'].capitalize()} is an? (Stable|Beta|Alpha|Preview) Sun", text):
                self.assertEqual(label.lower(), flavor["stability"], flavor["id"])

    def test_the_systemd_page_exists_and_is_linked(self):
        self.assertTrue((ROOT / "docs/SYSTEMD-ONLY.md").is_file())
        for readme in ("README.md", "README.uk.md"):
            self.assertIn("docs/SYSTEMD-ONLY.md", (ROOT / readme).read_text())


if __name__ == "__main__":
    unittest.main()
