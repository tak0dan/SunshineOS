import importlib.util
import pathlib
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "overlay/system/usr/local/lib/sunshine/eirwen_target.py"
SPEC = importlib.util.spec_from_file_location("eirwen_target", SCRIPT)
eirwen_target = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(eirwen_target)


class EirwenTargetCleanup(unittest.TestCase):
    def test_removes_arch_tree_and_cleans_data_mounts_but_preserves_live_mounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "target"
            for name in ("etc/passwd", "var/lib/pacman/local/db", "boot/vmlinuz-linux",
                         "boot/efi/EFI/BOOT/BOOTX64.EFI", "home/tester/.config/arch",
                         "run/live-marker", "sys/live-marker"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("old system")
            mounted = {root, root / "boot/efi", root / "home", root / "run", root / "sys"}
            protected = {root / "run", root / "sys"}

            eirwen_target.clear_target(root, mounted, protected)

            self.assertEqual({path.name for path in root.iterdir()}, {"boot", "home", "run", "sys"})
            self.assertTrue((root / "boot/efi").is_dir())
            self.assertFalse((root / "boot/efi/EFI/BOOT/BOOTX64.EFI").exists())
            self.assertTrue((root / "home").is_dir())
            self.assertFalse((root / "home/tester/.config/arch").exists())
            self.assertEqual((root / "run/live-marker").read_text(), "old system")
            self.assertEqual((root / "sys/live-marker").read_text(), "old system")

    def test_never_follows_a_symlink_out_of_the_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root, outside = base / "target", base / "outside"
            root.mkdir()
            outside.mkdir()
            sentinel = outside / "keep"
            sentinel.write_text("keep")
            (root / "escape").symlink_to(outside, target_is_directory=True)

            eirwen_target.clear_target(root, {root}, set())

            self.assertEqual(sentinel.read_text(), "keep")
            self.assertFalse((root / "escape").exists())

    def test_mountinfo_decodes_escaped_target_paths_and_ignores_outside_mounts(self):
        with tempfile.TemporaryDirectory(prefix="eirwen target ") as tmp:
            root = pathlib.Path(tmp)
            child = root / "boot/efi"
            escaped_child = str(child).replace(" ", r"\040")
            line = f"42 1 8:1 / {escaped_child} rw - vfat /dev/vda1 rw\n"
            line += "43 1 0:1 / /proc rw - proc proc rw\n"

            mounts = eirwen_target.mountpoints_under(root, line)

            self.assertEqual(mounts, {root, child})

    def test_refuses_a_filesystem_root(self):
        with self.assertRaises(ValueError):
            eirwen_target.clear_target(pathlib.Path("/"), {pathlib.Path("/")}, set())


if __name__ == "__main__":
    unittest.main()
