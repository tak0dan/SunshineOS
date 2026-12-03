"""The target state: what a current Sunshine OS looks like. Data only: there is no field that carries a command or a script.

Releases are cumulative. A release describes the whole target, plus tombstones for what earlier releases shipped, so a system of any age
goes to the newest release in one step.
"""
from __future__ import annotations

import json
import re

from . import ENGINE_VERSION, FORMAT
from .util import StateError

HEX64 = re.compile(r"[0-9a-f]{64}")
FINGERPRINT = re.compile(r"[0-9A-F]{40}")
PACKAGE = re.compile(r"[a-z0-9@_+][a-z0-9@._+-]{0,127}")
UNIT = re.compile(r"[A-Za-z0-9@:_.\\-]{1,200}\.(service|timer|socket|path|mount|target)")
STEP_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,80}")
FILE_CLASSES = ("distro", "managed", "seed-once", "user")
VALIDATORS = ("", "json", "toml", "ini", "shell")
FORBIDDEN = ("/proc", "/sys", "/dev", "/run", "/home", "/root", "/var/lib/pacman", "/var/lib/sunshine/state", "/etc/shadow", "/etc/passwd",
             "/etc/group", "/etc/gshadow", "/etc/sunshine/state", "/usr/share/sunshine-state")
STEP_FIELDS = {
    "unit": ({"name", "enabled"}, set()),
    "set_key": ({"path", "key", "value"}, {"section", "separator", "create"}),
    "replace_line": ({"path", "match", "replacement"}, {"optional"}),
    "mkdir": ({"path"}, {"mode"}),
}


def _need(cond, message):
    if not cond:
        raise StateError(f"invalid release: {message}")


def _path(value, what):
    _need(isinstance(value, str) and value.startswith("/") and "\n" not in value and "\0" not in value, f"{what}: not an absolute path")
    parts = value.split("/")[1:]
    _need(all(p not in ("", ".", "..") for p in parts), f"{what}: {value!r} is not in normal form")
    _need(not any(value == f or value.startswith(f + "/") for f in FORBIDDEN), f"{what}: releases may not touch {value}")


def version_tuple(v: str):
    _need(isinstance(v, str) and re.fullmatch(r"\d+(\.\d+)*", v) is not None, f"bad version {v!r}")
    return tuple(int(x) for x in v.split("."))


def _only(obj, allowed, what):
    _need(isinstance(obj, dict), f"{what} must be an object")
    extra = set(obj) - set(allowed)
    _need(not extra, f"{what}: unknown field(s) {sorted(extra)}")       # an unknown field may carry a requirement we would ignore


