"""Stacks, who wins, and the preview / apply / undo cycle.

A stack is a named group of programs with its own settings. Stacks are ordered: when two stacks set the same thing for the
same program, the one higher in the list wins.
"""
from __future__ import annotations

import json
import os
import shutil
import time

from . import backends
from .catalogue import Catalogue, UnisonError, config_home

DEFAULT = {"version": 1, "stacks": [{"name": "Desktops", "enabled": True, "members": ["hyprland", "plasma", "xfce"], "settings": {}}]}


class Engine:
    def __init__(self, catalogue=None):
        self.catalogue = catalogue or Catalogue()
        self.backends = backends.make()
        self.path = os.path.join(config_home(), "sunshine-unison", "stacks.json")
        self.history_dir = os.path.join(backends.state_home(), "history")
        self.config = self.load()

    # ---------------------------------------------------------------- the stacks
    def load(self):
        text = backends.read_text(self.path)
        if not text:
            return json.loads(json.dumps(DEFAULT))
        try:
            data = json.loads(text)
            assert isinstance(data["stacks"], list)
            return data
        except (ValueError, KeyError, AssertionError, TypeError):
            raise UnisonError(f"{self.path} is damaged; fix or remove it") from None

    def save(self):
        backends.atomic_write(self.path, json.dumps(self.config, indent=2) + "\n")

    @property
    def stacks(self):
        return self.config["stacks"]

    def stack(self, name):
        for s in self.stacks:
            if s["name"] == name:
                return s
        raise UnisonError(f"no stack called {name}")

    def add_stack(self, name, members=()):
        name = name.strip()
        if not name or len(name) > 60 or any(s["name"] == name for s in self.stacks):
            raise UnisonError("a stack needs a new name")
        self.stacks.append({"name": name, "enabled": True, "members": [], "settings": {}})
        for m in members:
            self.add_member(name, m)
        self.save()

    def remove_stack(self, name):
        self.stacks.remove(self.stack(name))
        self.save()

    def rename_stack(self, name, new):
        new = new.strip()
        if not new or len(new) > 60 or any(s["name"] == new for s in self.stacks):
            raise UnisonError("a stack needs a new name")
        self.stack(name)["name"] = new
        self.save()

    def move_stack(self, name, position):
        """position 0 is the top: the highest priority."""
        s = self.stack(name)
        self.stacks.remove(s)
        self.stacks.insert(max(0, min(int(position), len(self.stacks))), s)
        self.save()

    def enable_stack(self, name, enabled):
        self.stack(name)["enabled"] = bool(enabled)
        self.save()

    def add_member(self, name, member, position=None):
        if member not in self.catalogue.adapters:
            raise UnisonError(f"unknown program: {member}")
        members = self.stack(name)["members"]
        if member not in members:
            members.insert(len(members) if position is None else position, member)
        self.save()

    def remove_member(self, name, member):
        members = self.stack(name)["members"]
        if member in members:
            members.remove(member)
        self.save()

    def move_member(self, member, source, target):
        self.stack(target)
        if member not in self.stack(source)["members"]:
            raise UnisonError(f"{member} is not in {source}")
        self.add_member(target, member)
        if source != target:
            self.remove_member(source, member)

    def set(self, name, key, value):
        self.stack(name)["settings"][key] = self.catalogue.check(key, value)
        self.save()

    def unset(self, name, key):
        self.stack(name)["settings"].pop(key, None)
        self.save()

    # ---------------------------------------------------------------- who wins
    def resolve(self):
        """{(member, key): {"value", "stack", "shadowed": [(stack, value), ...]}}"""
        out = {}
        for s in self.stacks:
            if not s.get("enabled", True):
                continue
            for member in s["members"]:
                for key, value in s["settings"].items():
                    slot = out.get((member, key))
                    if slot is None:
                        out[(member, key)] = {"value": value, "stack": s["name"], "shadowed": []}
                    else:
                        slot["shadowed"].append((s["name"], value))
        return out

    def conflicts(self):
        return [{"member": m, "key": k, "winner": v["stack"], "value": v["value"], "shadowed": v["shadowed"]}
                for (m, k), v in sorted(self.resolve().items()) if any(x != v["value"] for _, x in v["shadowed"])]

    # ---------------------------------------------------------------- preview / apply / undo
    def native(self, op, value, member, resolved):
        """The text this program wants for a value."""
        if "value" in op:
            return op["value"]
        if "map" in op:
            looked = op["map"].get(str(value).lower() if isinstance(value, bool) else str(value))
            if looked is None:
                raise UnisonError(f"no translation for {value}")
            return looked
        fmt = op.get("format")
        if "template" in op:
            text = op["template"].replace("{value}", str(value))
            for key, spec in self.catalogue.settings.items():
                if "{" + key + "}" in text:
                    other = resolved.get((member, key), {}).get("value", spec.get("default", ""))
                    text = text.replace("{" + key + "}", str(other))
            return text
        if fmt == "rgb":
            return ",".join(str(int(value[i:i + 2], 16)) for i in (1, 3, 5))
        if fmt == "hypr_rgba":
            return f"rgba({value[1:].lower()}ee)"
        if fmt == "inverse":
            return f"{1 / float(value):.3g}"
        if fmt == "percent":
            return str(round(float(value) * 100))
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value)

    def plan(self):
        """The changes apply() would make, and what is left out with the reason. Changes nothing."""
        resolved = self.resolve()
        changes, skipped = [], []
        for (member, key), slot in sorted(resolved.items()):
            adapter = self.catalogue.adapters.get(member)
            label = self.catalogue.settings.get(key, {}).get("name", key)
            if adapter is None:
                skipped.append({"member": member, "key": key, "reason": "no adapter with this name"})
                continue
            mapping = adapter.get("map", {}).get(key, {})
            if not mapping.get("write"):
                skipped.append({"member": member, "key": key, "reason": mapping.get("unsupported", f"{adapter['name']} has no such setting")})
                continue
            if any(resolved.get((member, k), {}).get("value") == v for k, v in mapping.get("skip_if", {}).items()):
                skipped.append({"member": member, "key": key, "reason": "switched off by another setting"})
                continue
            if not self.catalogue.installed(member):
                skipped.append({"member": member, "key": key, "reason": f"{adapter['name']} is not installed"})
                continue
            try:
                value = self.catalogue.check(key, slot["value"])
                for op in mapping["write"]:
                    new = self.native(op, value, member, resolved)
                    old = self.backends[op["backend"]].read(op)
                    if old != new:
                        changes.append({"member": member, "key": key, "label": label, "stack": slot["stack"], "op": op, "old": old, "new": new})
            except UnisonError as e:
                skipped.append({"member": member, "key": key, "reason": str(e)})
        # two settings can drive one native value (animations on/off and their speed): the later one in the plan wins
        unique = {}
        for c in changes:
            unique[json.dumps({k: v for k, v in c["op"].items() if k not in ("map", "format", "template", "value")}, sort_keys=True)] = c
        return list(unique.values()), skipped

    def apply(self):
        changes, skipped = self.plan()
        if not changes:
            return {"applied": [], "failed": [], "skipped": skipped}
        os.makedirs(self.history_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{time.time_ns() % 1000000:06d}"
        record_path = os.path.join(self.history_dir, stamp + ".json")
        record = {"time": stamp, "changes": []}
        applied, failed = [], []
        self.backup_files(stamp, changes)
        for c in changes:
            # recorded before writing: an interrupted apply can still be undone
            record["changes"].append({k: c[k] for k in ("member", "key", "op", "old", "new")})
            backends.atomic_write(record_path, json.dumps(record, indent=1) + "\n")
            try:
                self.backends[c["op"]["backend"]].write(c["op"], c["new"])
                applied.append(c)
            except (UnisonError, OSError) as e:
                record["changes"].pop()
                backends.atomic_write(record_path, json.dumps(record, indent=1) + "\n")
                failed.append({**c, "reason": str(e)})
        if not record["changes"]:
            os.remove(record_path)
        self.reload({c["member"] for c in applied})
        return {"applied": applied, "failed": failed, "skipped": skipped}

    def backup_files(self, stamp, changes):
        """A plain copy of every configuration file about to change, as a last resort beside the per-value undo."""
        files = {os.path.join(config_home(), c["op"]["file"]) for c in changes if c["op"]["backend"] in ("kconfig", "ini")}
        if any(c["op"]["backend"] == "hyprland" for c in changes):
            files |= {os.path.join(config_home(), "hypr", n) for n in ("hyprland.lua", "hyprland.conf")}
        for path in files:
            if os.path.isfile(path):
                dest = os.path.join(backends.state_home(), "backups", stamp, os.path.relpath(path, config_home()))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy2(path, dest)

    def reload(self, members):
        commands = [c for m in sorted(members) for c in self.catalogue.adapters[m].get("reload", [])]
        if "hyprland" in members and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            commands.append(["hyprctl", "reload"])
        for c in commands:
            if shutil.which(c[0]):
                backends.run(c)

    def history(self):
        try:
            return sorted(n[:-5] for n in os.listdir(self.history_dir) if n.endswith(".json"))
        except FileNotFoundError:
            return []

    def undo(self):
        """Takes back the latest apply, newest change first."""
        names = self.history()
        if not names:
            raise UnisonError("there is nothing to undo")
        path = os.path.join(self.history_dir, names[-1] + ".json")
        with open(path) as f:
            record = json.load(f)
        failed = []
        for c in reversed(record["changes"]):
            try:
                self.backends[c["op"]["backend"]].write(c["op"], c["old"])
            except (UnisonError, OSError) as e:
                failed.append(f"{c['member']} {c['key']}: {e}")
        self.reload({c["member"] for c in record["changes"] if c["member"] in self.catalogue.adapters})
        os.replace(path, path + ".undone")
        return {"restored": len(record["changes"]) - len(failed), "failed": failed}

    # ---------------------------------------------------------------- taking over current values
    def import_from(self, name, member, keys=None):
        """Fills a stack with what a program is set to now (only values that translate back exactly)."""
        s = self.stack(name)
        adapter = self.catalogue.adapters.get(member)
        if adapter is None:
            raise UnisonError(f"unknown program: {member}")
        taken = {}
        for key, mapping in adapter.get("map", {}).items():
            if keys and key not in keys or not mapping.get("write"):
                continue
            op = mapping["write"][0]
            raw = self.backends[op["backend"]].read(op)
            if raw is None:
                continue
            if "map" in op:
                raw = next((k for k, v in op["map"].items() if v == raw), None)
            elif "template" in op:
                if op["template"].startswith("{value}"):
                    sep = op["template"][len("{value}")]
                    raw = raw.rsplit(sep, 1)[0] if sep == " " else raw.split(sep, 1)[0]
                else:
                    raw = None
            elif op.get("format") == "rgb":
                try:
                    raw = "#" + "".join(f"{int(x):02x}" for x in raw.split(",")[:3])
                except ValueError:
                    raw = None
            elif op.get("format") == "inverse":
                try:
                    raw = 1 / float(raw) if float(raw) else None
                except ValueError:
                    raw = None
            elif op.get("format") == "percent":
                raw = float(raw) / 100 if raw.isdigit() else None
            elif op.get("format") == "hypr_rgba":
                raw = "#" + raw[5:11] if raw.startswith("rgba(") else None
            if raw is None:
                continue
            try:
                taken[key] = self.catalogue.check(key, raw)
            except UnisonError:
                continue
        s["settings"].update(taken)
        self.save()
        return taken
