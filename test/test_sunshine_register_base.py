import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "overlay/system/usr/local/bin/sunshine-register-base"


class RegisterBase(unittest.TestCase):
    def test_eirwen_does_not_run_arch_package_registration_or_spkg(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp)
            backend = path / "installer-backend"
            backend.write_text("nixos\n")
            calls = path / "calls"
            bin_dir = path / "bin"
            bin_dir.mkdir()
            for name in ("pacman", "spkg"):
                tool = bin_dir / name
                tool.write_text(f"#!/bin/sh\necho {name} >> {calls}\n")
                tool.chmod(0o755)
            env = dict(os.environ, SUNSHINE_BACKEND_RECORD=str(backend), SUNSHINE_PKG_DIR=str(path / "no-pkgs"), PATH=f"{bin_dir}:/usr/bin:/bin")

            result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("uses NixOS packages", result.stdout)
            self.assertFalse(calls.exists())


if __name__ == "__main__":
    unittest.main()
