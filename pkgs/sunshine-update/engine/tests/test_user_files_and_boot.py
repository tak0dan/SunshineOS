"""Regressions: a stub written over /etc/nix/nix.conf; efibootmgr run for a missing loader on a guessed disk."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from src.core import OpType, Operation, Plan  # noqa: E402
from src.executor import execute_plan  # noqa: E402


class UserFilesAndBootTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # state root and system root differ, as on a live machine
        self.state = Path(tmp.name) / "state"
        self.fs = Path(tmp.name) / "fs"
        (self.fs / "etc/nix").mkdir(parents=True)
        self.commands = []

    def apply(self, kind, **params):
        plan = Plan(id="p1", source=None, target=None, operations=[
            Operation(id="cp", type=OpType.CREATE_CHECKPOINT, component="c", params={"name": "pre"}),
            Operation(id="x", type=kind, component="c", params=params, requires=["cp"]),
        ])
        result = execute_plan(plan, self.state, lambda cmd: (self.commands.append(cmd), (0, "", ""))[1],
                              system_root=self.fs, checkpoint=lambda label: "cp-1")
        self.assertEqual(result.status, "success", result.recovery_report)
        self.assertIn("x", result.completed_ops)

    def test_existing_user_file_is_kept_even_as_dangling_symlink(self):
        conf = self.fs / "etc/nix/nix.conf"
        conf.symlink_to("/nonexistent/nix.conf")
        self.apply(OpType.CREATE_CONFIGURATION, path="etc/nix/nix.conf")
        self.assertEqual(os.readlink(conf), "/nonexistent/nix.conf")

    def test_boot_entry_needs_an_installed_loader_and_a_known_disk(self):
        self.apply(OpType.INSTALL_BOOT_ENTRY, loader="/boot/EFI/Linux/sunshine.efi", label="Sunshine OS")
        self.assertFalse([c for c in self.commands if "efibootmgr -c" in c])

    def test_every_apply_runs_the_full_upgrade(self):
        for _ in range(2):
            self.apply(OpType.INSTALL_PACKAGES, packages=[], full_upgrade=True, repository_generation_changed=True)
        self.assertEqual(self.commands.count("pacman -Syu --noconfirm"), 2)


if __name__ == "__main__":
    unittest.main()
