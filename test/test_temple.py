import hashlib
import io
import pathlib
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SOURCES = ROOT / "temple" / "sources.json"


class Sources(unittest.TestCase):
    def test_sources_are_pinned(self):
        from temple import fetch
        entries = fetch.load(SOURCES)
        self.assertEqual(set(entries), {"templeos", "toom", "tinkeros"})
        for name, e in entries.items():
            self.assertTrue(e["url"].startswith("https://"), name)
            pin = e.get("sha256") or e.get("commit") or ""
            self.assertRegex(pin, r"^(?:[0-9a-f]{64}|[0-9a-f]{40})$", name)

    def test_verify_rejects_changed_file(self):
        from temple import fetch
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "x"
            f.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                fetch.verify(f, hashlib.sha256(b"original").hexdigest())

    def test_failed_download_leaves_no_file(self):
        from temple import fetch
        entry = {"t": {"url": "https://example.invalid/t.iso", "sha256": "0" * 64}}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(fetch, "load", return_value=entry), \
                mock.patch.object(fetch.urllib.request, "urlopen", return_value=io.BytesIO(b"bad")):
            with self.assertRaises(ValueError):
                fetch.fetch("t", d)
            self.assertEqual(list(pathlib.Path(d).rglob("*.iso*")), [])

    def test_download_sends_generic_user_agent(self):
        # templeos.org answers 403 to Python's default agent
        from temple import fetch
        entry = {"t": {"url": "https://example.invalid/t.iso", "sha256": hashlib.sha256(b"ok").hexdigest()}}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(fetch, "load", return_value=entry), \
                mock.patch.object(fetch.urllib.request, "urlopen", return_value=io.BytesIO(b"ok")) as op:
            fetch.fetch("t", d)
        self.assertEqual(op.call_args[0][0].get_header("User-agent"), "temple-fetch")


if __name__ == "__main__":
    unittest.main()
