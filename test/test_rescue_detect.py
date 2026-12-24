"""sunshine-rescue finding systems: LVM and RAID are brought up, btrfs systems are found in any subvolume (not only @), and an fstab entry
that names a mapper from /etc/crypttab is mapped to the container the tool opened. Functions run in bash against fake commands."""
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from shell_stubs import ROOT, StubCase  # noqa: E402

TEXT = (ROOT / "overlay/system/usr/local/bin/sunshine-rescue").read_text()


def functions(*names):
    found = [re.search(rf"^{n}\(\) *\{{(?:[^\n]*\}}[^\n]*$|.*?^\}})", TEXT, re.M | re.S) for n in names]
    missing = [n for n, m in zip(names, found) if not m]
    assert not missing, missing
    return "\n".join(m.group(0) for m in found)


class Detect(StubCase):
    def run_functions(self, names, body, **env):
        script = (f'set -u\nM={self.d}/m STATE={self.d} LOG={self.d}/log LUKS_STATE={self.d}/luks fails=0 CLEANED=0\n'
                  'sec() { :; }; ok() { echo "ok $*"; }; bad() { echo "bad $*"; }; fail() { echo "FAIL $*"; }; die() { echo "DIE $*"; exit 1; }\n'
                  'loc() { printf "%s" "$*"; }\n' + functions(*names) + "\n" + body)
        r = self.bash("-c", script, **env)
        return r.stdout + r.stderr

    def test_lvm_and_raid_are_brought_up_when_their_tools_exist(self):
        for n in ("vgchange", "mdadm"):
            self.stub(n)
        self.run_functions(["bring_up_stacks"], "bring_up_stacks")
        self.assertIn("vgchange -ay", self.calls())
        self.assertIn("mdadm --assemble --scan", self.calls())

    def test_nothing_happens_without_the_tools(self):
        out = self.run_functions(["bring_up_stacks"], "PATH=/nonexistent; bring_up_stacks; echo done")
        self.assertIn("done", out)

    def test_subvolume_candidates_put_the_usual_names_first_and_skip_snapshots(self):
        self.stub("btrfs", '''cat <<'EOT'
ID 256 gen 90 top level 5 path @home
ID 257 gen 91 top level 5 path @
ID 258 gen 92 top level 5 path @/.snapshots
ID 259 gen 93 top level 257 path @/.snapshots/1/snapshot
ID 260 gen 93 top level 5 path timeshift-btrfs/snapshots/2024/@
ID 261 gen 93 top level 5 path my arch root
EOT''')
        out = self.run_functions(["btrfs_root_candidates"], f"btrfs_root_candidates {self.d}")
        self.assertEqual(out.splitlines(), ["@", "root", "rootfs", "@home", "my arch root"])

    def test_scan_finds_a_system_in_an_unusual_subvolume(self):
        disk = self.d / "disk/my arch root/etc"
        disk.mkdir(parents=True)
        (disk / "os-release").write_text('PRETTY_NAME="Arch Linux"\n')
        self.stub("lsblk", 'case "$*" in *NAME,FSTYPE*) echo "/dev/sdz2 btrfs";; *) echo btrfs;; esac')
        self.stub("findmnt", "exit 1")
        self.stub("mount", 'for a; do last=$a; done; cp -a %s/disk/. "$last"' % self.d)
        self.stub("umount", 'find "$1" -mindepth 1 -delete')
        self.stub("btrfs", 'echo "ID 261 gen 93 top level 5 path my arch root"')
        out = self.run_functions(["osname", "open_luks", "bring_up_stacks", "btrfs_root_candidates", "scan"], "scan")
        self.assertEqual(out.strip(), "/dev/sdz2:my arch root\tbtrfs\tArch Linux")

    def test_a_crypttab_mapper_in_fstab_is_mapped_to_the_container_the_tool_opened(self):
        self.write("m/etc/crypttab", "# data\nhome UUID=1111-aaaa none luks\n")
        by = self.d / "dev/disk/by-uuid"
        by.mkdir(parents=True)
        (self.d / "dev/sdz3").write_text("")
        (by / "1111-aaaa").symlink_to(self.d / "dev/sdz3")
        mapper = self.d / "dev/mapper"
        mapper.mkdir()
        (mapper / "sunshine-luks-sdz3").write_text("")
        out = self.run_functions(["crypt_source"], f'DEVDIR={self.d}/dev; crypt_source /dev/mapper/home')
        self.assertEqual(out.strip(), f"{self.d}/dev/mapper/sunshine-luks-sdz3")

    def test_an_unknown_mapper_is_returned_unchanged(self):
        self.write("m/etc/crypttab", "home UUID=1111-aaaa none luks\n")
        out = self.run_functions(["crypt_source"], f'DEVDIR={self.d}/dev; crypt_source /dev/mapper/other')
        self.assertEqual(out.strip(), "/dev/mapper/other")


if __name__ == "__main__":
    unittest.main()
