"""The system tools drop end-4 packages from the managed list and keep everything else."""
import os, pathlib, subprocess, tempfile, tomllib, unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/share/sunshine/migrations/0022-end4-not-managed.sh"


class NotManaged(unittest.TestCase):
    def test_only_end4_entries_go(self):
        with tempfile.TemporaryDirectory() as root:
            f = pathlib.Path(root, "usr/share/sunshine/preinstalled.toml")
            f.parent.mkdir(parents=True)
            block = '[[package]]\nname = "{}"\ngit = "g"\n\n'
            f.write_text("# header\n\n" + "".join(block.format(n) for n in ("sunshine-a", "illogical-impulse-x", "sunshine-b")))
            for _ in range(2):
                subprocess.run(["bash", str(SCRIPT)], env={**os.environ, "SUNSHINE_ROOT": root}, check=True, capture_output=True)
            self.assertEqual([p["name"] for p in tomllib.loads(f.read_text())["package"]], ["sunshine-a", "sunshine-b"])


if __name__ == "__main__":
    unittest.main()
