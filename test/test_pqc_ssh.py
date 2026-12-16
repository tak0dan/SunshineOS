"""Exercise real OpenSSH hybrid KEX negotiation against an isolated local server."""

from __future__ import annotations

import getpass
import pathlib
import shutil
import socket
import subprocess
import tempfile
import time
import unittest


SSH = shutil.which("ssh")
SSHD = shutil.which("sshd")
SSH_KEYGEN = shutil.which("ssh-keygen")
HYBRID_KEX = (
    "mlkem768x25519-sha256",
    "mlkem768nistp256-sha256",
    "sntrup761x25519-sha512@openssh.com",
    "sntrup761x25519-sha512",
)


def supported_hybrid():
    if not SSH or not SSHD or not SSH_KEYGEN:
        raise unittest.SkipTest("OpenSSH client, server and keygen are required for KEX negotiation tests")
    result = subprocess.run([SSH, "-Q", "kex"], capture_output=True, text=True, check=True, timeout=5)
    supported = set(result.stdout.split())
    algorithm = next((name for name in HYBRID_KEX if name in supported), None)
    if not algorithm:
        raise unittest.SkipTest("installed OpenSSH has no hybrid KEX algorithm")
    return algorithm


class LocalOpenSSHNegotiation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kex = supported_hybrid()

    def run_exchange(self, server_kex, client_kex):
        temporary = tempfile.TemporaryDirectory(prefix="sunshine-ssh-pq-probe-")
        root = pathlib.Path(temporary.name)
        server_key, client_key = root / "server", root / "client"
        subprocess.run([SSH_KEYGEN, "-q", "-t", "ed25519", "-N", "", "-f", str(server_key)],
                       check=True, timeout=8)
        subprocess.run([SSH_KEYGEN, "-q", "-t", "ed25519", "-N", "", "-f", str(client_key)],
                       check=True, timeout=8)
        (root / "authorized_keys").write_text(client_key.with_suffix(".pub").read_text())
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        user = getpass.getuser()
        config = root / "sshd_config"
        config.write_text(
            f"Port {port}\nListenAddress 127.0.0.1\nHostKey {server_key}\nPidFile {root}/pid\n"
            f"AuthorizedKeysFile {root}/authorized_keys\nStrictModes no\nUsePAM no\n"
            f"PasswordAuthentication no\nPubkeyAuthentication yes\nPermitRootLogin yes\n"
            f"AllowUsers {user}\nKexAlgorithms {server_kex}\n"
        )
        server_log = (root / "server.log").open("w")
        server = subprocess.Popen([SSHD, "-D", "-e", "-f", str(config)],
                                  stdout=subprocess.DEVNULL, stderr=server_log)
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    server_log.flush()
                    raise AssertionError(f"sshd exited before listening: {(root / 'server.log').read_text()}")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise AssertionError("sshd did not start listening")
            return subprocess.run(
                [SSH, "-vv", "-i", str(client_key), "-o", "IdentitiesOnly=yes",
                 "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                 "-o", "BatchMode=yes", "-o", f"KexAlgorithms={client_kex}",
                 "-p", str(port), f"{user}@127.0.0.1", "true"],
                capture_output=True, text=True, timeout=8,
            )
        finally:
            server.terminate()
            try:
                server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=2)
            server_log.close()
            temporary.cleanup()

    def test_hybrid_only_peer_negotiates_and_authenticates(self):
        result = self.run_exchange(self.kex, self.kex)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"kex: algorithm: {self.kex}", result.stderr)
        self.assertIn("Authenticated to 127.0.0.1", result.stderr)

    def test_hybrid_only_client_rejects_classical_only_peer(self):
        result = self.run_exchange("curve25519-sha256", self.kex)
        self.assertNotEqual(result.returncode, 0, "hybrid-only client unexpectedly connected to classical-only peer")
        self.assertNotIn("Authenticated to 127.0.0.1", result.stderr)
        self.assertRegex(result.stderr.lower(), r"no matching key exchange method|handshake failed")


if __name__ == "__main__":
    unittest.main()
