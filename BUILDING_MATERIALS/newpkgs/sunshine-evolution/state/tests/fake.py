"""A fake system under a temporary root whose state lives in files, so that a separate process can crash and another one resume."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sunshine_state import engine, packages, release  # noqa: E402
from sunshine_state.util import StateError, sha256_bytes  # noqa: E402

NOW = 1_800_000_000


def put(root, path, data):
    full = os.path.join(root, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode())


def get(root, path):
    try:
        with open(os.path.join(root, path.lstrip("/")), "rb") as f:
            return f.read().decode()
    except FileNotFoundError:
        return None


class FakeBase:
    def __init__(self, root):
        self.root, self.path = root, os.path.join(root, "fake.json")

    def read(self):
        with open(self.path) as f:
            return json.load(f)

    def write(self, data):
        with open(self.path, "w") as f:
            json.dump(data, f)


class FakePacman(FakeBase, packages.Pacman):
    """The planning, locking and error rules of the real class stay; only the calls to pacman are replaced."""

    def installed(self):
        return dict(self.read()["installed"])

    def vercmp(self, a, b):
        x, y = [int(i) for i in a.replace("-", ".").split(".")], [int(i) for i in b.replace("-", ".").split(".")]
        return (x > y) - (x < y)

    def owner(self, path):
        return self.read().get("owners", {}).get(path)

    def required_by(self, name):
        return self.read().get("required_by", {}).get(name, [])

    def unsatisfied(self, names):
        d = self.read()
        provided = {v for n in d["installed"] for v in d.get("provides", {}).get(n, [])}
        return [n for n in names if n not in d["installed"] and n not in provided]

    def db_errors(self):
        return []

    def missing_files(self, names):
        return []

    def lock_path(self):
        return os.path.join(self.root, "db.lck")

    def running(self):
        return False

    def resolve(self, workdir, targets):
        d, have = self.read(), self.installed()
        names = {n for n in have if n in d["repo"]} | set(targets)
        missing = [n for n in targets if n not in d["repo"]]
        if missing:
            raise StateError(f"target not found: {missing[0]}")
        wanted = [{"name": n, "version": d["repo"][n], "size": 1000} for n in sorted(names) if have.get(n) != d["repo"][n]]
        conflicts = sorted({c for w in wanted for c in d.get("conflicts", {}).get(w["name"], []) if c in have})
        return {"packages": wanted, "conflicts": conflicts, "targets": targets, "db_before": {}, "db_planned": {}}

    def download(self, workdir, plan):
        d = self.read()
        d["cache"] = sorted(set(d["cache"]) | {f"{w['name']}={w['version']}" for w in plan["packages"]})
        self.write(d)

    def cached(self, name, version):
        return f"{name}={version}" if f"{name}={version}" in self.read()["cache"] else None

    def apply(self, workdir, plan, replace_conflicts, interrupted):
        d = self.read()
        d.setdefault("runs", []).append({"interrupted": interrupted, "replace": replace_conflicts})
        failure = d.get("fail")
        if replace_conflicts:
            for name in plan["conflicts"]:
                d["installed"].pop(name, None)
        for w in plan["packages"]:
            d["installed"][w["name"]] = w["version"]
        put(self.root, "/boot/vmlinuz-linux", "kernel " + d["installed"].get("linux", "?"))
        self.write(d)
        if failure == "hook":
            self._fail("a package hook failed")

    def _fail(self, text):
        raise StateError(text)

    def remove(self, names):
        d = self.read()
        for n in names:
            d["installed"].pop(n, None)
        self.write(d)

    def install_files(self, files):
        d = self.read()
        for item in files:
            name, version = item.split("=")
            d["installed"][name] = version
        self.write(d)


class FakeUnits(FakeBase):
    def is_enabled(self, name):
        return self.read()["units"].get(name)

    def set(self, name, enabled):
        d = self.read()
        d["units"][name] = enabled
        self.write(d)


class FakeSnapshots:
    def __init__(self, works=True):
        self.works = works

    def available(self):
        return True

    def create(self, label):
        return self.works


def context(root, free=lambda path: 100_000, snapshots=None):
    return engine.Context(root, pacman=FakePacman(root), units=FakeUnits(root), snapshots=snapshots or FakeSnapshots(), free=free)


# ------------------------------------------------------------------------------------------------- keys and releases
class Keys:
    """Throw-away signing keys, made once per test run."""

    def __init__(self, names=("old", "new", "stranger")):
        self.home = tempfile.mkdtemp(prefix="sst-gpg-")
        os.chmod(self.home, 0o700)
        self.fp, self.pub = {}, {}
        for n in names:
            self.gpg("--passphrase", "", "--pinentry-mode", "loopback", "--quick-generate-key", f"test-{n} <{n}@invalid>", "ed25519", "sign", "never")
            lines = self.gpg("--with-colons", "--list-keys", f"{n}@invalid").splitlines()
            self.fp[n] = next(x.split(":")[9] for x in lines if x.startswith("fpr:"))
            self.pub[n] = self.gpg("--armor", "--export", self.fp[n])

    def gpg(self, *args):
        return subprocess.run(["gpg", "--homedir", self.home, "--batch", "--no-tty", *args], check=True, capture_output=True, text=True).stdout

    def close(self):
        subprocess.run(["gpgconf", "--homedir", self.home, "--kill", "all"], capture_output=True)
        shutil.rmtree(self.home, ignore_errors=True)


def publish(keys, outdir, serial, files=(), tombstones=(), steps=(), packages_=None, signers=("old",), accepted=("old",), revoked=(),
            key_files=(), channel="stable", extra=None, now=NOW):
    """files: (path, class, content, {more}) -> a signed release directory."""
    tree = outdir + ".tree"
    os.makedirs(tree, exist_ok=True)
    spec = {"channel": channel, "serial": serial, "release": f"test-{serial}",
            "keys": {"accepted": [keys.fp[k] for k in accepted], "revoked": [keys.fp[k] for k in revoked]},
            "packages": packages_ or {}, "files": [], "file_tombstones": list(tombstones), "steps": list(steps),
            "limits": {"root_free_mb": 100, "boot_free_mb": 20, "esp_free_mb": 5}}
    for i, item in enumerate(files):
        path, cls, content = item[:3]
        put(tree, f"f{i}", content)
        spec["files"].append({"path": path, "class": cls, "source": f"f{i}", **(item[3] if len(item) > 3 else {})})
    if key_files:
        for k in key_files:
            put(tree, f"{k}.asc", keys.pub[k])
        spec["keys"]["files"] = [f"{k}.asc" for k in key_files]
    spec.update(extra or {})
    release.build(spec, tree, outdir, now=now, days=3650)
    release.sign(outdir, [keys.fp[k] for k in signers], keys.home)
    return outdir


def make_system(keys, base):
    """An 'older Sunshine OS': old default files (one untouched, one edited by the person), old packages, no ledger."""
    root = os.path.join(base, "root")
    put(root, "/usr/share/sunshine-state/trust.json", json.dumps({"channel": "stable", "accepted": [keys.fp["old"]]}))
    put(root, "/usr/share/sunshine-state/old.asc", keys.pub["old"])
    put(root, "/etc/sunshine/untouched.conf", OLD_DEFAULT)
    put(root, "/etc/sunshine/edited.conf", OLD_DEFAULT.replace("color=blue", "color=green"))
    put(root, "/etc/sunshine/legacy.conf", "legacy\n")
    put(root, "/etc/app.conf", "[main]\nmode=old\n# mode=commented\n")
    put(root, "/boot/vmlinuz-linux", "kernel 1.0-1")
    put(root, "/boot/efi/EFI/SunshineOS/grubx64.efi", "grub old")
    FakeBase(root).write({"installed": {"linux": "1.0-1", "sunshine-old": "1.0-1", "bash": "5.0-1"},
                          "repo": {"linux": "2.0-1", "bash": "5.0-1", "sunshine-new": "2.0-1", "tool": "1.0-1"},
                          "conflicts": {"sunshine-new": ["sunshine-old"]},
                          "cache": ["linux=1.0-1", "sunshine-old=1.0-1", "bash=5.0-1"],
                          "units": {"new.timer": False, "old.service": True}})
    return root


OLD_DEFAULT = "color=blue\nsize=1\n\n# comment\n\nspeed=slow\n"
NEW_DEFAULT = "color=blue\nsize=1\n\n# comment\n\nspeed=fast\n"


def standard_release(keys, outdir, serial=5, **kw):
    known = {"known": [sha256_bytes(OLD_DEFAULT.encode())]}
    return publish(keys, outdir, serial, files=[
        ("/etc/sunshine/untouched.conf", "managed", NEW_DEFAULT, known),
        ("/etc/sunshine/edited.conf", "managed", NEW_DEFAULT, known),
        ("/etc/sunshine/fresh.conf", "distro", "fresh\n"),
        ("/etc/skel/.seeded", "seed-once", "seed\n"),
    ], tombstones=[{"path": "/etc/sunshine/legacy.conf", "known": [sha256_bytes(b"legacy\n")]}], steps=[
        {"id": "mode", "type": "set_key", "path": "/etc/app.conf", "section": "main", "key": "mode", "value": "new"},
        {"id": "extra", "type": "set_key", "path": "/etc/app.conf", "section": "main", "key": "extra", "value": "1"},
        {"id": "dir", "type": "mkdir", "path": "/var/lib/sunshine/data"},
        {"id": "timer", "type": "unit", "name": "new.timer", "enabled": True},
    ], packages_={"required": ["sunshine-new"], "default": ["tool"], "tombstones": [{"name": "sunshine-old", "replaced_by": "sunshine-new"}]}, **kw)


def system_view(root):
    """Everything an update may change, without its own bookkeeping."""
    out = {}
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root)
        if rel.startswith(("var/lib/sunshine/state", "usr/share/sunshine-state")) or rel == "var/lib/sunshine/state":
            continue
        for n in files:
            if n != "fake.json":
                out[os.path.join(rel, n)] = get(d, n)
    d = FakeBase(root).read()
    out["packages"], out["units"] = d["installed"], d["units"]
    return out
