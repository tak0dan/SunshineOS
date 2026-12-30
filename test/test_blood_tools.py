"""Differential tests: sunshine-<tool>-blood must behave exactly like the shell original (exit code, stdout, stderr, commands run).
Skipped when the Blood toolchain (or clang) is missing."""
import random
import unittest
from pathlib import Path

import pytest

from blood_diff import twin, usable
from stubs import put, stub

pytestmark = pytest.mark.skipif(not usable(), reason="Blood toolchain (blood + clang) not installed")

GIB = 1024 ** 3
MIB = 1024 ** 2
BUILT = 1767225600
Y2000 = 946684800
UI = Path("/usr/local/lib/sunshine/ui.sh").exists()


class Twin(unittest.TestCase):
    def same(self, tool, setup, args=(), env=None):
        a, b = twin(tool, setup, args, env)
        self.assertEqual(a, b, f"{tool} {args}: shell {a!r} != blood {b!r}")
        return a


class Clock(Twin):
    def fixture(self, packages=((BUILT, "pgp"),), synced="no", now=BUILT + 3600, timedatectl=None, i18n=None, raw=None):
        def setup(d):
            for i, (built, validation) in enumerate(packages):
                put(f"{d}/var/lib/pacman/local/p{i}-1/desc",
                    raw or f"%NAME%\np{i}\n\n%BUILDDATE%\n{built}\n\n%INSTALLDATE%\n1\n\n%VALIDATION%\n{validation}\n")
            stub(d, "date", f'[ "$*" = +%s ] && {{ echo {now}; exit 0; }}\nexec /usr/bin/date "$@"')
            stub(d, "timedatectl", timedatectl or f'[ "$1" = show ] && echo {synced}; exit 0')
            if i18n is not None:
                put(f"{d}/i18n/uk.tsv", i18n)
                put(f"{d}/cfg/sunshine/tools.conf", "language=uk\n")
                return {"SUNSHINE_I18N": f"{d}/i18n", "XDG_CONFIG_HOME": f"{d}/cfg"}
        return setup

    def test_exit_codes_and_messages(self):
        normal = tuple((BUILT, "pgp") for _ in range(3))
        cases = [dict(synced="yes", now=Y2000), dict(), dict(now=BUILT - 3600), dict(now=Y2000), dict(packages=()),
                 dict(packages=((BUILT, "pgp"), (BUILT + 10 ** 8, "none"))), dict(packages=normal + ((BUILT + 10 ** 8, "pgp"),)),
                 dict(packages=normal + ((BUILT + 10 ** 8, "pgp"),), now=Y2000),
                 dict(packages=((BUILT, "sha256\npgp"),) * 3 + ((BUILT + 10 ** 8, "none"),) * 3),
                 dict(timedatectl="exit 127"), dict(timedatectl="exit 1", now=Y2000), dict(timedatectl="sleep 9", now=Y2000),
                 dict(raw="%BUILDDATE%\n12abc\n%VALIDATION%\npgp"), dict(raw="%BUILDDATE%\n\n\n99\n"), dict(now=BUILT - 86400),
                 dict(now=BUILT - 86401), dict(timedatectl="echo yes; exit 3")]
        for kw in cases:
            for args in ((), ("check",)):
                with self.subTest(kw=kw, args=args):
                    self.same("sunshine-clock", self.fixture(**kw), args)

    def test_arguments(self):
        for args in (("--wait",), ("--wait", "abc"), ("--wait", "5"), ("check", "--wait", "5"), ("bogus",), ("check", "x"), ("--wait", "1", "check")):
            with self.subTest(args=args):
                self.same("sunshine-clock", self.fixture(), args)

    def test_ensure_is_not_ported(self):
        a, b = twin("sunshine-clock", self.fixture(), ("ensure", "--wait", "1"))
        self.assertEqual(b[0], 127)   # the ports shim treats 127 as "not handled here" and runs the next port or the original
        self.assertIn("use sunshine-clock ensure", b[2])

    @unittest.skipUnless(UI, "needs the real ui.sh (translations are only used when it is readable)")
    def test_localisation(self):
        words = ("The clock of this computer is wrong: installed software is newer than today's date.\tЧАС ЗЛАМАНИЙ\n"
                 "The clock shows:\tЧас:\nConnect to the internet, or set the time yourself:\tПідключіться\n"
                 "The clock could not be checked*\tНеможливо перевірити*\n")
        for packages, now in ((((BUILT, "pgp"),), Y2000), ((), BUILT)):
            with self.subTest(now=now):
                a = self.same("sunshine-clock", self.fixture(packages=packages, now=now, i18n=words))
        # the last line without a newline is dropped by `while read`: so it is here
        self.same("sunshine-clock", self.fixture(now=Y2000, i18n=words.rstrip("\n")))
        self.same("sunshine-clock", self.fixture(now=Y2000, i18n="# c\n\nThe clock shows:\t\t\tЧас: \t\nbad line\n"))
        self.same("sunshine-clock", self.fixture(now=Y2000), env={"LANG": "uk_UA.UTF-8", "SUNSHINE_I18N": "/usr/share/sunshine/i18n"})

    def test_random_clocks(self):
        rng = random.Random(2026)
        for n in range(30):
            pk = tuple((BUILT + rng.randint(-10 ** 7, 10 ** 7), rng.choice(["pgp", "none", "sha256", "sha256\npgp"])) for _ in range(rng.randint(0, 6)))
            now = BUILT + rng.randint(-3 * 10 ** 7, 10 ** 7)
            with self.subTest(n=n):
                self.same("sunshine-clock", self.fixture(packages=pk, now=now, synced=rng.choice(["no", "yes", "no"])))


