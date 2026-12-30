"""System tools (update, repair, reset, check): a failure must be reported, and nothing may be left worse than before.
Runs without root: each script (or one block of it) runs on a throw-away tree with stub commands."""
import hashlib, json, os, pathlib, re, shutil, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "overlay/system/usr/local/bin"
ISO = ROOT / "profile/airootfs/usr/local/bin"   # tools that exist only in the profile


def text(name, base=BIN):
    # a copy of a tool cannot find common.sh next to itself: source the repo one, with ui.sh missing (the tool's own fallbacks)
    common = pathlib.Path(__file__).resolve().parents[1] / "overlay/system/usr/local/lib/sunshine/common.sh"
    stub = r'^\. "\$\(dirname "\$\(readlink -f "\$0"\)"\)/\.\./lib/sunshine/bootstrap\.sh".*\nsc_need common\.sh.*$'   # the tools' bootstrap stub
    return re.sub(stub, lambda m: f"SUN_UI=/nonexistent; . {common}", (base / f"sunshine-{name}").read_text(), flags=re.M).replace("/usr/local/lib/sunshine/ui.sh", "/nonexistent")


def function(script, name):
    return re.search(rf"^{name}\(\) *\{{(?:[^\n]*\}}[^\n]*$|.*?^\}})", script, re.M | re.S).group(0)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = pathlib.Path(tmp.name).resolve()
        self.stub("id", 'case "$*" in -u) echo 0;; -un) echo t;; *) /usr/bin/id "$@";; esac')
        self.stub("sudo", '[ "$1" = -u ] && shift 2; exec "$@"')

    def stub(self, name, body="exit 0"):
        path = self.d / "bin" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!/bin/bash\n{body}\n")
        path.chmod(0o755)

    def put(self, name, content=""):
        path = self.d / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def sh(self, code, *args, stdin="", **env):
        env = {"PATH": f"{self.d}/bin:/usr/bin:/bin", "HOME": str(self.d / "home"), **env}
        return subprocess.run(["bash", "-c", code, "tool", *args], capture_output=True, text=True, input=stdin, env=env)


class Toolsync(Case):
    def sync(self, command, files, installed=None):
        for path, content in files.items():
            self.put(f"release/x/{path}", content)
        manifest = {"version": "9.9", "files": {p: {"sha256": hashlib.sha256(c.encode()).hexdigest(), "mode": "755"} for p, c in files.items()}}
        self.put("release/manifest.json", json.dumps(manifest))
        self.put("state/tools-manifest.json", json.dumps(manifest))
        self.put("release/manifest.json.sig")
        subprocess.run(["tar", "-C", self.d / "release/x", "-czf", self.d / "release/sunshine-tools.tar.gz", "."], check=True)
        self.stub("repo-keys")
        self.stub("readonly", f'echo "$1" >> {self.d}/ro.log')
        script = (text("toolsync").replace("/var/lib/sunshine", str(self.d / "state")).replace("dest=/$path", f"dest={self.d}/root/$path")
                  .replace("/usr/local/bin/sunshine-readonly", str(self.d / "bin/readonly")).replace("/usr/local/bin/sunshine-migrate", "/usr/bin/true"))
        return self.sh(script, command, SUNSHINE_TOOLS_URL=f"file://{self.d}/release", REPO_KEYS=str(self.d / "bin/repo-keys"))

    def test_a_file_that_cannot_be_written_keeps_the_old_version(self):
        self.put("root/usr", "a file where a directory is needed")
        run = self.sync("update", {"usr/local/bin/sunshine-x": "new"})
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("could not be written", run.stdout)
        self.assertFalse((self.d / "state/tools-version").exists())

    def test_read_only_usr_is_opened_and_closed(self):
        run = self.sync("update", {"usr/local/bin/sunshine-x": "new"})
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual((self.d / "ro.log").read_text(), "open\nclose\n")

    def test_verify_leaves_out_what_update_leaves_out(self):
        self.stub("sunshine-handoff", 'case "$2" in */sunshine-gone) exit 0;; esac; exit 1')
        run = self.sync("verify", {"usr/local/bin/sunshine-gone": "handed over"})
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


