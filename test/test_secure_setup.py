"""The installer step that turns the pepper on only when the Protection page chose it (profile/airootfs/usr/local/bin/sunshine-secure-setup)."""
import os, stat, subprocess, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "profile", "airootfs", "usr", "local", "bin", "sunshine-secure-setup")


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sss-")
        self.root = self.d + "/root"; os.makedirs(self.root + "/usr/bin")
        self.log = self.d + "/log"; self.code = self.d + "/secure-code"
        self.bin = self.d + "/bin"; os.makedirs(self.bin)
        # a chroot that is not one: runs the command with the root prefix removed from nothing (the fake sunshine-secure is called directly)
        self.w(self.bin + "/chroot", '#!/bin/sh\nshift\nexec "$@"\n')
        self.w(self.root + "/usr/bin/sunshine-secure", '#!/bin/sh\necho "args: $*  kc=$SUNSHINE_SECURE_KERNELCHECK  code=$(cat <&3)" >> %s\nexit ${FAKE_RC:-0}\n' % self.log)
        # the script calls /usr/bin/sunshine-secure inside the chroot: our fake chroot maps it to the fake one
        self.w(self.bin + "/chroot", '#!/bin/sh\nR=$1; shift\nc=$1; [ "$c" = env ] && { shift; e=$1; shift; export "$e"; c=$1; }\nshift\nexec %s/${c#/} "$@"\n' % self.root)

    def w(self, p, t):
        open(p, "w").write(t); os.chmod(p, 0o755)

    def run_it(self, rc=0):
        env = dict(os.environ, PATH=self.bin + ":" + os.environ["PATH"], SUNSHINE_SECURE_CODE_FILE=self.code, FAKE_RC=str(rc))
        return subprocess.run(["bash", SCRIPT, self.root], env=env, capture_output=True, text=True)

    def test_basic_protection_does_nothing(self):
        r = self.run_it(); self.assertEqual(r.returncode, 0); self.assertFalse(os.path.exists(self.log)); self.assertIn("basic", r.stdout)

    def test_pepper_passes_the_code_by_fd_and_removes_it(self):
        open(self.code, "w").write("ABCDCODE\n")
        r = self.run_it(); self.assertEqual(r.returncode, 0, r.stderr)
        line = open(self.log).read()
        self.assertIn("enable --yes --recovery-code-fd 3", line); self.assertIn("code=ABCDCODE", line); self.assertIn("kc=0", line)
        self.assertFalse(os.path.exists(self.code))

    def test_failure_never_fails_the_install(self):
        open(self.code, "w").write("X\n")
        r = self.run_it(rc=3); self.assertEqual(r.returncode, 0); self.assertIn("basic protection stays", r.stderr); self.assertFalse(os.path.exists(self.code))

    def test_missing_package_keeps_basic(self):
        open(self.code, "w").write("X\n"); os.unlink(self.root + "/usr/bin/sunshine-secure")
        r = self.run_it(); self.assertEqual(r.returncode, 0); self.assertIn("not in the new system", r.stderr); self.assertFalse(os.path.exists(self.code))


if __name__ == "__main__":
    unittest.main()
