"""One class per library: how to wire a fragment in, out, and how to test it."""
import contextlib
import os
import pathlib
import re
import subprocess
import tempfile

from . import files, probes

# In /etc beside the links: a lost or rolled-back /var would leave sshd with a dangling Include.
STATE = pathlib.Path("/etc/sunshine-crypto")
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


def _with_includes(path, include, seen):
    """Text of a config file and of everything it includes, except files of ours."""
    if path in seen or not path.is_file() or (path.is_symlink() and os.readlink(path).startswith(f"{STATE}/")):
        return ""
    seen.add(path)
    text = files.without_block(path.read_bytes()).decode("utf-8", "surrogateescape")
    for match in include.finditer(text):
        for pattern in match[1].split():
            target = path.parent / pattern.strip('"')  # absolute patterns stay absolute
            found = sorted(target.parent.glob(target.name))
            for item in found:
                for one in sorted(item.iterdir()) if item.is_dir() else [item]:
                    text += "\n" + _with_includes(one, include, seen)
    return text


class Backend:
    def unchecked(self):
        """True if the library is installed but we have no tool to test it with."""
        return False

    def stale(self):
        """Why our wiring does not match the current profile, or None."""
        return None


class OpenSSH(Backend):
    """Drop-in link; the first value wins, so a low number."""

    def __init__(self, name, probe, binary, main):
        self.name, self.probe, self.binary = name, probe, binary
        self.fragment = f"{name}.conf"
        self.main = pathlib.Path(main)
        self.link = pathlib.Path(f"{main}.d/10-sunshine-crypto.conf")
        self.paths = [self.link]

    def stale(self):
        if not CURRENT.is_symlink() and self.link.is_symlink() and os.readlink(self.link).startswith(f"{STATE}/"):
            return f"{self.link} points to missing state"

    def present(self):
        return bool(probes.which(self.binary)) and self.main.exists()

    def guard(self):
        ours = self.link.is_symlink() and os.readlink(self.link).startswith(f"{STATE}/")
        if not ours and (self.link.is_symlink() or self.link.exists()):
            raise Unavailable(f"{self.link} exists and is not ours")
        return ours

    def respect(self):
        """Our first-wins drop-in would override, and could widen, the admin's own list."""
        text = _with_includes(self.main, re.compile(r"(?im)^[ \t]*include[ \t=]+(.+)$"), set())
        if re.search(r"(?im)^[ \t]*kexalgorithms[ \t=]", text):
            raise Unavailable(f"{self.main} or a file it includes already sets KexAlgorithms")

    def check_allowed(self):
        self.guard()
        self.respect()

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
        """Reload a running server; harmless if nothing changed."""
        try:
            self.probe(self.main)  # HUP with a broken configuration would stop sshd
        except probes.ProbeError as error:
            print(f"sunshine-crypto: WARNING: not reloading sshd, its configuration is broken: {error}")
            return
        try:  # a chroot or container has no systemd
            result = subprocess.run(["systemctl", "try-reload-or-restart", "sshd.service"],
                                    capture_output=True, timeout=30)
        except FileNotFoundError:
            return
        except (OSError, subprocess.TimeoutExpired) as error:
            result = error
        if getattr(result, "returncode", 1):
            print("sunshine-crypto: WARNING: could not reload sshd; restart it to apply the change")


class Block(Backend):
    """Libraries without a drop-in directory: a marked block in the system file."""

    def __init__(self, name, probe, binary, config, variables, conflict, content, library=None):
        self.name, self.probe, self.binary, self.variables = name, probe, binary, variables
        self.library = library
        self.fragment = f"{name}.conf"
        self.config = pathlib.Path(config)
        self.conflict, self.content = re.compile(conflict, re.M), content

    @property
    def paths(self):
        return [self.config.resolve()]

    def unchecked(self):
        found = self.library and any(pathlib.Path("/usr").glob(self.library))
        return bool(found) and not self.present()

    def stale(self):
        try:
            data = self.config.read_bytes() if self.config.exists() else b""
            if files.without_block(data) == data:
                return None
            if not CURRENT.is_symlink():
                return f"{self.config} still has our block"
            expected = self.content(CURRENT / self.fragment).rstrip()
        except (OSError, ValueError) as error:
            return f"{self.config}: {error}"
        if f"{files.BEGIN}\n{expected}\n{files.END}".encode() not in data.replace(b"\r\n", b"\n"):
            return f"{self.config} has a block from another profile"

    def present(self):
        return bool(probes.which(self.binary) and probes.which("openssl"))

    def _foreign(self):
        data = self.config.read_bytes() if self.config.exists() else b""
        return files.without_block(data).decode("utf-8", "surrogateescape")

    def check_allowed(self):
        include = re.compile(r"(?m)^[ \t]*\.include[ \t=]+(.+)$")
        if self.conflict.search(_with_includes(self.config, include, set())):
            raise Unavailable(f"{self.config} or a file it includes already sets its own policy")

    def wire(self):
        self.check_allowed()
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
          r"^\s*\[overrides\]", lambda fragment: fragment.read_text(), "lib*/**/libgnutls.so*"),
)