class UpdateRun(Case):
    script = text("update-run")

    def test_overwrite_paths_have_no_leading_slash(self):
        block = self.script[self.script.index('        conflicts=$('):self.script.index('        if [ -n "$unknown" ]; then rm -f "$log"; bad "Unrecognized')]
        clean = ("x: /usr/share/sunshine/channels.conf exists in filesystem\n"
                 "y: /usr/lib/python3.13/site-packages/a/__pycache__/b.pyc exists in filesystem")
        run = self.sh('clean=$1; extra=(); ' + block + '\nprintf "%s\\n" "${extra[@]}"', clean)
        self.assertEqual(run.stdout.split(), ["--overwrite", "usr/share/sunshine/channels.conf",
                                              "--overwrite", "usr/lib/python*/site-packages/*/__pycache__/*.pyc"], run.stderr)

    def test_the_1_19_image_conflict_is_adopted_in_full_and_nothing_else_is(self):
        """13.4.8.1.19 images hold /usr/share/sunshine/temple copied from the live root, owned by no package; sunshine-base 0.9-107+ ships them.
        The real pacman output of that update (VM matrix s2-03c) must turn into one exact --overwrite per file, with no glob."""
        block = self.script[self.script.index('      base_conflicts=$('):self.script.index('      else\n        conflicts=$(')]
        block = block.replace('[ -e "$path" ] || [ -L "$path" ] || { unknown+="$path (no longer exists)\\n"; continue; }', ":")   # the files exist on the image, not here
        self.stub("pacman", "exit 1")   # pacman -Qqo: no owner
        clean = (ROOT / "test/fixtures/syu-conflict-13.4.8.1.19.txt").read_text()
        run = self.sh('bad() { :; }; log=/dev/null; clean=$1; extra=(); unknown=""; ' + block + '\nfi\nprintf "%s\\n" "${extra[@]}"\necho "unknown=[$unknown]"', clean)
        out = run.stdout.split("\n")
        pairs = [x for x in out if x and not x.startswith("unknown")]
        self.assertEqual(len(pairs), 86, run.stderr)          # 43 files: --overwrite + path each
        self.assertTrue(all(x == "--overwrite" or x.startswith("usr/share/sunshine/temple/") for x in pairs))
        self.assertFalse(any("*" in x for x in pairs))
        self.assertIn("unknown=[]", out)

    def test_a_failed_migration_does_not_end_the_update(self):
        line = next(l for l in self.script.splitlines() if "sunshine-migrate run ||" in l)
        self.assertNotIn("finish", line)

    def test_the_inhibited_second_run_does_not_sync_or_ask_again(self):
        self.assertIn('[ -z "${SUN_INHIBITED:-}" ] && [ -x /usr/local/bin/sunshine-toolsync ]', self.script)
        self.assertRegex(self.script, r'\[ -n "\$\{SUN_INHIBITED:-\}" \] \|\| \{ read -rp "Update the live session')

    def test_a_lock_held_by_another_program_is_not_removed(self):
        lock = self.put("db.lck")
        self.stub("pgrep", "exit 1")
        check = function(self.script, "lock_held").replace("/var/lib/pacman/db.lck", str(lock)) + "\nlock_held && echo held || echo free"
        self.assertEqual(self.sh(check).stdout, "free\n")
        with lock.open() as held:
            self.assertTrue(held)
            self.assertEqual(self.sh(check).stdout, "held\n")
        for name, base in (("fix-pacman", BIN), ("doctor", ISO)):
            self.assertIn("-lname /var/lib/pacman/db.lck", text(name, base))


class Migrate(Case):
    def test_a_migration_that_failed_three_times_is_only_a_warning(self):
        self.put("migrations/0001-a.sh", "exit 1")
        self.put("state/0001-a", "failed:3\n")
        self.stub("sunshine-snapshot", f"echo $1 >> {self.d}/snap")
        script = (text("migrate").replace("/usr/share/sunshine/migrations", str(self.d / "migrations")).replace("/var/lib/sunshine/migrations", str(self.d / "state"))
                  .replace("/var/log/sunshine/migrations.log", str(self.d / "log")).replace("/etc/sunshine/.image-build", "/nonexistent"))
        run = self.sh(script, "run")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("0001-a", run.stdout)
        self.assertFalse((self.d / "snap").exists())


