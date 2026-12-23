# SPDX-License-Identifier: GPL-3.0-or-later
"""Convert an Arch based system into Sunshine OS: refuse what is unsafe, back up, go phase by phase, verify, undo on failure.
Reuses what Sunshine OS ships: sunshine-repo, sunshine-identity, sunshine-snapshot, sunshine-sddm-theme, the package lists."""
import copy
import hashlib
import json
import os
import re
import shutil
import tempfile
import time

from .checks import STATE, broken_db_entries, same_file
from .engine import ask, check_all, fix_all, print_outcome, print_report
from .pacman import move

BASE = f"{STATE}/health/transform"
REPO_KEY = "D529E172B85954614BE625CDA74372511A583EBA"      # as pinned by sunshine-keyring and sunshine-converge
DEFAULT_URL = "https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d"
SUPPORTED = ("arch", "endeavouros", "cachyos", "manjaro", "garuda", "sunshine", "sunshineos")
MARK_IMAGE = "/etc/sunshine/.image-build"                  # sunshine-migrate does nothing while this exists
# configuration that a rollback puts back
SAVED = ["/etc/pacman.conf", "/etc/pacman.d/mirrorlist", "/etc/pacman.d/hooks", "/etc/os-release", "/usr/lib/os-release",
         "/etc/lsb-release", "/etc/issue", "/etc/motd", "/etc/default/grub", "/boot/grub/grub.cfg", "/etc/mkinitcpio.conf",
         "/etc/sddm.conf", "/etc/sddm.conf.d", "/etc/systemd/system/display-manager.service"]
NET_UNITS = ("NetworkManager.service", "systemd-networkd.service", "dhcpcd.service", "connman.service")
GARUDA_HOOKS = ("20-os-release.hook", "20-lsb-release.hook")   # they rewrite the identity after every transaction


class Abort(Exception):
    pass


