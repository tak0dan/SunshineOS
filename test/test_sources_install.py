"""Online Calamares handoff must build packages as the new non-root account."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "profile/airootfs/usr/local/bin/sunshine-sources-install"


class SourcesInstall(unittest.TestCase):
    def run_installer(self, passwd, online=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name)
        target = base / "target"
        (target / "usr/bin").mkdir(parents=True)
        (target / "etc").mkdir()
        (target / "var/log").mkdir(parents=True)
        handoff = target / "usr/bin/sunshine-sources"
        handoff.touch()
        handoff.chmod(0o755)
        (target / "etc/passwd").write_text(passwd)
        log = base / "arch-chroot-args"
        bin_dir = base / "bin"
        bin_dir.mkdir()
        curl = bin_dir / "curl"
        curl.write_text("#!/bin/sh\n" + ("exit 0\n" if online else "exit 7\n"))
        curl.chmod(0o755)
        chroot = bin_dir / "arch-chroot"
        chroot.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGS_LOG"\n')
        chroot.chmod(0o755)
        env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", ARGS_LOG=str(log),
                   SUNSHINE_SOURCES_TIMEOUT="5")
        result = subprocess.run(["bash", str(INSTALLER), str(target)], env=env, capture_output=True, text=True, timeout=10)
        return result, log

    def test_online_install_builds_as_created_interactive_user(self):
        passwd = "root:x:0:0:root:/root:/bin/bash\ntester:x:1000:1000::/home/tester:/usr/bin/fish\n"
        result, log = self.run_installer(passwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log.read_text().splitlines(), [
            str(log.parent / "target"), "/usr/bin/sunshine-sources", "apply", "--user", "tester"
        ])

    def test_offline_install_defers_handoff_without_chroot(self):
        passwd = "root:x:0:0:root:/root:/bin/bash\ntester:x:1000:1000::/home/tester:/usr/bin/fish\n"
        result, log = self.run_installer(passwd, online=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("first update", result.stdout)
        self.assertFalse(log.exists())

    def test_missing_installer_user_never_passes_root_as_build_user(self):
        result, log = self.run_installer("root:x:0:0:root:/root:/bin/bash\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        args = log.read_text().splitlines()
        self.assertEqual(args, [str(log.parent / "target"), "/usr/bin/sunshine-sources", "apply"])


if __name__ == "__main__":
    unittest.main()
