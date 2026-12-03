"""Where a signed release comes from: explicit source, last-known-good, mirrors, channels.conf.

choose() only reads and verifies; it never writes. remember() records the source after a successful commit.
"""
from __future__ import annotations

import os
import re
import urllib.parse

from . import engine, manifest
from .util import StateError, read_bytes, write_atomic

NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
MAX_TARGET = 4 << 20
MAX_SIG = 1 << 20


def read_conf(path) -> dict:
    out = {}
    try:
        with open(path, "rb") as f:
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return out
    for line in text.splitlines():
        if not line or line.lstrip().startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        if NAME.fullmatch(name) is None:
            continue
        out[name] = value
    return out


def _acceptable(source) -> bool:
    if not isinstance(source, str) or not source or '\n' in source or '\0' in source:
        return False
    parsed = urllib.parse.urlparse(source)
    if parsed.scheme == 'https':
        return bool(parsed.netloc)
    if parsed.scheme == 'file':
        return bool(parsed.path)
    if parsed.scheme == '':
        return source.startswith('/') and not source.startswith('//')
    return False


def candidates(ctx, explicit=None) -> list[str]:
    if explicit is not None:
        return [explicit]

    found = []

    raw = read_bytes(os.path.join(ctx.state_dir, "last-good"))
    if raw:
        for line in raw.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if line:
                found.append(line)
                break

    try:
        lines = open(os.path.join(ctx.config_dir, "source"), "rb").read().decode("utf-8", "replace").splitlines()
    except OSError:
        lines = []

    for line in lines:
        line = line.strip()
        if line and not line.startswith("#"):
            found.append(line)

    url = read_conf(os.path.join(ctx.root, "usr/share/sunshine/channels.conf")).get("SUNSHINE_STATE_URL", "").strip()
    if url:
        found.append(url)

    out = []
    seen = set()
    rejected = []

    for source in found:
        if not _acceptable(source):
            rejected.append(source)
            continue
        if source not in seen:
            seen.add(source)
            out.append(source)

    if not out:
        detail = ""
        if rejected:
            detail = " (rejected: " + ", ".join(rejected[:3]) + ": only https://, file:// and absolute paths are accepted)"
        raise StateError("no release source is configured" + detail)

    return out


def _short_reason(exc) -> str:
    text = " ".join(str(exc).split())
    return text[:200] if text else exc.__class__.__name__


def choose(ctx, cands, channel=None, allow_expired=False, now=None, prefer_newest=False) -> str:
    failures = []
    best = None
    for where in cands:
        try:
            src = engine.Source(where)
            data = src.get('target.json', MAX_TARGET)
            signature = src.get('target.json.sig', MAX_SIG)
            m = manifest.parse(data)
            ctx.trust.verify(m, data, signature, channel, now=now, allow_expired=allow_expired)
        except Exception as e:
            failures.append((where, _short_reason(e)))
            continue
        if not prefer_newest:
            return where
        if best is None or m['serial'] > best[0]:
            best = (m['serial'], where)
    if best is not None:
        return best[1]
    if not failures:
        raise StateError('no release source is configured: nothing to try')
    raise StateError(
        'no release source could be used:\n'
        + '\n'.join('  %s: %s' % (where, reason) for where, reason in failures)
    )


def remember(ctx, source) -> None:
    if (
        not isinstance(source, str)
        or not source
        or "\n" in source
        or "\r" in source
        or "\0" in source
    ):
        raise StateError("a release source must be one non-empty line")
    write_atomic(
        os.path.join(ctx.state_dir, "last-good"),
        (source + "\n").encode(),
        0o644,
    )


def resolve_source(ctx, explicit=None, **kw) -> str:
    return choose(ctx, candidates(ctx, explicit), **kw)
