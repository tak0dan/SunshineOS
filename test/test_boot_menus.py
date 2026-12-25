"""Boot menus and repair mode, without a VM or a real disk: grub-script-check, the installed system's grub.d script, the repair finder on a
fake root (user namespace, stubbed lsblk/mount/cryptsetup), the NVIDIA load/cleanup helper and the repair menu."""
import os, pathlib, re, shutil, subprocess, tempfile, unittest

R = pathlib.Path(__file__).resolve().parent.parent
A = R / "profile/airootfs"
S = R / "overlay/system"   # the single source of the tools; make-iso.sh copies it into the profile


def stub(d, name, body):
    p = d / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


class Base(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, True)
        self.bin = self.t / "bin"
        self.bin.mkdir()
        self.calls = self.t / "calls"
        self.calls.touch()
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", CALLS=str(self.calls), FIXT=str(self.t))
        (self.t / "flavor").write_text("sol\n")
        self.env["SUNSHINE_FLAVOR"] = str(self.t / "flavor")   # the grub.d scripts only act on a Sunshine system

    def record(self, name, body=""):
        stub(self.bin, name, f'echo "{name} $*" >> "$CALLS"\n{body}')

    def run_(self, *cmd, **kw):
        return subprocess.run([str(c) for c in cmd], env=self.env, capture_output=True, text=True, timeout=30, **kw)

    def as_root(self, *cmd, stdin=""):   # uid 0 in a user namespace, with its own empty /run
        return self.run_("unshare", "-rm", "sh", "-c", '/usr/bin/mount -t tmpfs t /run && exec "$@"', "sh", *cmd, input=stdin)


@unittest.skipUnless(shutil.which("grub-script-check"), "grub-script-check missing")
class LiveMenus(Base):
    def test_grub_syntax_and_entries(self):
        for name in ("grub.cfg", "loopback.cfg"):
            text = (R / "profile/grub" / name).read_text()
            f = self.t / name
            f.write_text(re.sub(r"%[A-Z_]+%", "x", text))
            out = self.run_("grub-script-check", f)
            self.assertEqual(out.returncode, 0, name + out.stderr)
            for i in ("archlinux", "archlinux-nomodeset", "archlinux-repair", "archlinux-nvidia", "archlinux-nouveau"):
                self.assertEqual(text.count(f"--id '{i}'"), 1, f"{name}: {i}")
            self.assertIn("setpci -s 00:00.0 -v sunshine_pci", text)   # without it a missing setpci hides the NVIDIA entry
            for title in ("Power off", "Reboot"):
                self.assertEqual(text.count(f"menuentry '{title}'"), 1, f"{name}: {title}")
            self.assertIn("fwsetup --is-supported", text)          # the firmware entry only where the firmware supports it
            self.assertLess(text.index("fwsetup --is-supported"), text.index("fwsetup\n"))
            self.assertLess(text.index("menuentry 'Power off'"), text.index("menuentry 'Reboot'"))

    def test_syslinux_entries(self):
        text = (R / "profile/syslinux/archiso_sys-linux.cfg").read_text()
        for label in ("arch", "archsafe", "archrepair", "archnvidia", "archnouveau"):
            self.assertRegex(text, rf"(?m)^LABEL {label}$")

    def test_nvidia_packages_and_live_override(self):
        pk = (R / "profile/packages.x86_64").read_text().split()
        self.assertIn("nvidia-open", pk)
        self.assertIn("nvidia-utils", pk)
        conf = (A / "etc/modprobe.d/nvidia-utils.conf").read_text()
        self.assertNotRegex(conf, r"(?m)^blacklist nouveau")   # or the normal entry would have no driver on NVIDIA cards