def parse(data: bytes) -> dict:
    try:
        m = json.loads(data.decode())
    except (ValueError, UnicodeDecodeError) as e:
        raise StateError(f"the release description is unreadable: {e}") from None
    _need(isinstance(m, dict), "not an object")
    _need(m.get("format") == FORMAT, f"format {m.get('format')!r} is not supported by this engine (update sunshine-evolution first)")
    _need(version_tuple(m.get("min_engine", "0")) <= version_tuple(ENGINE_VERSION),
          f"it needs engine {m.get('min_engine')}, this is {ENGINE_VERSION}: update sunshine-evolution first")
    _only(m, ("format", "min_engine", "channel", "serial", "release", "issued", "expires", "keys", "packages", "files", "file_tombstones",
              "steps", "limits"), "release")
    _need(isinstance(m.get("serial"), int) and not isinstance(m["serial"], bool) and m["serial"] > 0, "serial must be a positive integer")
    _need(isinstance(m.get("channel"), str) and m["channel"], "channel is missing")
    _need(isinstance(m.get("release"), str) and m["release"], "release name is missing")
    for k in ("issued", "expires"):
        _need(isinstance(m.get(k), int) and m[k] > 0, f"{k} must be a Unix time")
    _need(m["expires"] > m["issued"], "expires is not after issued")

    keys = m.get("keys")
    _only(keys, ("accepted", "revoked", "files"), "keys")
    _need(isinstance(keys.get("accepted"), list) and keys["accepted"], "keys.accepted is empty")
    for fp in keys["accepted"] + keys.get("revoked", []):
        _need(isinstance(fp, str) and FINGERPRINT.fullmatch(fp) is not None, f"bad fingerprint {fp!r}")
    _need(not set(keys["accepted"]) & set(keys.get("revoked", [])), "a key is both accepted and revoked")
    for digest in keys.get("files", []):
        _need(HEX64.fullmatch(str(digest)) is not None, "bad key file digest")

    pk = m.setdefault("packages", {})
    _only(pk, ("required", "default", "tombstones"), "packages")
    for group in ("required", "default"):
        for n in pk.setdefault(group, []):
            _need(isinstance(n, str) and PACKAGE.fullmatch(n) is not None, f"bad package name {n!r}")
    for t in pk.setdefault("tombstones", []):
        _only(t, ("name", "replaced_by", "since", "reason"), "package tombstone")
        _need(PACKAGE.fullmatch(str(t.get("name", ""))) is not None, "bad tombstone name")
        _need(t.get("replaced_by") is None or PACKAGE.fullmatch(str(t["replaced_by"])) is not None, "bad replacement name")
    dead = {t["name"] for t in pk["tombstones"]}
    _need(not dead & set(pk["required"] + pk["default"]), "a package is both wanted and tombstoned")

    seen = set()
    for f in m.setdefault("files", []):
        _only(f, ("path", "class", "sha256", "mode", "known", "validator", "overrides_package"), "file")
        _path(f.get("path"), "file")
        _need(f["path"] not in seen, f"{f['path']} is listed twice")
        seen.add(f["path"])
        _need(f.get("class") in FILE_CLASSES, f"{f['path']}: unknown class {f.get('class')!r}")
        if f["class"] != "user":
            _need(HEX64.fullmatch(str(f.get("sha256", ""))) is not None, f"{f['path']}: bad sha256")
        _need(f.setdefault("mode", "644") in ("644", "755", "600", "640", "700", "440", "444"), f"{f['path']}: mode {f['mode']} not allowed")
        _need(f.setdefault("validator", "") in VALIDATORS, f"{f['path']}: unknown validator")
        for k in f.setdefault("known", []):
            _need(HEX64.fullmatch(str(k)) is not None, f"{f['path']}: bad known digest")
    for t in m.setdefault("file_tombstones", []):
        _only(t, ("path", "known", "since", "reason"), "file tombstone")
        _path(t.get("path"), "file tombstone")
        _need(t["path"] not in seen, f"{t['path']} is both shipped and tombstoned")
        seen.add(t["path"])
        for k in t.setdefault("known", []):
            _need(HEX64.fullmatch(str(k)) is not None, f"{t['path']}: bad known digest")

    ids = set()
    for s in m.setdefault("steps", []):
        _need(isinstance(s, dict) and STEP_ID.fullmatch(str(s.get("id", ""))) is not None, "a step has no valid id")
        _need(s["id"] not in ids, f"step id {s['id']} is used twice")
        ids.add(s["id"])
        kind = s.get("type")
        _need(kind in STEP_FIELDS, f"step {s['id']}: unknown type {kind!r}")
        need, optional = STEP_FIELDS[kind]
        _only(s, need | optional | {"id", "type", "when_package", "when_path"}, f"step {s['id']}")
        _need(need <= set(s), f"step {s['id']}: missing {sorted(need - set(s))}")
        if "path" in s:
            _path(s["path"], f"step {s['id']}")
        if kind == "unit":
            _need(UNIT.fullmatch(str(s["name"])) is not None and isinstance(s["enabled"], bool), f"step {s['id']}: bad unit")
        for k in ("key", "value", "match", "replacement", "section", "separator"):
            if k in s:
                _need(isinstance(s[k], str) and "\n" not in s[k] and "\0" not in s[k], f"step {s['id']}: {k} must be one line")
        if kind == "set_key":
            _need(s["key"].strip() == s["key"] != "" and s.get("separator", "=") in ("=", " = "), f"step {s['id']}: bad key or separator")
        if kind == "replace_line":
            _need(s["match"] != s["replacement"], f"step {s['id']}: match equals replacement")
        if kind == "mkdir":
            _need(s.setdefault("mode", "755") in ("755", "700", "750"), f"step {s['id']}: bad mode")

    distro = {f["path"] for f in m["files"] if f["class"] == "distro"}
    for s in m["steps"]:
        _need(not (s["type"] in ("set_key", "replace_line") and s["path"] in distro),
              f"step {s['id']} edits a distro file: ship the new content instead (the next update would undo the edit)")

    limits = m.setdefault("limits", {})
    _only(limits, ("root_free_mb", "boot_free_mb", "esp_free_mb"), "limits")
    for k, v in (("root_free_mb", 2048), ("boot_free_mb", 200), ("esp_free_mb", 50)):
        _need(isinstance(limits.setdefault(k, v), int) and limits[k] >= 0, f"limits.{k} is invalid")
    return m


def payload_digests(m: dict) -> list[str]:
    out = {f["sha256"] for f in m["files"] if f["class"] != "user"} | set(m["keys"].get("files", []))
    return sorted(out)
