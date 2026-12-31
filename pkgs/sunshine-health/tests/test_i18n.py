# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Every check has a name, what and why in every language, with its paths, commands and options intact; English is the fallback."""
import os
import re
import unittest

from helpers import Fake  # noqa: F401  (puts lib/ on sys.path)
from sunshine_health import cards, core, render, texts
from sunshine_health.engine import load_checks

LANGS = ("uk", "es", "fr")
TOKEN = re.compile(r"(?:(?<![\w])/[\w./{}*-]{2,}|\b(?:sunshine|pacman|btrfs|nix|grub|systemd|intel|amd|archlinux|switcheroo|nvidia|xfs|fsck|display|e4defrag|e2fsck|dumpe2fs)[\w.@-]*\b|(?<=\s)--?[a-z]\w*(?=[\s:,)]|$)|\*\.\w+|\b[A-Z][A-Z_]{3,}\b|\b\w+\.(?:conf|service|socket|lck)\b)")


class T(unittest.TestCase):
    def test_every_check_in_every_language(self):
        load_checks()
        for lang in LANGS:
            cat = texts.catalogue(lang)
            self.assertEqual({c.id for c in core.REGISTRY}, set(cat) - {"_ui"}, lang)
            for c in core.REGISTRY:
                for key in ("name", "what", "why"):
                    got, eng = cat[c.id].get(key), getattr(c, key)
                    self.assertTrue(got, f"{lang} {c.id} {key}")
                    for tok in TOKEN.findall(eng):
                        self.assertIn(tok, got, f"{lang} {c.id} {key}: {tok!r}")

    def test_labels(self):
        for lang in LANGS:
            self.assertEqual(set(texts.catalogue(lang)["_ui"]), {"Examines: ", "Why it matters: "} | set(cards.LABELS.values()))

    def test_fallback_and_render(self):
        rep = {"checks": [{"id": "pacman-lock", "name": "N", "what": "W", "why": "Y"}, {"id": "nope", "name": "N2", "what": "W2", "why": "Y2"}]}
        os.environ["SUNSHINE_LANG"] = "xx"
        try:
            self.assertIs(texts.localize(rep), rep)
            self.assertEqual(texts.ui("Examines: "), "Examines: ")
            os.environ["SUNSHINE_LANG"] = "uk"
            out = texts.localize(rep)["checks"]
            self.assertNotEqual(out[0]["name"], "N")
            self.assertEqual(out[1], rep["checks"][1])
            self.assertEqual(rep["checks"][0]["name"], "N")
        finally:
            del os.environ["SUNSHINE_LANG"]


if __name__ == "__main__":
    unittest.main()