class Rescue(Case):
    script = text("rescue")

    def test_a_failed_doctor_fails_the_repair(self):
        self.put("mnt/root/.keep")
        doctor = self.put("doctor", "exit 1")
        code = function(self.script, "step_doctor").replace("/usr/local/bin/sunshine-doctor", str(doctor))
        code = f'M={self.d}/mnt; fails=0; sec() {{ :; }}; loc() {{ :; }}; fail() {{ fails=1; }}; inchroot() {{ return 1; }}\n' + code
        doctor.chmod(0o755)
        run = self.sh(code + "\nstep_doctor; echo $fails")
        self.assertEqual(run.stdout.split()[-1], "1", run.stderr)

    def test_a_refused_password_unmounts(self):
        code = function(self.script, "do_mount")
        code = (f'M={self.d}/mnt; STATE={self.d}; LOG={self.d}/log; do_umount() {{ echo UNMOUNTED; }}; is_mounted() {{ false; }}\n'
                'mount() { :; }; mountpoint() { true; }; ok() { :; }; loc() { :; }; bad() { :; }; die() { exit 1; }\n' + code)
        self.put("mnt/etc/os-release")
        self.put("mnt/etc/fstab")
        run = self.sh(code + '\ndo_mount "/dev/x\text4\tn"; die no')
        self.assertEqual((run.returncode, run.stdout), (1, "UNMOUNTED\n"), run.stderr)

    def test_the_policy_says_that_a_new_password_needs_no_old_one(self):
        self.assertIn("never asks for the old one", self.script[self.script.index("  policy)\n"):])

    def test_fsck_is_not_refused_for_a_partition_with_a_longer_name(self):
        code = function(self.script, "do_fsck")
        code = ('is_mounted() { false; }; die() { echo REFUSED; exit 1; }; sec() { :; }; loc() { :; }; ok() { :; }; LOG=/dev/null\n' + code
                + '\ndo_fsck "/dev/sda1\tnone\tn"')
        self.stub("findmnt", "echo /dev/sda10")
        self.assertNotIn("REFUSED", self.sh(code).stdout)
        self.stub("findmnt", "echo '/dev/sda1[/@]'")
        self.assertIn("REFUSED", self.sh(code).stdout)


class FactoryReset(Case):
    def reset(self, level, restore_rc=0, **stubs):
        self.stub("getent", f"echo t:x:1000:1000::{self.d}/home:/bin/bash")
        for name, body in stubs.items():
            self.stub(name, body)
        self.stub("restore", f"exit {restore_rc}")
        script = (text("factory-reset").replace("/usr/local/bin/sunshine-restore-visuals", str(self.d / "bin/restore"))
                  .replace("/usr/local/bin/", "/nonexistent/").replace("/etc/skel", str(self.d / "skel")).replace("/boot/grub", "/nonexistent"))
        return self.sh(script, level, "--yes", SUDO_USER="t")

    def test_settings_never_leave_hyprland_without_a_config(self):
        self.put("home/.config/hypr/hyprland.conf", "mine")
        self.put("home/.config/gtk-3.0/settings.ini", "mine")
        self.put("skel/.config/gtk-3.0/settings.ini", "sunshine")
        run = self.reset("settings", restore_rc=1)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertEqual((self.d / "home/.config/hypr/hyprland.conf").read_text(), "mine")
        self.assertEqual((self.d / "home/.config/gtk-3.0/settings.ini").read_text(), "sunshine")

    def test_a_failed_system_reset_is_not_done(self):
        run = self.reset("system", pacman=f'echo "$@" >> {self.d}/pacman.log; case "$1" in -Qqen) echo base;; *) exit 1;; esac', mkinitcpio="exit 1")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertNotIn("Done.", run.stdout)
        self.assertIn("-Syu --noconfirm base", (self.d / "pacman.log").read_text())

    def test_it_asks_for_root(self):
        self.stub("id", "echo 1000")
        self.stub("sudo", "echo SUDO")
        self.assertEqual(self.sh(text("factory-reset"), "system").stdout, "SUDO\n")


