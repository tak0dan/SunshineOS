import os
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

    def test_cache_can_move_to_another_disk(self):
        import subprocess
        out = subprocess.run([sys.executable, "-B", "-c", "from temple import fetch; print(fetch.CACHE)"], cwd=ROOT,
                             env={"TEMPLE_CACHE": "/x/y", "PATH": "/usr/bin"}, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "/x/y")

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

    def test_pin_moved_in_existing_clone_is_fetched_and_strays_removed(self):
        import subprocess
        from temple import fetch

        def git(cwd, *a):
            return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                  check=True, capture_output=True, text=True).stdout.strip()
        with tempfile.TemporaryDirectory() as d:
            up, cache = pathlib.Path(d) / "up", pathlib.Path(d) / "cache"
            up.mkdir()
            git(up, "init", "-q")
            (up / "a").write_text("1")
            git(up, "add", "a")
            git(up, "commit", "-q", "-m", "one")
            first = git(up, "rev-parse", "HEAD")
            entry = {"r": {"url": str(up), "commit": first}}
            with mock.patch.object(fetch, "load", return_value=entry):
                dest = fetch.fetch("r", cache)
                (dest / "stray.HC").write_text("planted")
                (up / "b").write_text("2")
                git(up, "add", "b")
                git(up, "commit", "-q", "-m", "two")
                entry["r"]["commit"] = git(up, "rev-parse", "HEAD")
                fetch.fetch("r", cache)
            self.assertTrue((dest / "b").exists())
            self.assertFalse((dest / "stray.HC").exists())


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

    def test_cd_has_converter_list_and_payload_with_case_kept(self):
        from temple import build_cd, redsea
        tree(self.src / "a", {"Zed.HC": "z", "Sub/Abc.HC": "a"})
        out = build_cd.build([comp("a", "a")], self.src, self.src / "cd.iso")
        got = redsea.read(out)
        self.assertEqual(got["Files.TXT"], b"/Home/X/Sub/Abc.HC\n/Home/X/Zed.HC\n")
        self.assertEqual(got["Payload/Home/X/Sub/Abc.HC"], b"a")
        self.assertIn("Convert.HC", got)

    def test_rejects_name_templeos_cannot_hold(self):
        for bad in ("a*b", "a:b", 'a"b', "a+b", "a;b"):
            tree(self.src / "a", {bad: "x"})
            with self.assertRaises(ValueError):
                self.plan(comp("a", "a"))
            (self.src / "a" / bad).unlink()

    def test_rejects_characters_that_break_holyc_and_doldoc(self):
        for bad in ("a$b", "a%b"):
            tree(self.src / "a", {bad: "x"})
            with self.assertRaises(ValueError):
                self.plan(comp("a", "a"))
            (self.src / "a" / bad).unlink()

    def test_rejects_target_inside_the_state_directory(self):
        tree(self.src / "a", {"Lib.HC": "x"})
        for to in ("/Temple", "/temple/Backup"):
            with self.assertRaises(ValueError):
                self.plan(comp("a", "a", to=to))

    def test_rejects_file_and_directory_of_one_name(self):
        tree(self.src / "a", {"f": "1"})
        tree(self.src / "b", {"x": "2"})
        with self.assertRaises(ValueError):
            self.plan(comp("a", "a", to="/Home"), comp("b", "b", to="/Home/F"))


