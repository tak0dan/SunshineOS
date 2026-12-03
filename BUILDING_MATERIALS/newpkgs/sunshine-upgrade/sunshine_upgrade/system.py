"""The upgrade itself: mounting, the safety checks, running the installer into the prepared space, the follow-up steps and the rollback."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from . import files, inventory

TOP = "/mnt/sunshine-upgrade-top"
TARGET = "/mnt/sunshine-target"
JOURNAL = ".sunshine-upgrade/journal.json"
NEED_GB = int(os.environ.get("SUNSHINE_UPGRADE_NEED_GB", "14"))
APP_PREFIX = "sunshine-app-"
RESERVED = {"root", "sunshine-live", "nobody"}


def log(msg):
    print(f"==> {msg}", flush=True)


def sh(*cmd, check=True, **kw):
    r = subprocess.run(cmd, text=True, capture_output=True, **kw)
    if check and r.returncode != 0:
        raise files.UpgradeError(f"{' '.join(cmd[:3])}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def lsblk():
    out = sh("lsblk", "-J", "-o", "PATH,FSTYPE,UUID,PARTTYPE,PKNAME,LABEL,PARTUUID").stdout
    flat = []

    def walk(items):
        for it in items:
            flat.append(it)
            walk(it.get("children", []))
    walk(json.loads(out)["blockdevices"])
    return flat


def mount(device, where, options=""):
    os.makedirs(where, exist_ok=True)
    sh("mount", *(["-o", options] if options else []), device, where)


def umount(where):
    if os.path.ismount(where):
        if sh("umount", "-R", where, check=False).returncode:
            sh("umount", "-Rl", where, check=False)


def device_for(spec, devices):
    """/etc/fstab source (UUID=, PARTUUID=, LABEL=, path) -> device path present now."""
    key, _, value = spec.partition("=")
    column = {"UUID": "uuid", "PARTUUID": "partuuid", "LABEL": "label"}.get(key)
    for d in devices:
        if (column and d.get(column) == value) or d["path"] == spec:
            return d["path"]
    return None


# ---------------------------------------------------------------- detection (read-only)
def detect():
    found = []
    devices = lsblk()
    for d in devices:
        if d.get("fstype") not in ("btrfs", "ext4"):
            continue
        tmp = tempfile.mkdtemp(prefix="sunshine-detect-")
        try:
            opts = "ro,subvolid=5" if d["fstype"] == "btrfs" else "ro,noload"
            if sh("mount", "-o", opts, d["path"], tmp, check=False).returncode:
                continue
            for sub in ("@", ""):
                root = os.path.join(tmp, sub) if sub else tmp
                if os.path.isdir(os.path.join(root, "etc")) and inventory.is_sunshine(root):
                    info = inventory.describe(root)
                    rows = info.pop("fstab")
                    info.update(device=d["path"], fs=d["fstype"], root_subdir=sub, disk="/dev/" + d["pkname"] if d.get("pkname") else d["path"])
                    esp = next((device_for(r["source"], devices) for r in rows if r["target"] in ("/boot/efi", "/efi", "/boot") and r["type"] == "vfat"), None)
                    home = next((r for r in rows if r["target"] == "/home"), None)
                    home_dev = device_for(home["source"], devices) if home else None
                    info.update(esp=esp, separate_home=home_dev if home_dev and home_dev != d["path"] else None,
                                encrypted=any(r["source"].startswith("/dev/mapper/") for r in rows if r["target"] == "/"))
                    for u in info["users"]:
                        u.pop("hash", None)      # never leaves this process
                    found.append(info)
                    break
        finally:
            umount(tmp)
            try:
                os.rmdir(tmp)
            except OSError:
                pass
    return found


# ---------------------------------------------------------------- checks
def check_plan(plan, install):
    new = plan.get("new_user", "")
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", new) or new in RESERVED:
        raise files.UpgradeError("the new user name is not valid")
    if any(u["name"] == new for u in install["users"]):
        raise files.UpgradeError(f"{new} already exists on the old system: the new user needs a new name")
    if plan.get("users_mode") not in ("preserve", "merge"):
        raise files.UpgradeError("users_mode must be preserve or merge")
    if install.get("encrypted"):
        raise files.UpgradeError("encrypted systems cannot be upgraded in place yet: back up your data and install fresh")
    if os.path.isdir("/sys/firmware/efi") and not install.get("esp"):
        raise files.UpgradeError("no EFI system partition was found in the old system's /etc/fstab")
    for name in plan.get("packages", []):
        if not re.fullmatch(r"[a-z0-9][a-z0-9@._+-]{0,127}", name):
            raise files.UpgradeError(f"invalid package name: {name!r}")
    password = plan.get("password_file", "")
    if not (os.path.isfile(password) and os.stat(password).st_mode & 0o077 == 0):
        raise files.UpgradeError("the password file must exist and be readable by root only")


# ---------------------------------------------------------------- apply
def apply(plan):
    if os.geteuid() != 0:
        raise files.UpgradeError("run as root")
    if not os.path.isdir("/run/archiso"):
        raise files.UpgradeError("upgrade from the Sunshine OS live system: the installed system must not be running")
    matches = [i for i in detect() if i["device"] == plan.get("device")]
    if not matches:
        raise files.UpgradeError(f"no Sunshine OS installation found on {plan.get('device')}")
    install = matches[0]
    check_plan(plan, install)
    stamp = time.strftime("%Y%m%d-%H%M")
    umount(TARGET)
    umount(TOP)
    mount(install["device"], TOP, "subvolid=5" if install["fs"] == "btrfs" else "")
    journal = None
    try:
        free = shutil.disk_usage(TOP).free / 1e9
        if free < NEED_GB:
            raise files.UpgradeError(f"{free:.0f} GB free: the upgrade needs at least {NEED_GB} GB (the old system is kept until you remove it)")
        jpath = os.path.join(TOP, JOURNAL)
        if os.path.exists(jpath):
            os.rename(jpath, jpath + f".{stamp}.previous")
        journal = files.Journal(jpath)
        os.chmod(os.path.dirname(jpath), 0o700)
        old_root = os.path.join(TOP, install["root_subdir"]) if install["root_subdir"] else TOP
        full_users = inventory.users(old_root)
        home_names = [u["name"] for u in full_users]
        home_dir = os.path.join(TOP, "@home") if os.path.isdir(os.path.join(TOP, "@home")) else os.path.join(old_root, "home")
        if not install["separate_home"] and os.path.lexists(os.path.join(home_dir, plan["new_user"])):
            raise files.UpgradeError(f"/home/{plan['new_user']} already exists: choose another name for the new user")
        journal.data["info"] = {"install": install, "stamp": stamp, "users": full_users, "plan": {k: v for k, v in plan.items() if k != "password_file"},
                                "extra_mounts": inventory.extra_mounts(inventory.fstab(old_root)), "identity": inventory.identity(old_root),
                                "flavor": inventory.flavor(old_root)}
        journal.save()
        os.chmod(jpath, 0o600)

        log("Setting the old system aside (nothing is formatted or deleted)")
        if install["fs"] == "btrfs" and install["root_subdir"] == "@":
            old = files.move_aside_btrfs(journal, TOP, stamp)
            mount(install["device"], TARGET, "subvol=@,noatime")
            for sub, where in (("@home", "home"), ("@cache", "var/cache"), ("@log", "var/log")):
                os.makedirs(f"{TARGET}/{where}", exist_ok=True)
                mount(install["device"], f"{TARGET}/{where}", f"subvol={sub},noatime")
        else:
            old = files.move_aside_directory(journal, TOP, stamp)
            mount(install["device"], TARGET)
            os.makedirs(f"{TARGET}/home", exist_ok=True)
        journal.data["info"]["old_root"] = old
        journal.save()
        if install["separate_home"]:
            mount(install["separate_home"], f"{TARGET}/home")
            if os.path.lexists(f"{TARGET}/home/{plan['new_user']}"):
                raise files.UpgradeError(f"/home/{plan['new_user']} already exists: choose another name for the new user")
        if os.path.isdir("/sys/firmware/efi"):
            os.makedirs(f"{TARGET}/boot/efi", exist_ok=True)
            mount(install["esp"], f"{TARGET}/boot/efi")

        log("Installing the new Sunshine OS next to your files")
        ids = {u["uid"] for u in full_users} | {u["gid"] for u in full_users}
        new_uid = max(ids | {999}) + 1
        who = journal.data["info"]["identity"]
        env = dict(os.environ, SUNSHINE_AUTO="1", SUNSHINE_PREPARED="1", SUNSHINE_UPGRADE="1", SUNSHINE_USER=plan["new_user"], SUNSHINE_UID=str(new_uid),
                   SUNSHINE_PASS_FILE=plan["password_file"], SUNSHINE_FS=install["fs"], SUNSHINE_DISK=install["disk"], SUNSHINE_ROOT_DEV=install["device"],
                   SUNSHINE_ESP_DEV=install.get("esp") or "", SUNSHINE_FLAVOR=journal.data["info"]["flavor"], SUNSHINE_POST_HOOK=f"{os.path.abspath(sys.argv[0])} hook {jpath}")
        for key, var in (("hostname", "SUNSHINE_HOSTNAME"), ("timezone", "SUNSHINE_TZ"), ("locale", "SUNSHINE_LOCALE"), ("keymap", "SUNSHINE_KEYMAP")):
            if who.get(key):
                env[var] = who[key]
        rc = subprocess.run([os.environ.get("SUNSHINE_INSTALLER", "/usr/local/bin/sunshine-install")], env=env).returncode
        if rc != 0:
            raise files.UpgradeError(f"the installation step failed (code {rc}); see /var/log/sunshine-install.log")
        journal = files.Journal(jpath)          # the hook added steps
        if not journal.data["info"].get("hook_done"):
            raise files.UpgradeError("the follow-up steps (users, settings) did not finish")
        journal.data["state"] = "done"
        for u in journal.data["info"]["users"]:
            u.pop("hash", None)          # not needed once the accounts exist
        journal.save()
        log("Upgrade finished. Your old system is kept; remove it later with: sudo sunshine-upgrade cleanup")
        return 0
    except BaseException as e:
        log(f"The upgrade stopped: {e}")
        if journal is not None and journal.data["steps"]:
            log("Putting everything back as it was")
            umount(TARGET)
            journal = files.Journal(journal.path)
            problems = files.undo(journal)
            set_aside_new_home(install, plan)
            if not problems:
                restore_boot(install)
                log("Your previous system is restored.")
            else:
                log("Rollback was not complete: " + "; ".join(problems[:5]))
        raise
    finally:
        umount(TARGET)
        umount(TOP)


def set_aside_new_home(install, plan):
    """After a rollback the home made for the new account is renamed (never deleted). apply() refused names whose home already existed."""
    base = TOP + ("/@home" if os.path.isdir(f"{TOP}/@home") else "/home")
    separate = install.get("separate_home")
    if separate:
        base = f"{TARGET}-home"
        mount(separate, base)
    path = os.path.join(base, plan["new_user"])
    if os.path.isdir(path):
        os.rename(path, path + ".sunshine-failed")
    if separate:
        umount(base)


# ---------------------------------------------------------------- follow-up steps, run by the installer inside the prepared target
def chroot(target, *cmd, check=True, **kw):
    return sh("arch-chroot", target, *cmd, check=check, **kw)


def hook(jpath, target):
    journal = files.Journal(jpath)
    info = journal.data["info"]
    plan, old = info["plan"], info["old_root"]
    new_user = plan["new_user"]
    new_line = next(l.split(":") for l in inventory.read(f"{target}/etc/passwd").splitlines() if l.startswith(new_user + ":"))
    owner = (int(new_line[2]), int(new_line[3]))
    have_groups = {l.split(":")[0]: int(l.split(":")[2]) for l in inventory.read(f"{target}/etc/group").splitlines() if l.count(":") == 3}
    report = {"users": [], "merged": {"files": 0, "settings": 0}, "packages": {}, "warnings": []}

    if plan["users_mode"] == "preserve":
        for u in info["users"]:
            name = u["name"]
            if f"\n{name}:" in "\n" + inventory.read(f"{target}/etc/passwd"):
                report["warnings"].append(f"user {name} already exists on the new system; not recreated")
                continue
            group = u["group"] if u["group"] not in have_groups else name
            if u["gid"] not in have_groups.values():
                chroot(target, "groupadd", "-g", str(u["gid"]), group, check=False)
            shell = u["shell"] if os.path.exists(target + u["shell"]) else "/bin/bash"
            groups = [g for g in u["groups"] if g in have_groups]
            r = chroot(target, "useradd", "-M", "-u", str(u["uid"]), "-g", str(u["gid"]), "-d", u["home"], "-s", shell, "-c", u["gecos"],
                       *(["-G", ",".join(groups)] if groups else []), name, check=False)
            if r.returncode:
                report["warnings"].append(f"user {name} could not be recreated: {r.stderr.strip()}")
                continue
            chroot(target, "chpasswd", "-e", input=f"{name}:{u['hash']}\n")       # the hash travels on standard input only
            report["users"].append(name)
    else:
        new_home = f"{target}/home/{new_user}"
        for u in info["users"]:
            source = target + u["home"]
            if u["home"].startswith("/home/") and os.path.isdir(source) and os.path.realpath(source) != os.path.realpath(new_home):
                log(f"Merging the files of {u['name']} into /home/{new_user}")
                files.merge_home(journal, source, new_home, u["name"], owner, report["merged"])
            else:
                report["warnings"].append(f"the home of {u['name']} ({u['home']}) is not under /home: left where it is")

    # settings of the computer: network connections, SSH host keys, the user's extra drives
    kept = []
    for rel in ("etc/NetworkManager/system-connections", "etc/ssh"):
        src = os.path.join(old, rel)
        if not os.path.isdir(src):
            continue
        for name in os.listdir(src):
            if rel == "etc/ssh" and not name.startswith("ssh_host_"):
                continue
            os.makedirs(os.path.join(target, rel), exist_ok=True)
            shutil.copy2(os.path.join(src, name), os.path.join(target, rel, name))
            st = os.stat(os.path.join(src, name))
            os.chown(os.path.join(target, rel, name), 0, st.st_gid if rel == "etc/ssh" else 0)
            kept.append(f"{rel}/{name}")
    # Sirius: the declaration of packages and services is the person's own file; the new system's starter copy gives way to it
    declared = "etc/sunshine/declarative.toml"
    if info.get("flavor") == "sirius" and os.path.isfile(os.path.join(old, declared)):
        os.makedirs(f"{target}/etc/sunshine", exist_ok=True)
        if os.path.isfile(f"{target}/{declared}"):
            shutil.copy2(f"{target}/{declared}", f"{target}/{declared}.new-release")
        shutil.copy2(os.path.join(old, declared), f"{target}/{declared}")
        kept.append(declared)
    report["settings_kept"] = len(kept)
    if info["extra_mounts"]:
        with open(f"{target}/etc/fstab", "a") as f:
            f.write("\n# your drives from the previous installation (nofail: a missing drive never blocks the start)\n")
            for r in info["extra_mounts"]:
                options = r["options"] if "nofail" in r["options"] else r["options"] + ",nofail"
                parts = r["line"].split()
                parts[3] = options
                f.write("\t".join(parts) + "\n")
                os.makedirs(target + r["target"], exist_ok=True)

    wanted = plan.get("packages", [])
    # The apps ticked here are the only ones the first update may add: it must not bring back an app the person did not keep.
    # (It also installs the ticked sunshine-app-* packages that cannot be installed now: they exist only in the Sunshine repository.)
    apps = [p[len(APP_PREFIX):] for p in wanted if p.startswith(APP_PREFIX)]
    os.makedirs(f"{target}/var/lib/sunshine", exist_ok=True)
    with open(f"{target}/var/lib/sunshine/installer-apps.json", "w") as f:
        json.dump({"selected": apps}, f)
        f.write("\n")
    if wanted:
        log(f"Keeping {len(wanted)} of your packages")
        online = sh("curl", "-fsS", "--max-time", "10", "-o", "/dev/null", "-I", "https://archlinux.org/", check=False).returncode == 0
        left = list(wanted)
        if online:
            chroot(target, "pacman", "-Sy", "--noconfirm", check=False)
            known = [p for p in wanted if chroot(target, "pacman", "-Si", p, check=False).returncode == 0]
            if known and chroot(target, "pacman", "-S", "--needed", "--noconfirm", *known, check=False).returncode == 0:
                left = [p for p in wanted if p not in known]
                report["packages"]["installed"] = known
        later_apps = [p for p in left if p.startswith(APP_PREFIX)]
        if later_apps:
            report["packages"]["first_update_apps"] = later_apps
            left = [p for p in left if p not in later_apps]
        if left:
            # the rest (AUR, or no network now) is installed at the first update, from its real source
            os.makedirs(f"{target}/var/lib/sunshine", exist_ok=True)
            with open(f"{target}/var/lib/sunshine/wanted-packages", "w") as f:
                f.write("\n".join(left) + "\n")
            report["packages"]["first_update"] = left

    os.makedirs(f"{target}/var/lib/sunshine/upgrade", exist_ok=True)
    with open(f"{target}/var/lib/sunshine/upgrade/report.json", "w") as f:
        json.dump({"stamp": info["stamp"], "mode": plan["users_mode"], "new_user": new_user, "old_system": os.path.basename(old), **report}, f, indent=2)
    journal.data["info"]["hook_done"] = True
    journal.data["info"]["report"] = report
    journal.save()
    for w in report["warnings"]:
        log("warning: " + w)
    return 0


# ---------------------------------------------------------------- going back
def restore_boot(install):
    """Reinstall the old system's boot loader (the failed or rolled-back installation may have replaced it)."""
    if not install.get("esp") and os.path.isdir("/sys/firmware/efi"):
        return
    where = TARGET
    umount(where)
    try:
        mount(install["device"], where, "subvol=@" if install["root_subdir"] == "@" else "")
        if install["root_subdir"] == "@":
            for sub, d in (("@home", "home"), ("@cache", "var/cache"), ("@log", "var/log")):
                sh("mount", "-o", f"subvol={sub}", install["device"], f"{where}/{d}", check=False)
        if os.path.isdir("/sys/firmware/efi"):
            mount(install["esp"], f"{where}/boot/efi")
            chroot(where, "grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=SunshineOS", check=False)
            chroot(where, "grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--removable", check=False)
        else:
            chroot(where, "grub-install", "--target=i386-pc", install["disk"], check=False)
        chroot(where, "grub-mkconfig", "-o", "/boot/grub/grub.cfg", check=False)
    except files.UpgradeError as e:
        log(f"the old boot loader could not be reinstalled automatically ({e}); use sunshine-rescue bootloader")
    finally:
        umount(where)


