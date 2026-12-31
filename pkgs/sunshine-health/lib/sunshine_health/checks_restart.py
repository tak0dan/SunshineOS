# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""What an update leaves behind: services still running a replaced library, and a restart that is pending.

Designed from the public behaviour of the kernel (/proc/PID/maps marks a replaced file "(deleted)") and of systemd (the cgroup names the unit).
The login, session and bus services can never be restarted under a running desktop, so they are only ever reported as "needs a restart"."""
import re
import time
from datetime import datetime

from .core import check, installed_system, issue, ok

# restarting these ends or freezes the user's session: they wait for a reboot
DEFERRED = re.compile(r"^(dbus(-broker)?\.service|systemd-logind\.service|systemd-journald\.service|systemd-udevd\.service|user@\d+\.service|user-\d+\.slice|"
                      r"session-[\w.-]+\.scope|init\.scope|(sddm|plasmalogin|gdm|lightdm|greetd|lxdm|cosmic-greeter)\.service|(auto)?getty@[\w.-]+\.service|"
                      r"polkit\.service|NetworkManager\.service|wpa_supplicant\.service)$")
# the same for units of a user's own manager: these are the desktop session itself
USER_DEFERRED = re.compile(r"^((plasma-(kwin_\w+|ksmserver|workspace\S*)|wayland-wm(-env)?@.*|wayland-session\S*|gnome-session\S*|org\.gnome\.Shell\S*|"
                           r"cosmic-session|xfce4-session|niri|sway|hyprland\S*|uwsm\S*)\.(service|scope))$")
USER_MANAGER = re.compile(r"/user@(\d+)\.service/")
LIB = re.compile(r"\s(/(?:usr|lib|lib64|opt)/\S*\.so\S*)\s+\(deleted\)\s*$")
BOOT_PKGS = re.compile(r"^(linux(-[\w]+)?|systemd(-libs)?|glibc|dbus(-broker)?|intel-ucode|amd-ucode|linux-firmware|mkinitcpio)$")


def _unit(cgroup):
    for part in reversed(cgroup.strip().split(":", 2)[-1].split("/")):     # a D-Bus activated unit has a colon in its name
        if part.endswith((".service", ".scope")):
            return part
    return ""


def desktop_running(ctx):
    return any(ctx.p("/run/user").glob("*/wayland-*")) or any(ctx.p("/tmp/.X11-unix").glob("X*")) if ctx.p("/run/user").is_dir() or ctx.p("/tmp/.X11-unix").is_dir() else False


@check("restart-needed", "Services using replaced libraries", "system",
       "every running process whose shared library was replaced on disk by an update (/proc/PID/maps), and the service it belongs to",
       "such a service keeps running old code (and old security holes) until it is restarted; some cannot be restarted without ending your session", 10, installed_system)
def restart_needed(ctx):
    safe, deferred, own, user = {}, {}, {}, 0
    for pid in sorted(p for p in ctx.p("/proc").iterdir() if p.name.isdigit()) if ctx.p("/proc").is_dir() else []:
        try:
            maps = (pid / "maps").read_text(errors="replace")
        except OSError:
            continue
        hit = next((m.group(1) for l in maps.splitlines() if (m := LIB.search(l))), "")
        if not hit:
            continue
        cgroup = (pid / "cgroup").read_text(errors="replace") if (pid / "cgroup").exists() else ""
        unit = _unit(cgroup)
        manager = USER_MANAGER.search(cgroup)
        if unit and (DEFERRED.match(unit) or manager and USER_DEFERRED.match(unit)):
            deferred.setdefault(unit, hit)
        elif not unit or unit.endswith(".scope"):
            user += 1
        elif manager:       # a unit of that user's manager: the system manager does not know it
            own.setdefault((int(manager.group(1)), unit), hit)
        else:
            safe.setdefault(unit, hit)
    if not (safe or own or deferred or user):
        return ok("no running process uses a library that an update replaced")
    desk = desktop_running(ctx)
    mine = {f"{u} (user {uid})": lib for (uid, u), lib in own.items()}
    ev = [f"{u}: {lib}" for u, lib in {**safe, **mine, **deferred}.items()][:10]
    sev = "low" if safe or own else "info"
    what = []
    if safe or own:
        what.append(f"{len(safe) + len(own)} service(s) can be restarted")
    if deferred:
        what.append(f"{len(deferred)} need a restart of the computer (login, session or bus services): {', '.join(sorted(deferred)[:5])}")
    if user:
        what.append(f"{user} program(s) of your session: close and open them again")
    return issue(sev, "; ".join(what), "an update replaced a library while its users kept running", "restart the listed services; the others at the next reboot",
                 *ev, safe=sorted(safe), user_safe=[list(k) for k in sorted(own)], deferred=sorted(deferred), user=user, desktop=desk)


@check("reboot-pending", "Restart pending", "boot",
       "whether a package that is only fully active after a restart (kernel, systemd, glibc, dbus, microcode, firmware) was upgraded since the computer started",
       "until the restart the old kernel or system manager keeps running, and fixes of the update are not in effect", 6, installed_system)
def reboot_pending(ctx):
    boot = next((int(l.split()[1]) for l in ctx.read("/proc/stat").splitlines() if l.startswith("btime")), 0)
    names = set()
    for l in ctx.read("/var/log/pacman.log").splitlines():
        m = re.match(r"\[([^\]]+)\] \[ALPM\] (?:upgraded|installed|downgraded) (\S+) ", l)
        if not m or not BOOT_PKGS.match(m.group(2)):
            continue
        try:
            t = datetime.fromisoformat(m.group(1)).timestamp()
        except ValueError:
            continue
        if boot and t > boot:
            names.add(m.group(2))
    if ctx.exists("/run/reboot-required"):
        names.add("(marker /run/reboot-required)")
    if not names:
        return ok("nothing that needs a restart was upgraded since the computer started" if boot else "no restart marker found (boot time unknown)")
    return issue("info", f"{len(names)} package(s) upgraded since the start need a restart to take effect", "the update replaced code that is already running",
                 "restart the computer when it suits you", *sorted(names)[:10], pkgs=sorted(names))
