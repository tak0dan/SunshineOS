#!/usr/bin/env python3
"""sunshine-repos: the five default repositories are locked on, optional ones go in the right place with a checked key, and a failed sync rolls back.

Everything runs against fake pacman, pacman-key and gpg programs, a temporary pacman.conf and a folder that stands in for the network."""
import importlib.machinery, importlib.util, io, os, pathlib, re, stat, subprocess, sys, tarfile, tempfile, unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
TOOL = SRC / "overlay/system/usr/local/bin/sunshine-repos"
DATA = SRC / "overlay/system/usr/share/sunshine/repos.toml"
CONF = """[options]
Architecture = auto

[core]
Include = /etc/pacman.d/mirrorlist

[extra]
Include = /etc/pacman.d/mirrorlist

[multilib]
Include = /etc/pacman.d/mirrorlist

[chaotic-aur]
Include = /etc/pacman.d/chaotic-mirrorlist

# The Sunshine repository is last: the same package name in any other repository wins
[sunshine]
SigLevel = PackageRequired DatabaseOptional
Server = https://example.invalid/repo
"""
FAKES = {
    "pacman": '#!/bin/sh\necho "pacman $*" >> "$FAKE_LOG"\ncase "$*" in *-Sy*) [ -e "$FAKE_DIR/sync-fails" ] && { echo "error: failed to synchronize" >&2; exit 1; };; esac\nexit 0\n',
    "pacman-key": '#!/bin/sh\necho "pacman-key $*" >> "$FAKE_LOG"\ncase "$1" in\n  --finger) cat "$FAKE_DIR/finger" 2>/dev/null;;\n  --list-keys) [ -e "$FAKE_DIR/no-key" ] && exit 1;;\nesac\nexit 0\n',
    "gpg": '#!/bin/sh\nfor f in $(cat "$FAKE_DIR/fprs" 2>/dev/null); do echo "fpr:::::::::$f:"; done\nexit 0\n',
}


def url_name(url):
    return re.sub(r"[^A-Za-z0-9.]+", "_", url)


def tar_bytes(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, data in files.items():
            info = tarfile.TarInfo(name); info.size = len(data); t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.t))
        for d in ("bin", "fake", "net", "etc"):
            (self.t / d).mkdir()
        for n, body in FAKES.items():
            p = self.t / "bin" / n; p.write_text(body); p.chmod(p.stat().st_mode | stat.S_IXUSR)
        (self.t / "pacman.conf").write_text(CONF)
        self.env = dict(os.environ, PATH=f"{self.t}/bin:{os.environ['PATH']}", FAKE_LOG=str(self.t / "log"), FAKE_DIR=str(self.t / "fake"),
                        SUNSHINE_REPOS_ROOT=str(self.t), SUNSHINE_PACMAN_CONF=str(self.t / "pacman.conf"), SUNSHINE_REPOS_DATA=str(DATA),
                        SUNSHINE_REPOS_STATE=str(self.t / "etc/repos.conf"), SUNSHINE_REPOS_FETCH_DIR=str(self.t / "net"))
        (self.t / "log").write_text("")

    def run_tool(self, *args, **env):
        return subprocess.run([sys.executable, "-I", str(TOOL), *args], env=dict(self.env, **env), capture_output=True, text=True, timeout=60)

    def conf(self):
        return (self.t / "pacman.conf").read_text()

    def order(self):
        return re.findall(r"^\[([^\]]+)\]", self.conf(), re.M)

    def log(self):
        return (self.t / "log").read_text()

    def net(self, name, data):
        (self.t / "net" / name).write_bytes(data if isinstance(data, bytes) else data.encode())

    def fake(self, name, text):
        (self.t / "fake" / name).write_text(text)


