"""The action catalogue: every thing the toolbox can do is data in catalogue/*.toml.

One loader and one validator are used by the window, the command line and the root helper, so the helper accepts exactly what the catalogue
describes and nothing else. Commands are argument lists (never a shell string); parameters are single arguments checked against a pattern.
"""
from __future__ import annotations

import os
import re
import shutil
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

KINDS = {"action", "toggle"}
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
DEFAULT_PATTERNS = {
    "package": r"[a-z0-9][a-z0-9@._+-]{0,127}",
    "packages": r"[a-z0-9][a-z0-9@._+-]{0,127}",
    "unit": r"[A-Za-z0-9@_.\\:-]{1,128}\.(service|timer|socket|mount|path)",
    "username": r"[a-z_][a-z0-9_-]{0,31}",
    "group": r"[a-z_][a-z0-9_-]{0,31}",
    "number": r"[0-9]{1,4}",
    "locale": r"[a-z]{2,3}_[A-Z]{2}\.UTF-8",
}


class CatalogueError(ValueError):
    pass


@dataclass
class Action:
    id: str
    title: str
    description: str
    category: str
    section: str = ""
    kind: str = "action"
    run: list = field(default_factory=list)          # list of commands; each a list of arguments
    off: list = field(default_factory=list)          # toggles: commands that switch it off
    state: list = field(default_factory=list)        # toggles: one command, exit 0 means "on"
    root: bool = True
    terminal: bool = False                           # needs the user's attention (opens its own terminal or window)
    confirm: str = ""                                # shown before the queue runs
    requires: list = field(default_factory=list)     # programs that must exist
    live: bool = False                               # allowed in the live session
    params: dict = field(default_factory=dict)       # name -> pattern name or regular expression
    packages: list = field(default_factory=list)     # for package toggles

    def placeholders(self):
        found = set()
        for command in self.run + self.off:
            for arg in command:
                found.update(PLACEHOLDER.findall(arg))
        return found

    def missing(self):
        return [p for p in self.requires if shutil.which(p) is None]


def _package_toggle(entry):
    """A compact form: toggle = install/remove packages, optionally enabling services with them."""
    pkgs = entry["packages"]
    services = entry.pop("services", [])
    run = [["pacman", "-S", "--needed", "--noconfirm", *pkgs]]
    off = []
    for s in services:
        run.append(["systemctl", "enable", "--now", s])
        off.append(["systemctl", "disable", "--now", s])
    off.append(["pacman", "-Rs", "--noconfirm", *pkgs])
    entry.setdefault("run", run)
    entry.setdefault("off", off)
    entry.setdefault("state", ["pacman", "-Qq", *pkgs])
    entry.setdefault("kind", "toggle")


def _service_toggle(entry):
    unit = entry.pop("service")
    user = entry.pop("user_service", False)
    base = ["systemctl", "--user"] if user else ["systemctl"]
    entry.setdefault("run", [[*base, "enable", "--now", unit]])
    entry.setdefault("off", [[*base, "disable", "--now", unit]])
    entry.setdefault("state", [*base, "is-enabled", "--quiet", unit])
    entry.setdefault("kind", "toggle")
    if user:
        entry["root"] = False


def parse(entry, category, section, source):
    entry = dict(entry)
    if "service" in entry:
        _service_toggle(entry)
    elif "packages" in entry and "run" not in entry:
        _package_toggle(entry)
    unknown = set(entry) - set(Action.__dataclass_fields__)
    if unknown:
        raise CatalogueError(f"{source}: {entry.get('id', '?')}: unknown field(s) {sorted(unknown)}")
    entry.setdefault("category", category)
    entry.setdefault("section", section)
    try:
        action = Action(**entry)
    except TypeError as e:
        raise CatalogueError(f"{source}: {entry.get('id', '?')}: {e}") from None
    validate_action(action, source)
    return action


def validate_action(a, source=""):
    where = f"{source}: {a.id}"
    if not re.fullmatch(r"[a-z0-9]+(\.[a-z0-9-]+)+", a.id):
        raise CatalogueError(f"{where}: bad id")
    if a.kind not in KINDS:
        raise CatalogueError(f"{where}: unknown kind {a.kind}")
    if not a.run:
        raise CatalogueError(f"{where}: no command")
    if a.kind == "toggle" and (not a.off or not a.state):
        raise CatalogueError(f"{where}: a toggle needs run, off and state")
    for command in a.run + a.off + ([a.state] if a.state else []):
        if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
            raise CatalogueError(f"{where}: commands are lists of strings")
        if PLACEHOLDER.search(command[0]):
            raise CatalogueError(f"{where}: the program name cannot be a parameter")
        if a.root and command[0] in ("sh", "bash", "zsh", "fish") and any(PLACEHOLDER.search(x) for x in command):
            raise CatalogueError(f"{where}: a root shell command cannot take parameters")
    for name in a.placeholders():
        if name not in a.params:
            raise CatalogueError(f"{where}: parameter {name} has no pattern")
    for name, pattern in a.params.items():
        re.compile(DEFAULT_PATTERNS.get(pattern, pattern))


def check_params(action, values):
    """Returns clean parameter values or raises CatalogueError. Nothing may be missing, extra, or start like an option."""
    values = dict(values or {})
    if set(values) != action.placeholders():
        raise CatalogueError(f"{action.id}: expected parameters {sorted(action.placeholders())}, got {sorted(values)}")
    for name, value in values.items():
        pattern = DEFAULT_PATTERNS.get(action.params[name], action.params[name])
        items = value if name == "packages" and isinstance(value, list) else [value]
        for item in items:
            if not isinstance(item, str) or item.startswith("-") or not re.fullmatch(pattern, item):
                raise CatalogueError(f"{action.id}: invalid value for {name}: {item!r}")
        if name == "packages" and not items:
            raise CatalogueError(f"{action.id}: no packages given")
    return values


def build(action, values=None, off=False):
    """The concrete commands for one queued action."""
    values = check_params(action, values)
    out = []
    for command in (action.off if off else action.run):
        built = []
        for arg in command:
            if arg == "{packages}" and isinstance(values.get("packages"), list):
                built.extend(values["packages"])
            else:
                built.append(PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), arg))
        out.append(built)
    return out


def directories():
    env = os.environ.get("SUNSHINE_TOOLBOX_CATALOGUE")
    if env:
        return [Path(env)]
    here = Path(__file__).resolve().parent.parent / "catalogue"
    return [here] if here.is_dir() else [Path("/usr/share/sunshine-toolbox/catalogue")]


def load(dirs=None):
    actions, categories = {}, {}
    for directory in dirs or directories():
        for path in sorted(Path(directory).glob("*.toml")):
            with open(path, "rb") as f:
                data = tomllib.load(f)
            cat = data["category"]
            categories[cat["id"]] = cat
            for block in data.get("section", []):
                for entry in block.get("action", []):
                    action = parse(entry, cat["id"], block.get("title", ""), path.name)
                    if action.id in actions:
                        raise CatalogueError(f"{path.name}: duplicate id {action.id}")
                    actions[action.id] = action
    ordered = sorted(categories.values(), key=lambda c: (c.get("order", 100), c["id"]))
    return ordered, actions
