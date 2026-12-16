"""Pure logic and file handling, on temporary directories only."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib/sunshine-crypto"))
from sunshine_crypto import files, manager, probes  # noqa: E402


class Levels(unittest.TestCase):
    def test_classification(self):
        for names, level in (
            ("mlkem768x25519-sha256,sntrup761x25519-sha512", "required"),
            ("mlkem768x25519-sha256,curve25519-sha256", "preferred"),
            ("curve25519-sha256,mlkem768x25519-sha256", "mixed"),
            ("curve25519-sha256", "classical"),
        ):
            self.assertEqual(probes.level(names.split(",")), level, names)


class Legacy(unittest.TestCase):
    head = "# Managed by sunshine-crypto-profile; do not edit.\nHost *\n    KexAlgorithms "

    def test_every_released_format_maps_to_a_profile(self):
        for algorithms, profile in (
            ("^mlkem768x25519-sha256", "hybrid"),
            ("mlkem768x25519-sha256,curve25519-sha256", "hybrid"),  # pkgrel 3-4 prefer-hybrid
            ("mlkem768x25519-sha256,sntrup761x25519-sha512", "strict-client"),
        ):
            self.assertEqual(manager.legacy_profile(self.head + algorithms + "\n"), profile)

    def test_hand_edited_file_is_not_recognised(self):
        self.assertIsNone(manager.legacy_profile(self.head + "x\nHost work\n    User me\n"))


class Files(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = pathlib.Path(temporary.name)
        self.path = self.dir / "f"

    def test_block_is_added_once_and_removed_exactly(self):
        for original in ("", "a\n", "a\nb"):
            self.path.write_text(original)
            files.set_block(self.path, "x = 1")
            files.set_block(self.path, "x = 2")
            self.assertEqual(self.path.read_text().count(files.BEGIN), 1)
            self.assertIn("x = 2", self.path.read_text())
            files.set_block(self.path, None)
            self.assertEqual(self.path.read_text().rstrip("\n"), original.rstrip("\n"))

    def test_damaged_markers_are_never_cut(self):
        for damaged in (f"{files.BEGIN}\nkeep\n", f"{files.BEGIN}\n{files.BEGIN}\nkeep\n{files.END}\n"):
            self.path.write_text(damaged)
            for text in (None, "x"):
                with self.assertRaises(ValueError):
                    files.set_block(self.path, text)
            self.assertEqual(self.path.read_text(), damaged)

    def test_block_keeps_non_utf8_bytes_and_mode(self):
        self.path.write_bytes(b"caf\xe9\n")
        self.path.chmod(0o600)
        files.set_block(self.path, "x")
        files.set_block(self.path, None)
        self.assertEqual(self.path.read_bytes(), b"caf\xe9\n")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_block_follows_symlinks_and_crlf(self):
        real = self.dir / "real"
        real.write_bytes(b"a\n")
        self.path.symlink_to(real)
        files.set_block(self.path, "x")
        self.assertTrue(self.path.is_symlink())
        real.write_bytes(real.read_bytes().replace(b"\n", b"\r\n"))
        files.set_block(self.path, None)
        self.assertEqual(real.read_bytes(), b"a\r\n")

    def test_failed_restore_still_restores_the_rest(self):
        first, second = self.dir / "sub" / "first", self.path
        first.parent.mkdir()
        first.write_text("1")
        second.write_text("2")
        with self.assertRaises(OSError):
            with files.restoring([first, second]):
                second.write_text("changed")
                first.unlink()
                first.parent.rmdir()
                first.parent.write_text("in the way")
                raise KeyboardInterrupt
        self.assertEqual(second.read_text(), "2")

    def test_lock_gives_up_instead_of_hanging(self):
        with files.locked(self.path):
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(OSError):
                with files.locked(self.path, timeout=0.2):
                    pass

    def test_restore_on_interrupt(self):
        link, gone = self.dir / "link", self.dir / "gone"
        self.path.write_text("old")
        link.symlink_to("target")
        with self.assertRaises(KeyboardInterrupt):
            with files.restoring([self.path, link, gone]):
                files.write(self.path, b"new")
                link.unlink()
                files.link(gone, "x")
                raise KeyboardInterrupt
        self.assertEqual(self.path.read_text(), "old")
        self.assertEqual(str(link.readlink()), "target")
        self.assertFalse(gone.is_symlink())


if __name__ == "__main__":
    unittest.main()
