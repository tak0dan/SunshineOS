"""Black-box tests of the installed command against the real tools. Containers only."""
import os
import pathlib
import shutil
import subprocess
import time
import unittest

P = pathlib.Path
CLI = "/usr/bin/sunshine-crypto"
SSH_LINK = P("/etc/ssh/ssh_config.d/10-sunshine-crypto.conf")
SSHD_LINK = P("/etc/ssh/sshd_config.d/10-sunshine-crypto.conf")
LEGACY = P("/etc/ssh/ssh_config.d/95-sunshine-pqc.conf")
STATE = P("/var/lib/sunshine-crypto")
EDITED = [P("/etc/ssh/ssh_config"), P("/etc/ssh/sshd_config"), P("/etc/ssl/openssl.cnf"), P("/etc/gnutls/config")]
HEAD = "# Managed by sunshine-crypto-profile; do not edit.\nHost *\n    KexAlgorithms "
MODERN = os.path.exists("/etc/arch-release")  # PQ TLS available


def sh(*args, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=120, **kw)


def crypto(*args):
    return sh(CLI, *args)


def kex(tool="ssh"):
    if tool == "ssh":
        out = sh("ssh", "-G", "probe.invalid")
    else:
        key = P("/tmp/hostkey")
        if not key.exists():
            sh("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
        out = sh(shutil.which("sshd"), "-T", "-h", str(key))
    assert out.returncode == 0, out.stderr
    return next(x.split()[1] for x in out.stdout.splitlines() if x.startswith("kexalgorithms")).split(",")


def is_pq(name):
    return "mlkem" in name or "sntrup" in name


@unittest.skipUnless(os.environ.get("SUNSHINE_CRYPTO_CONTAINER") == "1", "containers only")
class System(unittest.TestCase):
    def setUp(self):
        self.originals = {p: p.read_bytes() for p in EDITED if p.exists()}
        self.addCleanup(self.clean)

    def clean(self):
        for path, data in self.originals.items():
            path.write_bytes(data)
        for path in (SSH_LINK, SSHD_LINK, LEGACY):
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        shutil.rmtree(STATE, ignore_errors=True)

    def ok(self, *args):
        result = crypto(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def assert_pristine(self):
        self.assertFalse(SSH_LINK.is_symlink() or SSHD_LINK.is_symlink())
        for path, data in self.originals.items():
            self.assertEqual(path.read_bytes(), data, path)

    def drop_include(self):
        config = P("/etc/ssh/ssh_config")
        config.write_text("".join(x for x in config.read_text().splitlines(True) if not x.startswith("Include")))
        changed = config.read_bytes()
        original = self.originals[config]
        self.originals[config] = changed
        self.addCleanup(config.write_bytes, original)

    def test_default_hybrid_never_restricts_ssh(self):
        before = kex(), kex("sshd")
        self.ok("set", "hybrid")
        self.assertEqual((kex(), kex("sshd")), before)
        self.assertFalse(SSH_LINK.is_symlink() or SSHD_LINK.is_symlink())
        self.assertIn("profile: hybrid", self.ok("status"))

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_hybrid_makes_gnutls_negotiate_mlkem(self):
        self.ok("set", "hybrid")
        self.assertRegex(self.ok("status"), r"gnutls\s+preferred")

    def test_strict_client_covers_ssh_only(self):
        server = kex("sshd")
        self.ok("set", "strict-client")
        self.assertTrue(all(map(is_pq, kex())), kex())
        self.assertEqual(kex("sshd"), server)
        self.assertRegex(self.ok("status"), r"ssh\s+required")

    def test_strict_needs_confirmation(self):
        result = crypto("set", "strict")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--yes", result.stderr)
        self.assert_pristine()

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_strict_restricts_everything(self):
        self.ok("set", "strict", "--yes")
        self.assertTrue(all(map(is_pq, kex())) and all(map(is_pq, kex("sshd"))))
        status = self.ok("status")
        for backend in ("ssh", "sshd", "openssl", "gnutls"):
            self.assertRegex(status, rf"{backend}\s+required")

    @unittest.skipIf(MODERN, "needs a system without PQ TLS")
    def test_strict_refused_without_pq_tls_and_changes_nothing(self):
        result = crypto("set", "strict", "--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("openssl", result.stderr)
        self.assert_pristine()

    def test_compat_removes_pq(self):
        self.ok("set", "compat")
        self.assertFalse(any(map(is_pq, kex())), kex())
        self.ok("status")

    def test_off_restores_every_byte(self):
        for profile in ("compat", "hybrid", "strict-client"):
            self.ok("set", profile)
        self.ok("off")
        self.assert_pristine()
        self.assertFalse(STATE.exists())
        self.assertIn("profile: off", self.ok("status"))

    def test_unknown_profile(self):
        for name in ("nonsense", "..", "current", ""):
            self.assertNotEqual(crypto("set", name).returncode, 0, name)
        self.assert_pristine()

    def test_unowned_dropin_is_refused_and_kept(self):
        for create in (lambda: SSH_LINK.write_text("# mine\n"), lambda: SSH_LINK.mkdir(),
                       lambda: SSH_LINK.write_bytes(b"\xff\xfe")):
            create()
            result = crypto("set", "strict-client")
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertNotIn("Traceback", crypto("status").stderr)
            self.assertTrue(SSH_LINK.exists())
            self.ok("off")
            self.assertTrue(SSH_LINK.exists())
            SSH_LINK.rmdir() if SSH_LINK.is_dir() else SSH_LINK.unlink()

    def test_earlier_override_is_reported_and_blocks_switching(self):
        self.ok("set", "strict-client")
        override = P("/etc/ssh/ssh_config.d/01-admin.conf")
        override.write_text("KexAlgorithms curve25519-sha256\n")
        self.addCleanup(override.unlink)
        status = crypto("status")
        self.assertEqual(status.returncode, 2)
        self.assertIn("MISMATCH", status.stdout)
        self.ok("off")
        self.assertNotEqual(crypto("set", "strict-client").returncode, 0)
        self.assert_pristine()

    def test_missing_include_is_not_a_false_success(self):
        self.drop_include()
        result = crypto("set", "strict-client")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ssh", result.stderr)
        self.assert_pristine()

    def test_broken_ssh_is_reported_with_reason(self):
        LEGACY.write_text(HEAD + "gone-kex-sha256\n")
        status = crypto("status")
        self.assertEqual(status.returncode, 2)
        self.assertIn("BROKEN", status.stdout)
        self.assertIn("gone-kex-sha256", status.stdout)
        self.ok("off")
        self.assertEqual(sh("ssh", "-G", "x").returncode, 0)

    def test_migration(self):
        for algorithms, profile in (("^sntrup761x25519-sha512", "hybrid"),
                                    ("sntrup761x25519-sha512", "strict-client"),
                                    ("gone-kex-sha256", "strict-client")):
            LEGACY.write_text(HEAD + algorithms + "\n")
            self.ok("migrate")
            self.assertFalse(LEGACY.exists())
            self.assertIn(f"profile: {profile}", crypto("status").stdout)
            self.ok("off")

    def test_hand_edited_legacy_file_is_preserved(self):
        content = HEAD + "^sntrup761x25519-sha512\nHost work\n    User me\n"
        LEGACY.write_text(content)
        backup = LEGACY.with_suffix(".conf.bak")
        self.addCleanup(backup.unlink, missing_ok=True)
        self.ok("migrate")
        self.assertEqual(backup.read_text(), content)

    def test_revalidate_respects_off(self):
        self.ok("revalidate")
        self.assert_pristine()

    def test_revalidate_rewires_replaced_files(self):
        self.ok("set", "compat")
        for path, data in self.originals.items():
            path.write_bytes(data)  # a package upgrade replaced them
        self.ok("revalidate")
        self.ok("status")

    def test_revalidate_falls_back_to_hybrid(self):
        self.ok("set", "strict-client")
        self.drop_include()
        self.ok("revalidate")
        self.assertIn("profile: hybrid", crypto("status").stdout)

    def test_revalidate_leaves_state_when_system_config_is_broken(self):
        self.ok("set", "strict-client")
        config = P("/etc/ssh/ssh_config")
        config.write_text(config.read_text() + "NotAnOption yes\n")
        before = os.readlink(STATE / "current")
        self.assertNotEqual(crypto("revalidate").returncode, 0)
        self.assertEqual(os.readlink(STATE / "current"), before)
        self.assertTrue(SSH_LINK.is_symlink())

    def test_stale_temporaries_are_removed(self):
        stale = SSH_LINK.parent / ".sunshine-crypto.dead"
        stale.symlink_to("nowhere")
        self.ok("set", "compat")
        self.assertFalse(stale.is_symlink())

    def test_parallel_switches_all_succeed(self):
        procs = [subprocess.Popen([CLI, "set", p], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                 for p in ("compat", "hybrid", "strict-client") * 2]
        for proc in procs:
            self.assertEqual(proc.wait(timeout=120), 0, proc.stderr.read())
            proc.stderr.close()
        self.ok("status")
        self.assertEqual(len(list(STATE.glob("*.*"))), 1)

    def test_interrupt_leaves_a_consistent_system(self):
        for delay in (0.05, 0.1, 0.2, 0.4):
            proc = subprocess.Popen([CLI, "set", "strict-client"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(delay)
            proc.terminate()
            proc.wait(timeout=60)
            self.assertEqual(crypto("status").returncode, 0, delay)
            self.ok("off")
            self.assert_pristine()

    def test_non_root_cannot_change_but_can_read(self):
        nobody = lambda *a: sh("setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", CLI, *a)
        result = nobody("set", "compat")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("root", result.stderr)
        self.assertNotIn("Traceback", nobody("status").stderr)


if __name__ == "__main__":
    unittest.main()
