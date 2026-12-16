"""One class per library: how to wire a fragment in, out, and how to test it."""
import contextlib
import os
import pathlib
import re
import subprocess
import tempfile

from . import files, probes

STATE = pathlib.Path("/var/lib/sunshine-crypto")
CURRENT = STATE / "current"


class Unavailable(RuntimeError):
    """The system is configured in a way we will not touch."""


def directives(text):
    return [x for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]


@contextlib.contextmanager
def candidate(text):
    with tempfile.NamedTemporaryFile("w", prefix="sunshine-crypto-", errors="surrogateescape") as stream:
        stream.write(text)
        stream.flush()
        yield pathlib.Path(stream.name)


class Backend:
    def changed(self):
        """Called after a successful switch if the wiring differs."""


class OpenSSH(Backend):
    """Drop-in link; the first value wins, so a low number."""

    def __init__(self, name, probe, binary, main):
        self.name, self.probe, self.binary = name, probe, binary
        self.fragment = f"{name}.conf"
        self.main = pathlib.Path(main)
        self.link = pathlib.Path(f"{main}.d/10-sunshine-crypto.conf")
        self.paths = [self.link]

    def present(self):
        return bool(probes.which(self.binary)) and self.main.exists()

    def guard(self):
        ours = self.link.is_symlink() and os.readlink(self.link).startswith(f"{STATE}/")
        if not ours and (self.link.is_symlink() or self.link.exists()):
            raise Unavailable(f"{self.link} exists and is not ours")
        return ours

    def wire(self):
        files.link(self.link, str(CURRENT / self.fragment))

    def unwire(self):
        with contextlib.suppress(Unavailable):
            if self.guard():
                self.link.unlink()

    def check(self, fragment):
        """Level with the fragment in front of the system configuration (None: without)."""
        extra = fragment.read_text() if fragment else ""
        with candidate(f"{extra}\nInclude {self.main}\n") as config:
            return probes.level(self.probe(config))

    def effective(self):
        return probes.level(self.probe(self.main))


class Sshd(OpenSSH):
    def changed(self):
        # Reload only, and only if running; a chroot or container has no systemd.
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(["systemctl", "try-reload-or-restart", "sshd.service"], capture_output=True, timeout=30)


class Block(Backend):
    """Libraries without a drop-in directory: a marked block in the system file."""

    def __init__(self, name, probe, binary, config, variables, conflict, content):
        self.name, self.probe, self.binary, self.variables = name, probe, binary, variables
        self.fragment = f"{name}.conf"
        self.config = pathlib.Path(config)
        self.conflict, self.content = re.compile(conflict, re.M), content
        self.paths = [self.config]

    def present(self):
        return bool(probes.which(self.binary) and probes.which("openssl"))

    def _foreign(self):
        data = self.config.read_bytes() if self.config.exists() else b""
        return files.without_block(data).decode("utf-8", "surrogateescape")

    def guard(self):
        if self.conflict.search(self._foreign()):
            raise Unavailable(f"{self.config} already sets its own policy")

    def wire(self):
        self.guard()
        files.set_block(self.config, self.content(CURRENT / self.fragment))

    def unwire(self):
        files.set_block(self.config, None)

    def check(self, fragment):
        extra = fragment.read_text() if fragment else ""
        with candidate(f"{self._foreign()}\n{extra}") as config:
            return self.probe({key: value.format(config) for key, value in self.variables.items()})

    def effective(self):
        return self.probe()


BACKENDS = (
    OpenSSH("ssh", probes.ssh_kex, "ssh", "/etc/ssh/ssh_config"),
    Sshd("sshd", probes.sshd_kex, "sshd", "/etc/ssh/sshd_config"),
    # OpenSSL ignores a missing .include, so the line can never break it.
    Block("openssl", probes.openssl_level, "openssl", "/etc/ssl/openssl.cnf", {"OPENSSL_CONF": "{}"},
          r"^\s*ssl_conf\s*=", lambda fragment: f".include {fragment}"),
    # GnuTLS has no include: the block is a copy.
    Block("gnutls", probes.gnutls_level, "gnutls-cli", "/etc/gnutls/config",
          {"GNUTLS_SYSTEM_PRIORITY_FILE": "{}", "GNUTLS_SYSTEM_PRIORITY_FAIL_ON_INVALID": "1"},
          r"^\s*\[overrides\]", lambda fragment: fragment.read_text()),
)
