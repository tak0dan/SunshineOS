"""The fixed vocabulary of changes. Each kind has prepare (save what undo needs, decide the outcome), apply, verify (observe the
postcondition) and undo. apply and undo can be repeated after an interruption at any point.
"""
from __future__ import annotations

import hashlib
import json
import os

from . import ledger as ledger_mod
from . import restore
from .merge import three_way, validate
from .packages import Blocked
from .util import StateError, read_bytes, remove, safe_target, sha256_bytes, snapshot_file, write_atomic


class Action:
    kind = ""

    def __init__(self, ctx, tx, spec):
        self.ctx, self.tx, self.spec, self.id = ctx, tx, spec, spec["id"]

    def prepare(self) -> dict:
        return {}

    def apply(self, prep: dict, interrupted: bool) -> None:
        raise NotImplementedError

    def verify(self, prep: dict) -> str:
        raise NotImplementedError

    def guard(self, prep: dict) -> None:
        """Before repeating an interrupted apply: refuse when someone else changed the object in between."""

    def undo(self, prep: dict) -> None:
        pass


# ------------------------------------------------------------------------------------------------------------- restore point
class RestorePoint(Action):
    kind = "restorepoint"

    def _where(self):
        return os.path.join(self.tx.dir, "restore")

    def apply(self, prep, interrupted):
        snap = "unavailable"
        if self.ctx.snapshots.available():
            if not self.ctx.snapshots.create(f"before Sunshine release {self.spec['serial']}"):
                raise StateError("the restore point could not be made: nothing is changed")
            snap = "made"
        elif self.spec.get("need_snapshot"):
            raise StateError("no file-system restore point is available and this update needs one")
        info = restore.create_boot_copy(self.ctx.root, self._where())
        info.update(snapshot=snap, packages=self.ctx.pacman.installed())
        self.tx.write_extra("restore-info.json", info)

    def verify(self, prep):
        info = self.tx.read_extra("restore-info.json")
        meta = self.tx.read_extra("restore/boot.json")
        if not info or meta is None:
            return "the restore point is not complete"
        try:
            restore.verify_boot_copy(self._where(), meta["files"])
        except StateError as e:
            return str(e)
        return ""

    def undo(self, prep):
        extra = restore.restore_boot_copy(self.ctx.root, self._where())
        if extra:
            self.tx.note("boot files added by the update are left in place: " + ", ".join(extra[:10]))


# ------------------------------------------------------------------------------------------------------------- packages
class Packages(Action):
    kind = "packages"

    def prepare(self):
        return {"before": self.ctx.pacman.installed(), "db_errors": self.ctx.pacman.db_errors()}

    def scope(self):
        """Names this action may have changed. Undo never touches anything else the person did in between."""
        plan = self.spec["plan"]
        return {w["name"] for w in plan["packages"]} | set(plan["conflicts"])

    def apply(self, prep, interrupted):
        self.ctx.pacman.check_lock(self.tx.clear_stale_lock)
        self.ctx.pacman.apply(self.tx.dir, self.spec["plan"], self.spec["replace_conflicts"], interrupted)

    def verify(self, prep):
        p = self.ctx.pacman
        have = p.installed()
        wanted = self.spec["plan"]["packages"]
        for w in wanted:
            if w["name"] not in have or p.vercmp(have[w["name"]], w["version"]) < 0:
                return f"{w['name']} is {have.get(w['name'], 'not installed')}, expected {w['version']}"
        missing = p.unsatisfied(self.spec["require"])
        if missing:
            return f"required packages are not installed: {', '.join(missing)}"
        new_errors = set(p.db_errors()) - set(prep["db_errors"])
        if new_errors:
            return f"the package database has new errors: {sorted(new_errors)[0]}"
        broken = p.missing_files([w["name"] for w in wanted])
        if broken:
            return f"installed files are missing: {broken[0]}"
        return boot_complete(self.ctx.root) if wanted else ""

    def undo(self, prep):
        p = self.ctx.pacman
        p.check_lock(self.tx.clear_stale_lock)
        have, before, scope = p.installed(), prep["before"], self.scope()
        back, lost = [], []
        for name, version in before.items():
            # a package that disappeared (replaced, or removed by the transaction) comes back too
            if have.get(name) != version and (name in scope or name not in have):
                archive = p.cached(name, version)
                (back if archive else lost).append(archive or f"{name} {version}")
        if lost:
            raise StateError("these old packages are not in the cache, restore the file-system snapshot instead: " + ", ".join(lost[:8]))
        if back:
            p.install_files(back)
        added = sorted((set(p.installed()) - set(before)) & scope)
        if added:
            p.remove(added)
        now = p.installed()
        wrong = {n for n, v in before.items() if n in scope and now.get(n) != v}
        if wrong:
            raise StateError("packages still differ after the downgrade: " + ", ".join(sorted(wrong)[:8]))


