import importlib.util
import pathlib
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

MODULE_PATH = pathlib.Path(__file__).parents[1] / "tools/verify-gpg-signer.py"
SPEC = importlib.util.spec_from_file_location("verify_gpg_signer", MODULE_PATH)
verify_gpg_signer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify_gpg_signer)

PRIMARY = "D529E172B85954614BE625CDA74372511A583EBA"
SUBKEY = "0123456789ABCDEF0123456789ABCDEF01234567"
OTHER = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


def result(status, code=0):
    return SimpleNamespace(returncode=code, stdout=status, stderr="")


class GpgSignerTests(unittest.TestCase):
    def test_accepts_pinned_primary_signer(self):
        runner = Mock(return_value=result(f"[GNUPG:] VALIDSIG {PRIMARY} date time expire 4 0 1 10 00\n"))
        self.assertTrue(verify_gpg_signer.verify(PRIMARY.lower(), "x.sig", "x", runner))

    def test_accepts_signing_subkey_when_primary_is_pinned(self):
        runner = Mock(return_value=result(
            f"[GNUPG:] VALIDSIG {SUBKEY} date time expire 4 0 1 10 00 {PRIMARY}\n"
        ))
        self.assertTrue(verify_gpg_signer.verify(PRIMARY, "x.sig", "x", runner))

    def test_rejects_valid_signature_from_another_key(self):
        runner = Mock(return_value=result(f"[GNUPG:] VALIDSIG {OTHER} date time expire 4 0 1 10 00\n"))
        self.assertFalse(verify_gpg_signer.verify(PRIMARY, "x.sig", "x", runner))

    def test_rejects_invalid_signature(self):
        runner = Mock(return_value=result("", code=1))
        self.assertFalse(verify_gpg_signer.verify(PRIMARY, "x.sig", "x", runner))

    def test_rejects_non_full_fingerprint_without_running_gpg(self):
        runner = Mock()
        self.assertFalse(verify_gpg_signer.verify("D529E172", "x.sig", "x", runner))
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