CONFLICT = "error: failed to prepare transaction (conflicting dependencies)\n:: {a} and {b} are in conflict\n"


class Conflicts(Twin):
    def fixture(self, out, rc=1, installed=("old-pkg",), table="# old\tnew\tsince\nold-pkg\tnew-pkg\t2026-12-01\n", no_table=False):
        def setup(d):
            put(Path(d, "table.tsv"), table)
            inst = "|".join(installed) or "none"
            stub(d, "pacman", f'''echo "pacman $LC_ALL $*" >> {d}/calls
case "$1" in -Q) case "$2" in {inst}) echo "$2 1-1"; exit 0;; *) exit 1;; esac;; esac
cat <<'EOF'
{out}EOF
exit {rc}''')
            return {"SUNSHINE_REPLACES_TABLE": str(d / ("nothing" if no_table else "table.tsv"))}
        return setup

    def test_scenarios(self):
        c = CONFLICT
        for name, kw, args in [
            ("none", dict(out="", rc=0), ()),
            ("known", dict(out=c.format(a="new-pkg", b="old-pkg")), ()),
            ("known reversed", dict(out=c.format(a="old-pkg", b="new-pkg")), ()),
            ("no trailing newline in table", dict(out=c.format(a="old-pkg", b="new-pkg"), table="old-pkg\tnew-pkg\t1"), ()),
            ("unknown", dict(out=c.format(a="x", b="y")), ()),
            ("mixed", dict(out=c.format(a="new-pkg", b="old-pkg") + ":: x and y are in conflict\n"), ()),
            ("two unknown, order", dict(out=":: q and r are in conflict\n:: x and y are in conflict. Remove?\n"), ()),
            ("old not installed", dict(out=c.format(a="new-pkg", b="old-pkg"), installed=()), ()),
            ("other failure", dict(out="error: failed to synchronize all databases\n"), ()),
            ("args", dict(out="", rc=0), ("--ignore", "foo", "--needed")),
            ("tab runs", dict(out=c.format(a="old-pkg", b="new-pkg"), table="old-pkg\t\t\tnew-pkg\t\n"), ()),
            ("leading tab", dict(out=c.format(a="new-pkg", b="old-pkg"), table="\told-pkg\tnew-pkg\n"), ()),
            ("comment and blanks", dict(out=c.format(a="old-pkg", b="new-pkg"), table="\n#x\told-pkg\tnew-pkg\n\nold-pkg\tnew-pkg\n"), ()),
            ("three names", dict(out=":: a and b and c are in conflict\n"), ()),
            ("not at line start", dict(out="x :: a and b are in conflict\n"), ()),
            ("pacman -Q is not run for a wrong pair", dict(out=c.format(a="p", b="q")), ()),
            ("duplicate pair", dict(out=c.format(a="x", b="y") + ":: x and y are in conflict\n"), ()),
            ("trailing text", dict(out=":: old-pkg and new-pkg are in conflict (foo)\n"), ()),
        ]:
            with self.subTest(name):
                self.same("sunshine-conflicts", self.fixture(**kw), args)

    def test_missing_table_is_all_unknown(self):
        # the shell original also prints bash's "No such file" for the table on stderr; the Blood build keeps stderr clean
        a, b = twin("sunshine-conflicts", self.fixture(out=CONFLICT.format(a="new-pkg", b="old-pkg"), no_table=True))
        self.assertEqual((a[0], a[1], a[3]), (b[0], b[1], b[3]))
        self.assertEqual(b[2], "")

    def test_random(self):
        rng = random.Random(7)
        names = ["a", "b", "old-pkg", "new-pkg", "z9", "linux", "x.y"]
        for n in range(25):
            lines = "".join(f":: {rng.choice(names)} and {rng.choice(names)} are in conflict\n" for _ in range(rng.randint(0, 4)))
            table = "".join(f"{rng.choice(names)}\t{rng.choice(names)}\t1\n" for _ in range(rng.randint(0, 3)))
            with self.subTest(n=n):
                self.same("sunshine-conflicts", self.fixture(out=lines, table=table, installed=tuple(rng.sample(names, 3))))


