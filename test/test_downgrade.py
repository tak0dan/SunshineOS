"""sunshine-downgrade: cache first, then the Arch Linux Archive; signature checked; boot-critical packages need --force."""
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, put, stub, run

TOOL = BIN / "sunshine-downgrade"


class Downgrade(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.calls = Path(self.d, "calls")
        stub(self.d, "id", "echo 0")
        stub(self.d, "pacman", f'echo "pacman $*" >> {self.calls}\ncase "$1" in -Q) [ "$2" = foo ] || [ "$2" = linux ] || exit 1; echo "$2 2.0-1";; esac')
        stub(self.d, "pacman-key", f'echo "pacman-key $*" >> {self.calls}\n[ ! -f {self.d}/badsig ]')
        stub(self.d, "sunshine-snapshot", f'echo "snapshot $*" >> {self.calls}')
        self.archive = Path(self.d, "archive")
        # curl stub: a directory listing, or copy a file from the fake archive
        stub(self.d, "curl", f'''for a; do last=$a; done
case "$last" in */) printf '<a href="%s">x</a>\\n' $(ls {self.archive}/f/foo 2>/dev/null | sed 's/:/%3A/') ;;
  *) f={self.archive}/f/foo/$(basename "$last" | sed 's/%3A/:/'); [ -f "$f" ] || exit 22
     out=; while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done; cp "$f" "$out" ;; esac''')

    def cache(self, *names):
        for n in names:
            put(Path(self.d, "var/cache/pacman/pkg", n), "x")

    def arch(self, *names):
        for n in names:
            put(self.archive / "f/foo" / n, "x")

    def go(self, *args, answer="", env=None):
        return run(self.d, [TOOL, *args], input=answer, env={"SUNSHINE_ARCHIVE_URL": "https://archive.test/packages", **(env or {})})

    def log(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def test_cache_lists_newest_first_and_a_similar_name_is_not_a_match(self):
        self.cache("foo-1.0-1-x86_64.pkg.tar.zst", "foo-1.10-1-x86_64.pkg.tar.zst", "foo-bar-9.9-1-x86_64.pkg.tar.zst", "foo-1.0-1-x86_64.pkg.tar.zst.sig")
        r = self.go("foo", answer="\n")
        self.assertLess(r.stdout.index("1.10-1"), r.stdout.index("1.0-1"))
        self.assertNotIn("9.9", r.stdout)
        self.assertNotIn("-U", self.log())

    def test_not_installed_refuses(self):
        r = self.go("nothere", "1.0-1", "--yes")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("-U", self.log())

    def test_boot_critical_needs_force(self):
        self.cache("linux-1.0-1-x86_64.pkg.tar.zst")
        self.assertNotEqual(self.go("linux", "1.0-1", "--yes").returncode, 0)
        self.assertNotIn("-U", self.log())
        self.assertEqual(self.go("linux", "1.0-1", "--yes", "--force").returncode, 0)
        self.assertIn("-U", self.log())

    def test_packages_pacman_and_boot_itself_depend_on_need_force_too(self):
        # break-7: openssl, libarchive, util-linux, kmod, cryptsetup ... were not on the list, and a wrong version breaks pacman or the initramfs
        stub(self.d, "pacman", f'echo "pacman $*" >> {self.calls}\ncase "$1" in -Q) echo "$2 2.0-1";; esac')
        for name in ("openssl", "libarchive", "util-linux", "util-linux-libs", "kmod", "cryptsetup", "btrfs-progs", "e2fsprogs", "gnupg", "sudo"):
            with self.subTest(name):
                self.cache(f"{name}-1.0-1-x86_64.pkg.tar.zst")
                r = self.go(name, "1.0-1", "--yes")
                self.assertNotEqual(r.returncode, 0)
                self.assertNotIn("-U", self.log())

    def test_yes_with_version_installs_the_cached_file_after_a_restore_point(self):
        self.cache("foo-1.0-1-x86_64.pkg.tar.zst")
        r = self.go("foo", "1.0-1", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        log = self.log().splitlines()
        self.assertLess(next(i for i, l in enumerate(log) if l.startswith("snapshot create")), next(i for i, l in enumerate(log) if l.startswith("pacman -U")))
        self.assertTrue(any(l.startswith("pacman -U") and "foo-1.0-1-x86_64.pkg.tar.zst" in l for l in log))
        self.assertIn("pacman -S foo", r.stdout)

    def test_no_answer_installs_nothing(self):
        self.cache("foo-1.0-1-x86_64.pkg.tar.zst")
        self.assertNotEqual(self.go("foo", answer="").returncode, 0)
        self.assertNotIn("-U", self.log())

    def test_picking_a_number_asks_before_installing(self):
        self.cache("foo-1.0-1-x86_64.pkg.tar.zst")
        r = self.go("foo", answer="1\nn\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("-U", self.log())
        self.assertEqual(self.go("foo", answer="1\ny\n").returncode, 0)
        self.assertIn("-U", self.log())

    def test_archive_fallback_with_a_good_signature(self):
        self.arch("foo-1:1.5-1-x86_64.pkg.tar.zst", "foo-1:1.5-1-x86_64.pkg.tar.zst.sig")
        r = self.go("foo", "1:1.5-1", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pacman-key --verify", self.log())
        self.assertIn("pacman -U", self.log())

    def test_bad_signature_refuses(self):
        self.arch("foo-1.5-1-x86_64.pkg.tar.zst", "foo-1.5-1-x86_64.pkg.tar.zst.sig")
        Path(self.d, "badsig").write_text("")
        self.assertNotEqual(self.go("foo", "1.5-1", "--yes").returncode, 0)
        self.assertNotIn("pacman -U", self.log())

    def test_missing_signature_refuses(self):
        self.arch("foo-1.5-1-x86_64.pkg.tar.zst")
        self.assertNotEqual(self.go("foo", "1.5-1", "--yes").returncode, 0)
        self.assertNotIn("pacman -U", self.log())

    def test_ignore_is_added_once(self):
        self.cache("foo-1.0-1-x86_64.pkg.tar.zst")
        conf = Path(self.d, "etc/pacman.conf")
        put(conf, "[options]\nIgnorePkg = bar\n\n[core]\n")
        for _ in range(2):
            self.assertEqual(self.go("foo", "1.0-1", "--yes", "--ignore").returncode, 0)
        self.assertEqual(conf.read_text().count("foo"), 1)
        self.assertIn("IgnorePkg = bar foo", conf.read_text())


if __name__ == "__main__":
    unittest.main()
