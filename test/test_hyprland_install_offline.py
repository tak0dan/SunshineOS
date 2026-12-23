#!/usr/bin/env python3
"""B2 of research/240: a link that is up but has no way out held sunshine-hyprland-install for ever (pacman --disable-download-timeout)."""
import os
import pathlib
import stat
import subprocess
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "profile/airootfs/usr/local/bin/sunshine-hyprland-install"


class Offline(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = pathlib.Path(d.name)
        self.target = self.tmp / "target"
        self.pay = self.tmp / "pay"
        for p in ("etc", "tmp", "var/lib/sddm", "var/log"):
            (self.target / p).mkdir(parents=True)
        (self.target / "etc/pacman.conf").write_text("[options]\n[core]\nInclude = x\n")
        (self.pay / "root").mkdir(parents=True)
        (self.pay / "repo").mkdir()
        (self.pay / "packages.txt").write_text("hyprland\nfoot\n")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.log = self.tmp / "calls"
        self.stub("chroot", f'echo "chroot $*" >> {self.log}; shift; case "$1" in pacman) exit 1;; esac; exec "$@"')
        self.stub("curl", "exit 28")          # the link is up, nothing answers
        self.stub("rsync", "exit 0")

    def stub(self, name, body):
        p = self.bin / name
        p.write_text("#!/bin/bash\n" + body + "\n")
        p.chmod(p.stat().st_mode | stat.S_IEXEC)

    def run_tool(self, **env):
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", SUNSHINE_HYPR_PAY=str(self.pay), SUNSHINE_PROBE_SECONDS="1", **env)
        start = time.time()
        r = subprocess.run(["bash", str(TOOL), str(self.target)], env=e, capture_output=True, text=True, timeout=60)
        return r, time.time() - start

    def test_no_way_out_skips_the_package_steps_at_once_and_keeps_plasma(self):
        r, seconds = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(seconds, 20)
        self.assertIn("NO INTERNET", r.stdout)
        self.assertIn("keeps Plasma", r.stdout)
        calls = self.log.read_text() if self.log.exists() else ""
        self.assertNotIn("pacman -S", calls)
        self.assertNotIn("pacman --config", calls)
        notice = (self.target / "var/lib/sunshine/install-notice").read_text()      # said at the first login; the doctor shows it as a notice
        self.assertIn("no internet", notice)
        self.assertIn("sunshine-update", notice)
        self.assertEqual((self.target / "var/lib/sunshine/hyprland-failed").read_text().split(), ["hyprland", "foot"])
        self.assertIn("Session=/usr/share/sunshine/wayland-sessions/plasma.desktop", (self.target / "var/lib/sddm/state.conf").read_text())

    def test_no_way_out_but_the_image_carries_hyprland_keeps_hyprland(self):
        """Offline + the packages on the image (owner rule 2026-12-23): nothing is missing, so Plasma is NOT the outcome."""
        self.stub("chroot", f'echo "chroot $*" >> {self.log}; shift; case "$1" in pacman) exit 0;; esac; exec "$@"')   # pacman -T: nothing unsatisfied, -Q: installed
        r, _ = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("installed from the image", r.stdout)
        self.assertNotIn("keeps Plasma as its default", r.stdout)
        self.assertFalse((self.target / "var/lib/sunshine/hyprland-failed").exists())

    def test_pacman_is_never_run_without_a_time_limit(self):
        text = TOOL.read_text()
        self.assertNotIn('CH $PM "$@"', text)
        self.assertIn("timeout", text)
        self.assertIn("reachable", text)


if __name__ == "__main__":
    unittest.main()


class Provided(unittest.TestCase):
    """B8 of research/300: fastfetch conflicted with the sunshine-fastfetch of that time and was retried ten times and skipped."""
    def test_the_list_has_no_fastfetch_and_the_step_asks_pacman_what_is_provided(self):
        self.assertNotIn("fastfetch", [l.strip() for l in (ROOT / "hyprland/packages.txt").read_text().splitlines()])
        self.assertIn("pacman -T", TOOL.read_text())
        self.assertIn("already provided by an installed Sunshine package", TOOL.read_text())
