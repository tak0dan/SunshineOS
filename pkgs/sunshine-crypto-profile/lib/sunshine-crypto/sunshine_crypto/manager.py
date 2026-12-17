"""Switching, removing, upgrading and reporting profiles."""
import os
import pathlib
import re
import shutil
import tempfile

from . import files, probes
from .backends import BACKENDS, CURRENT, STATE, Unavailable, directives

PROFILES = pathlib.Path(__file__).resolve().parents[3] / "share/sunshine-crypto/profiles"
DEFAULT = "hybrid"
LOCK = pathlib.Path("/run/sunshine-crypto.lock")
LEGACY = pathlib.Path("/etc/ssh/ssh_config.d/95-sunshine-pqc.conf")
LEGACY_MARKER = "# Managed by sunshine-crypto-profile; do not edit."


class ProfileError(RuntimeError):
    pass


def profiles():
    return sorted(p.name for p in PROFILES.iterdir() if p.is_dir())


def current():
    return os.readlink(CURRENT).rsplit(".", 1)[0] if CURRENT.is_symlink() else None


def wanted(directory, backend):
    """The level a profile fragment promises."""
    text = (directory / backend.fragment).read_text()
    return re.search(r"sunshine-crypto level: (\w+)", text)[1], text


def satisfies(level, want):
    return want == "any" or level == want or (want, level) == ("preferred", "required")


def _paths():
    return [CURRENT, LEGACY, *(p for b in BACKENDS for p in b.paths)]


def legacy_profile(content):
    """Map a file written by 0.1.x to a profile; None if it is not exactly one."""
    lines = content.splitlines()
    head = [LEGACY_MARKER, "Host *"]
    match = re.fullmatch(r" {4}KexAlgorithms (\^?)([\w.@,-]+)", lines[2]) if len(lines) == 3 else None
    if lines[:2] != head or not match:
        return None
    prefer = match[1] or any(n.startswith(("curve", "ecdh-", "diffie-")) for n in match[2].split(","))
    # Never "strict": the old profiles did not restrict the server.
    return "hybrid" if prefer else "strict-client"


def _legacy():
    """(ours, profile) for the 0.1.x drop-in."""
    if not LEGACY.is_file():
        return False, None
    content = LEGACY.read_bytes().decode("utf-8", "replace")
    return content.startswith(LEGACY_MARKER), legacy_profile(content)


def _retire_legacy():
    ours, profile = _legacy()
    if profile:
        LEGACY.unlink()
    elif ours:  # edited by the admin: theirs now, ssh keeps reading it
        print(f"sunshine-crypto: WARNING: {LEGACY} was edited by hand and is left as it is")


def _sweep():
    files.sweep({STATE, *(p.parent for p in _paths())})


def _drop_generations(keep=None):
    for directory in STATE.glob("*.*"):
        if directory.is_dir() and not directory.is_symlink() and directory.name != keep:
            shutil.rmtree(directory)


def _select(generation):
    """Backends to wire: non-inert fragments that pass on this system."""
    chosen = {}
    for backend in BACKENDS:
        want, text = wanted(generation, backend)
        if backend.unchecked() and (want != "any"):
            print(f"sunshine-crypto: WARNING: {backend.name} is NOT covered: install its command-line tool")
        if not directives(text) or not backend.present():
            continue
        try:
            backend.check_allowed()
            level = backend.check(generation / backend.fragment)
            if not satisfies(level, want):
                raise probes.ProbeError(f"would give {level}, profile needs {want}")
        except (Unavailable, probes.ProbeError) as error:
            if want != "preferred":
                raise ProfileError(f"{backend.name}: {error}; nothing changed") from error
            print(f"sunshine-crypto: skipping {backend.name}: {error}")
            continue
        chosen[backend] = want
    return chosen


def restricts_web(name):
    """True if the profile allows only post-quantum TLS for OpenSSL or GnuTLS programs: curl, pacman, Python, browsers' helpers."""
    return any(wanted(PROFILES / name, b)[0] == "required" for b in BACKENDS if b.name in ("openssl", "gnutls"))


def apply(name, confirmed=False, check_web=True):
    if name not in profiles():
        raise ProfileError(f"unknown profile {name!r}; choose from: {', '.join(profiles())}")
    if restricts_web(name) and not confirmed:
        raise ProfileError(f"{name} also stops HTTPS to every server without post-quantum key exchange, which is nearly all of "
                           "them: curl, pacman and system updates would fail. Undo with: sudo sunshine-crypto off. "
                           "If you want this anyway, repeat with --yes")
    web = probes.https_works() if check_web and restricts_web(name) else None   # None: offline or not restricted, nothing to compare
    sshd = next(b for b in BACKENDS if b.name == "sshd")
    if wanted(PROFILES / name, sshd)[0] == "required" and sshd.present() and not confirmed:
        raise ProfileError(f"{name} makes this SSH server refuse clients without post-quantum key exchange. "
                           "Check how you would get back in, then repeat with --yes")
    _sweep()
    STATE.mkdir(parents=True, exist_ok=True)
    STATE.chmod(0o755)
    # A copy, so links stay valid if the package disappears without its scripts.
    generation = pathlib.Path(tempfile.mkdtemp(prefix=f"{name}.", dir=STATE))
    try:
        with files.restoring(_paths()):
            _retire_legacy()
            for source in (PROFILES / name).iterdir():
                files.write(generation / source.name, source.read_bytes())
            generation.chmod(0o755)
            chosen = _select(generation)
            files.link(CURRENT, generation.name)
            for backend in BACKENDS:
                if backend not in chosen:
                    backend.unwire()
                    continue
                try:
                    backend.wire()
                except OSError as error:  # read-only /etc and the like
                    if chosen[backend] != "preferred":
                        raise
                    print(f"sunshine-crypto: skipping {backend.name}: {error}")
                    del chosen[backend]
            for backend, want in chosen.items():
                try:
                    level = backend.effective()
                    if not satisfies(level, want):
                        raise probes.ProbeError(f"system configuration still gives {level}; "
                                                "something overrides or does not include ours")
                except probes.ProbeError as error:
                    if want != "preferred":
                        raise ProfileError(f"{backend.name}: {error}; nothing changed") from error
                    print(f"sunshine-crypto: skipping {backend.name}: {error}")
                    backend.unwire()
            if web and not probes.https_works([web]):
                raise ProfileError(f"{name} would stop HTTPS to ordinary servers ({web} works now and would not): curl, pacman "
                                   "and updates would fail; nothing changed. Use hybrid or strict-client, or repeat with "
                                   "--skip-web-check if you accept that")
    except BaseException:
        if not (CURRENT.is_symlink() and os.readlink(CURRENT) == generation.name):  # a failed restore
            shutil.rmtree(generation, ignore_errors=True)
        raise


