"""What the compose screens (Qt window and terminal) share: the wizard state, the questions it asks the backend, and the commands it runs.
All decisions are made by `sunshine-migration` (conflicts, colours, plan, apply); this module only turns the user's choices into its arguments
and its JSON answers into rows. Nothing here needs Qt, and nothing here changes the system (apply is a command the caller starts, under pkexec)."""
import json
import os
import re
import shlex
import subprocess
import sys

STEPS = ("sources", "identity", "visuals", "review", "apply")
NAME_HELP = "letters, digits, space . _ - ; at most 24; not a built-in sun"


def default_cmd():
    env = os.environ.get("SUNSHINE_MIGRATION_CMD")
    if env:
        return shlex.split(env)
    here = os.path.dirname(os.path.abspath(__file__))
    mine = os.path.join(here, "..", "..", "bin", "sunshine-migration")
    return [mine] if os.path.isfile(mine) else ["sunshine-migration"]


class Backend:
    """The CLI as a service: every method runs one read-only command and returns parsed JSON (or an {"error"} / {"refused"} dict)."""

    def __init__(self, cmd=None, root=None):
        self.cmd = cmd or default_cmd()
        self.root = root or os.environ.get("SUNSHINE_MIGRATION_ROOT")

    def argv(self, *args):
        return self.cmd + (["--root", self.root] if self.root else []) + list(args)

    def call(self, *args):
        r = subprocess.run(self.argv("--json", *args), capture_output=True, text=True)
        try:
            data = json.loads(r.stdout)
        except ValueError:
            data = {"error": (r.stderr or r.stdout or "no answer").strip()[-400:]}
        if r.returncode and isinstance(data, dict) and "refused" not in data and "error" not in data:
            data["error"] = (r.stderr or "failed").strip()[-400:]
        return data

    def suns(self):
        return self.call("list")

    def features(self):
        return self.call("features")

    def status(self):
        return self.call("status")

    def palette(self, primary, accent=None):
        return self.call("look", "palette", "--primary", primary, *(["--accent", accent] if accent else []))

    def check_name(self, name):
        return self.call("look", "check-name", "--name", name or "")

    def logo_preview(self, out_dir, file=None, generate=False, repaint=None, primary=None):
        a = ["look", "logo-preview"] + ([file] if file and not generate and not repaint else []) + ["--out", out_dir]   # positionals before options (argparse)
        if generate:
            a += ["--generate"]
        elif repaint:
            a += ["--repaint", repaint]
        return self.call(*a, *(["--primary", primary] if primary else []))

    def visuals_preview(self, wiz):
        return self.call("visuals", "preview", "custom", *wiz.look_args())


class Wizard:
    """The user's choices. Feature ids are the stable ids of the backend, so a feature picked from two suns can only be in the set once."""

    def __init__(self):
        self.features = []         # add-on ids, in the order picked
        self.moons = []            # moon ids
        self.dm = None             # the winner when two display managers are wanted
        self.name = ""
        self.primary = "#4d8bff"
        self.accent = ""
        self.logo = None           # None | {"file": path} | {"generate": True} | {"repaint": sun}
        self.keep_repo = False     # the user accepts packages of a repository the new Sun no longer uses (they stay, without updates)
        self.art = "sol"           # the sun whose login screen, boot menu and wallpaper art the custom sun wears

    def toggle(self, fid, on=None, moon=False):
        lst = self.moons if moon else self.features
        on = (fid not in lst) if on is None else on
        if on and fid not in lst:
            lst.append(fid)
        elif not on and fid in lst:
            lst.remove(fid)

    def look_args(self):
        a = ["--name", self.name, "--primary", self.primary, "--art", self.art]
        if self.accent:
            a += ["--accent", self.accent]
        lg = self.logo or {}
        if lg.get("file"):
            a += ["--logo", lg["file"]]
        elif lg.get("repaint"):
            a += ["--repaint", lg["repaint"]]
        return a

    def source_args(self, dm=True):
        a = ["--features", ",".join(self.features)]
        if self.moons:
            a += ["--moons", ",".join(self.moons)]
        if self.dm and dm:
            a += ["--dm", self.dm]
        return a

    def args(self, *extra):
        return ["compose", *self.source_args(), "--look", "custom", *self.look_args(), *(["--keep-repo-packages"] if self.keep_repo else []), *extra]


