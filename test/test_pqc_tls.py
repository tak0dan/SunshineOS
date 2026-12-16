"""Verify upstream OpenSSL's hybrid TLS default without external network access."""

import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


class OpenSSLHybridTLSTests(unittest.TestCase):
    def test_local_tls13_prefers_hybrid_group_when_supported(self):
        openssl = "openssl"
        groups = subprocess.run(
            [openssl, "list", "-tls1_3", "-tls-groups"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split(":")
        if "X25519MLKEM768" not in groups:
            self.skipTest("installed OpenSSL has no X25519MLKEM768 group")

        with tempfile.TemporaryDirectory(prefix="sunshine-pqc-tls-") as temporary:
            directory = Path(temporary)
            key = directory / "server.key"
            certificate = directory / "server.crt"
            subprocess.run(
                [
                    openssl,
                    "req",
                    "-x509",
                    "-newkey",
                    "ec",
                    "-pkeyopt",
                    "ec_paramgen_curve:prime256v1",
                    "-nodes",
                    "-keyout",
                    str(key),
                    "-out",
                    str(certificate),
                    "-subj",
                    "/CN=localhost",
                    "-days",
                    "1",
                ],
                capture_output=True,
                check=True,
            )

            with socket.socket() as reservation:
                reservation.bind(("127.0.0.1", 0))
                port = reservation.getsockname()[1]
            server = subprocess.Popen(
                [
                    openssl,
                    "s_server",
                    "-accept",
                    f"127.0.0.1:{port}",
                    "-cert",
                    str(certificate),
                    "-key",
                    str(key),
                    "-www",
                    "-quiet",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.monotonic() + 5
                while True:
                    if server.poll() is not None:
                        self.fail("OpenSSL test server exited before accepting a connection")
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                            break
                    except OSError:
                        if time.monotonic() >= deadline:
                            self.fail("OpenSSL test server did not start listening")
                        time.sleep(0.05)

                client = subprocess.run(
                    [
                        openssl,
                        "s_client",
                        "-connect",
                        f"127.0.0.1:{port}",
                        "-tls1_3",
                        "-brief",
                        "-CAfile",
                        str(certificate),
                    ],
                    input="",
                    capture_output=True,
                    text=True,
                    timeout=8,
                )
                self.assertEqual(client.returncode, 0, client.stderr)
                self.assertIn("Negotiated TLS1.3 group: X25519MLKEM768", client.stderr)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=2)


if __name__ == "__main__":
    unittest.main()
