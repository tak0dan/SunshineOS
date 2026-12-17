"""Disk swap: sizes, and what sunshine-swap and the Calamares job write into a fake target root (system tools replaced by stubs)."""
import importlib.util
import os
import pathlib
import subprocess
import tempfile
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
TOOL = SRC / "profile/airootfs/usr/local/bin/sunshine-swap"
spec = importlib.util.spec_from_file_location("swapjob", SRC / "profile/airootfs/usr/lib/calamares/modules/sunshineswapjob/main.py")
job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(job)

HOOKS = "HOOKS=(base udev autodetect microcode modconf kms keyboard keymap consolefont block encrypt filesystems fsck)\n"
CRYPT = 'GRUB_CMDLINE_LINUX="cryptdevice=UUID=aaaa:cryptroot root=/dev/mapper/cryptroot cryptkey=rootfs:/crypto_keyfile.bin"'
STUBS = {
    "df": 'printf "Avail\\n%s\\n" "${FAKE_DF_AVAIL:-53687091200}"',
    "findmnt": 'case "$2" in FSTYPE) echo $FAKE_FS;; UUID) echo 1111-2222;; SOURCE) echo "/dev/fake[/@]";; esac',
    "mountpoint": "exit 1",
    "mount": 'echo "mount $*" >> $LOG',
    "umount": 'echo "umount $*" >> $LOG; rm -rf "$1/@swap"',
    "mkswap": 'echo "mkswap $*" >> $LOG; : > "${@: -1}"',
    "btrfs": 'echo "btrfs $*" >> $LOG; case "$*" in "subvolume create"*) mkdir "$3";; *mkswapfile*) : > "${@: -1}";; *map-swapfile*) echo 533760;; esac',
    "systemd-detect-virt": 'exit "${FAKE_VIRT:-1}"',      # 0: a virtual machine
    "filefrag": "printf 'Filesystem type is: ef53\\nFile size of /x is 1 (1 block of 4096 bytes)\\n"
                " ext:     logical_offset:        physical_offset: length:   expected: flags:\\n"
                "   0:        0..   32767:      34816..     67583:  32768:\\n"
                "   1:    32768..   65535:      67584..    100351:  32768:             last,eof\\n'",
}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(self.tmp.name)
        self.root, bin_ = t / "root", t / "bin"
        bin_.mkdir()
        for name, body in STUBS.items():
            (bin_ / name).write_text("#!/usr/bin/env bash\n" + body + "\n")
            (bin_ / name).chmod(0o755)
        (t / "power_state").write_text("freeze mem disk\n")
        (t / "lockdown").write_text("[none] integrity confidentiality\n")
        (t / "meminfo").write_text("MemTotal:       16165432 kB\nMemFree: 1 kB\n")
        (self.root / "etc").mkdir(parents=True)
        (self.root / "etc/default").mkdir()
        self.put("etc/fstab", "UUID=1111-2222 / ext4 noatime 0 1\n")
        self.put("etc/mkinitcpio.conf", HOOKS)
        self.put("etc/default/grub", 'GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6"\nGRUB_CMDLINE_LINUX=""\n')
        self.log = t / "log"
        self.env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", SUNSHINE_MEMINFO=str(t / "meminfo"),
                        SUNSHINE_POWER_STATE=str(t / "power_state"), SUNSHINE_LOCKDOWN=str(t / "lockdown"),
                        FAKE_FS="ext4", FAKE_DF_AVAIL="53687091200", LOG=str(self.log))

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        (self.root / rel).write_text(text)

    def get(self, rel):
        return (self.root / rel).read_text()

    def tool(self, *args, ok=True):
        p = subprocess.run([str(TOOL), *map(str, args)], env=self.env, capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        return p.stdout.strip() if ok else p.stderr


class Sizes(Base):
    def test_ram_is_rounded_up_to_whole_gib(self):
        self.assertEqual(self.tool("ramgib"), "16")
        self.assertEqual(self.tool("size", "ram"), "16")
        self.assertEqual(self.tool("size", "2xram"), "32")

    def test_bad_sizes_are_refused(self):
        for bad in ("0", "7", "16", "custom", "3xram", "$(id)"):
            self.tool("size", bad, ok=False)

    def test_too_small_target_is_refused_before_anything_changes(self):
        self.assertIn("not enough room", self.tool("check", self.root, 9999, 10 ** 15, ok=False))
        before = self.get("etc/fstab")
        (self.root.parent / "bin/df").write_text("#!/bin/sh\necho Avail; echo 1000\n")
        (self.root.parent / "bin/df").chmod(0o755)
        self.assertIn("not enough room", self.tool("apply", self.root, 1, "swap", ok=False))
        self.assertEqual(self.get("etc/fstab"), before)
        self.assertFalse((self.root / "swapfile").exists())

    def test_unavailable_or_malformed_space_probe_fails_closed(self):
        before = self.get("etc/fstab")
        df = self.root.parent / "bin/df"
        for body in ("exit 1", 'printf "Avail\\nunknown\\n"'):
            df.write_text("#!/usr/bin/env bash\\n" + body + "\\n")
            df.chmod(0o755)
            self.assertIn("cannot determine free space", self.tool("apply", self.root, 1, "swap", ok=False))
            self.assertEqual(self.get("etc/fstab"), before)
            self.assertFalse((self.root / "swapfile").exists())


class Config(Base):
    def test_swap_without_hibernation_only_touches_fstab(self):
        grub = self.get("etc/default/grub")
        self.tool("apply", self.root, 1, "swap")
        # found in a VM: Hibernate was offered, the image was refused at the next start and the session was lost
        self.assertIn("AllowHibernation=no", self.get("etc/systemd/sleep.conf.d/10-sunshine-no-hibernate.conf"))
        self.assertIn("\n/swapfile none swap defaults 0 0\n", self.get("etc/fstab"))
        self.assertEqual(self.get("etc/default/grub"), grub)
        self.assertEqual(self.get("etc/mkinitcpio.conf"), HOOKS)
        self.assertEqual((self.root / "swapfile").stat().st_mode & 0o777, 0o600)
        self.assertIn("--size 1G", self.log.read_text())

    def test_hibernation_on_encrypted_ext4_and_a_second_run(self):
        self.put("etc/default/grub", 'GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6 resume=UUID=old"\nGRUB_ENABLE_CRYPTODISK=y\n' + CRYPT + "\n")
        self.tool("apply", self.root, 1, "hibernate")
        once = [self.get(f) for f in ("etc/fstab", "etc/default/grub", "etc/mkinitcpio.conf")]
        self.assertFalse((self.root / "etc/systemd/sleep.conf.d/10-sunshine-no-hibernate.conf").exists())
        self.tool("apply", self.root, 1, "hibernate")
        self.assertEqual(once, [self.get(f) for f in ("etc/fstab", "etc/default/grub", "etc/mkinitcpio.conf")])
        fstab, grub, hooks = once
        self.assertEqual(fstab.count("/swapfile none swap"), 1)
        self.assertIn("block encrypt resume filesystems fsck)", hooks)
        self.assertIn(CRYPT[:-1] + ' resume=UUID=1111-2222 resume_offset=34816"', grub)
        self.assertEqual(grub.count("resume="), 1)
        self.assertIn('GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6"', grub)

    def test_hibernation_on_btrfs_uses_its_own_subvolume(self):
        self.env["FAKE_FS"] = "btrfs"
        self.put("etc/default/grub", "GRUB_TIMEOUT=5\n")
        self.tool("apply", self.root, 1, "hibernate")
        log = self.log.read_text()
        self.assertIn("mount -o subvolid=5 /dev/fake", log)
        self.assertRegex(log, r"btrfs subvolume create \S+/@swap")
        self.assertIn("mount -o subvol=@swap,noatime /dev/fake", log)
        self.assertIn("btrfs filesystem mkswapfile --size 1g --uuid clear", log)
        fstab = self.get("etc/fstab")
        self.assertIn("UUID=1111-2222 /swap btrfs subvol=/@swap,defaults,noatime 0 0\n/swap/swapfile none swap defaults 0 0\n", fstab)
        self.assertIn('GRUB_CMDLINE_LINUX="resume=UUID=1111-2222 resume_offset=533760"', self.get("etc/default/grub"))

    def test_systemd_initramfs_gets_no_resume_hook(self):
        """research/270 H2: systemd-hibernate-resume does the work of the udev-style resume hook; the hook is added only to udev initramfs."""
        self.put("etc/mkinitcpio.conf", "HOOKS=(base systemd autodetect microcode modconf kms keyboard sd-vconsole block sd-encrypt filesystems fsck)\n")
        self.tool("apply", self.root, 1, "hibernate")
        self.assertNotIn(" resume ", self.get("etc/mkinitcpio.conf"))
        self.assertIn("resume=UUID=1111-2222 resume_offset=", self.get("etc/default/grub"))

    def test_hibernation_is_not_offered_where_it_cannot_be_verified(self):
        """research/270 H2: in a virtual machine the image was never written and the session was lost: no Hibernate button there."""
        grub = self.get("etc/default/grub")
        for name, setup in (("a virtual machine", lambda: self.env.update(FAKE_VIRT="0")),
                            ("kernel lockdown", lambda: (self.root.parent / "lockdown").write_text("none [integrity] confidentiality\n")),
                            ("no disk state", lambda: (self.root.parent / "power_state").write_text("freeze mem\n"))):
            self.setUp()
            setup()
            out = self.tool("apply", self.root, 1, "hibernate")
            self.assertIn("AllowHibernation=no", self.get("etc/systemd/sleep.conf.d/10-sunshine-no-hibernate.conf"), name)
            self.assertIn("hibernation is not set up", out, name)
            self.assertNotIn("resume=", self.get("etc/default/grub"), name)
            self.assertEqual(self.get("etc/mkinitcpio.conf"), HOOKS, name)

    def test_hibernation_without_hooks_fails(self):
        (self.root / "etc/mkinitcpio.conf").unlink()
        self.assertIn("HOOKS", self.tool("apply", self.root, 1, "hibernate", ok=False))


class Job(Base):
    def parts(self, encrypted):
        root = {"mountPoint": "/", "fs": "ext4", **({"luksMapperName": "luks-a"} if encrypted else {})}
        return [root, {"fs": "linuxswap", "claimed": True, "uuid": "sw", "device": "/dev/fake3", "mountPoint": ""}]

    def test_unencrypted_swap_partition_is_dropped_on_an_encrypted_system(self):
        self.put("etc/fstab", "UUID=sw swap swap defaults 0 0\nUUID=r / ext4 defaults 0 1\n")
        out = job.sort_partitions(str(self.root), self.parts(True), "none")
        self.assertFalse(out[1]["claimed"])
        self.assertEqual(self.get("etc/fstab"), "# not used, it would leave memory unencrypted: UUID=sw swap swap defaults 0 0\nUUID=r / ext4 defaults 0 1\n")

    def test_a_swap_partition_stays_unless_it_would_fight_over_resume(self):
        before = self.get("etc/fstab")
        self.assertTrue(job.sort_partitions(str(self.root), self.parts(False), "swap")[1]["claimed"])
        self.assertFalse(job.sort_partitions(str(self.root), self.parts(False), "hibernate")[1]["claimed"])
        self.assertEqual(self.get("etc/fstab"), before)

    def test_no_swap_still_checks_that_the_system_fits(self):
        """B1b of research/240: 'No swap on the disk' skipped the size check, an 8 GiB disk was erased and the unpack died."""
        calls = []
        job.call = lambda *a: calls.append(a)
        store = {"rootMountPoint": "/m", "sunshineSwap": {"mode": "none"}, "requiredStorageGiB": 30}

        class GS:
            def value(self, k): return store.get(k)

        class FakeLib:
            globalstorage = GS()
            class job: configuration = {"check": True}

        job.libcalamares = FakeLib
        try:
            job.run()
        finally:
            job.libcalamares = None
        self.assertEqual(calls, [("check", "/m", 0, 30 * 1024 ** 3)])

    def test_the_swap_page_blocks_next_when_the_system_alone_does_not_fit(self):
        cpp = (SRC / "pkgs/calamares/sunshineswap/SwapPage.cpp").read_text()
        body = cpp[cpp.index("bool SwapPage::complete() const"):].split("\n")[0]
        self.assertNotIn("sizeGiB() == 0", body)
        self.assertIn("sizeGiB() + m_required <= m_target", body)

    def test_choice(self):
        self.assertEqual(job.choice(None), ("none", 0))
        self.assertEqual(job.choice({"mode": "hibernate", "sizeGiB": 16}), ("hibernate", 16))
        self.assertEqual(job.choice({"mode": "none", "sizeGiB": 16}), ("none", 0))


if __name__ == "__main__":
    unittest.main()


class PageHidesHibernation(unittest.TestCase):
    def test_the_page_hides_hibernation_where_the_tool_would_not_set_it_up(self):
        cpp = (SRC / "pkgs/calamares/sunshineswap/SwapPage.cpp").read_text()
        self.assertIn("m_hibernate->hide()", cpp)
        for needle in ("systemd-detect-virt", "[integrity]", "[confidentiality]", "/sys/power/state"):
            self.assertIn(needle, cpp)
