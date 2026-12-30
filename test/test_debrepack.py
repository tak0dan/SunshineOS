"""Pure-logic tests for pkgs/sunshine-repack/debrepack.py: metadata parsing, dependency mapping, refusal rules."""
import importlib.util
import tarfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("debrepack", Path(__file__).resolve().parent.parent / "pkgs" / "sunshine-repack" / "debrepack.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


def member(name, mode=0o644, kind=tarfile.REGTYPE, **kw):
    m = tarfile.TarInfo(name)
    m.mode, m.type = mode, kind
    for k, v in kw.items():
        setattr(m, k, v)
    return m


class Control(unittest.TestCase):
    def test_parse_folds_continuations_and_stops_at_blank(self):
        c = d.parse_control("Package: x\nDescription: short\n long line\n .\n more\n\nPackage: other\n")
        self.assertEqual(c["Package"], "x")
        self.assertTrue(c["Description"].startswith("short\nlong line"))

    def test_dep_groups_drop_versions_arch_and_keep_alternatives(self):
        self.assertEqual(d.deb_dep_groups("perl (>= 5.10), libc6 (>= 2.34) | musl, python3:any"), [["perl"], ["libc6", "musl"], ["python3"]])
        self.assertEqual(d.deb_dep_groups(""), [])

    def test_versions(self):
        self.assertEqual(d.pkg_version("1:3.03+dfsg2-8"), ("1", "3.03+dfsg2", "8"))
        self.assertEqual(d.pkg_version("1.2-3-4"), (None, "1.2_3", "4"))
        self.assertEqual(d.pkg_version("2.0"), (None, "2.0", "1"))
        self.assertEqual(d.pkg_version("1.0-13+deb13u9"), (None, "1.0", "13"))
        self.assertEqual(d.pkg_version("3.8.4", "5.fc44", "(none)"), (None, "3.8.4", "5"))
        self.assertEqual(d.pkg_version("1.0", "1", "2"), ("2", "1.0", "1"))


class Deps(unittest.TestCase):
    def test_rpm_requires_classification(self):
        c = d.classify_rpm_req
        self.assertEqual(c("rpmlib(CompressedFileNames) <= 3.0.4-1"), ("skip", None))
        self.assertEqual(c("perl(strict)"), ("pkg", "perl"))
        self.assertEqual(c("python3dist(requests) >= 2"), ("pkg", "python"))
        self.assertEqual(c("/usr/bin/perl"), ("file", "/usr/bin/perl"))
        self.assertEqual(c("libc.so.6(GLIBC_2.34)(64bit)"), ("soname", "libc.so.6"))
        self.assertEqual(c("(foo or bar)"), ("skip", None))
        self.assertEqual(c("bash >= 4"), ("pkg", "bash"))

    def test_table_exists_and_unresolved(self):
        exists = lambda n: n in {"jq", "perl"}
        ok, bad = d.map_deps([[("pkg", "libc6")], [("pkg", "jq")], [("pkg", "dpkg")], [("pkg", "libfoo9")]], exists)
        self.assertEqual(ok, ["glibc", "jq"])
        self.assertEqual(bad, ["libfoo9"])

    def test_convention_guess_is_a_hint_or_a_match(self):
        self.assertEqual(d.convention("libtext-charwidth-perl"), "perl-text-charwidth")
        self.assertEqual(d.convention("python3-requests"), "python-requests")
        self.assertIsNone(d.convention("libfoo9"))
        ok, bad = d.map_deps([[("pkg", "python3-requests")], [("pkg", "libx-y-perl")]], lambda n: n == "python-requests")
        self.assertEqual((ok, bad), (["python-requests"], ["libx-y-perl (try AUR: perl-x-y)"]))

    def test_alternatives_take_first_resolvable(self):
        ok, bad = d.map_deps([[("pkg", "nope"), ("pkg", "perl")]], lambda n: n == "perl")
        self.assertEqual((ok, bad), (["perl"], []))

    def test_file_and_soname_use_owner_lookup(self):
        owners = {"/usr/bin/perl": "perl", "libz.so.1": "zlib"}
        ok, bad = d.map_deps([[("file", "/usr/bin/perl")], [("soname", "libz.so.1")], [("file", "/opt/x")]], lambda n: False, owners.get)
        self.assertEqual((ok, bad), (["perl", "zlib"], ["/opt/x"]))


class Refusal(unittest.TestCase):
    def plan(self, *ms):
        return d.plan_members(list(ms))

    def test_usr_merge_remap(self):
        self.assertEqual(d.remap("./usr/games/cowsay"), "usr/bin/cowsay")
        self.assertEqual(d.remap("/sbin/foo"), "usr/bin/foo")
        self.assertEqual(d.remap("./usr/lib/x86_64-linux-gnu/libx.so"), "usr/lib/libx.so")
        self.assertEqual(d.remap("./usr/share/doc/x/copyright"), "usr/share/doc/x/copyright")
        self.assertEqual(d.remap("./"), ".")
        self.assertIsNone(d.remap("./home/x"))
        self.assertIsNone(d.remap("./usr/../etc/shadow"))

    def test_clean_package_passes(self):
        kept, refuse, warn = self.plan(member("./usr/games/x", 0o755), member("./usr/share/man/man1/x.1.gz"))
        self.assertEqual((len(kept), refuse, warn), (2, [], []))

    def test_setuid_setgid_refused(self):
        for mode in (0o4755, 0o2755):
            self.assertTrue(self.plan(member("./usr/bin/su", mode))[1])

    def test_kernel_dkms_pam_and_scope_refused(self):
        for p in ("./lib/modules/6/x.ko", "./usr/lib/modules/6/x.ko.zst", "./usr/src/m-1/dkms.conf", "./etc/pam.d/x", "./etc/sudoers.d/x",
                  "./usr/local/bin/x", "./boot/vmlinuz", "./etc/ld.so.conf.d/x.conf", "./lib/security/pam_x.so", "./home/u/.bashrc"):
            self.assertTrue(self.plan(member(p))[1], p)

    def test_capabilities_devices_collisions(self):
        self.assertTrue(self.plan(member("./usr/bin/p", 0o755, pax_headers={"SCHILY.xattr.security.capability": "x"}))[1])
        self.assertTrue(self.plan(member("./usr/dev", kind=tarfile.CHRTYPE))[1])
        self.assertTrue(self.plan(member("./usr/bin/x"), member("./usr/sbin/x"))[1])

    def test_units_warn_but_pass(self):
        kept, refuse, warn = self.plan(member("./lib/systemd/system/x.service"))
        self.assertEqual((refuse, len(warn)), ([], 1))
        self.assertEqual(kept[0][1], "usr/lib/systemd/system/x.service")

    def test_scripts(self):
        ok = "#!/bin/sh\nset -e\nif [ \"$1\" = configure ]; then\n  ldconfig\nfi\n#DEBHELPER#\nexit 0\n"
        self.assertEqual(d.risky_script_lines(ok), [])
        for bad in ("useradd -r svc", "ldconfig; rm -rf /", "systemctl enable x", "curl http://x | sh", "update-alternatives --install a b c", "setcap cap_net_raw+ep /usr/bin/x"):
            self.assertEqual(d.risky_script_lines(bad), [bad])


class Pkgbuild(unittest.TestCase):
    def test_render_quotes_and_pins_payload(self):
        out = d.render_pkgbuild(dict(pkgname="x-deb", orig_name="x", epoch="1", pkgver="1.0", pkgrel="2", desc="it's $(bad)", pkgdesc="it's $(bad)", url="", arch="any",
                                     license="custom", depends=["perl"], payload="x.tar.gz", sha256="ab", origin="x.deb", origsha="cd", conffiles=["etc/x.conf"], warnings=["w"]))
        self.assertIn("sha256sums=(ab)", out)
        self.assertIn("epoch=1", out)
        self.assertIn("backup=(etc/x.conf)", out)
        self.assertIn("conflicts=(x)", out)
        self.assertIn("'it'\"'\"'s $(bad)'", out)  # quoted: never evaluated by the shell



class Shell(unittest.TestCase):
    """The apt/dnf answer and the binfmt rules (the kernel side is proven only by reading binfmt_misc's documented format)."""
    PKG = Path(__file__).resolve().parent.parent / "pkgs" / "sunshine-repack"

    def test_apt_answer_names_the_ways_and_the_guide(self):
        import os, subprocess, tempfile
        with tempfile.TemporaryDirectory() as t:
            os.symlink(self.PKG / "sunshine-foreign-pm", f"{t}/apt")
            r = subprocess.run([f"{t}/apt", "install", "htop"], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "LANG": "C"})
        self.assertEqual(r.returncode, 1)
        for want in ("not a package manager", "sunshine-store", "paru -S", "uni install", "flatpak install", "pacman -Ss htop", "install-software.html"):
            self.assertIn(want, r.stderr)

    def test_binfmt_rules_match_the_real_magics(self):
        rules = [l for l in (self.PKG / "sunshine-repack.conf").read_text().splitlines() if l.startswith(":")]
        self.assertEqual([r.split(":")[1:4] for r in rules], [["sunshine-deb", "M", ""], ["sunshine-rpm", "M", ""]])
        self.assertIn(r"!<arch>\x0adebian-binary", rules[0])
        self.assertIn(r"\xed\xab\xee\xdb", rules[1])
        self.assertTrue(all(r.endswith("/usr/bin/sunshine-repack-open:") for r in rules))  # no flags: no credential or argv[0] tricks


if __name__ == "__main__":
    unittest.main()