class Transform:
    def __init__(self, ctx):
        self.ctx, self.sys, self.pac, self.opts = ctx, ctx.sys, ctx.pac, ctx.opts
        self.j = self.load()

    # ---------------------------------------------------------------- journal
    def load(self):
        try:
            return json.loads(self.sys.read(f"{BASE}/journal.json") or "{}")
        except ValueError:
            return {}

    def save(self):
        self.sys.write(f"{BASE}/journal.json", json.dumps(self.j, indent=1) + "\n", mode=0o600)

    def note(self, key, line):
        items = self.j.setdefault(key, [])
        if line not in items:
            items.append(line)
        self.sys.log(f"    {line}")

    @property
    def dir(self):
        return f"{BASE}/{self.j['id']}"

    def packages(self):
        r = self.pac.query("-Q")
        if not r.ok:
            raise Abort("the installed packages could not be listed: " + r.text[-200:])
        return dict(l.split()[:2] for l in r.out.splitlines() if l.strip())

    def repo_url(self):
        url = self.opts.repo_url or self.j.get("repo_url") or os.environ.get("SUNSHINE_REPO_URL")
        if not url:
            m = re.search(r"^SUNSHINE_REPO_URL=(\S+)", self.sys.read("/usr/share/sunshine/channels.conf"), re.M)
            url = m.group(1) if m else DEFAULT_URL
        return url.rstrip("/")

    def distro(self):
        osr = self.sys.os_release()
        return osr.get("ID", ""), osr.get("ID_LIKE", "").split(), osr.get("PRETTY_NAME", "unknown")

    def want_lists(self):
        if self.j.get("minimal", self.opts.minimal):
            return []
        return ["desktop.txt"] + (["hyprland.txt"] if self.j.get("hyprland", self.opts.hyprland) else [])

    # ---------------------------------------------------------------- preflight: reads only
    def preflight(self):
        s = self.sys
        stop, warn = [], []
        ident, like, pretty = self.distro()
        if not s.which("pacman"):
            return [f"{pretty} has no pacman: only Arch based systems can be converted"], warn
        if ident in ("artix",) or not (s.exists("/usr/lib/systemd/systemd")):
            return [f"{pretty} does not use systemd (Artix and the like): Sunshine OS needs systemd"], warn
        if ident in ("steamos", "holo"):
            return ["SteamOS has a read-only A/B system image that updates would overwrite: not supported"], warn
        if ident not in SUPPORTED:
            if "arch" not in like:
                stop.append(f"{pretty} is not an Arch based system")
            elif not self.opts.force_derivative:
                stop.append(f"{pretty} is an Arch derivative that was never tested: --force-derivative to go on")
        if ident == "manjaro" and not (self.opts.accept_branch_switch or self.j.get("branch_switch")):
            stop.append("Manjaro holds packages back; converting switches to the Arch repositories "
                        "(an upgrade that cannot be undone package by package): --accept-branch-switch to go on")
        machine = s.run(["uname", "-m"]).out
        if machine != "x86_64":
            stop.append(f"only x86_64 is supported (this is {machine})")
        if s.is_live():
            stop.append("this is a live session: convert the installed system")
        if s.in_snapshot():
            stop.append("a snapshot is booted: restore it first")
        if "ro" in s.run(["findmnt", "-no", "OPTIONS", "/"]).out.split(","):
            stop.append("the root filesystem is read-only")
        if self.pac.lock_held():
            stop.append("a package manager is running: let it finish")
        need = (3 if self.opts.minimal else 12 + (3 if self.opts.hyprland else 0)) * 1024 ** 3
        df = s.run(["df", "-B1", "--output=avail", "/"])
        if not df.ok:
            stop.append("free disk space could not be read")
        elif int(df.out.split()[-1]) < need:
            stop.append(f"not enough free space on /: {int(df.out.split()[-1]) // 1024 ** 3} GB, "
                        f"need {need // 1024 ** 3} GB (--minimal needs 3)")
        if s.exists("/boot/grub") and not s.is_container():
            boot = s.run(["df", "-B1", "--output=avail", "/boot"])
            if boot.ok and int(boot.out.split()[-1]) < 60 * 1024 ** 2:
                stop.append("/boot has less than 60 MB free: a kernel update would fail half way")
        for bat in s.glob("/sys/class/power_supply/BAT*"):
            if s.read(bat + "/status").strip() == "Discharging" and int(s.read(bat + "/capacity", "100").strip() or 100) < 40:
                stop.append("battery below 40% and discharging: plug the computer in")
        if ident == "cachyos":
            warn.append("CachyOS repositories and kernel stay as they are, above core")
        dm = self.display_manager()
        if dm and "sddm" not in dm:
            warn.append(f"your display manager ({dm}) stays; Sunshine's login screen needs SDDM")
        enabled = self.enabled_network()
        if enabled and "NetworkManager.service" not in enabled:
            warn.append(f"your network service ({', '.join(enabled)}) stays; NetworkManager is not switched on")
        return stop, warn

    def display_manager(self):
        link = self.sys.path("/etc/systemd/system/display-manager.service")
        return os.path.basename(os.readlink(link)) if os.path.islink(link) else ""

    def enabled_network(self):
        return [u for u in NET_UNITS if self.sys.run(["systemctl", "is-enabled", u]).out == "enabled"]

    def fetch(self, name, to):
        r = self.sys.run(["curl", "--proto", "=https,file", "--tlsv1.2", "-fsSL", "--retry", "3", "--max-time", "120",
                          "-o", to, f"{self.repo_url()}/{name}"], timeout=600)
        if not r.ok:
            raise Abort(f"cannot download {self.repo_url()}/{name}: {r.err[-200:]}")

    def simulate(self):
        """Resolve sunshine-base against a scratch copy of the databases. Nothing on the system is touched."""
        with tempfile.TemporaryDirectory(prefix="sunshine-sim-") as tmp:
            os.chmod(tmp, 0o755)           # pacman downloads as its own user
            os.makedirs(f"{tmp}/db/sync", mode=0o755)
            os.symlink(self.sys.path("/var/lib/pacman/local"), f"{tmp}/db/local")
            conf = self.sys.read("/etc/pacman.conf")
            conf = re.sub(r"\n\[sunshine\]\n(?:[^\[\n][^\n]*\n)*", "\n", conf)
            conf += f"\n[sunshine]\nSigLevel = Never\nServer = {self.repo_url()}\n"
            if self.distro()[0] == "manjaro":
                from .pacman import FALLBACK_MIRRORS
                conf = conf.replace("Include = /etc/pacman.d/mirrorlist", f"Server = {FALLBACK_MIRRORS[0]}")
            open(f"{tmp}/pacman.conf", "w").write(conf)
            base = ["pacman", "--config", f"{tmp}/pacman.conf", "--dbpath", f"{tmp}/db", "--logfile", "/dev/null"]
            r = self.sys.run([*base, "-Syy"], timeout=900)
            if not r.ok:
                raise Abort("the package databases cannot be downloaded: " + r.text[-300:])
            r = self.sys.run([*base, "-Sp", "--needed", "--noconfirm", "--print-format", "%n",
                              "sunshine-keyring", "sunshine-base"], timeout=600)
            if not r.ok:
                raise Abort("Sunshine OS cannot be installed on this system: " + r.text[-500:])
            return r.out.split()

    # ---------------------------------------------------------------- backup
    def copy(self, src, dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_symlink():
            if os.path.lexists(dst):
                dst.unlink()
            os.symlink(os.readlink(src), dst)
        elif src.is_dir():
            shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)

    def backup(self):
        s = self.sys
        root = s.path(f"{self.dir}/backup")
        root.mkdir(parents=True, exist_ok=True)
        os.chmod(root, 0o700)
        present = []
        for p in SAVED:
            if os.path.lexists(s.path(p)):
                self.copy(s.path(p), s.path(f"{self.dir}/backup/files{p}"))
                present.append(p)
        self.j["saved"] = present
        for name, args in (("packages.txt", "-Q"), ("explicit.txt", "-Qqe"), ("foreign.txt", "-Qm")):
            s.write(f"{self.dir}/backup/{name}", self.pac.query(args).out + "\n", mode=0o600)
        for name, rel in (("etc.tar.gz", "etc"), ("pacman-local.tar.gz", "var/lib/pacman/local")):
            r = s.run(["tar", "-C", s.root or "/", "-czf", str(s.path(f"{self.dir}/backup/{name}")),
                       "--warning=no-file-changed", rel], timeout=900)
            if r.code not in (0, 1):
                raise Abort(f"the backup of /{rel} failed, nothing was changed: {r.err[-200:]}")
        self.snapshot()

    def snapshot(self):
        text = "before Sunshine OS conversion"
        for argv in (["sunshine-snapshot", "create", text], ["snapper", "-c", "root", "create", "-d", text],
                     ["timeshift", "--create", "--comments", text, "--scripted"]):
            if self.sys.which(argv[0]) and self.sys.run(argv, timeout=1800).ok:
                self.note("notes", f"restore point made with {argv[0]}")
                return
        if self.ctx.root_fs() == "btrfs":
            target = f"/.sunshine-pre-transform-{self.j['id']}"
            if self.sys.run(["btrfs", "subvolume", "snapshot", "-r", self.sys.root or "/", str(self.sys.path(target))]).ok:
                self.note("notes", f"btrfs snapshot of the system in {target}")
                return
        self.note("notes", "no restore point tool: rollback restores configuration and packages from the file backup only")

    # ---------------------------------------------------------------- transactions
    def tx(self, args, targets=(), keep_conflicts=False, required=True):
        result = self.pac.transaction(args, targets, keep_conflicts=keep_conflicts)
        for line in result.preserved:
            self.note("preserved", line)
        for line in result.notes:
            self.sys.log("    " + line)
        for incoming, installed in result.conflicts:
            self.note("conflicts", f"{incoming} conflicts with your {installed}: yours kept, {incoming} not installed")
        if required and not result.ok:
            raise Abort("; ".join(result.errors))
        return result

    # ---------------------------------------------------------------- phases
    def phase_repair(self):
        """The system must be sound before anything is added: the ordinary repair loop."""
        opts = copy.copy(self.opts)
        opts.only = "pacman,stale_lock,local_database,interrupted_transaction,keyring,mirrorlist,sync_databases,time_sync,dependencies"
        opts.skip = None
        ctx = copy.copy(self.ctx)
        ctx.opts = opts
        report, _fixed, reasons = fix_all(ctx, check_all(ctx))
        if broken_db_entries(ctx):
            raise Abort("the package database is damaged and could not be repaired")
        for _n, i in report.problems:
            self.sys.log(f"    still open: {i.description} {reasons.get(i.key, '')}")

    def phase_prepare(self):
        s = self.sys
        ident = self.distro()[0]
        if ident == "garuda":
            for hook in GARUDA_HOOKS:
                mask = s.path(f"/etc/pacman.d/hooks/{hook}")
                if s.exists(f"/usr/share/libalpm/hooks/{hook}") and not os.path.lexists(mask):
                    mask.parent.mkdir(parents=True, exist_ok=True)
                    os.symlink("/dev/null", mask)
                    self.j.setdefault("created", []).append(f"/etc/pacman.d/hooks/{hook}")
        if ident == "manjaro" or self.j.get("branch_switch"):
            self.j["branch_switch"] = True
            self.save()
            self.pac.remedy_mirrors(3, branch_switch=True)
            conf = s.read("/etc/pacman.conf")
            s.write("/etc/pacman.conf", re.sub(r"^SyncFirst.*\n", "", conf, flags=re.M))
        self.trust_key()
        conf = s.read("/etc/pacman.conf")
        block = f"[sunshine]\nSigLevel = PackageRequired DatabaseOptional\nServer = {self.repo_url()}\n"
        conf = re.sub(r"\n\[sunshine\]\n(?:[^\[\n][^\n]*\n)*", "\n", conf).rstrip("\n")
        if not re.search(r"^\[multilib\]", conf, re.M):
            conf += "\n\n[multilib]\nInclude = /etc/pacman.d/mirrorlist"
        # sunshine-repo ensure (phase_base) puts it in its place: core, extra, multilib, chaotic-aur, sunshine, then every other repository
        s.write("/etc/pacman.conf", conf + "\n\n# The Sunshine repository comes after core, extra, multilib and Chaotic-AUR and before any other repository\n" + block)
        self.tx(["-Syy"])

    def trust_key(self):
        s = self.sys
        home = str(s.path("/etc/pacman.d/gnupg"))
        have = s.run(["gpg", "--homedir", home, "--no-permission-warning", "--lock-never", "--batch", "--with-colons",
                      "--list-keys", REPO_KEY])
        if any(l.startswith("pub:f:") for l in have.out.splitlines()):
            return
        with tempfile.TemporaryDirectory(prefix="sunshine-key-") as tmp:
            self.fetch("sunshine.gpg", f"{tmp}/published.gpg")
            gpg = ["gpg", "--homedir", tmp, "--batch"]
            s.run([*gpg, "--quiet", "--import", f"{tmp}/published.gpg"])
            s.run([*gpg, "--output", f"{tmp}/pinned.gpg", "--export", REPO_KEY])
            s.run(["gpgconf", "--homedir", tmp, "--kill", "all"])
            if not os.path.exists(f"{tmp}/pinned.gpg") or not os.path.getsize(f"{tmp}/pinned.gpg"):
                raise Abort("the repository does not offer the pinned Sunshine OS key: refused")
            for argv in (["pacman-key", "--add", f"{tmp}/pinned.gpg"], ["pacman-key", "--lsign-key", REPO_KEY]):
                r = s.run(argv, timeout=600)
                if not r.ok:          # no local master key to sign with (never initialised, or lost)
                    s.run(["pacman-key", "--init"], timeout=600)
                    r = s.run(argv, timeout=600)
                if not r.ok:
                    raise Abort("the Sunshine OS key could not be trusted: " + r.err[-200:])
        self.j["key_added"] = True

    def phase_upgrade(self):
        self.tx(["-S", "--needed"], ["archlinux-keyring"])
        self.tx(["-Syyuu" if self.j.get("branch_switch") else "-Syu"])
        self.j.setdefault("upgraded", self.packages())

    def phase_base(self):
        s = self.sys
        self.j.setdefault("upgraded", self.packages())
        s.write(MARK_IMAGE, "")
        try:
            self.tx(["-S", "--needed"], ["sunshine-keyring", "sunshine-base", "diffutils"])     # sunshine-identity needs cmp
        finally:
            s.remove(MARK_IMAGE)
        # migrations adapt an older Sunshine OS; a converted system has nothing to adapt, and they would edit the user's desktop
        for m in s.glob("/usr/share/sunshine/migrations/*.sh"):
            s.write(f"{STATE}/migrations/{m.rsplit('/', 1)[1][:-3]}", "ok\n")
        if s.which("sunshine-repo"):
            r = s.run(["sunshine-repo", "ensure"], timeout=1800, env={"SUNSHINE_REPO_URL": self.repo_url()})
            if not r.ok:
                self.note("notes", "sunshine-repo ensure: " + r.text[-200:])
        if not self.pac.transaction(["-Sy"]).ok:
            raise Abort("the repositories cannot be synchronised after adding them")

    def listed(self):
        names = []
        for name in self.want_lists():
            text = self.sys.read(f"/usr/share/sunshine/package-lists/{name}")
            if not text:
                raise Abort(f"sunshine-base has no package list {name}")
            names += [l.split()[0] for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        return list(dict.fromkeys(names))

    def phase_desktop(self):
        wanted = []
        for p in self.listed():
            if self.pac.provided(p) or self.pac.query("-Qqg", p).ok:
                continue
            if self.pac.available(p) or self.pac.query("-Sqg", p).ok:
                wanted.append(p)
            else:
                self.note("skipped", f"{p}: not in any repository")
        if not wanted:
            return
        result = self.tx(["-S", "--needed"], wanted, keep_conflicts=True, required=False)
        if result.ok:
            return
        self.sys.log("    installing one by one, so that one bad package does not stop the rest")
        for p in wanted:
            if self.pac.provided(p) or any(p == a for a, _ in result.conflicts):
                continue
            r = self.tx(["-S", "--needed"], [p], keep_conflicts=True, required=False)
            if not r.ok:
                self.note("skipped", f"{p}: {'; '.join(r.errors)[:200]}")

    def phase_hyprland(self):
        if "hyprland.txt" not in self.want_lists():
            return
        self.tx(["-S", "--needed"], ["sunshine-payload"])
        if "pre_sunshine" not in self.j:          # those that were there before this conversion are not ours
            self.j["pre_sunshine"] = self.pre_sunshine()
            self.save()
        self.keep_user_files()      # an earlier attempt that was cut off, before the payload could overwrite the copy
        try:
            r = self.sys.run(["sunshine-payload-apply"], timeout=3600)
        finally:
            self.keep_user_files()
        if not r.ok:
            raise Abort("applying the Hyprland payload failed: " + r.text[-300:])

    def pre_sunshine(self):
        r = self.sys.run(["find", str(self.sys.path("/etc")), str(self.sys.path("/usr")), str(self.sys.path("/opt")),
                          "-name", "*.pre-sunshine"], timeout=600)
        return sorted(line[len(self.sys.root):] for line in r.out.splitlines())

    def keep_user_files(self):
        """The payload keeps replaced files as .pre-sunshine; here the user's version stays and the new one is recorded."""
        for kept in sorted(set(self.pre_sunshine()) - set(self.j.get("pre_sunshine", []))):
            path = kept.removesuffix(".pre-sunshine")
            incoming = self.sys.path(f"{self.dir}/incoming{path}")
            incoming.parent.mkdir(parents=True, exist_ok=True)
            if os.path.lexists(self.sys.path(path)):
                move(self.sys.path(path), incoming)
            move(self.sys.path(kept), self.sys.path(path))
            self.note("preserved", f"{path}: your version kept; the Sunshine one is in {self.dir}/incoming{path}")

    def enable(self, unit, extra=()):
        if self.sys.run(["systemctl", *extra, "enable", unit]).ok:
            self.j.setdefault("enabled", []).append([*extra, unit])
        else:
            self.note("notes", f"{unit} could not be enabled")

    def phase_identity(self):
        s = self.sys
        r = s.run(["sunshine-identity", "apply"])
        if not r.ok:
            raise Abort("the Sunshine OS identity could not be applied: " + r.text[-200:])
        if not self.enabled_network() and self.pac.provided("networkmanager"):
            self.enable("NetworkManager.service")
        if not self.display_manager() and self.pac.provided("sddm"):
            self.enable("sddm.service")
        if "sddm" in self.display_manager() and s.which("sunshine-sddm-theme"):
            r = s.run(["sunshine-sddm-theme", *(["--root", s.root] if s.root else []), "apply"])
            if r.ok:
                self.j["sddm_theme"] = True
            else:
                self.note("notes", "login theme: " + r.text[-200:])
        if s.which("sunshine-update-notifier"):
            self.enable("sunshine-update-notifier.timer", ["--global"])
        # the boot loader is the user's: it is not replaced, so do not complain that it is not ours
        s.write("/etc/sunshine/health/bypass-wrong-bootloader-check", f"converted from {self.j['origin']}\n")

    def phase_verify(self):
        s = self.sys
        wrong = []
        if not s.is_sunshine():
            wrong.append("os-release does not say Sunshine OS")
        if not self.pac.is_installed("sunshine-base"):
            wrong.append("sunshine-base is not installed")
        if not re.search(r"^\[sunshine\]", s.read("/etc/pacman.conf"), re.M):
            wrong.append("[sunshine] is not in pacman.conf")
        r = self.pac.query("-Dk")
        if not r.ok:
            wrong.append("dependencies are broken: " + r.text[-300:])
        gone = [p for p in self.j["before"] if not self.pac.provided(p)]
        for p in gone:
            self.note("notes", f"{p} is no longer installed (replaced or dropped by the system upgrade)")
        lost = [p for p in gone if p in s.read(f"{self.dir}/backup/explicit.txt").split() and p not in
                ("python-xdg", "pipewire-media-session", "jack2", "gnu-netcat", "qemu-base", "proton-ge-custom", "iptables")]
        if lost:
            wrong.append("programs you had installed are gone: " + ", ".join(lost))
        if "/boot/grub/grub.cfg" in self.j.get("saved", []) and "menuentry" not in s.read("/boot/grub/grub.cfg"):
            self.copy(s.path(f"{self.dir}/backup/files/boot/grub/grub.cfg"), s.path("/boot/grub/grub.cfg"))
            wrong.append("the new boot menu was empty (the old one was put back)")
        if not s.is_container():
            wrong += self.check_boot_images()
        if wrong:
            raise Abort("verification failed: " + "; ".join(wrong))

    def account(self):
        """Add what the phase that just ran installed and removed to the journal: a rollback undoes exactly that."""
        start = self.j.pop("phase_start", None)
        if not start:
            return
        phase, names = start["phase"], set(start["names"])
        if phase in ("base", "desktop", "hyprland", "identity"):      # the system upgrade itself is never undone
            now = set(self.packages())
            self.j["added"] = sorted((set(self.j.get("added", [])) | (now - names)) - (names - now))
            self.j["removed"] = sorted(set(self.j.get("removed", [])) | (names - now - set(self.j.get("added", []))))
        self.save()

    def fingerprint(self, p):
        path = self.sys.path(p)
        if path.is_symlink():
            return "-> " + os.readlink(path)
        if path.is_dir():
            return {str(f.relative_to(path)): self.fingerprint(f"{p}/{f.relative_to(path)}")
                    for f in sorted(path.rglob("*")) if f.is_file() or f.is_symlink()}
        try:
            return hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            return None

    def check_boot_images(self):
        wrong = []
        for modules in self.ctx.kernels().values():
            base = self.sys.read(modules + "/pkgbase").strip()
            if not self.sys.exists(f"/boot/vmlinuz-{base}"):
                continue
            images = self.sys.glob(f"/boot/initramfs-{base}*.img")
            if not images:
                wrong.append(f"no initramfs for {base}")
                continue
            if not same_file(self.sys.path(modules + "/vmlinuz"), self.sys.path(f"/boot/vmlinuz-{base}")):
                wrong.append(f"/boot/vmlinuz-{base} is not the installed kernel")
            elif self.packages().get(base) != self.j["before"].get(base) and \
                    max(self.sys.path(i).stat().st_mtime for i in images) < self.j.get("started", 0):
                wrong.append(f"the initramfs of {base} was not rebuilt for the new kernel")
        if self.sys.exists(f"{STATE}/initramfs_error"):
            wrong.append("a pacman hook reports a failed initramfs build")
        return wrong

    PHASES = ["repair", "prepare", "upgrade", "base", "desktop", "hyprland", "identity", "verify"]


def summary(t):
    j = t.j
    for key, title in (("preserved", "Your files, kept (the Sunshine version is recorded)"),
                       ("conflicts", "Package conflicts, yours kept"), ("skipped", "Packages that were skipped"),
                       ("notes", "Notes")):
        if j.get(key):
            print(f"\n--- {title} ---")
            for line in j[key]:
                print(" - " + line)
    new = [p for p in t.sys.glob("/etc/**/*.pacnew")]
    if new:
        print("\n--- New default configuration waiting for you (yours is in use) ---")
        for p in new:
            print(" - " + p)
    print(f"\nBackup: {t.dir}/backup   Undo: sudo sunshine-health --rollback")


def run(ctx, plan_only=False):
    t = Transform(ctx)
    s = ctx.sys
    resuming = t.j.get("status") in ("running", "interrupted", "failed", "rollback-incomplete")
    if resuming:
        for key in ("minimal", "hyprland"):
            if getattr(ctx.opts, key) != t.j.get(key) and getattr(ctx.opts, key):
                s.log(f"note: continuing the earlier conversion; --{key} is ignored")
    if s.is_sunshine() and t.pac.is_installed("sunshine-base") and not resuming:
        print("This already is Sunshine OS: nothing to convert. Checking its health (--fix repairs):")
        report = check_all(ctx)
        print_report(ctx, report)
        return report.exit_code()
    stop, warn = t.preflight()
    for w in warn:
        print("warning: " + w)
    if stop:
        print("Not converted, nothing was changed:")
        for line in stop:
            print(" - " + line)
        return 2
    try:
        if not resuming:
            planned = t.simulate()
            if plan_only:
                print(f"Would convert {t.distro()[2]} to Sunshine OS from {t.repo_url()}")
                print(f"  base: {len(planned)} package(s): {' '.join(planned)}")
                print("  desktop packages: " + (", ".join(t.want_lists()) or "none (--minimal)"))
                print("  then: full system upgrade, identity, login theme (SDDM only), verification. Nothing was changed.")
                return 0
        elif plan_only:
            print(f"An unfinished conversion is waiting; done: {', '.join(t.j.get('done', [])) or 'nothing yet'}")
            return 0
        if not resuming or not t.j.get("backup"):
            t.j = {"id": time.strftime("%Y%m%d-%H%M%S"), "status": "running", "done": [], "origin": t.distro()[2],
                   "started": time.time(), "minimal": ctx.opts.minimal, "hyprland": ctx.opts.hyprland, "repo_url": t.repo_url(),
                   "branch_switch": ctx.opts.accept_branch_switch and t.distro()[0] == "manjaro"}
            t.j["before"] = t.packages()
            s.log(f"Backing up before converting {t.j['origin']} ...")
            t.save()
            t.backup()
            t.j["backup"] = True
            t.save()
        else:
            s.log("Continuing the interrupted conversion; done already: " + (", ".join(t.j["done"]) or "nothing"))
            t.j["status"] = "running"
            t.account()          # a phase that was killed outright
            if "upgrade" in t.j["done"]:        # never install against databases that may be days old
                t.j["done"].remove("upgrade")
            t.save()
        os.environ["SUNSHINE_REPO_URL"] = t.repo_url()
        for phase in t.PHASES:
            if phase in t.j["done"] and phase != "verify":
                continue
            s.log(f"\n=== {phase} ===")
            t.j["phase"] = phase
            t.save()
            if os.environ.get("SUNSHINE_HEALTH_INTERRUPT_AT") == phase:      # test seam
                raise KeyboardInterrupt
            t.j["phase_start"] = {"phase": phase, "names": sorted(t.packages())}
            t.save()
            try:
                getattr(t, "phase_" + phase)()
            finally:
                t.account()
            t.j["done"].append(phase)
            t.save()
    except KeyboardInterrupt:
        if t.j.get("status") == "running":
            t.j["status"] = "interrupted"
            t.save()
        print("\nInterrupted. Continue: sudo sunshine-health --transform    Undo: sudo sunshine-health --rollback")
        return 130
    except Exception as e:
        message = str(e) if isinstance(e, Abort) else f"{type(e).__name__}: {e}"
        s.log(f"\nCONVERSION FAILED: {message}")
        if t.j.get("status") != "running":
            return 2
        if not t.j.get("backup"):
            t.j["status"], t.j["error"] = "rolled-back", message      # stopped before anything was changed
            t.save()
            return 2
        t.j["status"], t.j["error"] = "failed", message
        t.save()
        summary(t)
        if ctx.opts.no_rollback:
            print("Left as it is (--no-rollback). Continue: --transform, undo: --rollback.")
            return 1
        rollback(ctx)
        return 1
    t.j["status"] = "done"
    t.j["after"] = {p: t.fingerprint(p) for p in SAVED}
    t.save()
    s.log(f"\n{t.j['origin']} is now Sunshine OS. Checking its health ...")
    ctx.sunshine = True
    # what the health fixes install belongs to the conversion too, so that a rollback knows about it
    t.j["phase_start"] = {"phase": "identity", "names": sorted(t.packages())}
    t.save()
    try:
        report, fixed, reasons = fix_all(ctx, check_all(ctx))
    finally:
        t.account()
    print_outcome(ctx, report, fixed, reasons)
    summary(t)
    print("\nRestart the computer to finish.")
    return report.exit_code()


def rollback(ctx):
    t = Transform(ctx)
    s = ctx.sys
    j = t.j
    if not j.get("id") or j.get("status") == "rolled-back":
        print("There is no conversion to undo.")
        return 2
    finished = j.get("status") == "done"
    t.account()
    now = t.packages()
    added = sorted(set(j.get("added", [])) & set(now))
    replaced = sorted(set(j.get("removed", [])) - set(now))
    # after a finished conversion the system has been in use: what was changed since is not ours to put back
    changed = [p for p in SAVED if finished and t.fingerprint(p) != j.get("after", {}).get(p)]
    if finished and not ctx.opts.yes:
        print("This conversion finished. Undoing it would:")
        print(" - remove: " + (" ".join(added) or "nothing"))
        print(" - reinstall: " + (" ".join(replaced) or "nothing"))
        print(" - put the configuration back" + (", except what changed since: " + " ".join(changed) if changed else ""))
        if not ask("Undo the conversion?"):
            print("Nothing was changed (run at a terminal, or with --yes, to undo it).")
            return 2
    s.log("\n=== rollback ===")
    errors = []
    t.pac.clear_lock()
    t.keep_user_files()
    s.write(MARK_IMAGE, "")
    try:
        for unit in j.get("enabled", []):
            s.run(["systemctl", *unit[:-1], "disable", unit[-1]])
        if j.get("sddm_theme") and s.which("sunshine-sddm-theme"):
            s.run(["sunshine-sddm-theme", *(["--root", s.root] if s.root else []), "undo"])
        # what was added after the system upgrade is removed; the upgrade itself stays (downgrading is what breaks Arch)
        if added and not finished:
            t.pac.config = t.pac.without_hold()
            r = t.pac.transaction(["-Rdd"], added)
            if not r.ok:
                errors.append("could not remove: " + "; ".join(r.errors))
        elif added:
            r, kept = remove_unneeded(t, added)
            if kept:
                s.log("    kept, because something installed later needs them: " + " ".join(kept))
            if r and not r.ok:      # nothing was removed: do not take the configuration away from under it
                print("Nothing was undone: the packages could not be removed: " + "; ".join(r.errors))
                return 1
        # configuration comes back before missing packages are installed from the original repositories
        for p in j.get("created", []):
            s.remove(p)
        for p in SAVED:
            saved, target = s.path(f"{t.dir}/backup/files{p}"), s.path(p)
            try:
                if p in changed:
                    s.log(f"    {p} changed since the conversion: left as it is (yours from before: {t.dir}/backup/files{p})")
                elif p in j.get("saved", []):
                    if target.is_dir() and not target.is_symlink():
                        shutil.rmtree(target)
                    elif os.path.lexists(target):
                        target.unlink()
                    t.copy(saved, target)
                elif os.path.lexists(target) and p in ("/etc/motd", "/etc/lsb-release", "/etc/sddm.conf.d"):
                    shutil.rmtree(target) if target.is_dir() and not target.is_symlink() else target.unlink()
            except OSError as e:
                errors.append(f"{p}: {e}")
        for p in ("/etc/sunshine/health/bypass-wrong-bootloader-check",):
            s.remove(p)
        if replaced:
            r = t.pac.transaction(["-Sy", "--needed"], replaced)
            if not r.ok:
                errors.append("could not reinstall: " + "; ".join(r.errors))
        elif not t.pac.transaction(["-Sy"]).ok:
            errors.append("the package databases could not be synchronised")
        if j.get("key_added"):
            s.run(["pacman-key", "--delete", REPO_KEY])
    finally:
        s.remove(MARK_IMAGE)
    upgraded = "upgrade" in j.get("done", []) or "upgraded" in j
    # what the system upgrade itself replaced or dropped stays that way
    upgrade_dropped = set(j.get("before", {})) - set(j.get("upgraded", j.get("before", {})))
    left = sorted(set(j.get("before", {})) - set(t.packages()) - upgrade_dropped)
    if left:
        errors.append("packages that were there before and are not now: " + ", ".join(left))
    # whatever happens next starts the phases again: what they had done is (partly) undone
    j["done"] = []
    for key in ("upgraded", "pre_sunshine", "phase_start"):
        j.pop(key, None)
    if not errors:
        j.pop("added", None)
        j.pop("removed", None)
    j["status"] = "rolled-back" if not errors else "rollback-incomplete"
    t.save()
    if errors:
        print("Rollback INCOMPLETE:")
        for e in errors:
            print(" - " + e)
        print(f"Your configuration and package lists are in {t.dir}/backup")
        return 1
    print("Rolled back." + (" The system upgrade that was part of the conversion stays." if upgraded else ""))
    return 0


def remove_unneeded(t, names):
    """pacman -R on a system that has been in use: what other packages need stays. (last result, kept names)"""
    names, kept, result = set(names), set(), None
    while names:
        t.pac.config = t.pac.without_hold()
        result = t.pac.transaction(["-R"], sorted(names))
        if result.ok:
            break
        needed = set(re.findall(r"removing (\S+) breaks dependency", result.output)) & names
        if not needed:
            break
        names -= needed
        kept |= needed
    return result, sorted(kept)


def status(ctx):
    j = Transform(ctx).j
    if not j:
        print("This system was never converted by sunshine-health.")
        return 0
    print(f"conversion {j['id']} of {j.get('origin')}: {j['status']}; done: {', '.join(j.get('done', []))}")
    if j.get("error"):
        print("last error: " + j["error"])
    return 0 if j["status"] in ("done", "rolled-back") else 1