class Space(Twin):
    def fixture(self, free, plan="core/a %d" % GIB, info="Installed Size  : 2048.00 MiB", fs="ext4", old="", si_rc=0, plan_rc=0):
        def setup(d):
            stub(d, "findmnt", f"echo {fs}")
            stub(d, "df", f"echo Avail; echo {free if fs == 'ext4' else 100 * GIB}")
            stub(d, "btrfs", f"printf '    Free (estimated):\\t\\t{free}\\t(min: 1)\\n'")
            stub(d, "pacman", f'echo "$LC_ALL $@" >> {d}/calls\ncase "$1" in -Sup) printf "%s\\n" "{plan}"; exit {plan_rc};; -Si) echo "{info}"; exit {si_rc};; -Qi) echo "{old}";; esac')
        return setup

    def test_scenarios(self):
        h = dict(plan="core/a %d" % (10 * GIB), info="Installed Size  : 10.00 GiB")
        for name, free, kw, args in [
            ("refused", int(3.5 * GIB), {}, ()), ("enough", 6 * GIB, {}, ()), ("10% low", int(21.5 * GIB), h, ()), ("10% high", int(22.5 * GIB), h, ()),
            ("btrfs low", int(3.5 * GIB), dict(fs="btrfs"), ()), ("btrfs ok", 6 * GIB, dict(fs="btrfs"), ()),
            ("bad plan low", 1400 * MIB, dict(plan="garbage"), ()), ("bad plan ok", 1600 * MIB, dict(plan="garbage"), ()),
            ("bad info low", 1400 * MIB, dict(info="garbage"), ()), ("bad info ok", 1600 * MIB, dict(info="garbage"), ()),
            ("bad free", "nonsense", {}, ()), ("same size old", int(2.5 * GIB), dict(old="Installed Size  : 2048.00 MiB"), ()),
            ("same size old low", int(1.9 * GIB), dict(old="Installed Size  : 2048.00 MiB"), ()),
            ("shrinking", int(3.5 * GIB), dict(plan="core/a %d" % (3 * GIB), old="Installed Size  : 9.00 GiB"), ()),
            ("nothing", 100 * MIB, dict(plan=""), ()), ("nothing to do", 100 * MIB, dict(plan=" there is nothing to do"), ()),
            ("starting", 100 * MIB, dict(plan=":: Starting full system upgrade..."), ()),
            ("ignore", 6 * GIB, {}, ("--ignore", "foo")), ("help", 1, {}, ("--help",)), ("-h", 1, {}, ("-h",)),
            ("si fails", int(1.4 * GIB), dict(si_rc=1), ()), ("plan fails", int(1.4 * GIB), dict(plan_rc=1), ()),
            ("kib and b units", int(2.2 * GIB), dict(info="Installed Size  : 512.50 KiB"), ()),
            ("b unit", int(1.4 * GIB), dict(info="Installed Size  : 100 B"), ()),
            ("odd unit", int(1.4 * GIB), dict(info="Installed Size  : 100 TiB"), ()),
            ("exact floor", 1500 * MIB, dict(plan="core/a 1"), ()), ("just below floor", 1500 * MIB - 1, dict(plan="core/a 1"), ()),
            ("repo with slash name", int(3.5 * GIB), dict(plan="extra/lib/x %d" % GIB), ()),
        ]:
            with self.subTest(name):
                self.same("sunshine-update-space", self.fixture(free, **kw), args)

    @unittest.skipUnless(UI, "needs the real ui.sh")
    def test_localisation(self):
        def setup(d):
            self.fixture(int(3.5 * GIB))(d)
            put(f"{d}/i18n/uk.tsv", "Free:\tВільно:\nNeeded:\tПотрібно:\nThe system disk may not*\tДиск може не*\n")
            put(f"{d}/cfg/sunshine/tools.conf", "language=uk\n")
            return {"SUNSHINE_I18N": f"{d}/i18n", "XDG_CONFIG_HOME": f"{d}/cfg"}
        self.same("sunshine-update-space", setup)

    def test_random(self):
        rng = random.Random(11)
        for n in range(25):
            size = rng.choice(["%d", "%d"]) % rng.randint(1, 8 * GIB)
            info = f"Installed Size  : {rng.uniform(0, 20):.2f} {rng.choice(['KiB', 'MiB', 'GiB', 'B'])}"
            with self.subTest(n=n):
                self.same("sunshine-update-space", self.fixture(rng.randint(500 * MIB, 20 * GIB), plan=f"core/a {size}", info=info,
                                                                  old=f"Installed Size  : {rng.uniform(0, 5):.2f} MiB"))


