#!/usr/bin/env python3
"""Generate pacman hooks and systemd units from automation.d/*.toml into a staged package tree: gen-automation.py AUTOMATION_D TREE"""
import pathlib
import sys
import tomllib

RUN = "/usr/lib/sunshine/hook-run"


def hook(h):
    t = [f"Operation = {o}" for o in h["operations"]]
    lines = ["[Trigger]", *t, "Type = Package", *[f"Target = {x}" for x in h["targets"]], "",
             "[Action]", f"Description = {h['description']}", f"When = {h['when']}"]
    flag = "--stdin " if h.get("needs_targets") else ""
    cmd = f"--builtin {h['builtin']}" if "builtin" in h else f"{h['id']} -- {h['exec']}"
    lines.append(f"Exec = {RUN} {flag}--timeout {h.get('timeout', 60)} {cmd}")
    if h.get("needs_targets"):
        lines.append("NeedsTargets")
    if h.get("abort_on_fail"):
        lines.append("AbortOnFail")
    return "\n".join(lines) + "\n"


def service(u, wanted=None):
    run = f"--builtin {u['builtin']}" if "builtin" in u else None
    execs = [f"ExecStart={RUN} {run}"] if run else [f"ExecStart={RUN} --timeout {u.get('timeout', 3600)} {u['id']} -- {e}" for e in u["exec"]]
    unit = ["[Unit]", f"Description={u['description']}", "ConditionPathExists=" + RUN]
    if u.get("condition"):
        unit.append(u["condition"])
    if u["kind"] == "boot":
        unit += ["After=local-fs.target", f"Before={u.get('before', 'multi-user.target')}"]
    if u["kind"] == "boot-ok":
        unit += ["After=graphical.target"]
    svc = ["", "[Service]", "Type=oneshot", "TimeoutStartSec=" + ("30" if u["kind"] == "boot" else "infinity"), *execs]
    if u["kind"] in ("timer", "path"):
        svc += ["Nice=15", "IOSchedulingClass=idle"]
    inst = ["", "[Install]", "WantedBy=" + ("graphical.target" if u["kind"] == "boot-ok" else "multi-user.target")] if u["kind"] in ("boot", "boot-ok") or u.get("boot") else []
    return "\n".join(unit + svc + inst) + "\n"


def main(src, tree):
    sysd = pathlib.Path(tree) / "usr/lib/systemd/system"
    hd = pathlib.Path(tree) / "usr/share/libalpm/hooks"
    sysd.mkdir(parents=True, exist_ok=True)
    hd.mkdir(parents=True, exist_ok=True)
    for f in sorted(pathlib.Path(src).glob("*.toml")):
        d = tomllib.loads(f.read_text())
        for h in d.get("hook", []):
            (hd / f"{h['order']}-sunshine-care-{h['id']}.hook").write_text(hook(h))
        for u in d.get("unit", []):
            (sysd / f"{u['name']}.service").write_text(service(u))
            wants = sysd / "timers.target.wants"
            if u["kind"] == "timer":
                (sysd / f"{u['name']}.timer").write_text(
                    f"[Unit]\nDescription={u['description']}\n\n[Timer]\nOnCalendar={u['oncalendar']}\nRandomizedDelaySec={u['delay']}\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n")
                wants.mkdir(exist_ok=True)
                (wants / f"{u['name']}.timer").symlink_to(f"../{u['name']}.timer")
            elif u["kind"] == "path":
                body = "".join(f"PathChanged={p}\n" for p in u["paths"])
                (sysd / f"{u['name']}.path").write_text(f"[Unit]\nDescription={u['description']}\n\n[Path]\n{body}\n[Install]\nWantedBy=multi-user.target\n")
                wd = sysd / "multi-user.target.wants"
                wd.mkdir(exist_ok=True)
                (wd / f"{u['name']}.path").symlink_to(f"../{u['name']}.path")
            if u["kind"] in ("boot", "boot-ok") or u.get("boot"):
                wd = sysd / ("graphical.target.wants" if u["kind"] == "boot-ok" else "multi-user.target.wants")
                wd.mkdir(exist_ok=True)
                (wd / f"{u['name']}.service").symlink_to(f"../{u['name']}.service")


if __name__ == "__main__":
    main(*sys.argv[1:3])
