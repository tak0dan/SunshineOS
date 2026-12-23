#!/usr/bin/env python3
"""The one update notification: what is waiting, the Arch news that concern THIS system, orphans, .pacnew files and the restart flag.
  sunshine_notices.py --json      the facts        --message   "title\\nbody" for notify-send (nothing when there is nothing to say)
  --mark-told                     remember the news just shown (each item is announced once)        --all   include news already told
Idea from EndeavourOS's arch-news-for-you (news filtered by installed packages) and eos-update-notifier; written from scratch."""
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sunshine_news  # noqa: E402
from i18n import tr  # noqa: E402

ROOT = os.environ.get("SUNSHINE_ROOT", "")
STATE = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
TOLD = os.path.join(STATE, "sunshine", "news-told")
DAYS = 14                  # news older than this are not announced
FEED_TTL = 6 * 3600        # the feed is fetched at most every six hours
LOW_BATTERY = 15


def _out(*cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _lines(*cmd):
    return [l for l in (_out(*cmd) or "").splitlines() if l.strip()]


def mentioned(text, names):
    """The installed package names that appear in text as whole words ("linux" is not "linux-lts" and not "Linuxfest")."""
    return sorted(n for n in names if len(n) > 2 and re.search(rf"(?<![\w.+-]){re.escape(n)}(?![\w.+-])", text, re.I))


def told():
    try:
        with open(TOLD) as f:
            return set(f.read().split())
    except OSError:
        return set()


def news_for_you(installed, include_told=False, online=True):
    already = set() if include_told else told()
    out = []
    for n in sunshine_news.arch_news(limit=30, online=online, ttl=FEED_TTL):
        pk = mentioned(n["text"], installed)
        if pk and n["age"] <= DAYS and n["url"] not in already:
            out.append({**{k: n[k] for k in ("date", "title", "url", "action")}, "packages": pk})
    return out


def pacnew_count():
    n = 0
    for base, _dirs, files in os.walk(ROOT + "/etc"):
        n += sum(f.endswith(".pacnew") for f in files)
    return n


def boot_time():
    try:
        with open(ROOT + "/proc/stat") as f:
            return next(int(l.split()[1]) for l in f if l.startswith("btime "))
    except (OSError, StopIteration, ValueError):
        return 0


def reboot_packages():
    """What the pacman hook wrote down, unless the computer was restarted since (then the flag is stale)."""
    mark = ROOT + "/var/lib/sunshine/reboot-recommended"
    try:
        if os.stat(mark).st_mtime <= boot_time():
            return []
        with open(mark) as f:
            return sorted(set(f.read().split()))
    except OSError:
        return []


def low_battery():
    for bat in glob.glob(ROOT + "/sys/class/power_supply/BAT*"):
        try:
            if open(bat + "/status").read().strip() == "Discharging" and int(open(bat + "/capacity").read()) < LOW_BATTERY:
                return True
        except (OSError, ValueError):
            pass
    return False


def metered():
    return "yes" in (_out("nmcli", "-g", "GENERAL.METERED", "dev", "show") or "")


def distro_update():
    try:
        with open(os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "sunshine", "update-state.json")) as f:
            return bool(json.load(f).get("distro"))
    except (OSError, ValueError):
        return False


def summary(include_told=False):
    installed = set(_lines("pacman", "-Qq"))
    return {"busy": os.path.exists(ROOT + "/var/lib/pacman/db.lck"), "low_battery": low_battery(), "metered": metered(),
            "updates": len(_lines("checkupdates")), "distro": distro_update(),
            "news": news_for_you(installed, include_told, online=not metered()),
            "orphans": len(_lines("pacman", "-Qdtq")), "pacnew": pacnew_count(), "reboot": reboot_packages()}


def message(s):
    """(title, body), or None when nothing deserves the user's attention. Orphans and .pacnew files only ride along."""
    if s["busy"] or s["low_battery"] or not (s["updates"] or s["distro"] or s["news"] or s["reboot"]):
        return None
    lines = []
    if s["distro"]:
        lines.append(tr("A new Sunshine OS release is available."))
    if s["updates"]:
        lines.append(f"{s['updates']} {tr('package updates are ready.')}")
    for n in s["news"][:3]:
        lines.append(("! " if n["action"] else "") + n["title"])
    if len(s["news"]) > 3:
        lines.append(f"+{len(s['news']) - 3} {tr('more news for your packages')}")
    if s["orphans"]:
        lines.append(f"{s['orphans']} {tr('orphaned packages')}")
    if s["pacnew"]:
        lines.append(f"{s['pacnew']} {tr('.pacnew files to review')}")
    if s["reboot"]:
        lines.append(tr("A restart is recommended after updating:") + " " + ", ".join(s["reboot"][:4]))
    return tr("Updates are waiting"), "\n".join(lines)


def mark_told(news):
    os.makedirs(os.path.dirname(TOLD), exist_ok=True)
    with open(TOLD, "a") as f:
        f.write("".join(n["url"] + "\n" for n in news))


def main(argv):
    s = summary("--all" in argv)
    if "--mark-told" in argv:
        mark_told(s["news"])
    if "--message" in argv:
        m = message(s)
        if m:
            print(m[0] + "\n" + m[1])
    elif "--json" in argv:
        print(json.dumps(s))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
