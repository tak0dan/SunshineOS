"""What the upgrade carries from the old system into the new one: the flavor, the Sirius declaration and the app choice."""
import json, os, subprocess, sys, tempfile, shutil, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sunshine_upgrade import files, inventory, system


def write(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read(path):
    with open(path) as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.t)
        self.old, self.new = f"{self.t}/old", f"{self.t}/new"
        os.makedirs(self.old)
        write(f"{self.new}/etc/passwd", f"neo:x:{os.getuid()}:{os.getgid()}::/home/neo:/bin/bash\n")
        write(f"{self.new}/etc/group", "")


class Flavor(Base):
    def test_flavor_file_wins_then_edition_then_sol(self):
        self.assertEqual(inventory.flavor(self.old), "sol")
        write(f"{self.old}/etc/sunshine/edition", "Sirius\n")
        self.assertEqual(inventory.flavor(self.old), "sirius")
        write(f"{self.old}/var/lib/sunshine/flavor", "sol\n")
        self.assertEqual(inventory.flavor(self.old), "sol")

    def test_garbage_is_not_a_flavor(self):
        write(f"{self.old}/var/lib/sunshine/flavor", "../../x\n")
        self.assertEqual(inventory.flavor(self.old), "sol")


class Hook(Base):
    def run_hook(self, flavor="sol", packages=(), online=False, repo=()):
        jpath = f"{self.t}/j/journal.json"
        journal = files.Journal(jpath)
        journal.data["info"] = {"plan": {"new_user": "neo", "users_mode": "preserve", "packages": list(packages)}, "old_root": self.old,
                                "users": [], "extra_mounts": [], "stamp": "s", "flavor": flavor}
        journal.save()
        calls = []

        def fake(*cmd, check=True, **kw):
            calls.append(cmd)
            code = 0
            if cmd[0] == "curl":
                code = 0 if online else 7
            if "-Si" in cmd:
                code = 0 if cmd[-1] in repo else 1
            return subprocess.CompletedProcess(cmd, code, "", "")
        with mock.patch.object(system, "sh", fake):
            self.assertEqual(system.hook(jpath, self.new), 0)
        return calls

    def apps(self):
        return json.loads(read(f"{self.new}/var/lib/sunshine/installer-apps.json"))["selected"]

    def wanted(self):
        path = f"{self.new}/var/lib/sunshine/wanted-packages"
        return read(path).split() if os.path.exists(path) else []

    def test_nothing_ticked_means_the_first_update_adds_no_app(self):
        self.run_hook()
        self.assertEqual(self.apps(), [])
        self.assertEqual(self.wanted(), [])

    def test_offline_apps_go_to_the_app_record_other_packages_to_the_wanted_list(self):
        self.run_hook(packages=["sunshine-app-zen", "steam", "paru-bin"])
        self.assertEqual(self.apps(), ["zen"])
        self.assertEqual(self.wanted(), ["steam", "paru-bin"])

    def test_online(self):
        self.run_hook(packages=["sunshine-app-zen", "steam", "paru-bin"], online=True, repo=("sunshine-app-zen", "steam"))
        self.assertEqual(self.apps(), ["zen"])
        self.assertEqual(self.wanted(), ["paru-bin"])

    def declaration(self, flavor):
        write(f"{self.old}/etc/sunshine/declarative.toml", "mine\n")
        write(f"{self.new}/etc/sunshine/declarative.toml", "starter\n")
        with mock.patch.object(os, "chown"):
            self.run_hook(flavor=flavor)
        return read(f"{self.new}/etc/sunshine/declarative.toml")

    def test_sirius_keeps_the_persons_declaration(self):
        self.assertEqual(self.declaration("sirius"), "mine\n")
        self.assertEqual(read(f"{self.new}/etc/sunshine/declarative.toml.new-release"), "starter\n")

    def test_sol_does_not_take_a_declaration(self):
        self.assertEqual(self.declaration("sol"), "starter\n")


if __name__ == "__main__":
    unittest.main()