class Defaults(Base):
    def test_the_five_defaults_cannot_be_switched_off(self):
        for name in ("core", "extra", "multilib", "chaotic-aur", "sunshine"):
            r = self.run_tool("disable", name)
            self.assertEqual(r.returncode, 1, name)
            self.assertIn("always enabled", r.stderr)
        self.assertEqual(self.conf(), CONF)

    def test_enabling_a_default_changes_nothing(self):
        r = self.run_tool("enable", "multilib")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.conf(), CONF)

    def test_list_shows_the_defaults_and_the_four_choices(self):
        out = self.run_tool("list").stdout
        for name in ("core", "extra", "multilib", "chaotic-aur", "sunshine", "cachyos", "athena", "garuda", "steamos"):
            self.assertIn(name, out)

    def test_an_unknown_name_is_refused(self):
        self.assertEqual(self.run_tool("enable", "nonsense").returncode, 1)


class FamilyMembers(Base):
    """[sunshine-ferum] (Rust tools) and [sunshine-sangvine] (Blood tools): opt-in everywhere, placed by the Sun's order (docs/REPOSITORIES.md)."""
    URL = "https://example.invalid/dl/repo-2026d"

    def setUp(self):
        super().setUp()
        (self.t / "channels.conf").write_text(f"SUNSHINE_REPO_URL={self.URL}\n")
        self.fl = self.t / "flavors"; self.fl.mkdir()
        import json as _j
        for name, d in {"sol": {"id": "sol"},
                        "ferruginea": {"id": "ferruginea", "repos": ["ferum"], "repo_order": ["sunshine-ferum", "sunshine-sangvine", "sunshine"]},
                        "sangvinius": {"id": "sangvinius", "parent": "ferruginea", "repos": ["sangvine"], "repo_order": ["sunshine-sangvine", "sunshine-ferum", "sunshine"]}}.items():
            (self.fl / f"{name}.json").write_text(_j.dumps(d))
        self.env.update(SUNSHINE_CHANNELS=str(self.t / "channels.conf"), SUNSHINE_FLAVORS_DIR=str(self.fl), SUNSHINE_FLAVORS_D=str(self.t / "none"))

    def sun(self, name):
        (self.t / "flavor").write_text(name + "\n"); self.env["SUNSHINE_FLAVOR_FILE"] = str(self.t / "flavor")

    def test_off_by_default_on_every_sun(self):
        for sun in ("sol", "ferruginea", "sangvinius"):
            self.sun(sun)
            for fam in ("ferum", "sangvine"):
                self.assertIn("is off", self.run_tool(fam, "status").stdout)
        self.assertEqual(self.conf(), CONF)

    def test_other_suns_put_them_after_sunshine_ferum_before_sangvine(self):
        self.sun("sol")
        self.assertEqual(self.run_tool("sangvine", "enable").returncode, 0)
        self.assertEqual(self.run_tool("ferum", "enable").returncode, 0)
        self.assertEqual(self.order(), ["options", "core", "extra", "multilib", "chaotic-aur", "sunshine", "sunshine-ferum", "sunshine-sangvine"])
        block = self.conf().split("[sunshine-ferum]")[1]
        self.assertIn("Server = https://example.invalid/dl/repo-ferum-2026d", block)
        self.assertIn("SigLevel = PackageRequired DatabaseOptional", block)
        self.assertEqual(self.run_tool("ferum", "enable").returncode, 0)
        self.assertEqual(self.conf().count("[sunshine-ferum]"), 1)
        self.assertEqual(self.run_tool("ferum", "disable").returncode, 0)
        self.assertEqual(self.run_tool("sangvine", "disable").returncode, 0)
        self.assertEqual(self.order(), ["options", "core", "extra", "multilib", "chaotic-aur", "sunshine"])     # (the order fixer rewords the old "is last" comment)

    def test_github_release_address_uses_the_member_repository(self):
        """Published layout: [sunshine] is a release of tak0dan/sunshineos-repo, ferum and sangvine are releases of their own repositories."""
        (self.t / "channels.conf").write_text("SUNSHINE_REPO_URL=https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d\n")
        self.sun("sol")
        self.run_tool("ferum", "enable"); self.run_tool("sangvine", "enable")
        conf = self.conf()
        self.assertIn("Server = https://github.com/tak0dan/sunshine-ferum/releases/download/repo-ferum-2026d", conf)
        self.assertIn("Server = https://github.com/tak0dan/sunshine-sangvine/releases/download/repo-sangvine-2026d", conf)

    def test_ferruginea_and_sangvinius_put_their_own_first(self):
        self.sun("ferruginea")
        self.run_tool("sangvine", "enable"); self.run_tool("ferum", "enable")
        self.assertEqual(self.order()[5:], ["sunshine-ferum", "sunshine-sangvine", "sunshine"])
        self.run_tool("ferum", "disable"); self.run_tool("sangvine", "disable")
        self.sun("sangvinius")
        self.run_tool("ferum", "enable"); self.run_tool("sangvine", "enable")
        self.assertEqual(self.order()[5:], ["sunshine-sangvine", "sunshine-ferum", "sunshine"])

    def test_sun_apply_switches_on_what_the_sun_and_its_parent_name_and_is_idempotent(self):
        self.sun("sangvinius")
        r = self.run_tool("sun", "apply", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("wants : sangvine ferum", r.stdout); self.assertEqual(self.conf(), CONF)
        self.assertEqual(self.run_tool("sun", "apply").returncode, 0)
        self.assertEqual(self.order()[5:], ["sunshine-sangvine", "sunshine-ferum", "sunshine"])
        self.assertFalse((self.t / "etc/repos.conf").exists(), "the Sun's own repositories are not remembered as the user's optional= choice")
        once = self.conf(); self.assertEqual(self.run_tool("sun", "apply").returncode, 0); self.assertEqual(self.conf(), once)
        self.assertEqual(self.run_tool("sun", "apply", "sol").returncode, 0)             # applying another Sun's wishes never switches anything off
        self.assertIn("[sunshine-ferum]", self.conf())
        self.assertEqual(self.run_tool("sun", "status", "nope").returncode, 1)

    def test_a_section_the_installer_wrote_counts_as_on(self):
        self.sun("ferruginea")
        (self.t / "pacman.conf").write_text(CONF + "\n[sunshine-ferum]\nServer = https://example.invalid/x\n")
        self.assertIn("is on", self.run_tool("ferum", "status").stdout)
        self.assertIn("already enabled", self.run_tool("ferum", "enable").stdout)

    def test_refused_without_the_pinned_key_and_usage(self):
        self.sun("sol"); self.fake("no-key", "")
        self.assertEqual(self.run_tool("ferum", "enable").returncode, 1)
        self.assertNotIn("sunshine-ferum", self.conf())
        self.assertEqual(self.run_tool("ferum", "bogus").returncode, 2)


class Testing(Base):
    """[sunshine-testing]: the opt-in alpha repository of the family (docs/REPOSITORIES.md)."""
    URL = "https://example.invalid/dl/repo-2026d"

    def setUp(self):
        super().setUp()
        (self.t / "channels.conf").write_text(f"SUNSHINE_REPO_URL={self.URL}\n")
        self.env["SUNSHINE_CHANNELS"] = str(self.t / "channels.conf")

    def test_off_by_default_and_status_says_so(self):
        r = self.run_tool("testing", "status")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("is off", r.stdout)
        self.assertNotIn("sunshine-testing", self.conf())

    def test_enable_derives_the_address_signs_like_sunshine_and_disable_restores_the_file(self):
        r = self.run_tool("testing", "enable")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order(), ["options", "core", "extra", "multilib", "chaotic-aur", "sunshine", "sunshine-testing"])
        block = self.conf().split("[sunshine-testing]")[1]
        self.assertIn("Server = https://example.invalid/dl/repo-testing-2026d", block)
        self.assertIn("SigLevel = PackageRequired DatabaseOptional", block)
        self.assertIn("is on", self.run_tool("testing", "status").stdout)
        self.assertEqual(self.run_tool("testing", "enable").returncode, 0)
        self.assertEqual(self.conf().count("[sunshine-testing]"), 1)
        self.assertEqual(self.run_tool("testing", "disable").returncode, 0)
        self.assertEqual(self.conf(), CONF)

    def test_dry_run_changes_nothing_and_needs_no_root(self):
        r = self.run_tool("testing", "enable", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[sunshine-testing]", r.stdout)
        self.assertEqual(self.conf(), CONF)
        self.assertFalse((self.t / "etc/repos.conf").exists())
        self.assertNotIn("pacman -Sy", self.log())
        self.run_tool("testing", "enable")
        before = self.conf()
        self.assertIn("nothing was changed", self.run_tool("testing", "disable", "--dry-run").stdout)
        self.assertEqual(self.conf(), before)

    def test_an_explicit_testing_address_in_channels_wins(self):
        (self.t / "channels.conf").write_text(f"SUNSHINE_REPO_URL={self.URL}\nSUNSHINE_TESTING_URL=https://example.invalid/t/x\n")
        self.run_tool("testing", "enable")
        self.assertIn("Server = https://example.invalid/t/x", self.conf())

    def test_refused_without_sunshine_or_its_key_or_an_address(self):
        self.fake("no-key", "")
        r = self.run_tool("testing", "enable")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("[sunshine-testing]", self.conf())
        (self.t / "fake/no-key").unlink()
        (self.t / "channels.conf").write_text("SUNSHINE_REPO_URL=not-a-release-address\n")
        self.assertEqual(self.run_tool("testing", "enable").returncode, 1)
        (self.t / "pacman.conf").write_text(CONF.split("# The Sunshine")[0])
        self.assertIn("[sunshine] is not in pacman.conf", self.run_tool("testing", "enable").stderr)

    def test_a_failed_sync_puts_pacman_conf_back_and_other_words_are_usage(self):
        self.fake("sync-fails", "")
        self.assertEqual(self.run_tool("testing", "enable").returncode, 1)
        self.assertEqual(self.conf(), CONF)
        self.assertEqual(self.run_tool("testing", "bogus").returncode, 2)


class Garuda(Base):
    def test_goes_after_sunshine_and_off_restores_the_file(self):
        r = self.run_tool("enable", "garuda")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order(), ["options", "core", "extra", "multilib", "chaotic-aur", "sunshine", "garuda"])
        self.assertIn("Include = /etc/pacman.d/chaotic-mirrorlist", self.conf().split("[garuda]")[1])
        self.assertIn("optional=garuda", (self.t / "etc/repos.conf").read_text())
        self.assertEqual(self.run_tool("enable", "garuda").returncode, 0)          # twice: no second block
        self.assertEqual(self.conf().count("[garuda]"), 1)
        self.assertEqual(self.run_tool("disable", "garuda").returncode, 0)
        self.assertEqual(self.conf(), CONF)
        self.assertNotIn("garuda", (self.t / "etc/repos.conf").read_text())

    def test_needs_chaotic_and_its_key(self):
        (self.t / "pacman.conf").write_text(CONF.replace("[chaotic-aur]\nInclude = /etc/pacman.d/chaotic-mirrorlist\n\n", ""))
        r = self.run_tool("enable", "garuda")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Chaotic-AUR", r.stderr)
        self.assertNotIn("[garuda]", self.conf())
        (self.t / "pacman.conf").write_text(CONF)
        self.fake("no-key", "")
        self.assertEqual(self.run_tool("enable", "garuda").returncode, 1)
        self.assertNotIn("[garuda]", self.conf())

    def test_a_failed_sync_puts_pacman_conf_back(self):
        self.fake("sync-fails", "")
        r = self.run_tool("enable", "garuda")
        self.assertEqual(r.returncode, 1)
        self.assertIn("put back", r.stderr)
        self.assertEqual(self.conf(), CONF)
        self.assertFalse((self.t / "etc/repos.conf").exists())


