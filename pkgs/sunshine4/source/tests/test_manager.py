import glob, importlib.machinery, importlib.util, itertools, os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
loader = importlib.machinery.SourceFileLoader("s4", os.path.join(ROOT, "bin", "sunshine4"))
s4 = importlib.util.module_from_spec(importlib.util.spec_from_loader("s4", loader))
loader.exec_module(s4)


def fake_shell(where, addons):
    """A shell that has every anchor the addons look for, in a file each (CRLF and no final newline included)."""
    files = {}
    for a in addons.values():
        for h in a["hook"]:
            anchor = next(h[k] for k in ("before", "after", "replace") if k in h).strip("\n")
            chunks = files.setdefault(h["file"], [])
            if anchor not in chunks:
                chunks.append(anchor)
    files.setdefault("shell.qml", ["ShellRoot {}"])
    for n, (name, chunks) in enumerate(files.items()):
        path = os.path.join(where, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        text = "\n// gap\n".join("    " + c.replace("\n", "\n    ") for c in chunks) + ("\n" if n % 2 else "")
        with open(path, "w", newline="") as f:
            f.write(text)


def snapshot(shell):
    out = {}
    for base, _, names in os.walk(shell):
        for n in names:
            with open(os.path.join(base, n), "rb") as f:
                out[os.path.relpath(os.path.join(base, n), shell)] = f.read()
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s4test-")
        self.addCleanup(shutil.rmtree, self.tmp)
        s4.STATE, s4.USER_ADDONS = f"{self.tmp}/state", f"{self.tmp}/user"
        self.addons = s4.addons()
        self.shell = f"{self.tmp}/ii"
        fake_shell(self.shell, self.addons)
        self.pristine = snapshot(self.shell)


class Manager(Base):
    def test_ships_all_addons(self):
        self.assertEqual(sorted(self.addons), ["desktop", "taskbar", "windowmode"])

    def test_any_order_restores_bytes(self):
        for on in itertools.permutations(self.addons):
            for off in itertools.permutations(self.addons):
                for i in on:
                    s4.apply(self.addons[i], self.shell)
                for i in off:
                    self.assertTrue(s4.remove(i, self.shell))
                self.assertEqual(snapshot(self.shell), self.pristine, (on, off))

    def test_apply_twice_changes_nothing(self):
        s4.apply(self.addons["taskbar"], self.shell)
        once = snapshot(self.shell)
        s4.apply(self.addons["taskbar"], self.shell)
        self.assertEqual(snapshot(self.shell), once)

    def test_missing_anchor_writes_nothing(self):
        with open(f"{self.shell}/settings.qml", "w") as f:
            f.write("changed upstream\n")
        before = snapshot(self.shell)
        with self.assertRaises(s4.AddonError):
            s4.apply(self.addons["taskbar"], self.shell)
        self.assertEqual(snapshot(self.shell), before)

    def test_write_failure_rolls_back(self):
        real, count = s4.write, [0]
        def failing(path, text):
            count[0] += 1
            if count[0] == 3:
                raise OSError("disk full")
            real(path, text)
        s4.write = failing
        self.addCleanup(setattr, s4, "write", real)
        with self.assertRaises(OSError):
            s4.apply(self.addons["taskbar"], self.shell)
        self.assertEqual(snapshot(self.shell), self.pristine)

    def test_remove_without_records(self):
        for a in self.addons.values():
            s4.apply(a, self.shell)
        shutil.rmtree(s4.STATE)
        self.assertEqual(s4.present(self.shell), ["desktop", "taskbar", "windowmode"])
        self.assertEqual(s4.main(["remove", "--all", "--shell", self.shell]), 0)
        self.assertEqual(snapshot(self.shell), self.pristine)

    def test_update_leaves_broken_and_repair_puts_back(self):
        a = self.addons["desktop"]
        s4.apply(a, self.shell)
        name = a["hook"][0]["file"]
        with open(os.path.join(self.shell, name), "wb") as f:      # "end-4 update" restores one file
            f.write(self.pristine[name])
        self.assertEqual(s4.status(a, self.shell), "broken")
        self.assertEqual(s4.main(["repair", "--shell", self.shell]), 0)
        self.assertEqual(s4.status(a, self.shell), "applied")
        s4.remove("desktop", self.shell)
        self.assertEqual(snapshot(self.shell), self.pristine)

    def test_repair_continues_when_one_addon_anchor_moved(self):
        s4.apply(self.addons["desktop"], self.shell)
        s4.apply(self.addons["taskbar"], self.shell)
        background = f"{self.shell}/modules/ii/background/Background.qml"
        with open(background, "w", encoding="utf-8") as f:
            f.write("upstream changed this hook file\n")
        dock = f"{self.shell}/modules/ii/dock/Dock.qml"
        with open(dock, "wb") as f:
            f.write(self.pristine["modules/ii/dock/Dock.qml"])

        self.assertEqual(s4.main(["repair", "--shell", self.shell]), 1)
        self.assertEqual(s4.status(self.addons["taskbar"], self.shell), "applied")
        self.assertNotEqual(s4.status(self.addons["desktop"], self.shell), "applied")

    def test_user_edits_elsewhere_survive_removal(self):
        s4.apply(self.addons["desktop"], self.shell)
        path = f"{self.shell}/modules/common/Config.qml"
        s4.write(path, s4.read(path) + "\n// mine")
        s4.remove("desktop", self.shell)
        self.assertEqual(s4.read(path).encode(), self.pristine["modules/common/Config.qml"] + b"\n// mine")

    def test_damaged_block_is_not_touched(self):
        s4.apply(self.addons["desktop"], self.shell)
        path = f"{self.shell}/modules/common/Config.qml"
        s4.write(path, s4.read(path).replace("// <<< sunshine4:desktop", ""))
        before = snapshot(self.shell)
        with self.assertRaises(s4.AddonError):
            s4.remove("desktop", self.shell)
        self.assertEqual(snapshot(self.shell), before)

    def test_remove_rejects_paths_and_reports_absent(self):
        with self.assertRaises(s4.AddonError):
            s4.remove("../..", self.shell)
        self.assertFalse(s4.remove("desktop", self.shell))

    def test_anchor_inside_another_addons_block_is_refused(self):
        path = f"{self.shell}/x.qml"
        with open(path, "w") as f:
            f.write("A {\n}\n")
        os.makedirs(f"{self.tmp}/fake/files")
        mk = lambda i, anchor, text: {"id": i, "dir": f"{self.tmp}/fake", "hook": [{"file": "x.qml", "after": anchor, "text": text}]}
        s4.apply(mk("one", "A {", "B {"), self.shell)
        before = snapshot(self.shell)
        with self.assertRaises(s4.AddonError):
            s4.apply(mk("two", "B {", "C {"), self.shell)
        self.assertEqual(snapshot(self.shell), before)

    def test_third_party_checks(self):
        src = f"{self.tmp}/evil"
        os.makedirs(f"{src}/files")
        with open(f"{src}/addon.toml", "w") as f:
            f.write('id = "evil"\n')
        os.symlink("/etc/passwd", f"{src}/files/x")
        with self.assertRaises(s4.AddonError):
            s4.install(src)
        with open(f"{src}/addon.toml", "w") as f:
            f.write('id = "evil"\n[[hook]]\nfile = "../x.qml"\nafter = "a"\ntext = "b"\n')
        with self.assertRaises(s4.AddonError):
            s4.load(src)

    def test_never_restarts_the_shell(self):
        with open(os.path.join(ROOT, "bin", "sunshine4")) as f:
            code = f.read()
        for word in ("pkill", "killall", "os.kill", "qs kill", "systemctl", "hyprctl"):
            self.assertNotIn(word, code)

    def test_install_script_round_trip(self):
        env = dict(os.environ, HOME=self.tmp, XDG_DATA_HOME=f"{self.tmp}/data", XDG_STATE_HOME=f"{self.tmp}/st")
        run = lambda *a: subprocess.run(a, env=env, check=True, capture_output=True)
        run(f"{ROOT}/install.sh")
        cli = f"{self.tmp}/.local/bin/sunshine4"
        run(cli, "apply", "desktop", "--shell", self.shell)
        run(f"{ROOT}/install.sh", "--uninstall", self.shell)
        self.assertEqual(snapshot(self.shell), self.pristine)
        self.assertFalse(os.path.lexists(cli))


def reports(lint, tmp):
    bad = f"{tmp}/broken.qml"
    with open(bad, "w") as f:
        f.write("import QtQuick\nItem { x: ( }\n")
    out = subprocess.run([lint, bad], capture_output=True, text=True)
    return "[syntax]" in out.stdout + out.stderr


@unittest.skipUnless(os.environ.get("END4"), "set END4=<clone of end-4/dots-hyprland> (END4_REVS to choose versions)")
class RealEnd4(unittest.TestCase):
    def test_versions(self):
        for rev in os.environ.get("END4_REVS", "HEAD 2026.05.11 HEAD~100 HEAD~300").split():
            with self.subTest(rev), tempfile.TemporaryDirectory() as tmp:
                s4.STATE, s4.USER_ADDONS = f"{tmp}/state", f"{tmp}/user"
                data = subprocess.run(["git", "-C", os.environ["END4"], "archive", rev, "dots/.config/quickshell/ii"], check=True, capture_output=True).stdout
                subprocess.run(["tar", "-x", "-C", tmp], input=data, check=True)
                shell = f"{tmp}/dots/.config/quickshell/ii"
                pristine, addons = snapshot(shell), s4.addons()
                for a in addons.values():
                    s4.apply(a, shell)
                    self.assertEqual(s4.status(a, shell), "applied")
                # /usr/bin/qmllint may be Qt 5's, which says nothing; only a linter that reports a broken file is believed
                lint = next((q for q in ("/usr/lib/qt6/bin/qmllint", shutil.which("qmllint6"), shutil.which("qmllint")) if q and os.path.exists(q) and reports(q, tmp)), None)
                self.assertTrue(lint, "no Qt 6 qmllint")
                if lint:          # syntax only: the shell's own types are unknown to a bare qmllint
                    changed = [os.path.join(shell, n) for n, b in snapshot(shell).items() if n.endswith(".qml") and pristine.get(n) != b]
                    for path in changed:
                        out = subprocess.run([lint, path], capture_output=True, text=True)
                        self.assertNotIn("[syntax]", out.stdout + out.stderr, path)
                for i in addons:
                    s4.remove(i, shell)
                self.assertEqual(snapshot(shell), pristine)


if __name__ == "__main__":
    unittest.main()
