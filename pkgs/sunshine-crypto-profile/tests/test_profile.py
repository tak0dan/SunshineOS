import pathlib
import importlib.machinery
import importlib.util
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

module = pathlib.Path(__file__).parents[1] / "bin/sunshine-crypto"
loader = importlib.machinery.SourceFileLoader("sunshine_crypto_profile", str(module))
spec = importlib.util.spec_from_loader(loader.name, loader)
manager = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = manager
spec.loader.exec_module(manager)


HYBRID = "mlkem768x25519-sha256"
DISABLED_HYBRID = "mlkem768nistp256-sha256"
DEFAULTS = f"kexalgorithms curve25519-sha256,{HYBRID},{DISABLED_HYBRID},diffie-hellman-group14-sha256\n"


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.config = self.root / manager.CONFIG

    def tearDown(self):
        self.tmp.cleanup()

    def runner(self, args):
        if args[1:3] == ["-Q", "kex"]:
            return f"curve25519-sha256\n{HYBRID}\n"
        if args[1:3] == ["-G", "-F"]:
            if args[3] == "/dev/null":
                return DEFAULTS
            config = pathlib.Path(args[3]).read_text()
            directive = next(line.split(None, 1)[1] for line in config.splitlines()
                             if line.startswith("    KexAlgorithms "))
            defaults = manager.kexalgorithms(DEFAULTS).split(",")
            if directive.startswith("^"):
                preferred = directive[1:].split(",")
                algorithms = preferred + [item for item in defaults if item not in preferred]
            else:
                algorithms = directive.split(",")
            return f"kexalgorithms {','.join(algorithms)}\n"
        if args[1:2] == ["-G"]:
            line = next((x.split(None, 1)[1] for x in self.config.read_text().splitlines()
                         if x.startswith("    KexAlgorithms ")), "")
            defaults = manager.kexalgorithms(DEFAULTS).split(",")
            if line.startswith("^"):
                preferred = line[1:].split(",")
                line = ",".join(preferred + [item for item in defaults if item not in preferred])
            return f"kexalgorithms {line}\n"
        return ""

    def test_prefer_moves_hybrid_first_and_keeps_fallbacks(self):
        manager.apply("prefer-hybrid", self.root, self.runner)
        content = self.config.read_text()
        self.assertIn(f"KexAlgorithms ^{HYBRID}", content)
        effective = manager.kexalgorithms(self.runner(["ssh", "-G", "sunshine-pqc-probe.invalid"]))
        self.assertEqual(effective.split(",")[0], HYBRID)
        self.assertIn("curve25519-sha256", effective)
        self.assertNotIn(DISABLED_HYBRID, content)
        self.assertEqual(manager.status(self.root, self.runner).splitlines()[0], "SSH profile: prefer-hybrid")

    def test_prefer_keeps_new_upstream_defaults_after_upgrade(self):
        manager.apply("prefer-hybrid", self.root, self.runner)
        new_default = "future-kex-example"

        def upgraded(args):
            if args[1:3] == ["-Q", "kex"]:
                return f"curve25519-sha256\n{HYBRID}\n"
            if args[1:3] == ["-G", "-F"]:
                if args[3] == "/dev/null":
                    return f"kexalgorithms {HYBRID},{new_default},curve25519-sha256\n"
                config = pathlib.Path(args[3]).read_text()
                self.assertIn(f"KexAlgorithms ^{HYBRID}", config)
                return f"kexalgorithms {HYBRID},{new_default},curve25519-sha256\n"
            if args[1:2] == ["-G"]:
                return f"kexalgorithms {HYBRID},{new_default},curve25519-sha256\n"
            return ""

        self.assertEqual(manager.status(self.root, upgraded).splitlines()[0], "SSH profile: prefer-hybrid")
        manager.apply("prefer-hybrid", self.root, upgraded)
        self.assertIn(f"KexAlgorithms ^{HYBRID}", self.config.read_text())

    def test_prefer_uses_native_openssh_prefix_and_keeps_effective_defaults(self):
        try:
            hybrids, defaults = manager.capabilities()
        except manager.ProfileError as error:
            self.skipTest(str(error))
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as config:
            config.write(manager.render("prefer-hybrid", hybrids, defaults))
            config.flush()
            actual = manager.kexalgorithms(
                manager.command(["ssh", "-G", "-F", config.name, "sunshine-pqc-probe.invalid"])
            ).split(",")
        self.assertEqual(actual[:len(hybrids)], hybrids)
        self.assertTrue(set(defaults) <= set(actual))
        self.assertEqual(len(actual), len(set(actual)))

    def test_explicit_host_policy_precedes_wildcard_default(self):
        try:
            hybrids, _ = manager.capabilities()
        except manager.ProfileError as error:
            self.skipTest(str(error))
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as config:
            config.write(
                "Host example.invalid\n"
                "    KexAlgorithms curve25519-sha256\n"
                "Host *\n"
                f"    KexAlgorithms ^{','.join(hybrids)}\n"
            )
            config.flush()
            explicit = manager.kexalgorithms(manager.command(
                ["ssh", "-G", "-F", config.name, "example.invalid"]
            )).split(",")
            wildcard = manager.kexalgorithms(manager.command(
                ["ssh", "-G", "-F", config.name, "other.invalid"]
            )).split(",")
        self.assertEqual(explicit, ["curve25519-sha256"])
        self.assertEqual(wildcard[:len(hybrids)], hybrids)

    def test_required_contains_only_detected_hybrid_and_no_classical_fallback(self):
        manager.apply("require-hybrid", self.root, self.runner)
        self.assertTrue(self.config.read_text().endswith(f"KexAlgorithms {HYBRID}\n"))
        self.assertEqual(manager.status(self.root, self.runner).splitlines()[0], "SSH profile: require-hybrid")

    def test_no_hybrid_fails_without_creating_config(self):
        def classical_only(args):
            return "curve25519-sha256\n" if args[1:3] == ["-Q", "kex"] else DEFAULTS
        with self.assertRaises(manager.ProfileError):
            manager.apply("require-hybrid", self.root, classical_only)
        self.assertFalse(self.config.exists())

    def test_refuses_to_replace_unowned_config(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text("Host example.org\n  KexAlgorithms curve25519-sha256\n")
        with self.assertRaises(manager.ProfileError):
            manager.apply("prefer-hybrid", self.root, self.runner)
        self.assertIn("example.org", self.config.read_text())

    def test_automatic_removes_owned_config_and_preserves_unowned(self):
        manager.apply("prefer-hybrid", self.root, self.runner)
        manager.apply("automatic", self.root, self.runner)
        self.assertFalse(self.config.exists())
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text("user config\n")
        with self.assertRaises(manager.ProfileError):
            manager.apply("automatic", self.root, self.runner)
        self.assertEqual(self.config.read_text(), "user config\n")

    def test_unknown_profile_does_not_create_config(self):
        with self.assertRaises(manager.ProfileError):
            manager.apply("pqc-only", self.root, self.runner)
        self.assertFalse(self.config.exists())

    def test_effective_policy_mismatch_rolls_back_profile(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text(manager.MARKER + "\nHost *\n    KexAlgorithms curve25519-sha256\n")
        before = self.config.read_bytes()
        def wrong_effective(args):
            if args[1:2] == ["-G"] and args[1:3] != ["-G", "-F"]:
                return "kexalgorithms curve25519-sha256\n"
            return self.runner(args)
        with self.assertRaises(manager.ProfileError):
            manager.apply("require-hybrid", self.root, wrong_effective)
        self.assertEqual(self.config.read_bytes(), before)

    def test_require_hybrid_rejects_effective_classical_fallback(self):
        def inject_classical_fallback(args):
            if args[1:3] == ["-G", "-F"]:
                return f"kexalgorithms {HYBRID},curve25519-sha256\n"
            return self.runner(args)

        with self.assertRaisesRegex(manager.ProfileError, "still permits a non-hybrid"):
            manager.apply("require-hybrid", self.root, inject_classical_fallback)
        self.assertFalse(self.config.exists())

    def test_status_reports_malformed_owned_config(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text(manager.MARKER + "\nHost *\n")
        self.assertIn("invalid (malformed Sunshine config)", manager.status(self.root, self.runner))

    def test_status_rejects_unexpected_subset_of_hybrid_algorithms(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text(manager.MARKER + f"\nHost *\n    KexAlgorithms {HYBRID},curve25519-sha256\n")
        self.assertIn("invalid (malformed Sunshine config)", manager.status(self.root, self.runner))

    def test_status_rejects_unknown_preferred_algorithm(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text(manager.MARKER + "\nHost *\n    KexAlgorithms ^future-kex-example\n")
        self.assertIn("invalid (malformed Sunshine config)", manager.status(self.root, self.runner))

    def test_status_distinguishes_disabled_hybrid_from_malformed_policy(self):
        manager.apply("prefer-hybrid", self.root, self.runner)

        def classical_only(args):
            if args[1:3] == ["-Q", "kex"]:
                return "curve25519-sha256\n"
            if args[1:3] == ["-G", "-F"]:
                return DEFAULTS
            return self.runner(args)

        status = manager.status(self.root, classical_only)
        self.assertIn("SSH profile: prefer-hybrid (no enabled hybrid KEX; profile is ineffective)", status)
        self.assertIn("Hybrid key exchanges: none detected", status)

    def test_status_marks_removed_configured_hybrid_as_unavailable(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text(manager.MARKER + f"\nHost *\n    KexAlgorithms ^{HYBRID}\n")
        replacement = manager.HYBRID[1]

        def removed(args):
            if args[1:3] == ["-Q", "kex"]:
                return f"curve25519-sha256\n{replacement}\n"
            if args[1:3] == ["-G", "-F"]:
                return f"kexalgorithms {replacement},curve25519-sha256\n"
            return self.runner(args)

        self.assertIn("SSH profile: prefer-hybrid (configured hybrid unavailable; refresh the profile)",
                      manager.status(self.root, removed))

    def test_status_does_not_call_unmanaged_dropin_automatic(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text("Host example.org\n  KexAlgorithms curve25519-sha256\n")
        self.assertIn("SSH profile: custom (unmanaged SSH drop-in present)", manager.status(self.root, self.runner))

    def test_prefer_order_is_stable_across_random_default_orders(self):
        rng = random.Random(20261216)
        classical = [f"classical-kex-{i}" for i in range(40)]
        for _ in range(250):
            defaults = classical[:]
            rng.shuffle(defaults)
            content = manager.render("prefer-hybrid", [HYBRID], defaults)
            self.assertIn(f"KexAlgorithms ^{HYBRID}", content)
            self.assertEqual(content, manager.render("prefer-hybrid", [HYBRID], list(reversed(defaults))))

    def test_cli_rejects_profile_changes_without_root(self):
        error = StringIO()
        with patch.object(sys, "argv", ["sunshine-crypto", "set", "automatic"]), \
             patch.object(manager.os, "geteuid", return_value=1000), redirect_stderr(error):
            self.assertEqual(manager.main(), 1)
        self.assertIn("requires root", error.getvalue())


if __name__ == "__main__":
    unittest.main()
