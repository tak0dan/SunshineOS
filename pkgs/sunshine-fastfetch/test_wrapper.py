"""CLI-contract tests for the upstream Fastfetch adapter."""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parent
WRAPPER = ROOT / "sunshine-fastfetch"


class WrapperTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temporary.name)
        self.aliases = self.root / "aliases with spaces"
        self.aliases.mkdir()
        self.real = self.root / "upstream-fastfetch"
        self.real.write_text(
            "#!/usr/bin/env python3\nimport json,sys\n"
            "if '--list-logos' in sys.argv:\n"
            " print('Builtin logos:\\n1) \\\"Linux\\\"')\n"
            "else: print(json.dumps(sys.argv[1:]))\n"
        )
        self.real.chmod(0o755)

    def tearDown(self):
        self.temporary.cleanup()

    def run_wrapper(self, *args):
        return subprocess.run(
            [str(WRAPPER), *args],
            env={**os.environ, "FASTFETCH_LOGO_ALIAS_DIR": str(self.aliases),
                 "SUNSHINE_FASTFETCH_REAL": str(self.real)},
            check=True, capture_output=True, text=True,
        )

    def forwarded(self, *args):
        return json.loads(self.run_wrapper(*args).stdout)

    def test_png_is_preferred_and_alias_match_ignores_case(self):
        (self.aliases / "sol.png").write_bytes(b"png")
        (self.aliases / "sol.txt").write_text("ASCII\n")
        actual = self.forwarded("--logo", "SoL", "--structure", "Title")
        self.assertEqual(actual, ["--logo", str(self.aliases / "sol.png"), "--structure", "Title",
                                  "--logo-type", "auto"])

    def test_ascii_only_alias_and_equals_syntax(self):
        (self.aliases / "sunshineos.txt").write_text("ASCII\n")
        self.assertEqual(self.forwarded("--logo=SunshineOS"),
                         [f"--logo={self.aliases / 'sunshineos.txt'}", "--logo-type", "auto"])

    def test_cli_type_auto_maps_alias_but_explicit_other_types_pass_through(self):
        (self.aliases / "sol.png").touch()
        self.assertEqual(self.forwarded("--logo-type", "auto", "--logo", "Sol"),
                         ["--logo-type", "auto", "--logo", str(self.aliases / "sol.png")])
        self.assertEqual(self.forwarded("--logo-type", "builtin", "--logo", "Sol"),
                         ["--logo-type", "builtin", "--logo", "Sol"])

    def test_missing_unsafe_and_unrelated_names_are_unchanged(self):
        (self.root / "outside.txt").write_text("must stay unreachable")
        for name in ("MissingSun", "../outside", "/etc/passwd", "Linux"):
            with self.subTest(name=name):
                self.assertEqual(self.forwarded("--logo", name), ["--logo", name])

    def test_non_logo_invocations_and_argument_boundaries_are_unchanged(self):
        self.assertEqual(self.forwarded("--version"), ["--version"])
        self.assertEqual(self.forwarded("--logo", "Sol", "--title", "two words"),
                         ["--logo", "Sol", "--title", "two words"])
        (self.aliases / "sol.png").touch()
        self.assertEqual(self.forwarded("--logo", "Sol", "--title", "two words"),
                         ["--logo", str(self.aliases / "sol.png"), "--title", "two words",
                          "--logo-type", "auto"])

    def test_last_logo_option_controls_alias_mode(self):
        (self.aliases / "sol.txt").write_text("ASCII\n")
        self.assertEqual(self.forwarded("--logo", "Sol", "--logo", "Linux"),
                         ["--logo", str(self.aliases / "sol.txt"), "--logo", "Linux"])
        self.assertEqual(self.forwarded("--logo", "Sol", "--logo", "Linux", "--logo", "Sol"),
                         ["--logo", str(self.aliases / "sol.txt"), "--logo", "Linux",
                          "--logo", str(self.aliases / "sol.txt"), "--logo-type", "auto"])

    def test_option_terminator_prevents_alias_rewriting(self):
        (self.aliases / "sol.txt").write_text("ASCII\n")
        self.assertEqual(self.forwarded("--", "--logo", "Sol"), ["--", "--logo", "Sol"])

    def test_list_logos_keeps_upstream_and_adds_installed_sun_aliases_once(self):
        (self.aliases / "sol.png").touch()
        (self.aliases / "sol.txt").write_text("ASCII\n")
        (self.aliases / "sunshineos.txt").write_text("ASCII\n")
        output = self.run_wrapper("--list-logos").stdout
        self.assertTrue(output.startswith('Builtin logos:\n1) "Linux"\n'))
        self.assertIn('1) "Linux"', output)
        self.assertIn("SunshineOS logos (use with --logo NAME):", output)
        self.assertIn("  Sol\n", output)
        self.assertIn("  SunshineOS\n", output)
        self.assertEqual(output.count("  Sol\n"), 1)

    def test_list_logos_lookalikes_are_forwarded_unchanged(self):
        output = self.run_wrapper("--list-logos=false").stdout
        self.assertEqual(json.loads(output), ["--list-logos=false"])

    def test_completion_list_is_plain_one_name_per_line(self):
        (self.aliases / "sol.png").touch()
        (self.aliases / "sunshineos.txt").touch()
        output = self.run_wrapper("--list-logos", "autocompletion").stdout.splitlines()
        self.assertIn("Sol", output)
        self.assertIn("SunshineOS", output)
        self.assertNotIn("SunshineOS logos (use with --logo NAME):", output)
        self.assertTrue(all(not line.startswith("  ") for line in output))

    def test_list_logos_without_aliases_preserves_upstream_output(self):
        output = self.run_wrapper("--list-logos").stdout
        self.assertIn('1) "Linux"', output)
        self.assertNotIn("SunshineOS logos", output)

    def test_local_directory_logos_win_and_are_listed(self):
        local = self.root / "local"
        local.mkdir()
        (self.aliases / "sol.png").write_bytes(b"png")
        (local / "sol.png").write_bytes(b"mine")
        (local / "aurora.txt").write_text("X\n")
        env = {**os.environ, "FASTFETCH_LOGO_ALIAS_DIR": str(self.aliases), "SUNSHINE_FASTFETCH_REAL": str(self.real),
               "SUNSHINE_FASTFETCH_LOCAL_DIR": str(local)}
        out = lambda *a: subprocess.run([str(WRAPPER), *a], env=env, check=True, capture_output=True, text=True).stdout
        self.assertEqual(json.loads(out("--logo", "Sol"))[:2], ["--logo", str(local / "sol.png")])
        self.assertEqual(json.loads(out("--logo=Aurora"))[0], f"--logo={local / 'aurora.txt'}")
        self.assertIn("Aurora", out("--list-logos", "autocompletion").split())


if __name__ == "__main__":
    unittest.main()