def _server_setting(server):
    """What our drop-in makes sshd read; None when it reads nothing of ours."""
    link = server.link
    if not link.is_symlink() or not os.readlink(link).startswith(f"{STATE}/"):
        return None
    return os.readlink(link), link.read_bytes() if link.exists() else b""


def reloading(action, *args):
    """Run a change, then reload a running SSH server if its part changed, also after a half-way failure.

    A reload also applies whatever the admin edited and did not apply yet, so not without a reason.
    """
    server = next(b for b in BACKENDS if b.name == "sshd")
    before = _server_setting(server)
    try:
        action(*args)
    finally:
        if server.present() and _server_setting(server) != before:
            server.changed()
    # Only now: until the change is through, a rollback may need the previous generation.
    if CURRENT.is_symlink():
        _drop_generations(keep=os.readlink(CURRENT))


def off():
    _sweep()
    problems = []
    for backend in BACKENDS:  # one damaged file must not keep the others configured
        try:
            backend.unwire()
        except (OSError, ValueError) as error:
            problems.append(str(error))
    _retire_legacy()
    if problems:
        raise ProfileError("; ".join(problems))
    CURRENT.unlink(missing_ok=True)
    shutil.rmtree(STATE, ignore_errors=True)


def _apply_or_default(name):
    try:
        apply(name, confirmed=True)
    except ProfileError as error:
        print(f"sunshine-crypto: WARNING: {name} no longer works here ({error}); using {DEFAULT}")
        apply(DEFAULT, confirmed=True)


def revalidate():
    """After upgrades: take our settings out, test again, put back what still works."""
    name = current()
    if name is None:  # off, or the state was lost: nothing of ours may stay behind
        for backend in BACKENDS:
            backend.unwire()
        return
    with files.restoring(_paths()):
        for backend in BACKENDS:
            backend.unwire()
        for backend in BACKENDS:
            source = PROFILES / (name if name in profiles() else DEFAULT)
            if directives(wanted(source, backend)[1]) and backend.present():
                try:
                    backend.check(None)
                except probes.ProbeError as error:
                    raise ProfileError(f"{backend.name} is broken without our settings ({error}); "
                                       "nothing changed") from error
        _apply_or_default(name if name in profiles() else DEFAULT)


def migrate():
    """First install, or coming from 0.1.x."""
    if current() is not None:
        return revalidate()
    _apply_or_default(_legacy()[1] or DEFAULT)


def status():
    """Report what is effective; the second value is False if that is not what was chosen."""
    name, healthy = current(), True
    lines = [f"profile: {name or 'off'}"]
    for backend in BACKENDS:
        stale = backend.stale()
        if stale:
            healthy = False
            lines.append(f"{backend.name:8} STALE      {stale} (run: sudo sunshine-crypto revalidate)")
        if backend.unchecked():
            lines.append(f"{backend.name:8} uncovered  its command-line tool is not installed")
        if not backend.present():
            continue
        want = "any"
        if name:
            try:
                want = wanted(CURRENT, backend)[0]
            except (OSError, TypeError):
                healthy = False
                lines.append(f"state is damaged; run: sunshine-crypto set {DEFAULT}")
        try:
            level = backend.effective()
        except probes.ProbeError as error:
            if backend.name == "sshd" and os.geteuid() != 0 and "Permission denied" in str(error):
                lines.append(f"{backend.name:8} unknown    (run as root: {error})")
                continue
            healthy = False
            lines.append(f"{backend.name:8} BROKEN     {error} (recover with: sunshine-crypto off)")
            continue
        note = ""
        if not satisfies(level, want):
            # An unmet preference only means this system cannot do it yet.
            healthy = healthy and want == "preferred"
            note = f"profile wants {want}: " + ("not protected" if want == "preferred" else "MISMATCH")
            note += " (try: sudo sunshine-crypto revalidate)"
        lines.append(f"{backend.name:8} {level:10} {note}".rstrip())
        if backend.name == "ssh" and os.geteuid() != 0:
            try:
                mine = probes.level(probes.ssh_kex())
                if mine != level:
                    lines.append(f"         {mine:10} with your ~/.ssh/config")
            except probes.ProbeError as error:
                healthy = False
                lines.append(f"         BROKEN     with your ~/.ssh/config: {error}")
    return "\n".join(lines), healthy
