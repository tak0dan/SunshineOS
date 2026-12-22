"""Probe TLS 1.3 hybrid defaults and fail-closed group negotiation locally."""

import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


def run_tls13_probe(server_groups=None, client_groups=None):
    groups = subprocess.run(
        ["openssl", "list", "-tls1_3", "-tls-groups"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.lower().split(":")
    required = {"x25519", "x25519mlkem768"}
    if not required.issubset(groups):
        raise unittest.SkipTest("installed OpenSSL lacks a group needed for the TLS 1.3 probe")

    with tempfile.TemporaryDirectory(prefix="sunshine-pqc-tls-") as temporary:
        directory = Path(temporary)
        key, certificate = directory / "server.key", directory / "server.crt"
        subprocess.run(
            [
                "openssl", "req", "-x509", "-newkey", "ec",
                "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                "-keyout", str(key), "-out", str(certificate),
                "-subj", "/CN=localhost", "-days", "1",
            ],
            capture_output=True,
            check=True,
            timeout=8,
        )
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        address = f"127.0.0.1:{port}"
        server_args = [
            "openssl", "s_server", "-accept", address, "-tls1_3",
            "-cert", str(certificate), "-key", str(key), "-www", "-quiet",
        ]
        if server_groups:
            server_args.extend(["-groups", server_groups])
        server = subprocess.Popen(server_args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 5
            while True:
                if server.poll() is not None:
                    error = server.stderr.read() if server.stderr else ""
                    raise AssertionError(f"OpenSSL test server exited before listening: {error}")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise AssertionError("OpenSSL test server did not start listening")
                    time.sleep(0.05)

            client_args = [
                "openssl", "s_client", "-connect", address, "-tls1_3",
                "-brief", "-CAfile", str(certificate),
            ]
            if client_groups:
                client_args.extend(["-groups", client_groups])
            return subprocess.run(
                client_args, input="", capture_output=True, text=True, timeout=8,
            )
        finally:
            server.terminate()
            try:
                server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=2)
            if server.stderr:
                server.stderr.close()


class OpenSSLHybridTLSTests(unittest.TestCase):
    def test_local_tls13_prefers_hybrid_group_when_supported(self):
        client = run_tls13_probe()
        self.assertEqual(client.returncode, 0, client.stderr)
        self.assertIn("Negotiated TLS1.3 group: X25519MLKEM768", client.stderr)

    def test_hybrid_only_client_fails_against_classical_only_server(self):
        client = run_tls13_probe(server_groups="X25519", client_groups="X25519MLKEM768")
        self.assertNotEqual(client.returncode, 0, "TLS must fail when no group is shared")
        self.assertNotIn("Negotiated TLS1.3 group:", client.stderr)
        self.assertRegex(client.stderr.lower(), r"handshake failure|no suitable key share")


if __name__ == "__main__":
    unittest.main()
