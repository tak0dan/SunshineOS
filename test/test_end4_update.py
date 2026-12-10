"""illogical-impulse is rebuilt from end-4's recipes only when they are newer than what is installed."""
import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-end4"


class End4(unittest.TestCase):
    def run_update(self, installed):
        with tempfile.TemporaryDirectory() as work:
            work = pathlib.Path(work)
            recipe = work / "up/sdata/dist-arch/illogical-impulse-widgets"
            recipe.mkdir(parents=True)
            (recipe / "PKGBUILD").write_text("recipe")
            git = ["git", "-C", str(work / "up"), "-c", "user.name=t", "-c", "user.email=t@t"]
            for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
                subprocess.run(git + args, check=True)
            fakes = {
                "pacman": f'[ "$1" = -Qq ] && echo illogical-impulse-widgets || echo "illogical-impulse-widgets {installed}"',
                "makepkg": f'[ "$1" = --printsrcinfo ] && printf "\\tpkgver = 2.0\\n\\tpkgrel = 1\\n" || echo "$*" >> {work}/built',
            }
            (work / "bin").mkdir()
            for name, body in fakes.items():
                (work / "bin" / name).write_text(f"#!/bin/sh\n{body}\n")
                (work / "bin" / name).chmod(0o755)
            env = {**os.environ, "PATH": f"{work}/bin:{os.environ['PATH']}", "XDG_CACHE_HOME": str(work / "cache"),
                   "SUNSHINE_END4_REPO": f"file://{work}/up"}
            run = subprocess.run(["bash", str(SCRIPT), "update"], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            return (work / "built").exists()

    def test_newer_recipe_is_built(self):
        self.assertTrue(self.run_update("1.0-1"))

    def test_same_or_older_recipe_is_not(self):
        self.assertFalse(self.run_update("2.0-1"))
        self.assertFalse(self.run_update("3.0-1"))


if __name__ == "__main__":
    unittest.main()
