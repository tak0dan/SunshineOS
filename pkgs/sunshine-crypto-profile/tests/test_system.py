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
STATE = P("/etc/sunshine-crypto")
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
    return next(x.split()[1] for x in out.stdout.splitlines() if x.lower().startswith("kexalgorithms ")).split(",")


def is_pq(name):
    return "mlkem" in name or "sntrup" in name


@unittest.skipUnless(os.environ.get("SUNSHINE_CRYPTO_CONTAINER") == "1", "containers only")
class System(unittest.TestCase):
    def setUp(self):
        self.originals = {p: p.read_bytes() for p in EDITED if p.exists()}
        self.expected = dict(self.originals)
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
        for path, data in self.expected.items():
            self.assertEqual(path.read_bytes(), data, path)

    def drop_include(self):
        config = P("/etc/ssh/ssh_config")
        config.write_text("".join(x for x in config.read_text().splitlines(True) if not x.startswith("Include")))
        self.expected[config] = config.read_bytes()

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

    def web_server(self, port):
        """A web server without post-quantum key exchange, like nearly every real one (the probe host)."""
        key, crt = f"/tmp/web{port}.key", f"/tmp/web{port}.crt"
        clean = dict(os.environ, OPENSSL_CONF="/dev/null")
        sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", crt,
           "-subj", "/CN=localhost", "-days", "1", env=clean)
        server = subprocess.Popen(["openssl", "s_server", "-accept", f"127.0.0.1:{port}", "-cert", crt, "-key", key,
                                   "-groups", "x25519:secp256r1"], env=clean, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(server.communicate)
        self.addCleanup(server.kill)
        while not server.stdout.readline().startswith("ACCEPT"):
            pass
        return dict(os.environ, SUNSHINE_CRYPTO_WEB_HOSTS=f"127.0.0.1:{port}")

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_strict_that_stops_https_is_rolled_back(self):
        """B2 of research/210: strict made curl and pacman fail on every ordinary server and nothing said so."""
        env = self.web_server(4002)
        result = sh(CLI, "set", "strict", "--yes", env=env)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("HTTPS", result.stderr)
        self.assertIn("nothing changed", result.stderr)
        self.assert_pristine()
        self.assertEqual(sh(CLI, "status").stdout.splitlines()[0], "profile: off")

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_strict_can_be_forced_past_the_web_check(self):
        env = self.web_server(4003)
        result = sh(CLI, "set", "strict", "--yes", "--skip-web-check", env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_strict_confirmation_names_https_even_without_an_ssh_server(self):
        result = crypto("set", "strict")
        self.assertIn("HTTPS", result.stderr)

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

    def test_hand_edited_legacy_file_is_left_alone(self):
        content = HEAD + "^sntrup761x25519-sha512\nHost work\n    User me\n"
        LEGACY.write_text(content)
        backup = LEGACY.with_suffix(".conf.bak")
        backup.write_text("admin backup")
        self.addCleanup(backup.unlink, missing_ok=True)
        said = self.ok("migrate")
        self.assertEqual((LEGACY.read_text(), backup.read_text()), (content, "admin backup"))
        self.assertIn(str(LEGACY), said)
        self.assertIn("User me", sh("ssh", "-G", "work").stdout.replace("user ", "User "))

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

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_strict_refuses_tls12_even_when_the_program_allows_it(self):
        self.ok("set", "strict", "--yes")
        key, crt = "/tmp/k.pem", "/tmp/c.pem"
        clean = dict(os.environ, OPENSSL_CONF="/dev/null")
        sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", crt,
           "-subj", "/CN=localhost", "-days", "1", env=clean)
        server = subprocess.Popen(["openssl", "s_server", "-accept", "127.0.0.1:4001", "-cert", crt, "-key", key,
                                   "-tls1_2", "-cipher", "kRSA+AESGCM"], env=clean, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(server.communicate)
        self.addCleanup(server.kill)
        while not server.stdout.readline().startswith("ACCEPT"):
            pass
        client = sh("openssl", "s_client", "-connect", "127.0.0.1:4001", "-min_protocol", "TLSv1.2", "-brief", input="")
        self.assertNotEqual(client.returncode, 0, client.stderr)

    def refused_and_untouched(self, path, extra, profile, word):
        original = path.read_bytes()
        path.write_bytes(original + extra.encode())
        self.expected[path] = path.read_bytes()
        result = crypto("set", profile)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(word, result.stderr)
        self.assert_pristine()

    def test_admin_ssh_key_exchange_list_is_never_widened(self):
        self.refused_and_untouched(P("/etc/ssh/ssh_config"), "KexAlgorithms curve25519-sha256\n", "compat", "ssh")
        self.assertEqual(kex(), ["curve25519-sha256"])

    def test_admin_tls_policy_behind_an_include_is_never_overridden(self):
        included = P("/etc/ssl/admin.cnf")
        included.write_text("[openssl_init]\nssl_conf = a\n[a]\nsystem_default = b\n[b]\nMinProtocol = TLSv1.3\n")
        self.addCleanup(included.unlink)
        self.refused_and_untouched(P("/etc/ssl/openssl.cnf"), f".include {included}\n", "compat", "openssl")

    def test_damaged_block_keeps_admin_text_and_off_cleans_the_rest(self):
        config = P("/etc/ssl/openssl.cnf")
        self.ok("set", "compat")
        config.write_text(config.read_text().replace("# <<< sunshine-crypto <<<\n", "") + "[admin_important]\n")
        result = crypto("off")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("openssl.cnf", result.stderr)
        self.assertIn("admin_important", config.read_text())
        self.assertFalse(SSH_LINK.is_symlink())

    def test_server_is_reloaded_when_the_hook_falls_back(self):
        if not MODERN:
            self.skipTest("strict needs PQ TLS")
        stub, log = P("/usr/local/bin/systemctl"), P("/tmp/systemctl.log")
        stub.write_text(f"#!/bin/sh\necho \"$@\" >>{log}\n")
        stub.chmod(0o755)
        self.addCleanup(stub.unlink)
        self.ok("set", "strict", "--yes")
        log.unlink()
        config = P("/etc/ssl/openssl.cnf")
        config.write_text(config.read_text() + "[openssl_init]\nssl_conf = mine\n[mine]\nsystem_default = d\n[d]\nCipherString = DEFAULT\n")
        self.ok("revalidate")
        self.assertIn("profile: hybrid", crypto("status").stdout)
        self.assertIn("sshd", log.read_text())

    def test_links_into_lost_state_are_removed(self):
        self.ok("set", "strict-client")
        shutil.rmtree(STATE)
        status = crypto("status")
        self.assertEqual(status.returncode, 2, status.stdout)
        self.ok("revalidate")
        self.assert_pristine()

    def test_leftover_strict_block_is_not_healthy(self):
        if not MODERN:
            self.skipTest("strict needs PQ TLS")
        self.ok("set", "hybrid")
        config = P("/etc/gnutls/config")
        config.write_text(config.read_text().replace("+GROUP-ALL", ""))
        self.assertEqual(crypto("status").returncode, 2)
        self.ok("revalidate")
        self.ok("status")

    def test_damaged_block_shows_in_status(self):
        config = P("/etc/ssl/openssl.cnf")
        config.write_text(config.read_text() + "# >>> sunshine-crypto >>>\n")
        status = crypto("status")
        self.assertEqual(status.returncode, 2, status.stdout)
        self.assertNotIn("Traceback", status.stderr)

    def test_uncheckable_library_is_named(self):
        tool = P(shutil.which("gnutls-cli"))
        tool.rename(tool.with_suffix(".away"))
        self.addCleanup(tool.with_suffix(".away").rename, tool)
        self.ok("set", "compat")
        self.assertRegex(self.ok("set", "hybrid"), "gnutls is NOT covered")
        self.assertRegex(self.ok("status"), r"gnutls\s+uncovered")

    def test_broken_server_config_is_not_hidden_from_users(self):
        config = P("/etc/ssh/sshd_config")
        config.write_text(config.read_text() + "BogusDirective yes\n")
        result = sh("setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", CLI, "status")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("BROKEN", result.stdout)

    def test_another_user_cannot_block_changes(self):
        self.ok("set", "hybrid")
        lock = P("/run/sunshine-crypto.lock")
        self.assertEqual(lock.stat().st_mode & 0o777, 0o600)

    def test_symlinked_system_config_stays_a_symlink(self):
        config, real = P("/etc/ssl/openssl.cnf"), P("/root/real.cnf")
        real.write_bytes(config.read_bytes())
        config.unlink()
        config.symlink_to(real)
        self.addCleanup(lambda: (config.unlink(), real.unlink(), config.write_bytes(self.originals[config])))
        self.ok("set", "compat")
        self.assertTrue(config.is_symlink())
        self.assertIn(b"sunshine-crypto", real.read_bytes())
        self.ok("off")
        self.assertEqual(real.read_bytes(), self.originals[config])

    def test_non_root_cannot_change_but_can_read(self):
        nobody = lambda *a: sh("setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", CLI, *a)
        result = nobody("set", "compat")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("root", result.stderr)
        self.assertNotIn("Traceback", nobody("status").stderr)

    def stub_systemctl(self):
        stub, log = P("/usr/local/bin/systemctl"), P("/tmp/systemctl.log")
        stub.write_text(f"#!/bin/sh\necho \"$@\" >>{log}\n")
        stub.chmod(0o755)
        log.unlink(missing_ok=True)
        self.addCleanup(stub.unlink)
        return log

    def test_server_is_not_reloaded_when_nothing_of_it_changed(self):
        log = self.stub_systemctl()
        for command in (("set", "hybrid"), ("revalidate",), ("migrate",), ("off",)):
            self.ok(*command)
        self.assertFalse(log.exists(), "a pending edit of sshd_config would have been applied")

    @unittest.skipUnless(MODERN, "no PQ TLS here")
    def test_interrupt_during_cleanup_leaves_no_dangling_server_config(self):
        self.ok("set", "strict", "--yes")
        program = """
import sys
sys.path.insert(0, "/usr/lib/sunshine-crypto")
from sunshine_crypto import manager
drop = manager._drop_generations
def interrupted(**kw):
    drop(**kw)
    raise KeyboardInterrupt
manager._drop_generations = interrupted
try:
    manager.reloading(manager.revalidate)
except KeyboardInterrupt:
    pass
"""
        result = sh("python3", "-B", "-c", program)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(SSHD_LINK.is_symlink() and SSHD_LINK.exists(), "sshd includes a missing file")


if __name__ == "__main__":
    unittest.main()
