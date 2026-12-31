"""sunshine-services: services that still run replaced libraries (fake /proc tree and stub systemctl)."""
import os
import tempfile
import unittest
from pathlib import Path

from stubs import BIN, put, run, stub

LIB = "7f00-7f10 r-xp 00000000 08:01 42 /usr/lib/libcrypto.so.3 (deleted)"


def process(root, pid, unit, maps=LIB, exe="/usr/bin/thing", ppid=1, comm="thing"):
    base = Path(root, "proc", str(pid))
    put(base / "maps", maps + "\n")
    put(base / "cgroup", f"0::/system.slice/{unit}\n" if "/" not in unit else f"0::{unit}\n")
    put(base / "stat", f"{pid} ({comm}) S {ppid} 0 0\n")
    os.symlink(exe, base / "exe")


class Services(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        Path(self.d, "proc").mkdir()
        stub(self.d, "systemctl", f'echo "$*" >> {self.d}/calls\ncase "$*" in *bad.service*) exit 1;; esac')

    def tool(self, *args, env=None):
        mark = {"SUNSHINE_REBOOT_MARK_TOOL": str(BIN / "sunshine-reboot-recommended")}
        return run(self.d, [BIN / "sunshine-services", *args], env={**mark, **(env or {})})

    def calls(self):
        p = Path(self.d, "calls")
        return p.read_text() if p.exists() else ""

    def mark(self):
        p = Path(self.d, "var/lib/sunshine/reboot-recommended")
        return p.read_text() if p.exists() else ""

    def test_nothing_replaced(self):
        process(self.d, 10, "sshd.service", maps="7f00-7f10 r-xp 0 08:01 4 /usr/lib/libc.so.6")
        r = self.tool("list")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_lists_and_restarts_only_the_affected_service(self):
        process(self.d, 10, "sshd.service")
        process(self.d, 11, "cups.service", maps="")
        r = self.tool("list")
        self.assertEqual((r.returncode, r.stdout), (10, "sshd.service\n"))
        self.assertEqual(self.tool("restart").returncode, 0)
        self.assertEqual(self.calls(), "daemon-reload\ntry-restart -- sshd.service\n")

    def test_kind_marks_session_services(self):
        process(self.d, 10, "cups.service")
        process(self.d, 11, "dbus-broker.service")
        process(self.d, 12, "user@1000.service")
        r = self.tool("list", "--kind")
        self.assertEqual((r.returncode, r.stdout), (10, "cups.service\tsafe\ndbus-broker.service\tsession\nuser@1000.service\tsession\n"))

    def test_deleted_executable_counts(self):
        process(self.d, 10, "foo.service", maps="", exe="/usr/bin/foo (deleted)")
        self.assertEqual(self.tool("list").stdout, "foo.service\n")

    def test_memfd_tmp_run_dev_and_data_mappings_are_ignored(self):
        maps = "\n".join(f"7f00-7f10 r-xp 0 00:01 4 {p} (deleted)" for p in
                         ("/memfd:x", "/tmp/a.so", "/run/b.so", "/dev/zero", "/usr/share/c"))
        maps += "\n7f00-7f10 r--p 0 08:01 4 /usr/lib/locale/locale-archive (deleted)"
        process(self.d, 10, "sshd.service", maps=maps, exe="/tmp/x (deleted)")
        self.assertEqual(self.tool("list").returncode, 0)

    def test_display_manager_is_never_restarted_and_marks_a_restart(self):
        process(self.d, 10, "sddm.service")
        r = self.tool("restart")
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("try-restart", self.calls())
        self.assertIn("restart the computer", r.stdout)
        self.assertIn("sddm.service", self.mark())

    def test_a_connection_unit_of_sshd_is_never_restarted(self):
        process(self.d, 11, "sshd@0-10.0.0.1:22-10.0.0.2:5555.service")
        self.tool("restart")
        self.assertNotIn("try-restart", self.calls())

    def test_critical_and_own_units_are_never_restarted(self):
        units = ["systemd-logind.service", "dbus.service", "dbus-broker.service", "getty@tty1.service",
                 "/user.slice/user-1.slice/user@1.service/app.slice/x.service", "myupdate.service"]
        for i, unit in enumerate(units):
            process(self.d, 20 + i, unit)
        put(f"{self.d}/proc/self/cgroup", "0::/system.slice/myupdate.service\n")
        self.tool("restart")
        self.assertNotIn("try-restart", self.calls())

    def test_seat_and_login_managers_are_never_restarted(self):
        units = ["seatd.service", "elogind.service", "emptty.service", "cosmic-greeter.service", "kmsconvt@tty1.service"]
        for i, unit in enumerate(units):
            process(self.d, 40 + i, unit)
        r = self.tool("restart")
        self.assertNotIn("try-restart", self.calls(), r.stdout)

    def test_the_network_is_kept_in_an_ssh_session(self):
        process(self.d, 10, "NetworkManager.service")
        process(self.d, 11, "iwd.service")
        self.tool("restart", env={"SSH_CONNECTION": "1 2 3 4"})
        self.assertNotIn("try-restart", self.calls())
        self.tool("restart")
        self.assertIn("try-restart -- NetworkManager.service", self.calls())

    def test_list_marks_only_when_asked(self):
        process(self.d, 10, "sddm.service")
        self.tool("list")
        self.assertEqual(self.mark(), "")
        self.tool("list", "--mark")
        self.assertIn("sddm.service", self.mark())

    def test_unreadable_or_vanished_process_is_skipped(self):
        Path(self.d, "proc", "99").mkdir()
        process(self.d, 10, "sshd.service")
        r = self.tool("list")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (10, "sshd.service\n", ""))

    def test_one_failure_does_not_stop_the_rest(self):
        process(self.d, 10, "bad.service")
        process(self.d, 11, "sshd.service")
        r = self.tool("restart")
        self.assertEqual(r.returncode, 1)
        self.assertIn("try-restart -- sshd.service", self.calls())

    def test_nothing_on_the_live_medium_or_in_a_chroot(self):
        process(self.d, 10, "sshd.service")
        self.assertEqual(self.tool("list", env={"SUNSHINE_IN_RESCUE": "1"}).stdout, "")
        Path(self.d, "run/archiso").mkdir(parents=True)
        self.assertEqual(self.tool("list").returncode, 0)


if __name__ == "__main__":
    unittest.main()
