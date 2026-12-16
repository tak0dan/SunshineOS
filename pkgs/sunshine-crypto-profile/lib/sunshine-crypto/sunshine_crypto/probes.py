"""Ask the installed tools what they would really negotiate."""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile

PQ = ("mlkem", "ml-kem", "sntrup", "hqc")  # hybrid key exchange name fragments
PATH = "/usr/bin:/usr/sbin:/bin:/sbin"
HOST = "sunshine-pqc-probe.invalid"
TIMEOUT = 15


class ProbeError(RuntimeError):
    pass


def which(name):
    return shutil.which(name, path=PATH)


def is_pq(name):
    return any(part in name.lower() for part in PQ)


def level(algorithms):
    """required: only PQ; preferred: PQ first; classical: anything else."""
    if not algorithms or not is_pq(algorithms[0]):
        return "classical"
    return "required" if all(map(is_pq, algorithms)) else "preferred"


def _environment(extra=None):
    # The caller's overrides must not change what "the system" means.
    drop = ("OPENSSL_", "GNUTLS_", "SSLKEY")
    clean = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    return {**clean, "PATH": PATH, "LC_ALL": "C", **(extra or {})}


def run(args, env=None):
    try:
        result = subprocess.run(args, env=_environment(env), input="", capture_output=True,
                                text=True, errors="replace", timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ProbeError(f"{args[0]}: {error}") from error
    if result.returncode:
        lines = (result.stderr or result.stdout).strip().splitlines()
        reason = next((x for x in lines if re.search(r"(?i)bad|error|invalid|denied|no such", x)),
                      lines[0] if lines else f"exit {result.returncode}")
        raise ProbeError(f"{pathlib.Path(args[0]).name}: {reason.strip()}")
    return result.stdout + result.stderr


def _kex(output):
    for line in output.splitlines():
        if line.lower().startswith("kexalgorithms "):
            return line.split(None, 1)[1].split(",")
    raise ProbeError("no key exchange list reported")


def ssh_kex(config=None):
    extra = ["-F", str(config)] if config else []
    return _kex(run([which("ssh"), "-G", *extra, HOST]))


def sshd_kex(config):
    # A throwaway host key lets this work before any exists and without root.
    with tempfile.TemporaryDirectory(prefix="sunshine-crypto-") as temporary:
        key = pathlib.Path(temporary) / "key"
        run([which("ssh-keygen"), "-q", "-t", "ed25519", "-N", "", "-f", str(key)])
        return _kex(run([which("sshd"), "-T", "-h", str(key), "-f", str(config)]))


def _handshake(client, env, directory, server_groups=None):
    """Run one local TLS connection; return the client's report."""
    server_args = [which("openssl"), "s_server", "-accept", "127.0.0.1:0", "-naccept", "1",
                   "-cert", str(directory / "crt"), "-key", str(directory / "key")]
    if server_groups:
        server_args += ["-groups", server_groups]
    with subprocess.Popen(server_args, env=_environment({"OPENSSL_CONF": "/dev/null"}), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as server:
        try:
            for line in server.stdout:
                if line.startswith("ACCEPT "):
                    return run(client(line.rsplit(":", 1)[1].strip()), env)
            raise ProbeError("openssl: local test server did not start")
        finally:
            server.kill()


def tls_level(client, env=None):
    with tempfile.TemporaryDirectory(prefix="sunshine-crypto-") as temporary:
        directory = pathlib.Path(temporary)
        run([which("openssl"), "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
             "-keyout", str(directory / "key"), "-out", str(directory / "crt"), "-subj", "/CN=localhost",
             "-days", "1"], {"OPENSSL_CONF": "/etc/ssl/openssl.cnf"} if not env else None)
        report = _handshake(client, env, directory)
        negotiated = "\n".join(x for x in report.splitlines()
                               if re.search(r"(?i)group:|temp key:|description:", x))
        if not is_pq(negotiated):
            return "classical"
        try:
            _handshake(client, env, directory, "x25519:secp256r1:secp384r1")
        except ProbeError:
            return "required"
        return "preferred"


def openssl_level(env=None):
    return tls_level(lambda port: [which("openssl"), "s_client", "-connect", f"127.0.0.1:{port}", "-brief"], env)


def gnutls_level(env=None):
    return tls_level(lambda port: [which("gnutls-cli"), "--insecure", "-p", port, "127.0.0.1"], env)
