import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sunshine_upgrade import files, inventory, system


def write(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def tree(root):
    out = {}
    for d, dirs, names in os.walk(root):
        rel = os.path.relpath(d, root)
        if rel.startswith(".sunshine-upgrade"):
            continue
        out[rel + "/"] = os.stat(d).st_mode & 0o777
        for n in names:
            p = os.path.join(d, n)
            out[os.path.join(rel, n)] = os.readlink(p) if os.path.islink(p) else open(p).read()
    out.pop(".sunshine-upgrade/", None)
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.w, True)
        self.journal = files.Journal(f"{self.w}/.sunshine-upgrade/journal.json")


class Aside(Base):
    def test_ext4_moves_system_keeps_home_and_undoes(self):
        for p in ("etc/os-release", "usr/bin/x", "home/alice/doc.txt", "home/sunshine/precious.txt", "lost+found/y", "root/.k"):
            write(f"{self.w}/{p}", p)
        before = tree(self.w)
        old = files.move_aside_directory(self.journal, self.w, "T")
        self.assertEqual(sorted(os.listdir(self.w)), sorted([".sunshine-upgrade", os.path.basename(old), "home", "lost+found"]))
        self.assertTrue(os.path.exists(f"{self.w}/home/sunshine/precious.txt"))
        self.assertEqual(files.undo(self.journal), [])
        self.assertEqual(tree(self.w), before)


class Merge(Base):
    def test_merge_tags_every_file_and_is_reversible(self):
        h = f"{self.w}/home"
        write(f"{h}/new/Documents/report (alice).txt", "already there")
        write(f"{h}/alice/Documents/report.txt", "A")
        write(f"{h}/alice/Documents/work/plan", "p")
        write(f"{h}/bob/Documents/report.txt", "B")
        write(f"{h}/bob/notes.tar.gz", "n")
        write(f"{h}/bob/.bashrc", "rc")
        write(f"{h}/bob/.config/app/c", "c")
        os.symlink("/etc/hostname", f"{h}/bob/link")
        os.chmod(f"{h}/alice/Documents", 0o700)
        before = tree(h)
        report = {"files": 0, "settings": 0}
        for user in ("alice", "bob"):
            files.merge_home(self.journal, f"{h}/{user}", f"{h}/new", user, None, report)
        docs = sorted(os.listdir(f"{h}/new/Documents"))
        self.assertEqual(docs, ["report (alice) 2.txt", "report (alice).txt", "report (bob).txt", "work"])
        self.assertEqual(open(f"{h}/new/Documents/report (alice).txt").read(), "already there")
        self.assertEqual(os.listdir(f"{h}/new/Documents/work"), ["plan (alice)"])
        self.assertIn("notes.tar (bob).gz", os.listdir(f"{h}/new"))
        self.assertEqual(open(f"{h}/new/Merged settings/bob/.bashrc").read(), "rc")
        self.assertEqual(os.readlink(f"{h}/new/link (bob)"), "/etc/hostname")
        self.assertFalse(os.path.exists(f"{h}/alice") or os.path.exists(f"{h}/bob"))
        self.assertEqual(report, {"files": 5, "settings": 2})
        self.assertEqual(files.undo(self.journal), [])
        self.assertEqual(tree(h), before)

    def test_never_overwrites(self):
        write(f"{self.w}/a")
        write(f"{self.w}/b", "keep")
        with self.assertRaises(files.UpgradeError):
            files.rename(self.journal, f"{self.w}/a", f"{self.w}/b")
        self.assertEqual(open(f"{self.w}/b").read(), "keep")


class Inventory(Base):
    def setUp(self):
        super().setUp()
        r = self.w
        write(f"{r}/etc/os-release", 'NAME="Sunshine OS"\nID=sunshineos\n')
        write(f"{r}/etc/passwd", "root:x:0:0::/root:/bin/bash\nalice:x:1000:1000:Alice:/home/alice:/usr/bin/fish\nsvc:x:1001:1001::/var/x:/usr/bin/nologin\n")
        write(f"{r}/etc/shadow", "alice:$6$hash:1::::::\n")
        write(f"{r}/etc/group", "wheel:x:998:alice\nalice:x:1000:\n")
        write(f"{r}/etc/fstab", "UUID=1 / btrfs subvol=@ 0 0\nUUID=2 /mnt/games ext4 defaults 0 2\nUUID=3 none swap sw 0 0\n")
        write(f"{r}/var/lib/pacman/local/steam-1/desc", "%NAME%\nsteam\n\n")
        write(f"{r}/var/lib/pacman/local/lib32-1/desc", "%NAME%\nlib32\n\n%REASON%\n1\n")
        write(f"{r}/var/lib/pacman/local/base-1/desc", "%NAME%\nbase\n\n")

    def test_describes_the_system(self):
        self.assertTrue(inventory.is_sunshine(self.w))
        users = inventory.users(self.w)
        self.assertEqual([(u["name"], u["groups"], u["hash"]) for u in users], [("alice", ["wheel"], "$6$hash")])
        self.assertEqual(inventory.package_candidates(self.w, {"base"}, {"steam"}), [{"name": "steam", "origin": "repository"}])
        self.assertEqual([r["target"] for r in inventory.extra_mounts(inventory.fstab(self.w))], ["/mnt/games"])

    def test_plan_checks(self):
        pw = f"{self.w}/pw"
        write(pw)
        os.chmod(pw, 0o600)
        install = {"users": [{"name": "alice"}], "esp": "/dev/x1"}
        good = {"new_user": "neo", "users_mode": "merge", "password_file": pw, "packages": ["steam"]}
        system.check_plan(good, install)
        for bad in ({"new_user": "alice"}, {"new_user": "root"}, {"new_user": "A b"}, {"users_mode": "wipe"}, {"packages": ["--noconfirm"]}, {"packages": ["a;rm"]}):
            with self.assertRaises(files.UpgradeError, msg=bad):
                system.check_plan({**good, **bad}, install)
        os.chmod(pw, 0o644)
        with self.assertRaises(files.UpgradeError):
            system.check_plan(good, install)


if __name__ == "__main__":
    unittest.main()
