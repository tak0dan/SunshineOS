"""B1 of research/240: sunshine-doctor must notice a btrfs subvolume (@home ...) that exists but is not mounted."""
import unittest

from test_system_tools import Case, ISO, function, text


class SubvolumeMounts(Case):
    def run_check(self, fix, listed, mounted):
        """listed: subvolume paths btrfs knows; mounted: mount points whose findmnt answer carries their subvolume."""
        self.put("etc/fstab", "UUID=u1 / btrfs subvol=/@,defaults 0 0\n")
        self.stub("btrfs", f"printf 'ID 256 gen 9 top level 5 path %s\\n' {' '.join(listed)}")
        self.stub("findmnt", f'''case "$*" in
  *FSTYPE*) echo btrfs;;
  *UUID*) echo u1;;
  *--target*) mp=${{@: -1}}; case " {' '.join(mounted)} " in *" $mp "*) hit=1;; *) hit=;; esac
    case "$*" in *TARGET*) [ -n "$hit" ] && echo "$mp" || echo /;; *) [ -n "$hit" ] && echo "rw,subvol=/@${{mp##*/}}" || echo "rw,subvol=/@";; esac;;
esac''')
        script = function(text("doctor", ISO), "check_subvolume_mounts").replace("/etc/fstab", str(self.d / "etc/fstab"))
        code = ('ok() { echo "OK $*"; }; warn() { echo "WARN $*"; }; bad() { echo "BAD $*"; }; fx() { echo "FIX $*"; }\n'
                f"FIX={fix}\n{script}\ncheck_subvolume_mounts")
        return self.sh(code)

    def test_an_existing_subvolume_without_a_mount_is_reported(self):
        r = self.run_check(0, ["@", "@home", "@log"], ["/var/log"])
        self.assertIn("BAD", r.stdout)
        self.assertIn("/home", r.stdout)
        self.assertNotIn("/var/log is", r.stdout)

    def test_fix_writes_the_fstab_line_and_says_a_restart_is_needed(self):
        r = self.run_check(1, ["@", "@home"], [])
        self.assertIn("FIX", r.stdout)
        self.assertIn("UUID=u1 /home btrfs subvol=/@home,defaults,noatime,compress=zstd 0 0", (self.d / "etc/fstab").read_text())
        self.assertIn("restart", r.stdout)

    def test_everything_mounted_is_fine(self):
        r = self.run_check(0, ["@", "@home"], ["/home"])
        self.assertIn("OK", r.stdout)
        self.assertNotIn("BAD", r.stdout)

    def test_the_doctor_runs_the_check_in_its_system_section(self):
        self.assertIn("\ncheck_subvolume_mounts\n", text("doctor", ISO))


if __name__ == "__main__":
    unittest.main()
