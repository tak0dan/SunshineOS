"""Settings, adapters and value checking. Everything is data: new adapters are TOML files."""
from __future__ import annotations

import glob
import os
import re
import shutil
import tomllib


class UnisonError(ValueError):
    pass


def data_dir():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for d in (os.environ.get("UNISON_DATA", ""), os.path.join(here, "data"), "/usr/share/sunshine-unison"):
        if d and os.path.isfile(os.path.join(d, "settings.toml")):
            return d
    raise UnisonError("the settings catalogue was not found")


def config_home():
    return os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")


def load_toml(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


class Catalogue:
    def __init__(self):
        base = load_toml(os.path.join(data_dir(), "settings.toml"))
        self.categories = base["category"]
        self.settings = base["settings"]
        self.adapters, self.problems = {}, []
        # the user's adapters come last, so they can add programs or replace a shipped one
        for folder in (os.path.join(data_dir(), "adapters"), os.path.join(config_home(), "sunshine-unison", "adapters")):
            for path in sorted(glob.glob(os.path.join(folder, "*.toml"))):
                try:
                    a = load_toml(path)
                    check_adapter(a, self.settings)
                    self.adapters[a["id"]] = a
                except (OSError, tomllib.TOMLDecodeError, UnisonError, KeyError, TypeError) as e:
                    self.problems.append(f"{path}: {e}")

    def installed(self, adapter_id):
        names = self.adapters[adapter_id].get("detect", [])
        if not names:
            return True
        found = [shutil.which(n) is not None for n in names]
        return all(found) if self.adapters[adapter_id].get("requires_all") else any(found)

    def supports(self, adapter_id, key):
        return bool(self.adapters.get(adapter_id, {}).get("map", {}).get(key, {}).get("write"))

    def check(self, key, value):
        """The value in its proper type, or UnisonError. Values end up in configuration files, so nothing odd passes."""
        spec = self.settings.get(key)
        if spec is None:
            raise UnisonError(f"unknown setting: {key}")
        kind = spec["type"]
        if kind == "bool":
            if isinstance(value, bool):
                return value
            if str(value).lower() in ("true", "yes", "on", "1"):
                return True
            if str(value).lower() in ("false", "no", "off", "0"):
                return False
            raise UnisonError(f"{spec['name']}: use on or off")
        if kind in ("int", "float"):
            try:
                number = float(value)
            except (TypeError, ValueError):
                raise UnisonError(f"{spec['name']}: that is not a number") from None
            if not spec["min"] <= number <= spec["max"]:
                raise UnisonError(f"{spec['name']}: between {spec['min']} and {spec['max']}")
            if kind == "int":
                if number != int(number):
                    raise UnisonError(f"{spec['name']}: a whole number")
                return int(number)
            return round(number, 3)
        text = str(value)
        if not text or len(text) > 400 or any(ord(c) < 32 for c in text) or text.startswith("-"):
            raise UnisonError(f"{spec['name']}: not a valid value")
        if kind == "choice" and text not in spec["choices"]:
            raise UnisonError(f"{spec['name']}: one of {', '.join(spec['choices'])}")
        if kind == "color" and not re.fullmatch(r"#[0-9a-fA-F]{6}", text):
            raise UnisonError(f"{spec['name']}: a colour like #f5a97f")
        if kind == "layouts" and not re.fullmatch(r"[a-z]{2,8}(,[a-z]{2,8}){0,3}", text):
            raise UnisonError(f"{spec['name']}: codes like us,ua")
        if kind in ("theme", "font") and not re.fullmatch(r"[^\\\"'`$;{}<>|]+", text):
            raise UnisonError(f"{spec['name']}: that name has characters that are not allowed")
        if kind == "path" and not (os.path.isabs(text) and os.path.isfile(text)):
            raise UnisonError(f"{spec['name']}: the full path of an existing file")
        return text


BACKENDS = {"kconfig": {"file", "group", "key"}, "xfconf": {"channel", "property", "type"}, "gsettings": {"schema", "key"},
            "ini": {"file", "section", "key"}, "hyprland": {"key"}, "command": {"set"}}


def check_adapter(a, settings):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", a["id"]) or not a.get("name"):
        raise UnisonError("an adapter needs a simple id and a name")
    for key, mapping in a.get("map", {}).items():
        if key not in settings:
            raise UnisonError(f"unknown setting {key}")
        for op in mapping.get("write", []):
            need = BACKENDS.get(op.get("backend"))
            if need is None or not need <= set(op):
                raise UnisonError(f"{key}: incomplete or unknown backend {op.get('backend')}")
            if op["backend"] in ("kconfig", "ini") and (os.path.isabs(op["file"]) or ".." in op["file"].split("/")):
                raise UnisonError(f"{key}: files are inside the configuration folder")
            if op["backend"] == "command" and not (isinstance(op["set"], list) and op["set"] and "{" not in op["set"][0]):
                raise UnisonError(f"{key}: a command is a list that starts with a fixed program name")


def theme_choices(kind):
    """Installed GTK, icon or cursor themes."""
    sub = "themes" if kind == "gtk" else "icons"
    found = set()
    for root in (f"/usr/share/{sub}", os.path.expanduser(f"~/.local/share/{sub}"), os.path.expanduser(f"~/.{sub}")):
        for d in glob.glob(root + "/*"):
            if kind == "gtk" and os.path.isdir(d + "/gtk-3.0"):
                found.add(os.path.basename(d))
            elif kind == "cursors" and os.path.isdir(d + "/cursors"):
                found.add(os.path.basename(d))
            elif kind == "icons" and os.path.isfile(d + "/index.theme") and not os.path.isdir(d + "/cursors"):
                found.add(os.path.basename(d))
    return sorted(found - {"default", "hicolor"})