class Athena(Base):
    FP = "5A34EB551197A065F8A401AFA3F78B994C2171D5"

    def serve(self):
        desc = lambda n, f: f"%NAME%\n{n}\n\n%FILENAME%\n{f}\n"
        self.net("athena.db", tar_bytes({"athena-keyring-1.0.1-1/desc": desc("athena-keyring", "athena-keyring-1.0.1-1-any.pkg.tar.zst").encode(),
                                         "athena-mirrorlist-1.0.3-1/desc": desc("athena-mirrorlist", "athena-mirrorlist-1.0.3-1-any.pkg.tar.zst").encode()}))
        self.net("athena-keyring-1.0.1-1-any.pkg.tar.zst", tar_bytes({"usr/share/pacman/keyrings/athena.gpg": b"KEYDATA"}))
        self.net("athena-mirrorlist-1.0.3-1-any.pkg.tar.zst", tar_bytes({"etc/pacman.d/athena-mirrorlist": b"Server = x"}))

    def test_pinned_key_adds_the_repository_after_sunshine(self):
        self.serve(); self.fake("fprs", self.FP)
        r = self.run_tool("enable", "athena")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order()[-2:], ["sunshine", "athena"])
        self.assertIn("pacman-key --add", self.log())
        self.assertIn(f"pacman-key --lsign-key {self.FP}", self.log())
        self.assertRegex(self.log(), r"pacman -U --noconfirm \S*athena-keyring\S* \S*athena-mirrorlist\S*")

    def test_any_other_key_is_refused_before_anything_changes(self):
        self.serve(); self.fake("fprs", "0" * 40)
        r = self.run_tool("enable", "athena")
        self.assertEqual(r.returncode, 1)
        self.assertIn("pinned fingerprint", r.stderr)
        self.assertEqual(self.conf(), CONF)
        self.assertNotIn("pacman-key --add", self.log())
        self.assertNotIn("pacman -U", self.log())