class Prompt(Twin):
    """sunshine-prompt: same exit code, stdout, stderr (success paths) and the same resulting files."""

    def snapshot(self, tool, args, files, env=None):
        import tempfile
        from portdiff import binaries
        from stubs import run
        out = []
        for exe in binaries(tool, ("shell", "blood")).values():
            with tempfile.TemporaryDirectory() as d:
                for rel, text in files.items():
                    put(f"{d}/{rel}", text)
                (Path(d) / "home").mkdir(exist_ok=True)
                r = run(d, [exe, *args], env={"HOME": f"{d}/home", **{k: v.replace("@D", d) for k, v in (env or {}).items()}})
                tree = {str(p.relative_to(d)): p.read_text() for p in sorted(Path(d).rglob("*"))
                        if p.is_file() and not str(p.relative_to(d)).startswith("bin/")}
                out.append((r.returncode, r.stdout, r.stderr, tree))
        return out

    def same_prompt(self, args, files, env=None, stderr=True):
        a, b = self.snapshot("sunshine-prompt", args, files, env)
        if not stderr:
            a, b = a[:2] + a[3:], b[:2] + b[3:]
        self.assertEqual(a, b, f"{args}: shell {a!r} != blood {b!r}")
        return a

    def test_styles_and_fallbacks(self):
        mine = {"home/.config/sunshine/prompts/tokyo.toml": "mine\n"}
        skel = {"etc/skel/.config/sunshine/prompts/pastel.toml": "skel\n"}
        xdg = {"cfg/sunshine/prompts/tokyo.toml": "xdg\n"}
        for args, files, env in [(("tokyo",), mine, None), (("pastel",), skel, None), (("tokyo",), {**mine, **skel}, None),
                                 (("pastel",), {**mine, **skel}, None), (("tokyo", "extra"), mine, None),
                                 (("tokyo",), xdg, {"XDG_CONFIG_HOME": "@D/cfg"}), (("tokyo",), xdg, {"XDG_CONFIG_HOME": ""}),
                                 (("tokyo",), {**mine, "home/.config/starship.toml": "old\n"}, None)]:
            with self.subTest(args=args, files=list(files), env=env):
                self.same_prompt(args, files, env)

    def test_failures_and_usage(self):
        for args in ((), ("bogus",), ("Tokyo",), ("",), ("tokyo ",), ("-h",)):
            with self.subTest(args=args):
                self.same_prompt(args, {})
        r = self.same_prompt(("tokyo",), {})   # style missing everywhere
        self.assertEqual(r[0], 1)
        # an unwritable target: the exit code is the same (the tools' own error text differs)
        self.same_prompt(("tokyo",), {"etc/skel/.config/sunshine/prompts/tokyo.toml": "x\n", "cfg": "a file, not a directory\n"},
                         {"XDG_CONFIG_HOME": "@D/cfg"}, stderr=False)