class Support(Case):
    def test_a_quoted_password_with_spaces_is_removed_whole(self):
        clean = function(text("support"), "clean")
        self.stub("nmcli")
        self.stub("getent")
        run = self.sh(f"U=; H=\n{clean}\nclean", stdin='WIFI_PASSWORD="my secret pass"\npsk=\'two words\' end\n')
        self.assertEqual(run.stdout, "WIFI_PASSWORD=SECRET\npsk=SECRET end\n", run.stderr)


class Kernel(Case):
    def kernel(self, *args, release="6.1.0-1-lts", cmdline=""):
        self.stub("uname", f"echo {release}")
        self.stub("pacman", f'echo "$@" >> {self.d}/pacman.log; case "$*" in -Qq) printf "linux\\nlinux-lts\\nnetworkmanager\\n";; *-headers) exit 1;; esac')
        script = text("kernel").replace("/proc/cmdline", str(self.put("cmdline", cmdline))).replace("/run/archiso", "/nonexistent").replace("/usr/lib/modules", str(self.d / "mod"))
        return self.sh(script.replace("/usr/bin/grub-mkconfig", "/nonexistent"), *args)

    def removed(self):
        return "-Rns" in (self.d / "pacman.log").read_text()

    def test_only_kernels_can_be_removed(self):
        self.assertEqual(self.kernel("remove", "networkmanager").returncode, 2)
        self.assertFalse((self.d / "pacman.log").exists())

    def test_the_running_kernel_is_known_after_an_update(self):
        for release, cmdline in (("6.1.0-1-lts", ""), ("odd", "BOOT_IMAGE=/boot/vmlinuz-linux-lts root=x"), ("odd", "")):
            self.assertEqual(self.kernel("remove", "linux-lts", release=release, cmdline=cmdline).returncode, 1)
            self.assertFalse(self.removed())
        self.assertEqual(self.kernel("remove", "linux").returncode, 0)
        self.assertTrue(self.removed())


class Sanity(Case):
    def test_fix_repairs_every_area(self):
        self.assertIn("exec /usr/local/bin/sunshine-fix all", text("sanity"))

    def test_a_normal_user_gets_it_run_as_root(self):
        self.stub("id", "echo 1000")
        self.stub("sudo", '[ "$1" = -n ] && exit 0; echo SUDO')
        script = text("sanity")
        script = script[:script.index('sec "$(loc "Packages")"')]
        self.assertEqual(self.sh(script).stdout, "SUDO\n")

    def test_what_cannot_be_read_is_not_a_pass(self):
        script = text("sanity")
        line = script[script.index("if [ ! -r /etc/shadow ]"):script.index('[ "$(stat -c %a /etc/shadow)"')]
        run = self.sh('pass() { echo PASS; }; fail() { echo FAIL; }; warn() { echo WARN; }; loc() { :; }\n' + line.replace("/etc/shadow", "/nonexistent"))
        self.assertEqual(run.stdout, "WARN\n")


class Boot(Case):
    def test_the_boot_disk_is_found_below_luks(self):
        script = text("boot-repair", ISO)
        line = next(l for l in script.splitlines() if "disk=$(lsblk" in l)
        self.stub("lsblk", 'printf "root crypt\\nsda2 part\\nsda disk\\n"')
        self.assertEqual(self.sh(f'src=/dev/mapper/root\n{line}\necho "$disk"').stdout, "sda\n")

    def test_removing_a_repository_keeps_the_comments_around_it(self):
        script = text("fix-pacman")
        conf = self.put("pacman.conf", "[testing]\nInclude = /x\n\n# >>> sunshine-repos: a\n[a]\nServer = y\n")
        block = script[script.index("for r in community "):script.index("command -v faillock")]
        self.sh('ok() { :; }\n' + block.replace("/etc/pacman.conf", str(conf)))
        self.assertEqual(conf.read_text(), "\n# >>> sunshine-repos: a\n[a]\nServer = y\n")


class Doctor(Case):
    def test_hooks_are_those_of_the_file_the_presets_read(self):
        """B0 of research/240: presets pass -c /etc/mkinitcpio.conf, which ignores mkinitcpio.conf.d: the doctor must not count drop-in hooks as working."""
        script = text("doctor", ISO)
        self.put("mkinitcpio.conf", "HOOKS=(base udev)\n")
        self.put("mkinitcpio.conf.d/sunshine.conf", "HOOKS=(base udev encrypt)\n")
        code = function(script, "mk_hooks").replace("/etc/mkinitcpio.conf", str(self.d / "mkinitcpio.conf"))
        self.assertEqual(self.sh(code + "\nmk_hooks").stdout, "base udev\n")
        self.assertNotRegex(script, r"grep[^\n]*HOOKS[^\n]*/etc/mkinitcpio\.conf")