class CachyOS(Base):
    FP = "882DCFE48E2051D48E2562ABF3B607488DB35A47"
    BASE = "https://mirror.cachyos.org/repo/x86_64/cachyos/"

    def serve(self):
        files = ["cachyos-keyring-20240331-1-any.pkg.tar.zst", "cachyos-keyring-20230101-1-any.pkg.tar.zst", "cachyos-mirrorlist-27-1-any.pkg.tar.zst",
                 "cachyos-v3-mirrorlist-27-1-any.pkg.tar.zst", "cachyos-v4-mirrorlist-27-1-any.pkg.tar.zst"]
        self.net(url_name(self.BASE), "".join(f'<a href="{f}">{f}</a>\n' for f in files))
        for f in files:
            self.net(f, b"pkg")

    def test_v3_goes_above_core_and_only_the_optimized_repositories(self):
        self.serve(); self.fake("finger", f"      Key fingerprint = {self.FP[:4]} {self.FP[4:8]}\n      {self.FP}\n")
        r = self.run_tool("enable", "cachyos", SUNSHINE_REPOS_CPU_LEVEL="v3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order(), ["options", "cachyos-v3", "cachyos-core-v3", "cachyos-extra-v3", "core", "extra", "multilib", "chaotic-aur", "sunshine"])
        self.assertNotIn("[cachyos]", self.conf())
        self.assertIn("cachyos-v3-mirrorlist", self.conf())
        self.assertIn("cachyos-keyring-20240331-1-any.pkg.tar.zst", self.log())          # the newest keyring, not the old one
        self.assertNotIn("cachyos-keyring-20230101", self.log())

    def test_znver4_uses_its_own_repositories_with_the_v4_mirror_list(self):
        self.serve(); self.fake("finger", self.FP)
        self.assertEqual(self.run_tool("enable", "cachyos", "--level", "znver4").returncode, 0)
        self.assertIn("[cachyos-znver4]", self.conf())
        self.assertIn("cachyos-v4-mirrorlist", self.conf().split("[cachyos-znver4]")[1].split("[")[0])

    def test_a_wrong_key_is_refused_and_removed_again(self):
        self.serve(); self.fake("finger", "F" * 40)
        r = self.run_tool("enable", "cachyos", "--level", "v3")
        self.assertEqual(r.returncode, 1)
        self.assertIn("pinned fingerprint", r.stderr)
        self.assertEqual(self.conf(), CONF)
        self.assertIn("pacman-key --delete", self.log())
        self.assertNotIn("--lsign-key", self.log())

    def test_a_cpu_below_v3_gets_nothing(self):
        r = self.run_tool("enable", "cachyos", "--level", "v2")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.conf(), CONF)