def boot_complete(root: str) -> str:
    """Every installed kernel has its image and initramfs in /boot (checked only for systems that use that layout)."""
    modules = os.path.join(root, "usr/lib/modules")
    preset_dir = os.path.join(root, "etc/mkinitcpio.d")
    if not os.path.isdir(modules):
        return ""
    for version in sorted(os.listdir(modules)):
        base = (read_bytes(os.path.join(modules, version, "pkgbase")) or b"").decode().strip()
        if not base or not os.path.isfile(os.path.join(preset_dir, base + ".preset")):
            continue
        for name in (f"vmlinuz-{base}", f"initramfs-{base}.img"):
            path = os.path.join(root, "boot", name)
            if not os.path.isfile(path) or os.path.getsize(path) == 0:
                return f"/boot/{name} is missing or empty"
    return ""


class RemovePackages(Packages):
    kind = "remove_packages"

    def scope(self):
        return set(self.spec["names"])

    def apply(self, prep, interrupted):
        self.ctx.pacman.check_lock(self.tx.clear_stale_lock)
        present = [n for n in self.spec["names"] if n in self.ctx.pacman.installed()]
        if present:
            self.ctx.pacman.remove(present)

    def verify(self, prep):
        left = [n for n in self.spec["names"] if n in self.ctx.pacman.installed()]
        return f"still installed: {', '.join(left)}" if left else ""


# ------------------------------------------------------------------------------------------------------------- files
class Write(Action):
    """Base of everything that changes one file: prepare decides the exact new content and keeps the old one."""

    def decide(self, local: bytes | None) -> dict:
        """-> {"outcome", "content": bytes|None, "delete": bool, "side": bytes|None, "ledger": dict|None, "drop": bool,
               "save_old": bool}"""
        raise NotImplementedError

    def path(self) -> str:
        return self.spec["path"]

    def full(self) -> str:
        return safe_target(self.ctx.root, self.path())

    def _current(self):
        s = snapshot_file(self.full())
        if s["kind"] not in ("absent", "file"):
            raise StateError(f"{self.path()} is not a regular file: refusing to change it")
        return s

    def preview(self) -> dict:
        self._current()
        return self.decide(read_bytes(self.full()))

    def prepare(self):
        pre = self._current()
        local = read_bytes(self.full())
        d = self.decide(local)
        prep = {"outcome": d["outcome"], "pre": pre, "ledger": d.get("ledger"), "drop": d.get("drop", False)}
        if pre["kind"] == "file":
            prep["pre_blob"] = self.tx.store(local)
            if d.get("save_old"):
                self.tx.save_for_person(self.path(), local)
        if d.get("delete"):
            prep["post"] = {"kind": "absent"}
        elif d.get("content") is not None and d["content"] != local:
            mode = int(self.spec["mode"], 8) if self.spec.get("mode") else pre.get("mode", 0o644)
            prep["post"] = {"kind": "file", "sha256": self.tx.store(d["content"]), "mode": mode,
                            "uid": pre.get("uid", os.geteuid()), "gid": pre.get("gid", os.getegid())}
        else:
            prep["post"] = pre
        if d.get("side") is not None:
            side = safe_target(self.ctx.root, self.path() + ".sunshine-new")
            prep["side"] = {"sha256": self.tx.store(d["side"]), "existed": os.path.lexists(side)}
            if os.path.isfile(side):
                prep["side"]["old"] = self.tx.store(read_bytes(side))
        return prep

    def apply(self, prep, interrupted):
        post = prep["post"]
        if post != prep["pre"]:
            if post["kind"] == "absent":
                remove(self.full())
            else:
                write_atomic(self.full(), self.tx.load(post["sha256"]), post["mode"], (post["uid"], post["gid"]))
        if "side" in prep:
            write_atomic(self.full() + ".sunshine-new", self.tx.load(prep["side"]["sha256"]), 0o600)

    def guard(self, prep):
        now = self._current()
        if not (same(now, prep["pre"]) or same(now, prep["post"])):
            raise Blocked(f"{self.path()} was changed while the update was interrupted: copy your change somewhere safe and roll back")

    def verify(self, prep):
        if not same(self._current(), prep["post"]):
            return f"{self.path()} does not have the expected content"
        if "side" in prep and snapshot_file(self.full() + ".sunshine-new").get("sha256") != prep["side"]["sha256"]:
            return f"{self.path()}.sunshine-new was not written"
        return ""

    def undo(self, prep):
        now = self._current()
        pre, post = prep["pre"], prep["post"]
        if not same(now, pre):
            if not same(now, post) and now["kind"] == "file":
                self.tx.save_for_person(self.path(), read_bytes(self.full()))
                self.tx.note(f"{self.path()} had been changed after the update; that version is saved")
            if pre["kind"] == "absent":
                remove(self.full())
            else:
                write_atomic(self.full(), self.tx.load(prep["pre_blob"]), pre["mode"], (pre["uid"], pre["gid"]))
        if "side" in prep:
            side = self.full() + ".sunshine-new"
            if "old" in prep["side"]:
                write_atomic(side, self.tx.load(prep["side"]["old"]), 0o600)
            elif not prep["side"]["existed"] and snapshot_file(side).get("sha256") == prep["side"]["sha256"]:
                remove(side)


