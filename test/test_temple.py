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


def tree(root, files):
    for rel, data in files.items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(data)


def comp(name, source, frm=".", to="/Home/X", **kw):
    return {"name": name, "source": source, "from": frm, "to": to, "exclude": kw.get("exclude", []), "license": "x"}


class Cd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = pathlib.Path(self.tmp.name)

    def plan(self, *components):
        from temple import build_cd
        return build_cd.plan(list(components), self.src)

    def test_excludes_doom1_wad(self):
        tree(self.src / "a", {"doom1.wad": "no", "Menu.HC": "m", ".git/HEAD": "h"})
        got = self.plan(comp("toom", "a", exclude=["doom1.wad", ".git*"]))
        self.assertEqual([t for _, t in got], ["/Home/X/Menu.HC"])

    def test_shipped_manifest_excludes_doom1_wad(self):
        import json
        toom = [c for c in json.loads((ROOT / "temple/components.json").read_text()) if c["name"] == "toom"][0]
        self.assertIn("doom1.wad", toom["exclude"])

    def test_rejects_name_over_37_chars(self):
        tree(self.src / "a", {"n" * 38: "x"})
        with self.assertRaises(ValueError):
            self.plan(comp("a", "a"))

    def test_rejects_two_components_writing_one_target(self):
        tree(self.src / "a", {"f.HC": "1"})
        tree(self.src / "b", {"F.HC": "2"})
        with self.assertRaises(ValueError):
            self.plan(comp("a", "a"), comp("b", "b"))

    def test_rejects_symlink(self):
        tree(self.src / "a", {"f.HC": "1"})
        (self.src / "a" / "l").symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):
            self.plan(comp("a", "a"))

    def test_rejects_missing_component_directory(self):
        (self.src / "a").mkdir()
        with self.assertRaises(ValueError):
            self.plan(comp("a", "a", frm="Apps/Nothing"))

    def test_cd_has_the_supplementary_descriptor_templeos_mounts(self):
        # TempleOS ISOInit ignores the primary descriptor and throws at the terminator without a supplementary one
        from temple import build_cd
        tree(self.src / "a", {"f.HC": "1"})
        out = build_cd.build([comp("a", "a")], self.src, self.src / "cd.iso")
        data = out.read_bytes()
        types = [data[i * 2048] for i in range(16, 24) if data[i * 2048 + 1:i * 2048 + 6] == b"CD001"]
        self.assertIn(2, types[:types.index(255)])

    def test_cd_has_converter_list_and_payload_with_case_kept(self):
        import subprocess
        from temple import build_cd
        tree(self.src / "a", {"Zed.HC": "z", "Sub/Abc.HC": "a"})
        out = self.src / "cd.iso"
        build_cd.build([comp("a", "a")], self.src, out)
        x = self.src / "x"
        x.mkdir()
        subprocess.run(["xorriso", "-osirrox", "on", "-indev", str(out), "-extract", "/", str(x)], check=True, capture_output=True)
        self.assertEqual((x / "Files.TXT").read_text(), "/Home/X/Sub/Abc.HC\n/Home/X/Zed.HC\n")
        self.assertEqual((x / "Payload/Home/X/Sub/Abc.HC").read_text(), "a")
        self.assertTrue((x / "Convert.HC").exists())

class Vm(unittest.TestCase):
    def test_qcodes_shifted(self):
        from temple import vm
        self.assertEqual(vm.qcodes('A;"'), [["shift", "a"], ["semicolon"], ["shift", "apostrophe"]])

    def test_qcodes_covers_holyc_punctuation(self):
        from temple import vm
        self.assertEqual(len(vm.qcodes('#include "T:/C.HC";\n{}()<>*&_-+=|!?.,\'`~^%$@[]\\ 0')),
                         len('#include "T:/C.HC";\n{}()<>*&_-+=|!?.,\'`~^%$@[]\\ 0'))

    def test_command_is_bios_pc_without_network(self):
        from temple import vm
        cmd = " ".join(vm.command("/x/a.iso", "/x/d.qcow2"))
        for want in ("-machine pc", "-nic none", "-m 1g", "-smp 4", "-display none", "if=ide", "/x/a.iso"):
            self.assertIn(want, cmd)
        self.assertNotIn("virtio", cmd)


if __name__ == "__main__":
    unittest.main()