class SteamOS(Base):
    ROOT = "https://steamdeck-packages.steamos.cloud/archlinux-mirror/"
    TRUSTED = ["21CCB1E37CDEDA6E7F8527BEDE5ADAE0004B20B8", "21F94268CDDE1750B5A57834E016D87C776DA51F", "56847CCFB6F58BEB955450AC974E9966847B6169",
               "8703B6700E7EE06D7A39B8D6EDAE37B02CEB490D", "DA98F25C0871C49A59EAFF2C4DE8FF2A63C7CC90"]
    BUILDER = "889B5EBDDD505A683621900DAF1D2199EF0A3CCF"

    def serve(self, trusted=None):
        self.net(url_name(self.ROOT), '<a href="holo-rel/">holo-rel/</a><a href="holo-3.9/">x</a><a href="holo-3.10/">x</a><a href="holo-main/">x</a>')
        self.net(url_name(self.ROOT + "holo-rel/os/x86_64/"), '<a href="holo-keyring-20220203-4-any.pkg.tar.zst">x</a>')
        self.net(url_name(self.ROOT + "holo-3.10/os/x86_64/"), '<a href="holo-keyring-20250801-1-any.pkg.tar.zst">x</a><a href="holo-keyring-20250110-1.1-any.pkg.tar.zst">x</a>')
        self.net("holo-keyring-20250801-1-any.pkg.tar.zst", tar_bytes({
            "usr/share/pacman/keyrings/holo.gpg": b"K",
            "usr/share/pacman/keyrings/holo-trusted": "".join(f"{f}:4:\n" for f in (trusted or self.TRUSTED)).encode()}))

    def test_pinned_keys_add_both_repositories_after_sunshine(self):
        self.serve(); self.fake("fprs", " ".join(self.TRUSTED + [self.BUILDER]))
        r = self.run_tool("enable", "steamos")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order()[-3:], ["sunshine", "holo-rel", "jupiter-rel"])
        self.assertIn("Server = https://steamdeck-packages.steamos.cloud/archlinux-mirror/$repo/os/$arch", self.conf())
        self.assertIn("holo-keyring-20250801-1-any", self.log())       # the newest keyring across the stable channel and the newest numbered one
        self.assertIn("pacman-key --populate holo", self.log())

    def test_an_unpinned_key_in_the_keyring_is_refused(self):
        self.serve(); self.fake("fprs", " ".join(self.TRUSTED + [self.BUILDER, "A" * 40]))
        r = self.run_tool("enable", "steamos")
        self.assertEqual(r.returncode, 1)
        self.assertIn("pinned", r.stderr)
        self.assertEqual(self.conf(), CONF)
        self.assertNotIn("pacman -U", self.log())

    def test_a_new_fully_trusted_key_is_refused(self):
        self.serve(trusted=self.TRUSTED + ["B" * 40]); self.fake("fprs", " ".join(self.TRUSTED + [self.BUILDER]))
        self.assertEqual(self.run_tool("enable", "steamos").returncode, 1)
        self.assertEqual(self.conf(), CONF)

    def test_a_missing_builder_key_is_refused(self):
        self.serve(); self.fake("fprs", " ".join(self.TRUSTED))
        self.assertEqual(self.run_tool("enable", "steamos").returncode, 1)
        self.assertEqual(self.conf(), CONF)


class Network(Base):
    def test_only_https_is_ever_fetched(self):
        loader = importlib.machinery.SourceFileLoader("repos", str(TOOL))
        spec = importlib.util.spec_from_loader("repos", loader); mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        with self.assertRaises(mod.Fail):
            mod.fetch("http://example.invalid/x")

    def test_the_newest_package_is_chosen_by_version_not_by_name(self):
        loader = importlib.machinery.SourceFileLoader("repos2", str(TOOL))
        spec = importlib.util.spec_from_loader("repos2", loader); mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        names = ["x-keyring-20240331-1-any.pkg.tar.zst", "x-keyring-20250110-1.1-any.pkg.tar.zst", "x-keyring-20250801-1-any.pkg.tar.zst", "x-keyring-9-1-any.pkg.tar.zst.sig"]
        self.assertEqual(mod.newest(names, "x-keyring"), "x-keyring-20250801-1-any.pkg.tar.zst")


if __name__ == "__main__":
    unittest.main()