def same(a: dict, b: dict) -> bool:
    return a["kind"] == b["kind"] and a.get("sha256") == b.get("sha256")


def result(outcome, content=None, ledger=None, **more):
    return {"outcome": outcome, "content": content, "ledger": ledger, **more}


class ShipFile(Write):
    kind = "file"

    def decide(self, local):
        f, led = self.spec["file"], self.ctx.ledger
        path, cls = f["path"], f["class"]
        entry = led.file(path)
        if path in ledger_mod.overrides(self.ctx.config_dir) or cls == "user" or (entry and entry["class"] == "user"):
            return result("user-owned", ledger={"class": "user"})
        if self.ctx.handed_over(path):                    # sunshine-handoff gave this component to its mainstream package
            return result("handed-over")
        new = self.tx.payload(f["sha256"])
        digest = f["sha256"]
        mine = {"class": cls, "base": digest}
        if cls == "seed-once":
            if entry:
                return result("seeded-before", ledger=entry)
            if local is None:
                return result("created", new, mine)
            return result("kept-local", ledger=mine)
        problem = validate(f["validator"], new)
        if problem:
            raise StateError(f"the release ships a broken {path}: {problem}")
        base = entry.get("base") if entry else None
        local_sha = None if local is None else sha256_bytes(local)
        if local is None:
            if entry and cls == "managed":
                return result("removed-by-you", ledger=mine)
            return result("created", new, mine)
        if local_sha == digest:
            return result("unchanged", new, mine)
        if local_sha in f["known"] or local_sha == base:        # untouched since an earlier Sunshine release
            return result("updated", new, mine)
        if cls == "distro":
            return result("replaced-modified", new, mine, save_old=True)
        conflict = result("conflict", ledger={"class": cls, "base": base, "conflict": digest}, side=new)
        if base is None:
            return conflict
        outcome, content = three_way(self.ctx.ledger_blob(base, self.tx), local, new, f["validator"])
        if outcome == "conflict":
            return conflict
        return result(outcome, content, mine)


class DropFile(Write):
    kind = "file_tombstone"

    def decide(self, local):
        t, entry = self.spec["file"], self.ctx.ledger.file(self.spec["file"]["path"])
        if t["path"] in ledger_mod.overrides(self.ctx.config_dir) or (entry and entry["class"] == "user"):
            return result("user-owned")
        if local is None:
            return result("already-gone", drop=True)
        digest = sha256_bytes(local)
        if digest in t["known"] or (entry and entry.get("base") == digest):
            return result("removed", delete=True, drop=True)
        return result("kept-modified", ledger={"class": "user"})      # changed by the person: it is theirs now


