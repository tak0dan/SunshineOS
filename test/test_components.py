"""tools/apply-components.sh in a throw-away checkout (temp directory, no root, no network: git sources come from a local file:// repository)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
SCRIPT = SRC / "tools/apply-components.sh"

MANIFEST = '''
[[component]]
id = "overlay-system"
description = "system"
kind = "tree"
default = "overlay/system"
target = "profile/airootfs"

[[component]]
id = "branding"
description = "in place"
kind = "tree"
default = "profile/airootfs/etc/calamares/branding"
target = "profile/airootfs/etc/calamares/branding"

[[component]]
id = "catalogue"
description = "file"
kind = "file"
default = "catalogue/apps.toml"
target = "profile/airootfs/usr/share/sunshine/catalogue.toml"

[[component]]
id = "sunshine-update"
description = "package"
kind = "package"
default = "pkgs/sunshine-update"

[[component]]
id = "evil"
description = "bad target"
kind = "tree"
default = "overlay/system"
target = "../outside"
'''


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "co"
        (self.root / "tools").mkdir(parents=True)
        shutil.copy(SCRIPT, self.root / "tools/apply-components.sh")
        self.w("overlay/system/etc/a.conf", "default-a")
        self.w("overlay/system/etc/b.conf", "default-b")
        self.w("profile/airootfs/etc/a.conf", "default-a")
        self.w("profile/airootfs/etc/calamares/branding/logo.txt", "orig-logo")
        self.w("profile/airootfs/etc/calamares/branding/show.qml", "orig-show")
        self.w("catalogue/apps.toml", "orig-catalogue")
        self.w("pkgs/sunshine-update/PKGBUILD", "pkgname=x")
        self.w("components.toml", MANIFEST.split("[[component]]\nid = \"evil\"")[0])
        self.src = self.tmp / "mine"
        self.w_abs(self.src / "etc/a.conf", "mine-a")
        self.w_abs(self.src / "etc/new.conf", "mine-new")

    def w(self, rel, text):
        self.w_abs(self.root / rel, text)

    def w_abs(self, p, text):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def r(self, rel):
        p = self.root / rel
        return p.read_text() if p.exists() else None

    def run_(self, *args):
        return subprocess.run(["bash", str(self.root / "tools/apply-components.sh"), *args], capture_output=True, text=True, cwd=self.tmp)

    def ok(self, *args):
        p = self.run_(*args)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def bad(self, *args):
        p = self.run_(*args)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        return p.stderr

    def snapshot(self):
        return sorted((str(f.relative_to(self.root)), f.read_text()) for f in self.root.rglob("*") if f.is_file() and "build" not in f.parts)


class Tests(Case):
    def test_list_marks_overrides(self):
        out = self.ok("list")
        self.assertIn("overlay-system", out); self.assertNotIn("* /", out)
        self.ok("set", "overlay-system", str(self.src))
        self.assertIn(f"* {self.src}", self.ok("list"))
        self.assertIn("components.local.toml", (self.root / "components.local.toml").name)

    def test_apply_tree_over_target(self):
        self.ok("set", "overlay-system", str(self.src)); self.ok("apply")
        self.assertEqual(self.r("profile/airootfs/etc/a.conf"), "mine-a")
        self.assertEqual(self.r("profile/airootfs/etc/new.conf"), "mine-new")
        self.assertEqual(self.r("overlay/system/etc/a.conf"), "default-a")   # the default tree (tracked) is never touched
        self.assertIn("applied from", self.ok("status"))

    def test_idempotent(self):
        self.ok("set", "overlay-system", str(self.src)); self.ok("apply")
        first = self.snapshot()
        self.ok("apply"); self.ok("apply")
        self.assertEqual(self.snapshot(), first)

    def test_reset_restores_everything(self):
        before = self.snapshot()
        self.ok("set", "overlay-system", str(self.src)); self.ok("set", "branding", str(self.src))
        self.ok("apply"); self.assertNotEqual(self.snapshot(), before)
        self.ok("reset", "all")
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / "components.local.toml").exists())

    def test_reset_one_keeps_others(self):
        self.ok("set", "overlay-system", str(self.src)); self.ok("set", "catalogue", str(self.tmp / "cat.toml"))
        self.w_abs(self.tmp / "cat.toml", "my-catalogue"); self.ok("apply")
        self.assertEqual(self.r("profile/airootfs/usr/share/sunshine/catalogue.toml"), "my-catalogue")
        self.ok("reset", "overlay-system")
        self.assertIsNone(self.r("profile/airootfs/etc/new.conf"))
        self.assertEqual(self.r("profile/airootfs/etc/a.conf"), "default-a")
        self.assertEqual(self.r("profile/airootfs/usr/share/sunshine/catalogue.toml"), "my-catalogue")

    def test_exclusive_removes_default_files(self):
        self.ok("set", "branding", str(self.src), "--exclusive"); self.ok("apply")
        self.assertIsNone(self.r("profile/airootfs/etc/calamares/branding/logo.txt"))
        self.assertIsNone(self.r("profile/airootfs/etc/calamares/branding/show.qml"))
        self.assertEqual(self.r("profile/airootfs/etc/calamares/branding/etc/new.conf"), "mine-new")
        self.ok("apply")   # twice: still exclusive, nothing lost
        self.ok("reset", "branding")
        self.assertEqual(self.r("profile/airootfs/etc/calamares/branding/logo.txt"), "orig-logo")
        self.assertIsNone(self.r("profile/airootfs/etc/calamares/branding/etc/new.conf"))

    def test_non_exclusive_keeps_default_files(self):
        self.ok("set", "branding", str(self.src)); self.ok("apply")
        self.assertEqual(self.r("profile/airootfs/etc/calamares/branding/logo.txt"), "orig-logo")

    def test_exclusive_overlay_removes_only_default_files(self):
        self.w("profile/airootfs/etc/generated.conf", "from-elsewhere")
        self.ok("set", "overlay-system", str(self.src), "--exclusive"); self.ok("apply")
        self.assertEqual(self.r("profile/airootfs/etc/a.conf"), "mine-a")
        self.assertEqual(self.r("profile/airootfs/etc/generated.conf"), "from-elsewhere")
        self.ok("reset", "all")

    def test_package_override_copied(self):
        pk = self.tmp / "upd"; self.w_abs(pk / "PKGBUILD", "pkgname=mine"); self.w_abs(pk / "src/junk", "x"); self.w_abs(pk / "run.sh", "r")
        self.w("pkgs/sunshine-update/sunshine-update-src.tar.zst", "fresh"); self.w_abs(pk / "sunshine-update-src.tar.zst", "stale")
        self.ok("set", "sunshine-update", str(pk)); self.ok("apply")
        self.assertEqual(self.r("build/pkgs-override/sunshine-update/sunshine-update-src.tar.zst"), "fresh")   # staged tarball of the checkout wins
        self.assertEqual(self.r("build/pkgs-override/sunshine-update/PKGBUILD"), "pkgname=mine")
        self.assertEqual(self.r("build/pkgs-override/sunshine-update/run.sh"), "r")
        self.assertIsNone(self.r("build/pkgs-override/sunshine-update/src/junk"))
        self.assertEqual(self.r("pkgs/sunshine-update/PKGBUILD"), "pkgname=x")
        self.ok("reset", "sunshine-update")
        self.assertFalse((self.root / "build/pkgs-override/sunshine-update").exists())

    def test_package_without_pkgbuild_rejected(self):
        (self.tmp / "empty").mkdir(); self.ok("set", "sunshine-update", str(self.tmp / "empty"))
        self.assertIn("no PKGBUILD", self.bad("apply"))

    def test_path_command(self):
        self.assertEqual(self.ok("path", "catalogue").strip(), str(self.root / "catalogue/apps.toml"))
        self.ok("set", "catalogue", str(self.tmp / "c.toml"))
        self.assertEqual(self.ok("path", "catalogue").strip(), str(self.tmp / "c.toml"))

    def test_changed_file_is_kept_on_reset(self):
        self.ok("set", "overlay-system", str(self.src)); self.ok("apply")
        (self.root / "profile/airootfs/etc/a.conf").write_text("hand edited")
        p = self.run_("reset", "all")
        self.assertEqual(p.returncode, 0); self.assertIn("changed since apply", p.stderr)
        self.assertEqual(self.r("profile/airootfs/etc/a.conf"), "hand edited")

    def test_git_source_pinned(self):
        g = self.tmp / "repo"; self.w_abs(g / "etc/a.conf", "from-git")
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        for c in (["init", "-q", "-b", "main"], ["add", "."], ["commit", "-q", "-m", "x"], ["tag", "v1"]):
            subprocess.run(["git", "-C", str(g), *c], check=True, env=env, capture_output=True)
        self.ok("set", "overlay-system", f"git+file://{g}#v1"); self.ok("apply")
        self.assertEqual(self.r("profile/airootfs/etc/a.conf"), "from-git")
        self.assertTrue(list((self.root / "cache/components").glob("overlay-system-*/.git")))
        self.ok("reset", "all")

    def test_validation_changes_nothing(self):
        self.ok("set", "overlay-system", str(self.src)); self.ok("apply")
        # a second, broken entry: unknown id
        (self.root / "components.local.toml").write_text((self.root / "components.local.toml").read_text() + '\n[[component]]\nid = "nope"\nsource = "/x"\n')
        snap = self.snapshot()
        self.assertIn("unknown id", self.bad("apply"))
        self.assertEqual(self.snapshot(), snap)
        self.assertIn("unknown id", self.bad("set", "nope", "/x"))

    def test_missing_source_rejected_without_change(self):
        self.ok("set", "overlay-system", str(self.src)); self.ok("apply")
        self.ok("set", "overlay-system", str(self.tmp / "does-not-exist")); snap = self.snapshot()
        self.assertIn("not a directory", self.bad("apply"))
        self.assertEqual(self.snapshot(), snap)

    def test_traversal_rejected(self):
        for s in ("../etc", "a/../../b", "git+https://x/y.git#../x", "git+https://x/y.git", "git+https://x/y.git#-bad", "git+ftp://x/y#v1", "git+https://x/y.git#a b", "-rf"):
            self.bad("set", "overlay-system", s)
        self.assertFalse((self.root / "components.local.toml").exists())

    def test_target_outside_profile_rejected(self):
        self.w("components.toml", MANIFEST)   # has the component "evil" with target ../outside
        self.assertIn("relative target", self.bad("list"))
        self.w("components.toml", MANIFEST.replace('../outside', 'profile/../../x').split("[[component]]\nid = \"evil\"")[0] + '[[component]]\nid = "evil"\ndescription = "x"\nkind = "tree"\ndefault = "overlay/system"\ntarget = "profile/../../x"\n')
        self.assertIn("relative target", self.bad("list"))
        self.w("components.toml", MANIFEST.split("[[component]]\nid = \"evil\"")[0] + '[[component]]\nid = "evil"\ndescription = "x"\nkind = "tree"\ndefault = "overlay/system"\ntarget = "etc/passwd"\n')
        self.assertIn("outside profile/", self.bad("list"))
        self.w("components.toml", MANIFEST.split("[[component]]\nid = \"evil\"")[0] + '[[component]]\nid = "evil"\ndescription = "x"\nkind = "tree"\ndefault = "/etc"\ntarget = "profile/x"\n')
        self.assertIn("bad default", self.bad("list"))

    def test_exclusive_only_for_trees(self):
        self.assertIn("trees only", self.bad("set", "catalogue", str(self.tmp / "c.toml"), "--exclusive"))

    def test_symlink_target_escape_rejected(self):
        outside = self.tmp / "outside"; outside.mkdir()
        shutil.rmtree(self.root / "profile/airootfs/etc/calamares")
        (self.root / "profile/airootfs/etc/calamares").symlink_to(outside)
        self.w_abs(self.root / "x", "")   # placeholder
        self.w("components.toml", MANIFEST.split("[[component]]\nid = \"evil\"")[0].replace('default = "profile/airootfs/etc/calamares/branding"', 'default = "overlay/system"'))
        self.ok("set", "branding", str(self.src))
        self.assertIn("outside profile/", self.bad("apply"))
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