class InstalledMenu(Base):
    def generate(self, card=True, module=True):
        stub(self.t, "10_linux", """cat <<EOF
menuentry 'Sunshine OS Linux, with Linux linux' --class os \\$menuentry_id_option 'gnulinux-linux-advanced-U' {
\tlinux\t/@/boot/vmlinuz-linux root=UUID=U rw rootflags=subvol=@ $GRUB_CMDLINE_LINUX_DEFAULT
\tinitrd\t/@/boot/initramfs-linux.img
}
menuentry 'second kernel' {
}
EOF""")
        dev = self.t / "sys/bus/pci/devices/0000:01:00.0"
        dev.mkdir(parents=True, exist_ok=True)
        (dev / "vendor").write_text("0x10de\n" if card else "0x8086\n")
        (dev / "class").write_text("0x030000\n")
        k = self.t / "modules/6.0-arch/extramodules"
        k.mkdir(parents=True, exist_ok=True)
        (k.parent / "pkgbase").write_text("linux\n")
        if module:
            (k / "nvidia.ko.zst").touch()
        self.env.update(SUNSHINE_10_LINUX=str(self.t / "10_linux"), SUNSHINE_SYS=str(self.t / "sys"),
                        SUNSHINE_MODULES=str(self.t / "modules"), GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6")
        out = self.run_("sh", A / "etc/grub.d/11_sunshine_modes")
        self.assertEqual(out.returncode, 0, out.stderr)
        if shutil.which("grub-script-check"):
            (self.t / "g.cfg").write_text(out.stdout)
            self.assertEqual(self.run_("grub-script-check", self.t / "g.cfg").returncode, 0, out.stdout)
        return out.stdout

    def test_with_nvidia(self):
        out = self.generate()
        self.assertEqual(out.count("menuentry '"), 3, out)
        self.assertNotIn("second kernel", out)
        self.assertIn("'sunshine-safe-graphics'", out)
        self.assertRegex(out, r"rootflags=subvol=@ loglevel=6 nomodeset\n")
        self.assertRegex(out, r"nomodeset systemd.unit=multi-user.target sunshine.repair")
        self.assertRegex(out, r"rootflags=subvol=@ loglevel=6 modprobe.blacklist=nouveau")
        self.assertIn('if [ "${sunshine_nvidia}" != no ]', out)

    def test_no_card_or_no_driver(self):
        for kw in ({"card": False}, {"module": False}):
            shutil.rmtree(self.t / "modules", True)
            out = self.generate(**kw)
            self.assertEqual(out.count("menuentry '"), 2, out)
            self.assertNotIn("nvidia", out)


class PowerEntries(Base):
    """The installed system's last menu entries: Power off, Reboot, and the firmware entry only when GRUB's own script is absent."""
    script = A / "etc/grub.d/90_sunshine_power"

    def test_entries_and_syntax(self):
        out = self.run_("sh", self.script)
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        self.assertEqual(re.findall(r"menuentry '([^']+)'", out.stdout), ["Power off", "Reboot"] if pathlib.Path("/etc/grub.d/30_uefi-firmware").exists()
                         else ["Power off", "Reboot", "UEFI Firmware Settings"])
        self.assertIn("--class shutdown", out.stdout)
        self.assertIn("--class reboot", out.stdout)
        self.assertRegex(out.stdout, r"(?m)^\s+halt$")
        self.assertRegex(out.stdout, r"(?m)^\s+reboot$")
        self.assertNotIn("load_video", out.stdout)      # sunshine-bootguard counts a boot try there
        if shutil.which("grub-script-check"):
            (self.t / "g.cfg").write_text(out.stdout)
            self.assertEqual(self.run_("grub-script-check", self.t / "g.cfg").returncode, 0, out.stdout)

    def test_firmware_entry_is_ours_only_without_grubs_own_script(self):
        src = self.script.read_text().replace("/etc/grub.d/30_uefi-firmware", str(self.t / "30_uefi-firmware"))
        mine = self.t / "mine"
        mine.write_text(src)
        without = self.run_("sh", mine).stdout
        self.assertIn("fwsetup --is-supported", without)
        self.assertIn("--class efi", without)
        self.assertLess(without.index("grub_platform"), without.index("fwsetup"))   # never on BIOS
        (self.t / "30_uefi-firmware").write_text("#!/bin/sh\n")
        (self.t / "30_uefi-firmware").chmod(0o755)
        self.assertNotIn("fwsetup", self.run_("sh", mine).stdout)

    def test_silent_on_a_system_that_is_not_sunshine(self):
        (self.t / "flavor").unlink()
        for script in (self.script, A / "etc/grub.d/11_sunshine_modes", A / "etc/grub.d/42_nixos"):
            out = self.run_("sh", script)
            self.assertEqual((out.returncode, out.stdout, out.stderr), (0, "", ""), script.name)

    def test_packaged_everywhere_the_other_grub_scripts_are(self):
        for f in ("pkgs/sunshine-base/PKGBUILD", "profile/profiledef.sh", "tools/stage-base.sh"):
            self.assertIn("90_sunshine_power", (R / f).read_text(), f)
        self.assertTrue(os.access(self.script, os.X_OK))


@unittest.skipUnless(subprocess.run(["unshare", "-rm", "true"], capture_output=True).returncode == 0, "no user namespaces")
class RepairFinder(Base):
    """/dev names below do not exist: lsblk, mount and cryptsetup are stubs that serve fixture directories."""
    def setUp(self):
        super().setUp()
        for dev, root, name in (("fake1", "", "Plain Ext4"), ("fake2", "@/", "Btrfs Sub"), ("sunshine-luks-fake3", "@/", "Inside LUKS")):
            etc = self.t / "disks" / dev / root / "etc"
            etc.mkdir(parents=True)
            (etc / "os-release").write_text(f'PRETTY_NAME="{name}"\n')
            (etc / "fstab").write_text("")
        (self.t / "disks/fake4").mkdir()   # a data partition
        self.record("lsblk", r'''all="/dev/fake1 ext4
/dev/fake2 btrfs
/dev/fake3 crypto_LUKS
/dev/fake4 xfs"
[ -f $FIXT/opened ] && all="$all
/dev/mapper/sunshine-luks-fake3 btrfs"
case "$1 $2" in "-rpno NAME,FSTYPE") echo "$all";; "-rno FSTYPE") echo "$all" | awk -v d="$3" '$1==d{print $2}';; esac''')
        self.record("mount", 'cp -a "$FIXT/disks/$(basename "$3")/." "$4/"')
        self.record("umount", 'find "$1" -mindepth 1 -delete')
        self.record("findmnt", "exit 1")
        self.record("cryptsetup", '[ "$(cat)" = right ] && touch $FIXT/opened')
        self.record("arch-chroot")

    def list_(self, password):
        self.env["SUNSHINE_LUKS_PASS"] = password
        return self.as_root("bash", S / "usr/local/bin/sunshine-rescue", "list")

    def test_finds_ext4_btrfs_and_luks_read_only(self):
        out = self.list_("right")
        for name in ("Plain Ext4", "Btrfs Sub", "Inside LUKS"):
            self.assertIn(name, out.stdout, out.stderr)
        self.assertIn("/dev/fake2:@", out.stdout)
        mounts = [l for l in self.calls.read_text().splitlines() if l.startswith("mount ")]
        self.assertEqual([m.split()[2] for m in mounts], ["ro,noload", "ro,rescue=nologreplay", "ro,norecovery", "ro,rescue=nologreplay"])

    def test_wrong_passphrase_skips_the_container(self):
        out = self.list_("wrong")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("cryptsetup open /dev/fake3", self.calls.read_text())
        self.assertNotIn("Inside LUKS", out.stdout)
        self.assertIn("Plain Ext4", out.stdout)


@unittest.skipUnless(subprocess.run(["unshare", "-rm", "true"], capture_output=True).returncode == 0, "no user namespaces")
class RepairMenu(Base):
    def menu(self, live, answers):
        for n in ("sunshine-rescue", "sunshine-doctor", "sunshine-boot-repair", "testdisk", "systemctl"):
            self.record(n)
        self.env["SUNSHINE_ARCHISO"] = str(self.t if live else self.t / "none")
        out = self.as_root("bash", A / "usr/local/bin/sunshine-repair-mode", stdin=answers)
        self.assertEqual(out.returncode, 0, out.stderr)
        return self.calls.read_text()

    def test_nothing_runs_without_a_yes(self):
        self.assertEqual(self.menu(True, "\n3\n\nq\n"), "")
        self.assertEqual(self.menu(False, "2\n\nq\n"), "")

    def test_yes_runs_the_tool(self):
        self.assertEqual(self.menu(True, "y\n1\nq\n"), "sunshine-rescue list\nsunshine-rescue \n")
        self.calls.write_text("")
        self.assertEqual(self.menu(False, "2\ny\nq\n"), "sunshine-doctor --fix\n")


class LiveNvidia(Base):
    def setUp(self):
        super().setUp()
        self.record("modprobe")
        self.record("udevadm")
        self.record("pacman")
        (self.t / "etc/modprobe.d").mkdir(parents=True)
        (self.t / "etc/modprobe.d/nvidia-utils.conf").touch()
        self.env.update(SUNSHINE_SYS=str(self.t / "sys"), SUNSHINE_ETC=str(self.t / "etc"), SUNSHINE_CMDLINE=str(self.t / "cmdline"))

    def go(self, action, bound, cmdline):
        if bound:
            (self.t / "sys/bus/pci/drivers/nvidia/0000:01:00.0").mkdir(parents=True)
        (self.t / "cmdline").write_text(cmdline + "\n")
        out = self.run_("bash", A / "usr/local/bin/sunshine-live-nvidia", action)
        self.assertEqual(out.returncode, 0, out.stderr)
        return self.calls.read_text()

    def test_start_falls_back_to_nouveau(self):
        self.assertIn("modprobe nouveau", self.go("start", False, "sunshine.nvidia"))

    def test_start_keeps_nvidia(self):
        self.assertNotIn("nouveau", self.go("start", True, "sunshine.nvidia"))

    def test_cleanup_removes_driver(self):
        self.assertIn("pacman -Rns --noconfirm nvidia-open nvidia-utils", self.go("cleanup", False, "sunshine.nvidia"))
        self.assertFalse((self.t / "etc/modprobe.d/nvidia-utils.conf").exists())

    def test_cleanup_keeps_a_driver_in_use(self):
        self.assertEqual(self.go("cleanup", True, "x sunshine.nvidia"), "")


if __name__ == "__main__":
    unittest.main()


class FreeDriversEntry(unittest.TestCase):
    """EndeavourOS's nouveau-boot: an entry that installs without NVIDIA's driver (sunshine-drivers reads driver=free)."""
    def test_every_menu_has_it_next_to_the_nvidia_entry_and_it_carries_the_token(self):
        for name in ("grub/grub.cfg", "grub/loopback.cfg", "syslinux/archiso_sys-linux.cfg"):
            text = (R / "profile" / name).read_text()
            self.assertEqual(text.count("driver=free"), 1, name)
            self.assertLess(text.index("nvidia"), text.index("driver=free"))
            line = next(l for l in text.splitlines() if "driver=free" in l)
            self.assertNotIn("sunshine.nvidia", line)   # it must not load the NVIDIA driver
