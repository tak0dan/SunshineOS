#!/usr/bin/env python3
"""Keep the install matrix's post-install verifier isolated and self-cleaning."""

import pathlib
import shlex
import subprocess
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "test"))
import run_install_matrix  # noqa: E402


def case(encryption="on", filesystem="btrfs", firmware="uefi", case_id="case-0040"):
    return {
        "id": case_id,
        "encryption": encryption,
        "filesystem": filesystem,
        "firmware": firmware,
        "sun": "sol",
        "moons": "none",
    }


class MatrixVerification(unittest.TestCase):
    def script(self, item):
        command = run_install_matrix.verification_script(item)
        payload = shlex.split(command)
        self.assertEqual(payload[:2], ["bash", "-c"])
        source = payload[2]
        result = subprocess.run(["bash", "-n"], input=source, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return source

    def test_encrypted_verification_validates_cryptroot_source_and_closes_mapping(self):
        source = self.script(case())
        self.assertIn("cryptsetup status cryptroot", source)
        self.assertIn("cryptroot does not map the test target", source)
        self.assertIn("cryptsetup open /dev/vda2 \"$MAPPER\"", source)
        self.assertIn("sunshine-verify-case-0040", source)
        self.assertIn('trap cleanup EXIT', source)
        self.assertIn('cryptsetup close "$MAPPER"', source)

    def test_plain_bios_ext4_command_is_valid_without_mapper_or_uefi_checks(self):
        source = self.script(case("off", "ext4", "bios"))
        self.assertIn("ROOTDEV=/dev/vda2", source)
        self.assertNotIn("cryptsetup open", source)
        self.assertNotIn("EFI/BOOT/BOOTX64.EFI", source)
        self.assertIn("boot/grub/i386-pc/normal.mod", source)

    def test_invalid_case_id_cannot_become_a_mapper_command(self):
        with self.assertRaises(ValueError):
            run_install_matrix.verification_script(case(case_id="case;touch-pwned"))

    def test_optional_sysfs_rescan_suppresses_redirection_denial(self):
        script = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        self.assertIn('echo 1 2>/dev/null > "$rescan" || true', script)


if __name__ == "__main__":
    unittest.main()