class SmallTools(Case):
    def test_secure_boot_asks_the_firmware_when_mokutil_fails(self):
        efi = self.d / "efi"
        var = self.put("efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c")
        var.write_bytes(bytes([6, 0, 0, 0, 1]))
        self.stub("mokutil", "exit 1")
        self.stub("sbctl")
        run = self.sh(text("secureboot").replace("/sys/firmware/efi", str(efi)))
        self.assertIn("Secure Boot is ON", run.stdout, run.stderr)

    def backup(self, *args):
        self.stub("restic", f'echo "$@" >> {self.d}/restic.log')
        self.stub("secret-tool", "exit 1")
        self.stub("systemctl")
        return self.sh(text("backup"), *args, RESTIC_PASSWORD="p")

    def test_a_repository_in_the_home_folder_is_left_out(self):
        repo = self.d / "home/bk"
        repo.mkdir(parents=True)
        self.put("home/.config/sunshine/backup.conf", f"repo={repo}\n")
        self.backup("run")
        self.assertIn(f"--exclude {repo} ", (self.d / "restic.log").read_text())

    def test_a_schedule_without_a_stored_password_is_refused(self):
        self.put("home/.config/sunshine/backup.conf", "repo=/x\n")
        self.assertEqual(self.backup("schedule", "on").returncode, 1)

    def test_free_drivers_can_still_be_shown(self):
        self.stub("sunshine-hwdetect", 'echo "$@"')
        cmdline = self.put("cmdline", "driver=free")
        lib = text("drivers").replace("sc_need nvidia.sh", f'. "{ROOT}/overlay/system/usr/local/lib/sunshine/nvidia.sh"').replace('"$(dirname "$0")/../lib/sunshine', f'"{ROOT}/overlay/system/usr/local/lib/sunshine')
        run = self.sh(lib.replace("/proc/cmdline", str(cmdline)), "detect")
        self.assertEqual(run.stdout, "plan --free\n", run.stderr)

    def test_identity_that_could_not_be_written_is_an_error(self):
        self.stub("install", "exit 1")
        run = self.sh(text("identity", ISO), "apply")
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("restored: Sunshine", run.stdout)

    def test_a_failed_remount_is_not_reported_as_writable(self):
        self.stub("mountpoint")
        self.stub("mount", "exit 1")
        run = self.sh(text("readonly").replace("/etc/sunshine", str(self.d / "etc")), "off")
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("is writable", run.stdout)


