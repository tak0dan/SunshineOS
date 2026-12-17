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


class RestoreLimit(Case):
    """B5 of research/240: the doctor counted against 20 (tools.conf) while Snapper kept 10: one source, the limit Snapper enforces."""
    def limit(self, snapper_conf, tools_conf=None):
        if snapper_conf is not None:
            self.put("snapper-root", snapper_conf)
        if tools_conf is not None:
            self.put("etc/sunshine/tools.conf", tools_conf)
        doc = text("doctor", ISO).replace("/etc/sunshine/tools.conf", str(self.d / "etc/sunshine/tools.conf"))
        code = function(doc, "restore_limit") + "\n" + function(doc, "conf_num") + "\nrestore_limit"
        return self.sh(code, SUNSHINE_SNAPPER_CONF=str(self.d / "snapper-root")).stdout.strip()

    def test_snappers_limit_wins(self):
        self.assertEqual(self.limit('NUMBER_LIMIT="10"\nNUMBER_LIMIT_IMPORTANT="5"\n', "snapshots_keep=20\n"), "10")

    def test_a_range_means_its_upper_value(self):
        self.assertEqual(self.limit('NUMBER_LIMIT="2-12"\n', "snapshots_keep=20\n"), "12")

    def test_without_snapper_the_tools_conf_decides(self):
        self.assertEqual(self.limit('SOMETHING="1"\n', "snapshots_keep=15\n"), "15")


class OfflineFinish(Case):
    """B5 of research/300: 'Finish the installation now' offline sat silent for minutes and ended with 'All good'."""
    def test_pac_does_not_start_pacman_without_internet(self):
        doc = text("doctor", ISO)
        code = 'NET=0\npacman() { echo RAN; }\n' + function(doc, "pac") + "\npac -Sy; echo rc=$?"
        out = self.sh(code).stdout
        self.assertNotIn("RAN", out)
        self.assertIn("rc=1", out)

    def test_pac_is_time_limited_online(self):
        self.assertIn("timeout 900 pacman", text("doctor", ISO))

    def test_every_repair_that_downloads_goes_through_pac(self):
        doc = text("doctor", ISO)
        for line in doc.splitlines():
            if "$FIX = 1" in line and ("pacman -Sy" in line or 'pacman -S --noconfirm' in line):
                self.fail(line)

    def test_an_unfinished_install_is_not_reported_as_all_good(self):
        doc = text("doctor", ISO)
        self.assertLess(doc.index("Not finished:"), doc.index("All good"))
        self.assertIn("install-notice", doc[doc.index("Not finished:") - 200:doc.index("Not finished:")])
