"""Reading and writing one value in one program's configuration. Every backend: read(op) -> text or None, write(op, text or None).
None means "not set", so undo can remove what did not exist before."""
from __future__ import annotations

import json
import os
import shutil
import subprocess

from .catalogue import UnisonError, config_home

MISSING = "\x01unison-missing\x01"


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def must(cmd):
    r = run(cmd)
    if r.returncode != 0:
        raise UnisonError(f"{cmd[0]}: {(r.stderr or r.stdout).strip()[:200] or 'failed'}")


def state_home():
    return os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "sunshine-unison")


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    real = os.path.realpath(path)          # a dotfile that is a symlink stays a symlink
    with open(real + ".unison-new", "w") as f:
        f.write(text)
    if os.path.exists(real):
        shutil.copymode(real, real + ".unison-new")
    os.replace(real + ".unison-new", real)


def read_text(path):
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return ""


class KConfig:
    @staticmethod
    def args(op):
        out = ["--file", op["file"]]
        for g in op["group"]:
            out += ["--group", g]
        return out + ["--key", op["key"]]

    def read(self, op):
        r = run(["kreadconfig6", *self.args(op), "--default", MISSING])
        value = r.stdout.rstrip("\n")
        return None if r.returncode != 0 or value == MISSING else value

    def write(self, op, value):
        must(["kwriteconfig6", *self.args(op), *(["--delete"] if value is None else ["--", value] if value.startswith("-") else [value])])


class Xfconf:
    def properties(self, op):
        if "*" not in op["property"]:
            return [op["property"]]
        head, tail = op["property"].split("*", 1)
        listed = run(["xfconf-query", "-c", op["channel"], "-l"]).stdout.split()
        return [p for p in listed if p.startswith(head) and p.endswith(tail)]

    def read(self, op):
        found = self.properties(op)
        if not found:
            return None
        r = run(["xfconf-query", "-c", op["channel"], "-p", found[0]])
        return r.stdout.rstrip("\n") if r.returncode == 0 else None

    def write(self, op, value):
        for prop in self.properties(op):
            base = ["xfconf-query", "-c", op["channel"], "-p", prop]
            if value is None:
                run(base + ["-r"])
            else:
                kind = {"float": "double"}.get(op["type"], op["type"])
                must(base + ["--create", "-t", kind, "-s", value])


class GSettings:
    def read(self, op):
        r = run(["gsettings", "get", op["schema"], op["key"]])
        if r.returncode != 0:
            return None
        text = r.stdout.strip()
        return text[1:-1] if len(text) >= 2 and text[0] == text[-1] == "'" else text

    def write(self, op, value):
        if value is None:
            must(["gsettings", "reset", op["schema"], op["key"]])
        else:
            must(["gsettings", "set", op["schema"], op["key"], value])


class Ini:
    """Changes one line and keeps everything else (comments, order) as it was."""

    @staticmethod
    def path(op):
        return os.path.join(config_home(), op["file"])

    def locate(self, lines, op):
        section, start, end = None, None, None
        for i, line in enumerate(lines):
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                section = s[1:-1]
                if section == op["section"]:
                    start = i
            elif section == op["section"]:
                end = i
                if "=" in s and not s.startswith("#") and s.split("=", 1)[0].strip() == op["key"]:
                    return start, end, i
        return start, end, None

    def read(self, op):
        lines = read_text(self.path(op)).splitlines()
        _, _, at = self.locate(lines, op)
        return None if at is None else lines[at].split("=", 1)[1].strip()

    def write(self, op, value):
        lines = read_text(self.path(op)).splitlines()
        start, _, at = self.locate(lines, op)
        if value is None:
            if at is None:
                return
            del lines[at]
        elif at is not None:
            lines[at] = f"{op['key']}={value}"
        elif start is not None:
            lines.insert(start + 1, f"{op['key']}={value}")
        else:
            lines += ([""] if lines else []) + [f"[{op['section']}]", f"{op['key']}={value}"]
        atomic_write(self.path(op), "\n".join(lines) + "\n")


def lua_string(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Hyprland:
    """Hyprland values live in a file of our own (unison.lua, or unison.conf for classic configurations), loaded last."""
    LUA_HOOK = '\n-- sunshine-unison (shared settings, loaded last so they win)\nif io.open(os.getenv("HOME") .. "/.config/hypr/unison.lua", "r") then require("unison") end\n'

    def __init__(self):
        self.store = os.path.join(state_home(), "hyprland.json")

    def values(self):
        try:
            return json.loads(read_text(self.store) or "{}")
        except ValueError:
            return {}

    @staticmethod
    def ident(op):
        return f"{op.get('kind', 'option')}:{op['key']}"

    def read(self, op):
        entry = self.values().get(self.ident(op))
        return None if entry is None else entry["value"]

    def write(self, op, value):
        values = self.values()
        if value is None:
            values.pop(self.ident(op), None)
        else:
            values[self.ident(op)] = {"value": value, "type": op.get("type", "string")}
        self.render(values)
        atomic_write(self.store, json.dumps(values, indent=1, sort_keys=True) + "\n")

    def render(self, values):
        hypr = os.path.join(config_home(), "hypr")
        lua_main = os.path.join(hypr, "hyprland.lua")
        lua = os.path.exists(lua_main) or not os.path.exists(os.path.join(hypr, "hyprland.conf"))
        env, options = [], []
        for ident, entry in sorted(values.items()):
            kind, key = ident.split(":", 1)
            (env if kind == "env" else options).append((key, entry["value"], entry["type"]))
        if lua:
            out = ["-- Written by sunshine-unison. Changes made here are overwritten: use sunshine-unison."]
            out += [f"hl.env({lua_string(k)}, {lua_string(v)})" for k, v, _ in env]
            for key, value, kind in options:
                literal = value if kind in ("int", "float", "bool") else lua_string(value)
                parts = key.split(".")
                text = literal
                for part in reversed(parts[1:]):
                    text = f"{{ {part} = {text} }}"
                out.append(f"hl.config({{ {parts[0]} = {text} }})")
            atomic_write(os.path.join(hypr, "unison.lua"), "\n".join(out) + "\n")
            if os.path.exists(lua_main) and 'require("unison")' not in read_text(lua_main):
                atomic_write(lua_main, read_text(lua_main).rstrip("\n") + "\n" + self.LUA_HOOK)
        else:
            out = ["# Written by sunshine-unison. Changes made here are overwritten: use sunshine-unison."]
            out += [f"env = {k},{v}" for k, v, _ in env]
            out += [f"{key.replace('.', ':')} = {value}" for key, value, _ in options]
            atomic_write(os.path.join(hypr, "unison.conf"), "\n".join(out) + "\n")
            main = os.path.join(hypr, "hyprland.conf")
            line = "source = ~/.config/hypr/unison.conf"
            if line not in read_text(main):
                atomic_write(main, read_text(main).rstrip("\n") + f"\n\n# sunshine-unison\n{line}\n")


class Command:
    """Programs with their own "apply" tool. The old value is read through the nested read operation, when there is one."""

    def __init__(self, all_backends):
        self.all = all_backends

    def read(self, op):
        probe = op.get("read")
        return self.all[probe["backend"]].read(probe) if probe else None

    def write(self, op, value):
        if value is None:
            return                      # nothing to go back to
        must([part.replace("{value}", value) for part in op["set"]])


def make():
    table = {"kconfig": KConfig(), "xfconf": Xfconf(), "gsettings": GSettings(), "ini": Ini(), "hyprland": Hyprland()}
    table["command"] = Command(table)
    return table
