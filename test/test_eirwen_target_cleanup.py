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
            protected = {root / "run", root / "sys", root / "home"}

            eirwen_target.clear_target(root, mounted, protected)

            self.assertEqual({path.name for path in root.iterdir()}, {"boot", "home", "run", "sys"})
            self.assertTrue((root / "boot/efi").is_dir())
            self.assertFalse((root / "boot/efi/EFI/BOOT/BOOTX64.EFI").exists())
            self.assertTrue((root / "home").is_dir())
            self.assertEqual((root / "home/tester/.config/arch").read_text(), "old system")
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
            escaped_root = str(root).replace(" ", r"\040")
            escaped_child = str(child).replace(" ", r"\040")
            line = f"41 1 8:2 / {escaped_root} rw - ext4 /dev/vda2 rw\n"
            line += f"42 1 8:1 / {escaped_child} rw - vfat /dev/vda1 rw\n"
            line += "43 1 0:1 / /proc rw - proc proc rw\n"

            mounts = eirwen_target.mountpoints_under(root, line)

            self.assertEqual(mounts, {root, child})

    def test_mountinfo_does_not_invent_a_mount_for_an_unmounted_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "target"
            root.mkdir()
            mounts = eirwen_target.mountpoints_under(root, "42 1 8:1 / / rw - ext4 /dev/vda1 rw\n")
            self.assertEqual(mounts, set())
            with self.assertRaises(ValueError):
                eirwen_target.clear_target(root, mounts, set())

    def test_refuses_a_filesystem_root(self):
        with self.assertRaises(ValueError):
            eirwen_target.clear_target(pathlib.Path("/"), {pathlib.Path("/")}, set())

    def test_refuses_symlink_root_and_noncanonical_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root = base / "target"
            root.mkdir()
            alias = base / "alias"
            alias.symlink_to(root, target_is_directory=True)
            for unsafe in (alias, root / ".." / "target"):
                with self.assertRaises(ValueError):
                    eirwen_target.clear_target(unsafe, {root}, set())

    def test_refuses_protected_mount_outside_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "target"
            root.mkdir()
            outside = pathlib.Path(tmp) / "outside"
            with self.assertRaises(ValueError):
                eirwen_target.clear_target(root, {root}, {outside})


if __name__ == "__main__":
    unittest.main()
