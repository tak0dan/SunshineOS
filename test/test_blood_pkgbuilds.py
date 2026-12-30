"""The <tool>-blood packages: structure of the PKGBUILDs and the shared sources. Needs no toolchain."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ("sunshine-clock", "sunshine-conflicts", "sunshine-update-space", "sunshine-prompt", "sunshine-gpu-order")
WITH_COMMON = tuple(t for t in TOOLS if t not in ("sunshine-prompt", "sunshine-gpu-order"))   # these need no word lists
PREVIEW = ("sunshine-gpu-order",)
ORIGINAL = {"sunshine-gpu-order": "hyprland/root/usr/local/bin"}   # where the shell original lives when not in the system overlay
PINNED_SHA = "48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6"   # blood-0.0.26-linux-x86_64.tar.gz from SHA256SUMS.txt


class Blood(unittest.TestCase):
    def pkgbuild(self, tool):
        return (ROOT / "pkgs" / f"{tool}-blood" / "PKGBUILD").read_text()

    def test_each_tool_has_its_own_package_beside_the_original(self):
        for t in TOOLS:
            text = self.pkgbuild(t)
            self.assertIn(f"pkgname={t}-blood\n", text)
            self.assertIn(f'install -Dm755 "$srcdir/{t}-blood" "$pkgdir/usr/bin/{t}-blood"', text)
            self.assertTrue((ROOT / ORIGINAL.get(t, "overlay/system/usr/local/bin") / t).exists(), t)
            self.assertNotRegex(text, r"(?m)^(conflicts|replaces|provides)=", f"{t}-blood must not touch the original")

    def test_ports_are_reached_through_the_shim_and_never_replace_the_original(self):
        for t in TOOLS:
            text = self.pkgbuild(t)
            self.assertIn(f'"$pkgdir/usr/lib/sunshine/blood/{t}"', text)
            self.assertNotIn("ln -s ../shim", text, f"{t}-blood must not own the shim symlink (it would conflict with the Rust port)")
            if t not in PREVIEW:   # preview ports are not wired into tools.list until a release round (docs/FERRUGINEA.md)
                self.assertIn(t, (ROOT / "pkgs/sunshine-rust-switch/tools.list").read_text().split())
            self.assertRegex(text, r"(?m)^depends=\(.*'sunshine-rust-switch'")
            self.assertNotIn("/usr/local/bin", text)

    def test_blood_lang_is_pinned_and_not_a_dependency_of_a_tool(self):
        text = (ROOT / "pkgs/sunshine-blood-lang/PKGBUILD").read_text()
        self.assertIn(PINNED_SHA, text)
        self.assertRegex(text, r"(?m)^_blood=0\.0\.26$")
        self.assertIn("license=('MIT')", text)
        self.assertIn("[alpha]", text)
        for t in TOOLS:
            self.assertNotIn("sunshine-blood-lang", self.pkgbuild(t))

    def test_compiler_is_pinned_by_version_and_sha256(self):
        for t in TOOLS:
            text = self.pkgbuild(t)
            self.assertRegex(text, r"(?m)^_blood=\d+\.\d+\.\d+$")
            self.assertIn(PINNED_SHA, text)
            self.assertIn("BLOOD_TOOLCHAIN=local", text)
            self.assertIn("BLOOD_CPU=generic", text)   # the default x86-64-v3 needs AVX2

    def test_licences_and_notices(self):
        for t in TOOLS:
            text = self.pkgbuild(t)
            self.assertIn("license=('GPL-3.0-or-later' 'MIT')", text)
            for n in ("BLOOD-LICENSE-MIT", "THIRD-PARTY-NOTICES.md", "UNICODE-LICENSE.txt"):
                self.assertIn(n, text)
            for f in ("main.blood", "common.blood")[: 2 if t in WITH_COMMON else 1]:
                self.assertTrue((ROOT / "pkgs" / f"{t}-blood" / f).read_text().startswith("// SPDX-License-Identifier: GPL-3.0-or-later"), f"{t} {f}")

    def test_opt_in_not_in_base_or_iso(self):
        base = (ROOT / "pkgs/sunshine-base/PKGBUILD").read_text()
        for t in TOOLS:
            self.assertNotIn(f"{t}-blood", base)
            for lst in list((ROOT / "profile").glob("packages*")) + [ROOT / "components.toml"]:
                self.assertNotIn(f"{t}-blood", lst.read_text(), lst.name)

    def test_shared_common_source_is_identical(self):
        texts = {t: re.sub(r"(?m)^namespace .*$", "", (ROOT / "pkgs" / f"{t}-blood" / "common.blood").read_text()) for t in WITH_COMMON}
        self.assertEqual(len(set(texts.values())), 1)

    def test_no_secrets_or_networking_at_install(self):
        for t in TOOLS:
            self.assertNotRegex(self.pkgbuild(t), r"(?m)^post_install|^install=")


if __name__ == "__main__":
    unittest.main()