def edit_set_key(text: str, key: str, value: str, section: str | None, sep: str) -> str:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    current, hits, end_of_section = None, [], None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            current = s[1:-1]
        if section is None or current == section:
            end_of_section = i
            if not s.startswith(("#", ";", "[")) and "=" in s and s.split("=", 1)[0].strip() == key:
                hits.append(i)
    new = f"{key}{sep}{value}"
    if hits:
        for i in hits:
            indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
            if lines[i].split("=", 1)[1].strip() != value:
                lines[i] = indent + new
    elif section is None:
        first_section = next((i for i, x in enumerate(lines) if x.strip().startswith("[")), None)
        lines.insert(len(lines) if first_section is None else first_section, new)
    elif end_of_section is None:
        lines += [f"[{section}]", new]
    else:
        lines.insert(end_of_section + 1, new)
    return "\n".join(lines) + "\n"


def key_values(text: str, key: str, section: str | None) -> list[str]:
    current, out = None, []
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            current = s[1:-1]
        elif (section is None or current == section) and not s.startswith(("#", ";")) and "=" in s and s.split("=", 1)[0].strip() == key:
            out.append(s.split("=", 1)[1].strip())
    return out


class Edit(Write):
    """set_key and replace_line. An edit that finds nothing to edit FAILS (or is reported as skipped when marked optional)."""
    kind = "edit"

    def path(self):
        return self.spec["step"]["path"]

    def decide(self, local):
        s = self.spec["step"]
        if self.path() in ledger_mod.overrides(self.ctx.config_dir):
            return result("user-owned")
        if local is None and not s.get("create"):
            if s.get("optional"):
                return result("skipped-no-file")
            raise StateError(f"step {s['id']}: {s['path']} does not exist")
        try:
            text = (local or b"").decode()
        except UnicodeDecodeError:
            raise StateError(f"step {s['id']}: {s['path']} is not a text file") from None
        if s["type"] == "set_key":
            new = edit_set_key(text, s["key"], s["value"], s.get("section"), s.get("separator", "="))
            values = key_values(new, s["key"], s.get("section"))
            if not values or any(v != s["value"].strip() for v in values):
                raise StateError(f"step {s['id']}: the edit of {s['path']} would not take effect")
        else:
            lines = text.split("\n")
            if s["match"] in lines:
                new = "\n".join(s["replacement"] if x == s["match"] else x for x in lines)
            elif s["replacement"] in lines:
                new = text
            elif s.get("optional"):
                return result("skipped-no-match")
            else:
                raise StateError(f"step {s['id']}: the line to replace is not in {s['path']} (not guessing)")
        if new == text or (local is not None and new.rstrip("\n") == text.rstrip("\n")):
            return result("already-set")
        return result("edited", new.encode())


class MakeDir(Action):
    kind = "mkdir"

    def full(self):
        return safe_target(self.ctx.root, self.spec["step"]["path"])

    def prepare(self):
        path, missing = self.full(), []
        while not os.path.lexists(path):
            missing.append(path)
            path = os.path.dirname(path)
        if not os.path.isdir(path):
            raise StateError(f"{path} is not a directory")
        return {"created": missing}

    def apply(self, prep, interrupted):
        for path in reversed(prep["created"]):
            if not os.path.isdir(path):
                os.mkdir(path, 0o755)
        if prep["created"]:
            os.chmod(self.full(), int(self.spec["step"]["mode"], 8))

    def verify(self, prep):
        return "" if os.path.isdir(self.full()) else f"{self.spec['step']['path']} is not a directory"

    def undo(self, prep):
        for path in prep["created"]:
            if os.path.isdir(path) and not os.listdir(path):
                os.rmdir(path)


class Unit(Action):
    kind = "unit"

    def _enabled(self):
        return self.ctx.units.is_enabled(self.spec["step"]["name"])

    def prepare(self):
        state = self._enabled()
        if state is None:
            raise StateError(f"the unit {self.spec['step']['name']} does not exist")
        return {"was": state}

    def apply(self, prep, interrupted):
        self.ctx.units.set(self.spec["step"]["name"], self.spec["step"]["enabled"])

    def verify(self, prep):
        want = self.spec["step"]["enabled"]
        return "" if self._enabled() is want else f"{self.spec['step']['name']} is not {'enabled' if want else 'disabled'}"

    def undo(self, prep):
        self.ctx.units.set(self.spec["step"]["name"], prep["was"])
        if self._enabled() is not prep["was"]:
            raise StateError(f"{self.spec['step']['name']} could not be put back")


KINDS = {c.kind: c for c in (RestorePoint, Packages, RemovePackages, ShipFile, DropFile, Edit, MakeDir, Unit)}


def step_digest(step: dict) -> str:
    return hashlib.sha256(json.dumps(step, sort_keys=True).encode()).hexdigest()
