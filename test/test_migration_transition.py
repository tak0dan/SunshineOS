"""Scratch-root experiment (no root, no network): an installed sunshine-migration 0.1.0 must be moved to
sunshine-base by the updater's unmodified `pacman -S --noconfirm sunshine-update sunshine-base`, by a plain
`pacman -Syu --noconfirm`, and a fresh install must work. Fake packages carry the real PKGBUILDs' relations."""
import shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEED = ("pacman", "makepkg", "fakeroot", "repo-add", "bash")
FILES = ["usr/lib/sunshine/migration/a", "usr/lib/sunshine/migration/b"]


def relations(pkg):
    """pkgver-pkgrel and the relation arrays of the real PKGBUILD."""
    out = subprocess.run(["bash", "-c", 'source "$1"; echo "$pkgver-$pkgrel"; for a in depends provides conflicts replaces; do '
                         'n=$a[@]; echo "$a=(${!n})"; done', "x", str(ROOT / "pkgs" / pkg / "PKGBUILD")],
                         capture_output=True, text=True, check=True).stdout.splitlines()
    return out[0], out[1:]


@unittest.skipUnless(all(shutil.which(t) for t in NEED), "needs pacman, makepkg, fakeroot, repo-add")
class MigrationTransition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = Path(tempfile.mkdtemp(prefix="migtrans-"))
        cls.pool = cls.w / "pool"
        cls.pool.mkdir()
        cls.build("sunshine-migration", "0.1.0-1", [], FILES)
        cls.build("sunshine-base", "0.9-100", [], ["usr/bin/sunshine-x"])
        cls.build("sunshine-update", "1-1", [], [])
        nv, rel = relations("sunshine-base")
        cls.new_base = nv
        # real relations; the huge real depends list is cut to the one that matters here
        rel = [r for r in rel if not r.startswith("depends=")]
        rel = [r.split("=(")[0] + "=(" + " ".join("'%s'" % x for x in r.split("=(")[1][:-1].split()) + ")" for r in rel]
        dep = [d for d in relations("sunshine-base")[1] if d.startswith("depends=")][0]
        mig = "depends=(" + " ".join("'%s'" % x for x in dep[9:-1].split() if x.startswith("sunshine-migration")) + ")"
        cls.build("sunshine-base", nv, [mig] + rel, FILES + ["usr/bin/sunshine-x"])
        mv, mrel = relations("sunshine-migration")
        cls.build("sunshine-migration", mv, mrel, [])
        pass

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.w, ignore_errors=True)

    @classmethod
    def build(cls, name, ver, rels, files, sub="pool"):
        d = cls.w / "src" / f"{name}-{ver}-{sub}"
        d.mkdir(parents=True)
        lines = [f"pkgname={name}", f"pkgver={ver.rsplit('-', 1)[0]}", f"pkgrel={ver.rsplit('-', 1)[1]}", "arch=(any)", "pkgdesc=fake"] + rels
        lines.append("package(){ :; " + "".join(f'mkdir -p "$pkgdir/{Path(f).parent}"; echo {name} > "$pkgdir/{f}"; ' for f in files) + "}")
        (d / "PKGBUILD").write_text("\n".join(lines) + "\n")
        dest = cls.w / ("pool" if sub == "pool" else "repo")
        dest.mkdir(exist_ok=True)
        subprocess.run(["makepkg", "-df", "--nocheck"], cwd=d, check=True, capture_output=True,
                       env={"PATH": "/usr/bin", "HOME": str(cls.w), "PKGDEST": str(dest), "BUILDDIR": str(cls.w / "b")})

    def system(self, name, installed):
        s = self.w / name
        for sub in ("R", "D/local", "K", "gpg", "hooks"):
            (s / sub).mkdir(parents=True)
        repo = self.w / "repo"
        repo.mkdir(exist_ok=True)
        for f in list(repo.glob("*.zst")) + list(repo.glob("sunshine.db*")):
            f.unlink()
        for f in self.pool.glob("*.zst"):
            if f"sunshine-base-{self.new_base}" in f.name or "sunshine-migration-0.2" in f.name or "sunshine-update" in f.name:
                shutil.copy(f, repo)
        (s / "pacman.conf").write_text(f"[options]\nRootDir={s}/R\nDBPath={s}/D\nCacheDir={s}/K\nLogFile={s}/log\nGPGDir={s}/gpg\n"
                                       f"HookDir={s}/hooks\nArchitecture=auto\nSigLevel=Never\n[sunshine]\nSigLevel=Never\nServer=file://{repo}\n")
        subprocess.run(["bash", "-c", f"repo-add -q {repo}/sunshine.db.tar.gz {repo}/*.pkg.tar.zst"], check=True)
        self.s = s
        if installed:
            old = [str(p) for n in ("sunshine-migration-0.1.0", "sunshine-base-0.9-100", "sunshine-update-1-1") for p in self.pool.glob(n + "*.zst")]
            self.pac("-U", "--noconfirm", *old)

    def pac(self, *a):
        return subprocess.run(["fakeroot", "--", "pacman", "--root", f"{self.s}/R", "--dbpath", f"{self.s}/D", "--config",
                               f"{self.s}/pacman.conf", "--cachedir", f"{self.s}/K", *a], capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def q(self):
        return {l.split()[0]: l.split()[1] for l in self.pac("-Q").stdout.splitlines()}

    def check_moved(self):
        q = self.q()
        self.assertEqual(q["sunshine-base"], self.new_base)
        self.assertEqual(q["sunshine-migration"], "0.2.0-1")
        o = self.pac("-Qo", f"{self.s}/R/{FILES[0]}")
        self.assertIn("sunshine-base", o.stdout)

    def test_targeted_noconfirm(self):
        self.system("targeted", True)
        self.pac("-Sy")
        r = self.pac("-S", "--noconfirm", "sunshine-update", "sunshine-base")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.check_moved()

    def test_syu_noconfirm(self):
        self.system("syu", True)
        r = self.pac("-Syu", "--noconfirm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.check_moved()

    def test_fresh_install(self):
        self.system("fresh", False)
        self.pac("-Sy")
        r = self.pac("-S", "--noconfirm", "sunshine-base")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.check_moved()


if __name__ == "__main__":
    unittest.main()