class GpuOrder(Twin):
    """sunshine-gpu-order: same stdout and exit code for fake sysfs trees (card numbers, vendors, connectors, nothing at all)."""

    def machine(self, cards, dri="/dev/dri/by-path", extra=None, drm=True):
        def setup(d):
            for i, (slot, vendor) in enumerate(cards):
                dev = d / f"sys/devices/pci0000:00/{slot}"
                dev.mkdir(parents=True)
                (dev / "vendor").write_text(vendor)
                (d / f"sys/class/drm/card{i}").mkdir(parents=True)
                (d / f"sys/class/drm/card{i}/device").symlink_to(dev)
                (d / f"sys/class/drm/card{i}-eDP-1").mkdir()
            if drm:
                (d / "sys/class/drm").mkdir(parents=True, exist_ok=True)
            return {"SUNSHINE_SYS": f"{d}/sys", "SUNSHINE_DRI": dri, **(extra or {})}
        return self.same("sunshine-gpu-order", setup)

    def test_machines(self):
        nv, intel, amd = "0x10de\n", "0x8086\n", "0x1002\n"
        for cards in ([("0000:01:00.0", nv), ("0000:00:02.0", intel)], [("0000:05:00.0", amd), ("0000:01:00.0", nv)],
                      [("0000:01:00.0", nv)], [("0000:00:02.0", intel), ("0000:03:00.0", amd)], [], [("0000:01:00.0", "0x10de\n\n"), ("0000:00:02.0", intel)],
                      [("0000:01:00.0", nv), ("0000:02:00.0", nv), ("0000:00:02.0", intel), ("0000:03:00.0", amd)]):
            with self.subTest(cards=cards):
                self.machine(cards)

    def test_empty_dri_override_means_the_default(self):
        out = self.machine([("0000:00:02.0", "0x8086\n"), ("0000:01:00.0", "0x10de\n")], dri="")[1]
        self.assertTrue(out.startswith("/dev/dri/by-path/pci-0000:00:02.0-card:"), out)

    def test_paths_and_missing_tree(self):
        nv, intel = "0x10de\n", "0x8086\n"
        two = [("0000:01:00.0", nv), ("0000:00:02.0", intel)]
        self.machine(two, dri="/tmp/by path")
        self.machine(two, extra={"SUNSHINE_SYS": "/nonexistent"})
        self.machine([], drm=False)                             # no class/drm at all


if __name__ == "__main__":
    unittest.main()