class RedSea(unittest.TestCase):
    """TempleOS V5.03 has no ISO9660 reader: a CD is a RedSea volume behind ISO descriptors."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = pathlib.Path(self.tmp.name)

    def image(self, files):
        from temple import redsea
        tree(self.d / "in", files)
        redsea.build(self.d / "in", self.d / "o.iso")
        return (self.d / "o.iso").read_bytes()

    def test_descriptors_templeos_mounts(self):
        data = self.image({"f": "1"})
        types = [data[i * 2048] for i in (16, 17, 18)]
        self.assertEqual(types, [1, 2, 255])
        self.assertEqual(data[17 * 2048 + 314:17 * 2048 + 330], b"TempleOS RedSea\0")
        self.assertEqual(len(data) % 2048, 0)
        boot = data[76 * 512:77 * 512]
        self.assertEqual((boot[3], boot[510:]), (0x88, b"\x55\xaa"))

    def test_round_trip_with_nested_large_empty_and_many(self):
        files = {"a/b/c.HC": "x" * 1500, "empty": "", **{f"m/{i}": str(i) for i in range(40)}}
        self.image(files)
        from temple import redsea
        self.assertEqual(redsea.read(self.d / "o.iso"), {k: v.encode() for k, v in files.items()})

    def test_build_rejects_name_that_does_not_fit_an_entry(self):
        from temple import redsea
        tree(self.d / "in", {"n" * 38: "x"})
        with self.assertRaises(ValueError):
            redsea.build(self.d / "in", self.d / "o.iso")

    def test_reader_rejects_directory_loop(self):
        from temple import redsea
        self.image({"d/f": "1"})
        data = bytearray((self.d / "o.iso").read_bytes())
        boot = redsea.VOL * redsea.SECT
        root = redsea.BOOT.unpack_from(data, boot)[3]
        at = root * redsea.SECT + 2 * redsea.ENTRY.size     # first entry: d
        attr, name, child, size, date = redsea.ENTRY.unpack_from(data, at)
        at = child * redsea.SECT + 2 * redsea.ENTRY.size
        data[at:at + redsea.ENTRY.size] = redsea.ENTRY.pack(attr, b"loop", root, size, date)
        (self.d / "bad.iso").write_bytes(data)
        with self.assertRaises(ValueError):
            redsea.read(self.d / "bad.iso")

    def test_build_is_reproducible(self):
        first = self.image({"a/f": "1"})
        self.assertEqual(self.image({"a/f": "1"}), first)

    def test_reader_reads_the_official_templeos_cd(self):
        from temple import fetch, redsea
        iso = fetch.CACHE / "templeos.iso"
        if not iso.exists():
            self.skipTest("templeos.iso not fetched")
        self.assertIn("Kernel/BlkDev/DskCDDVD.HC.Z", redsea.read(iso))


class PkgRepoVersions(unittest.TestCase):
    def test_the_index_lists_the_highest_version_by_number_not_by_letters(self):
        from temple import pkgrepo
        with tempfile.TemporaryDirectory() as d:
            src, out = pathlib.Path(d, "src"), pathlib.Path(d, "out")
            for v in ("9.0", "10.0", "10.1"):
                tree(src / "tool" / v, {"DESC.txt": "t", "tree/Apps/T/T.HC": v})
            out.mkdir()
            pkgrepo.build(src, out)
            self.assertEqual((out / "index.TXT").read_text().split("\t")[1], "10.1")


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

    def test_disk_format_is_named_so_qemu_does_not_probe(self):
        from temple import vm
        self.assertIn("file=/x/d.img,format=raw,", " ".join(vm.command(None, "/x/d.img")))
        self.assertIn("file=/x/d.qcow2,format=qcow2,", " ".join(vm.command(None, "/x/d.qcow2")))

    def test_command_falls_back_to_tcg(self):
        # the installer may itself run in a VM without /dev/kvm: a fixed "-accel kvm" would stop the image build
        from temple import vm
        cmd = vm.command("/x/a.iso", "/x/d.qcow2")
        self.assertEqual([cmd[i + 1] for i, a in enumerate(cmd) if a == "-accel"], ["kvm", "tcg"])

    @staticmethod
    def ppm(rows, width=4, height=40, fill=0):
        pix = bytearray([fill]) * (width * height * 3)
        for (x, y) in rows:
            pix[(y * width + x) * 3] = 255
        return b"P6\n%d %d\n255\n" % (width, height) + bytes(pix)

    def test_picture_change_ignores_the_status_bar_and_a_blinking_cursor(self):
        from temple import vm
        a = self.ppm([])
        self.assertFalse(vm.changed(a, self.ppm([(1, 2)])))              # clock in the top bar
        self.assertFalse(vm.changed(a, self.ppm([(1, 30)]), 0.02))       # one pixel of 160: the cursor
        self.assertTrue(vm.changed(a, self.ppm([(x, 30) for x in range(4)] + [(x, 31) for x in range(4)]), 0.02))

    def test_picture_change_sees_a_new_size(self):
        from temple import vm
        self.assertTrue(vm.changed(self.ppm([]), self.ppm([], height=60)))


class VmSerial(unittest.TestCase):
    def test_serial_log_goes_to_a_host_file_only_when_asked(self):
        from temple import vm
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TEMPLE_VM_SERIAL", None)
            self.assertNotIn("-serial", vm.command(None, "d.img"))
            os.environ["TEMPLE_VM_SERIAL"] = "/tmp/x.log"
            c = vm.command(None, "d.img")
            self.assertEqual(c[c.index("-serial") + 1], "file:/tmp/x.log")


class Payload(unittest.TestCase):
    """The HolyC we ship cannot be compiled on the host: these checks catch the mistakes the VM runs found."""
    HC = sorted((ROOT / "temple" / "payload").rglob("*.HC"))

    def test_payload_builds_into_a_cd(self):
        from temple import build_cd
        manifest = [c for c in __import__("json").loads((ROOT / "temple" / "components.json").read_text())
                    if c["source"] == "local"]
        targets = [t for _, t in build_cd.plan(manifest, ROOT / "out")]
        self.assertIn("/Sun/Sun.HC", targets)
        self.assertIn("/Home/HomeSys.HC", targets)

    def test_dollar_sign_is_doubled_in_holyc(self):
        for f in (f for f in self.HC if "Net" not in f.parts):   # donor code uses DolDoc colour codes on purpose
            for n, line in enumerate(f.read_text().splitlines(), 1):
                self.assertNotRegex(line.replace("$$", ""), r"\$", f"{f.name}:{n} a single $ starts a DolDoc command")

    def test_no_holyc_gotchas(self):
        for f in self.HC:
            code = re.sub(r'"(\\.|[^"\\])*"', '""', f.read_text())
            for n, line in enumerate(code.splitlines(), 1):
                line = line.split("//")[0]
                self.assertNotRegex(line, r"\bcontinue\b", f"{f.name}:{n} HolyC has no continue")
                self.assertNotRegex(line, r"\?[^;]*:", f"{f.name}:{n} HolyC has no ternary operator")

    def test_hosted_boot_does_not_wait_for_the_tour_question(self):
        # stock Once.HC asks "Take Tour" on every boot: the hosted image starts unattended
        once = ROOT / "temple" / "payload" / "Home" / "Once.HC"
        text = once.read_text()
        self.assertNotIn("YorN", text)
        self.assertIn("OnceExe", text)         # the registry's run-once commands still run
        self.assertIn("TipOfDay", text)

    def test_net_is_off_until_switched_on(self):
        boot = (ROOT / "temple" / "payload" / "Sun" / "Sun.HC").read_text()
        self.assertNotIn("Net/Load", boot.split("//Boot:")[1])


class TileWm(unittest.TestCase):
    """Rules the VM runs taught the tiling manager (hiding a window needs a z-buffer rebuild; no disk or kill in the key handler)."""
    TEXT = (ROOT / "temple" / "payload" / "Sun" / "Tile" / "Tile.HC").read_text()

    def test_variable_is_one_word_among_mods(self):
        # "$mod SHIFT" once lost SHIFT: every shift bind (movetoworkspace, movewindow) never matched
        self.assertIn("TlMod(tl_var)", self.body("TlParseLine"))
        self.assertNotIn("mods=tl_var", self.body("TlParseLine"))

    def test_exec_runs_the_config_command_and_lives_in_adam(self):
        self.assertIn("ExePutS(cmd)", self.body("TlRun"))
        sun = (ROOT / "temple" / "payload" / "Sun" / "Sun.HC").read_text()
        self.assertNotIn('ExePrint("#include \\"C:/Sun/Tile', sun)   # code compiled in a terminal is freed when it closes

    @classmethod
    def body(cls, name):
        m = re.search(r"^\w+\s+\**" + name + r"\(.*?^}", cls.TEXT, re.S | re.M)
        assert m, name
        return m.group(0)

    def test_layout_rebuilds_the_z_buffer_after_hiding_windows(self):
        layout = self.body("TlLayout")
        self.assertIn("DISPLAYf_SHOW", layout)
        self.assertIn("WinZBufUpdate", layout)
        self.assertGreater(layout.index("WinZBufUpdate"), layout.rindex("LBtr(&tl_win"))

    def test_a_variable_does_not_swallow_the_other_modifiers(self):
        # "bind = $mod SHIFT, I, ..." lost its SHIFT when the whole modifier field was replaced by the variable
        parse = self.body("TlParseLine")
        self.assertNotRegex(parse, r"mods\s*=\s*tl_var")
        self.assertRegex(parse, r"TlMod\(tl_var\)")

    def test_stop_rebuilds_the_z_buffer(self):
        self.assertIn("WinZBufUpdate", self.body("TileStop"))

    def test_key_callback_only_queues(self):
        cb = self.body("TlCB")
        for forbidden in ("TlDispatch", "Kill", "FileWrite", "WinToTop"):
            self.assertNotIn(forbidden, cb)
        self.assertIn("TlDispatch", self.body("TlDrain"))
        self.assertIn("TlDrain", self.body("TlTask"))

    def test_log_is_written_by_the_wm_task_only(self):
        self.assertNotIn("FileWrite", self.body("TlLog"))
        self.assertIn("FileWrite", self.body("TlLogFlush"))
        self.assertIn("TlLogFlush", self.body("TlTask"))

    def test_functions_are_defined_before_use(self):
        defined = {}
        for m in re.finditer(r"^(?:\w+\s+\**)(Tl\w+)\(", self.TEXT, re.M):
            defined.setdefault(m.group(1), m.start())
        for name, at in defined.items():
            for use in re.finditer(r"\b" + name + r"\b", self.TEXT):
                if use.start() < at and not self.TEXT[use.start() - 20:use.start()].count("//"):
                    self.fail(f"{name} is used before it is defined")


class PkgRepo(unittest.TestCase):
    def test_index_pins_the_manifest_and_the_manifest_pins_every_file(self):
        from temple import pkgrepo
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "src/p/1.0/tree/Apps/P").mkdir(parents=True)
            (d / "src/p/1.0/DESC.txt").write_text("a package\n")
            (d / "src/p/1.0/tree/Apps/P/P.HC").write_bytes(b"hello")
            pkgrepo.build(d / "src", d / "out")
            name, ver, pin, desc = (d / "out/index.TXT").read_text().rstrip("\n").split("\t")
            pkg = (d / "out/p-1.0.PKG").read_bytes()
            self.assertEqual((name, ver, desc), ("p", "1.0", "a package"))
            self.assertEqual(pin, hashlib.sha256(pkg).hexdigest())
            kind, path, size, h = pkg.decode().rstrip("\n").split("\t")
            self.assertEqual((kind, path, size, h), ("file", "/Apps/P/P.HC", "5", hashlib.sha256(b"hello").hexdigest()))
            self.assertEqual((d / "out/files/p-1.0/Apps/P/P.HC").read_bytes(), b"hello")

    def test_refuses_names_temple_cannot_hold(self):
        from temple import pkgrepo
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "src/p/1.0/tree").mkdir(parents=True)
            (d / "src/p/1.0/DESC.txt").write_text("x")
            (d / "src/p/1.0/tree/a.Z").write_bytes(b"x")
            with self.assertRaises(ValueError):
                pkgrepo.build(d / "src", d / "out")


class LiveImage(unittest.TestCase):
    """sunshine-temple-install and its preflight run in the live installer: the files and QEMU must be in the image."""

    def test_image_carries_temple_sources_and_qemu(self):
        self.assertIn("usr/share/sunshine/temple", (ROOT / "tools/sync-overlay.sh").read_text())
        # QEMU is pulled in by the preflight (online by design, like Nix for Eirwen), not carried on every ISO
        preflight = (ROOT / "profile/airootfs/usr/local/bin/sunshine-temple-preflight").read_text()
        self.assertIn("pacman -Sy --needed --noconfirm qemu-base", preflight)
        self.assertLess(preflight.index("qemu-base"), preflight.index("templeos.org"))
        install = (ROOT / "profile/airootfs/usr/local/bin/sunshine-temple-install").read_text()
        self.assertIn("/usr/share/sunshine/temple", install)
        self.assertIn('image.py', install)

    def test_sync_copies_what_image_py_imports(self):
        import re
        text = (ROOT / "temple/image.py").read_text()
        for mod in re.findall(r"^\s*import (build_cd, fetch, vm)", text, re.M)[0].split(", "):
            self.assertTrue((ROOT / "temple" / f"{mod}.py").exists(), mod)
        self.assertTrue((ROOT / "temple/components.json").exists())
