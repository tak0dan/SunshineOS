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
LOCK = pathlib.Path("/run/lock/sunshine-crypto.lock")
LEGACY = pathlib.Path("/etc/ssh/ssh_config.d/95-sunshine-pqc.conf")
LEGACY_BACKUP = LEGACY.with_suffix(".conf.bak")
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
    return [CURRENT, LEGACY, LEGACY_BACKUP, *(p for b in BACKENDS for p in b.paths)]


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
    elif ours:  # hand edited: keep the text, stop ssh reading it
        os.replace(LEGACY, LEGACY_BACKUP)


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


def apply(name, confirmed=False):
    if name not in profiles():
        raise ProfileError(f"unknown profile {name!r}; choose from: {', '.join(profiles())}")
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
            shutil.copytree(PROFILES / name, generation, dirs_exist_ok=True)
            generation.chmod(0o755)
            chosen = _select(generation)
            files.link(CURRENT, generation.name)
            for backend in BACKENDS:
                backend.wire() if backend in chosen else backend.unwire()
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
    except BaseException:
        shutil.rmtree(generation, ignore_errors=True)
        raise
    _drop_generations(keep=generation.name)


def reloading(action, *args):
    """Run a change, then tell a running SSH server if its settings were or are ours."""
    server = next(b for b in BACKENDS if b.name == "sshd")
    had = server.link.is_symlink()
    action(*args)
    if had or server.link.is_symlink():
        server.changed()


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
    if name is None:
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
            if backend.name == "sshd" and os.geteuid() != 0:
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