def provenance_line(inherited, suns_by_id, tr=lambda s: s):
    """'Inherited from Polaris (tor-bridging, pentesting), Sirius (nix-management)': each add-on once, grouped by the sun it came from."""
    by = {}
    for fid, sun in inherited.items():
        by.setdefault(sun, []).append(fid)
    return tr("Inherited from") + " " + ", ".join(f"{suns_by_id.get(s, s)} ({', '.join(f)})" for s, f in by.items()) if by else ""


def plan_rows(pl, tr=lambda s: s):
    """The Review screen's lines, taken only from the backend plan: (label, [items]). The same lines for the window and the terminal."""
    v, inh, rp = pl["visual"], pl.get("inherited", {}), pl.get("repos") or {}
    given = lambda f: f"{f} ({tr('inherited from')} {inh[f]})" if f in inh else f
    repos = []
    if rp.get("switch_on") or rp.get("switch_off"):
        repos = [f"{tr('Order')}: {', '.join(rp['order'])}"]
        repos += [f"{tr(k)}: {', '.join(rp[key])}" for k, key in (("Switched on", "switch_on"), ("Switched off", "switch_off")) if rp[key]]
    rows = [(tr("Parent chain"), [" → ".join(reversed(pl["chain"]))] if len(pl.get("chain", [])) > 1 else []),
            (tr("Add-ons added"), [given(f) for f in pl["features_add"]]), (tr("Add-ons removed"), pl["features_remove"]), (tr("Overrides"), pl.get("overrides", [])),
            (tr("Repositories"), repos),
            (tr("Packages from a repository that is no longer enabled"), [f"{x['package']} ({x['repo']})" for x in pl.get("packages_repo_lost", [])]),
            (tr("Packages to install"), pl["packages_install"]), (tr("Packages to remove"), pl["packages_remove"]),
            (tr("Services to enable"), pl["services_enable"]), (tr("Services to disable"), pl["services_disable"]),
            (tr("Configuration"), pl["config"]), (tr("Files copied"), [f"{len(pl['files'])}"] if pl["files"] else []),
            (tr("Visual"), [f"{v['name']}  {v['primary']}", f"{tr('Wallpapers')}: {v['wallpapers']}", f"{tr('Logo')}: {v['logo'].get('mode')}", f"{tr('Identity')}: {v['identity']}"])]
    return [(k, list(i)) for k, i in rows if i]


def blockers(pl):
    """What stops the apply now, from the plan's `would_refuse`; `not root` is no stop, the window applies through pkexec."""
    return [b for b in pl.get("would_refuse", []) if not b.startswith("not root")]


def human_size(n):
    if n is None:
        return "?"
    for u in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or u == "GiB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def apply_argv(backend, wiz, privileged=True):
    """The command that applies, with progress as JSON lines (and a `cancel` line on stdin stops it before the next step). Privileged work goes through pkexec."""
    return (["pkexec"] if privileged and os.geteuid() != 0 and not os.environ.get("SUNSHINE_COMPOSE_NO_PKEXEC") else []) + \
        backend.argv(*wiz.args("--yes", "--events"))


def read_event(line):
    """One progress line -> dict, or None for anything that is not a JSON object (an unknown event type is passed on, the screens ignore it)."""
    try:
        ev = json.loads(line)
    except ValueError:
        return None
    return ev if isinstance(ev, dict) else None


def session_kind(env=None):
    """'gui' when a graphical session is there, else 'tui'."""
    env = os.environ if env is None else env
    return "gui" if env.get("WAYLAND_DISPLAY") or env.get("DISPLAY") else "tui"