class Identity(Case):
    """os-release carries the sun: PRETTY_NAME "Sunshine OS <arch> (<Sun>)", written for the chosen sun and kept by check/apply."""
    SUNS = ("sol", "sirius", "betelgeuse", "capella", "polaris", "canopus")

    def setUp(self):
        super().setUp()
        self.root = self.d / "target"
        shutil.copytree(ROOT / "profile/airootfs/usr/share/sunshine/identity", self.root / "usr/share/sunshine/identity")
        (self.root / "etc").mkdir(parents=True)
        (self.root / "usr/lib").mkdir(parents=True)
        (self.root / "usr/lib/os-release").write_text('NAME="Arch Linux"\nPRETTY_NAME="Arch Linux"\nID=arch\n')
        (self.root / "etc/os-release").symlink_to("../usr/lib/os-release")
        self.script = self.put("identity-tool", text("identity", ISO))
        self.script.chmod(0o755)

    def identity(self, *args):
        return self.sh(f'exec "{self.script}" "$@"', *args, "--root", str(self.root), SUNSHINE_IDENTITY_ARCH="x86_64")

    def choose(self, sun):
        flavor = self.root / "var/lib/sunshine/flavor"
        flavor.parent.mkdir(parents=True, exist_ok=True)
        flavor.write_text(sun + "\n")

    def os_release(self):
        return dict(line.split("=", 1) for line in (self.root / "etc/os-release").read_text().splitlines() if "=" in line)

    def test_every_sun_is_written_and_kept(self):
        for sun in self.SUNS:
            self.choose(sun)
            self.assertEqual(self.identity("check").returncode, 1, sun)
            run = self.identity("apply")
            self.assertEqual(run.returncode, 0, run.stderr)
            osr = self.os_release()
            self.assertEqual(osr["PRETTY_NAME"], f'"Sunshine OS x86_64 ({sun.capitalize()})"')
            self.assertEqual((osr["VARIANT"], osr["VARIANT_ID"], osr["ID"]), (f'"{sun.capitalize()}"', sun, "sunshineos"))
            self.assertEqual(self.identity("check").returncode, 0, sun)
            self.assertEqual(self.identity("apply").returncode, 0)
            self.assertEqual(len([k for k in (self.root / "usr/lib/os-release").read_text().splitlines() if k.startswith("PRETTY_NAME=")]), 1)

    def test_colour_names_from_ui_sh_do_not_become_the_root(self):
        ui = self.put("ui.sh", "R=red; loc() { printf '%s' \"$*\"; }\n")
        self.script.write_text((ISO / "sunshine-identity").read_text().replace("/usr/local/lib/sunshine/ui.sh", str(ui)))
        run = self.sh(f'exec "{self.script}" apply', SUNSHINE_IDENTITY_ROOT=str(self.root), SUNSHINE_IDENTITY_ARCH="x86_64")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.identity("check").returncode, 0)

    def test_a_reverted_or_plain_name_is_detected_and_fixed(self):
        self.choose("capella")
        self.identity("apply")
        plain = (self.root / "usr/lib/os-release").read_text().replace(" (Capella)", "")
        (self.root / "usr/lib/os-release").write_text(plain)
        self.assertEqual(self.identity("check", "--quiet").returncode, 1)
        self.assertEqual(self.identity("check", "--fix", "--quiet").returncode, 0)
        self.assertEqual(self.os_release()["PRETTY_NAME"], '"Sunshine OS x86_64 (Capella)"')
        self.choose("sirius")
        self.assertEqual(self.identity("check", "--quiet").returncode, 1)

    def test_without_a_recorded_sun_the_system_is_sol(self):
        self.identity("apply")
        self.assertEqual(self.os_release()["VARIANT_ID"], "sol")
        self.choose("../../etc")
        self.identity("apply")
        self.assertEqual(self.os_release()["VARIANT_ID"], "sol")

    def test_fastfetch_shows_the_sun_from_os_release_alone(self):
        if not shutil.which("fastfetch") or not shutil.which("unshare"):
            self.skipTest("fastfetch or unshare missing")
        self.choose("sirius")
        self.identity("apply")
        config = self.d / "config.jsonc"
        config.write_text('{"logo": null, "modules": [{"type": "os", "key": "OS"}]}')
        run = self.sh('unshare -rm sh -c \'mount --bind "$1" /etc/os-release && mount --bind "$1" /usr/lib/os-release && fastfetch -c "$2" --pipe\' sh "$1" "$2"',
                      str(self.root / "usr/lib/os-release"), str(config))
        if run.returncode != 0:
            self.skipTest("no user namespaces: " + run.stderr.strip())
        self.assertEqual(run.stdout.strip(), "OS: Sunshine OS x86_64 (Sirius)")
        shipped = (ROOT / "profile/airootfs/etc/xdg/fastfetch/config.jsonc").read_text()
        self.assertNotIn("Sirius", shipped)
        self.assertNotIn("(", re.search(r'\{ "type": "os"[^}]*\}', shipped).group(0))

    def test_both_installers_write_the_sun_name(self):
        flavor_install = (ISO / "sunshine-flavor-install").read_text()
        self.assertRegex(flavor_install, r"sunshine-identity apply .*--root")
        self.assertRegex(flavor_install, r"sunshine-visuals default --root")
        self.assertIn("sunshine-flavor-install", (ISO / "sunshine-install").read_text())
        self.assertIn("sunshine-flavor-install", (ROOT / "profile/airootfs/etc/calamares/modules/shellprocess-flavor.conf").read_text())


if __name__ == "__main__":
    unittest.main()
