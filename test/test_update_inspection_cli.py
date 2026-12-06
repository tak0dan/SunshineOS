"""Read-only health and rescue modes should reach the Evolution Engine."""
import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "profile/airootfs/usr/local/bin/sunshine-update"


class UpdateInspectionCLI(unittest.TestCase):
    def test_health_and_rescue_are_forwarded_to_the_engine(self):
        for mode in ("--health", "--rescue"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as td:
                root = pathlib.Path(td)
                bindir = root / "bin"
                bindir.mkdir()
                calls = root / "calls"
                calls.touch()
                sudo = bindir / "sudo"
                sudo.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$CALLS"\n')
                sudo.chmod(0o755)
                engine = bindir / "sunshine-evolve"
                engine.write_text("#!/bin/sh\nexit 99\n")
                engine.chmod(0o755)

                result = subprocess.run(
                    [str(WRAPPER), mode, "--fixture", "clean-arch"],
                    env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", CALLS=str(calls)),
                    capture_output=True,
                    text=True,
                    check=False,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls.read_text().splitlines(), ["sunshine-evolve", mode, "--fixture", "clean-arch"])


if __name__ == "__main__":
    unittest.main()