def rollback(device):
    if not os.path.isdir("/run/archiso"):
        raise files.UpgradeError("roll back from the Sunshine OS live system")
    fs = next((d["fstype"] for d in lsblk() if d["path"] == device), None)
    mount(device, TOP, "subvolid=5" if fs == "btrfs" else "")
    try:
        jpath = os.path.join(TOP, JOURNAL)
        if not os.path.exists(jpath):
            raise files.UpgradeError("there is no upgrade to roll back on this disk")
        journal = files.Journal(jpath)
        if journal.data.get("state") == "rolled back":
            raise files.UpgradeError("this upgrade was already rolled back")
        install = journal.data["info"]["install"]
        if install.get("separate_home") and journal.data["info"]["plan"]["users_mode"] == "merge":
            mount(install["separate_home"], f"{TARGET}-home")
            raise files.UpgradeError("rolling back a merge on a separate /home partition is not automated yet; the journal lists every move")
        problems = files.undo(journal)
        set_aside_new_home(install, journal.data["info"]["plan"])
        if problems:
            raise files.UpgradeError("rollback incomplete: " + "; ".join(problems[:5]))
        restore_boot(install)
        log("The previous system is back. The upgraded one is kept in *.sunshine-failed (delete it when you are sure).")
        return 0
    finally:
        umount(TOP)
