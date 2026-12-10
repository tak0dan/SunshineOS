"""pacman reads hooks from the image while it is still empty: one that aborts on failure would stop the whole ISO build."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class ImageHooks(unittest.TestCase):
    def test_every_aborting_hook_is_left_out_of_the_image(self):
        build, devvm = (ROOT / "build.sh").read_text(), (ROOT / "tools/devvm").read_text()
        for hook in (ROOT / "overlay/system/usr/share/libalpm/hooks").glob("*.hook"):
            if "AbortOnFail" in hook.read_text():
                self.assertIn(hook.name, build)
                self.assertIn(hook.name, devvm)


if __name__ == "__main__":
    unittest.main()
