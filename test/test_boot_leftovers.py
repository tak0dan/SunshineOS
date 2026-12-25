"""The upgrade of an owner's host printed (a) errors from a stale /etc/grub.d/05_galaxy_anim, (b) "bootstrap.sh is missing" from a tool started through a
stale /usr/local/bin symlink and (c) "error: command failed to execute correctly" because grub-mkconfig (set -e) died in the 99-sunshine-bootmodes hook.
No VM, no root: grub.d scripts run under sh with a fake PATH; the stubs run from a fake tree."""
import os, pathlib, re, shutil, subprocess, tempfile, textwrap

R = pathlib.Path(__file__).resolve().parent.parent
OV = R / "overlay/system"
GRUBD = R / "profile/airootfs/etc/grub.d"
HOOKS = R / "profile/airootfs/usr/share/libalpm/hooks"
MIG = OV / "usr/share/sunshine/migrations/0027-stale-boot-leftovers.sh"
HOOKRUN = OV / "usr/local/lib/sunshine/hook-run"

# the owner's real file (dated Feb 3, not in any package, never in the repository history)
GALAXY = textwrap.dedent("""\
    if [ "${grub_platform}" = "pc" ]; then
        insmod gfxterm
    fi

    terminal_output gfxterm
    set gfxpayload=keep

    function galaxy_anim {
        set i=0
        while [ $i -lt 25 ]; do
            clear
            set i=$((i+1))
        done
    }

    galaxy_anim
    """)


def sh(script, *args, env=None, cwd=None):
    return subprocess.run(["sh", str(script), *args], capture_output=True, text=True, env=env, cwd=cwd)


def test_stale_galaxy_script_reproduces_the_two_messages():
    d = pathlib.Path(tempfile.mkdtemp())
    f = d / "05_galaxy_anim"
    f.write_text(GALAXY)
    p = sh(f)
    assert "terminal_output: " in p.stderr and "not found" in p.stderr
    assert "-lt: unary operator expected" in p.stderr
    shutil.rmtree(d)


def fake_root():
    root = pathlib.Path(tempfile.mkdtemp())
    (root / "etc/grub.d").mkdir(parents=True)
    (root / "usr/local/bin").mkdir(parents=True)
    (root / "usr/bin").mkdir(parents=True)
    pm = root / "pacman-stub"
    # "pacman -Qo FILE": owned when the path is listed in OWNED
    pm.write_text('#!/bin/sh\nshift; shift; grep -qxF "$1" "$(dirname "$0")/OWNED"\n')
    pm.chmod(0o755)
    (root / "OWNED").write_text("")
    return root


def migrate(root):
    env = dict(os.environ, SUNSHINE_ROOT=str(root), SUNSHINE_PACMAN=str(root / "pacman-stub"))
    return subprocess.run(["bash", str(MIG)], capture_output=True, text=True, env=env)


def test_migration_removes_galaxy_with_backup_and_is_idempotent():
    root = fake_root()
    g = root / "etc/grub.d/05_galaxy_anim"
    g.write_text(GALAXY)
    p = migrate(root)
    assert p.returncode == 0, p.stderr
    assert not g.exists()
    bk = list((root / "var/lib/sunshine/migration-backup").glob("0027-*/etc/grub.d/05_galaxy_anim"))
    assert len(bk) == 1 and bk[0].read_text() == GALAXY
    p2 = migrate(root)
    assert p2.returncode == 0 and "nothing to clean" in p2.stdout
    shutil.rmtree(root)


def test_migration_keeps_owned_and_foreign_grub_scripts():
    root = fake_root()
    g = root / "etc/grub.d/05_galaxy_anim"
    g.write_text(GALAXY)
    (root / "OWNED").write_text("/etc/grub.d/05_galaxy_anim\n")          # a package owns it: never touched
    other = root / "etc/grub.d/06_mine"
    other.write_text("#!/bin/sh\necho hello\n")
    migrate(root)
    assert g.exists() and other.exists()
    shutil.rmtree(root)


def test_migration_old_bootguard_snippet_rewritten_and_fixed_one_kept():
    root = fake_root()
    s = root / "etc/grub.d/15_sunshine_bootguard"
    s.write_text("#!/bin/sh\n[ -x /usr/local/bin/sunshine-bootguard ] || exit 0\nexec /usr/local/bin/sunshine-bootguard grub-snippet\n")
    s.chmod(0o755)
    assert migrate(root).returncode == 0
    txt = s.read_text()
    assert "exit 0" in txt.splitlines()[-1] and "exec " not in txt and os.access(s, os.X_OK)
    assert list((root / "var/lib/sunshine/migration-backup").glob("0027-*/etc/grub.d/15_sunshine_bootguard"))
    s.write_text("#!/bin/sh\n# the user's own\necho x\n")                     # not a known old form: left alone
    migrate(root)
    assert "the user's own" in s.read_text()
    shutil.rmtree(root)


def test_migration_removes_only_duplicate_links_to_owned_tools():
    root = fake_root()
    (root / "usr/bin/sunshine-clock").write_text("x")
    (root / "usr/bin/sunshine-free").write_text("x")
    (root / "OWNED").write_text("/usr/bin/sunshine-clock\n")
    for n in ("sunshine-clock", "sunshine-free", "sunshine-other"):
        (root / "usr/local/bin" / n).symlink_to("/usr/bin/" + n)
    (root / "usr/local/bin/sunshine-install").write_text("installer copy")
    migrate(root)
    ls = {p.name for p in (root / "usr/local/bin").iterdir()}
    assert ls == {"sunshine-free", "sunshine-other", "sunshine-install"}, ls    # unowned target / dangling / regular file stay
    shutil.rmtree(root)


def stub_tree(via_symlink=True, relocated=False):
    """a tree with one tool and a library dir; the tool is started through a link in /usr/local/bin (the owner's host)"""
    root = pathlib.Path(tempfile.mkdtemp())
    (root / "usr/bin").mkdir(parents=True); (root / "usr/lib/sunshine").mkdir(parents=True); (root / "usr/local/bin").mkdir(parents=True)
    (root / "usr/lib/sunshine/bootstrap.sh").write_text("BOOT=1\n")
    tool = root / "usr/bin/sunshine-fix"
    shutil.copy(OV / "usr/local/bin/sunshine-fix", tool)
    return root, tool


def stub_line(tool):
    return next(l for l in tool.read_text().splitlines() if "bootstrap.sh" in l and "is missing" in l)


def test_stub_finds_its_library_through_a_symlink_and_when_copied_to_usr_local():
    root, tool = stub_tree()
    line = stub_line(tool)
    # run only the bootstrap line, with the library path made relative to the fake root
    def run(path):
        script = root / "probe.sh"
        script.write_text("#!/bin/bash\n" + line.replace("/usr/lib/sunshine/bootstrap.sh", f"{root}/usr/lib/sunshine/bootstrap.sh") + "\necho BOOT=${BOOT:-none}\n")
        script.chmod(0o755)
        shutil.copy(script, path) if not path.is_symlink() else None
        return subprocess.run(["bash", str(path)], capture_output=True, text=True, env={**os.environ, "SUNSHINE_LIB": f"{root}/usr/lib/sunshine"})
    # 1. a copy in /usr/local/bin (looks in usr/local/lib/sunshine, which has no bootstrap.sh) falls back to /usr/lib/sunshine
    copy = root / "usr/local/bin/probe"; p = run(copy)
    assert "BOOT=1" in p.stdout and "missing" not in p.stderr, p.stderr
    # 2. a link /usr/local/bin/x -> /usr/bin/x
    real = root / "usr/bin/probe"; shutil.copy(copy, real)
    link = root / "usr/local/bin/probe-link"; link.symlink_to(real)
    p = subprocess.run(["bash", str(link)], capture_output=True, text=True)
    assert "BOOT=1" in p.stdout and "missing" not in p.stderr, p.stderr
    shutil.rmtree(root)


def test_every_stub_has_the_fallback_to_usr_lib():
    for f in (OV / "usr/local/bin").iterdir():
        t = f.read_text(errors="ignore")
        if "bootstrap.sh is missing" in t:
            assert "SUNSHINE_LIB:-/usr/lib/sunshine}/bootstrap.sh" in t and "readlink -f" in t, f.name


def test_bootguard_snippet_never_fails_even_when_the_tool_fails():
    t = (OV / "usr/local/bin/sunshine-bootguard").read_text()
    m = re.search(r"printf '(#!/bin/sh.*?)' > \"\$SNIPPET\"", t)
    assert m
    d = pathlib.Path(tempfile.mkdtemp())
    snip = d / "15"
    snip.write_text(m.group(1).encode().decode("unicode_escape"))
    assert "exec " not in snip.read_text()
    # tool present but exits 4 (bootstrap missing): the script still exits 0 and prints nothing
    code = snip.read_text().replace("/usr/bin/sunshine-bootguard", str(d / "tool"))
    snip.write_text(code)
    (d / "tool").write_text("#!/bin/sh\necho 'sunshine: bootstrap.sh is missing' >&2\nexit 4\n")
    (d / "tool").chmod(0o755)
    p = sh(snip)
    assert p.returncode == 0 and p.stderr == "" and p.stdout == ""
    shutil.rmtree(d)


# --- hooks: a hook of the distro never fails the owner's upgrade -------------------------------------------------

def test_no_distro_hook_can_fail_a_transaction():
    for h in sorted(HOOKS.glob("*.hook")):
        t = h.read_text()
        assert "AbortOnFail" not in t, h.name
        for e in re.findall(r"(?m)^Exec\s*=\s*(.*)$", t):
            assert e.startswith(("/usr/local/lib/sunshine/hook-run", "/usr/bin/sync", "/usr/lib/sunshine/hook-run")), (h.name, e)


def test_hook_run_ids_of_the_profile_hooks_are_known():
    ids = set(re.search(r'IDS="([^"]*)"', HOOKRUN.read_text()).group(1).split())
    for h in HOOKS.glob("*.hook"):
        for i in re.findall(r"hook-run (?:--\S+ (?:\d+ )?)*([a-z-]+) --", h.read_text()):
            assert i in ids, (h.name, i)


def test_bootmodes_hook_survives_grub_mkconfig_failure():
    """before the fix grub-mkconfig ran directly: a failing grub.d script (set -e) made the hook exit 4 -> pacman 'command failed to execute correctly'"""
    text = (HOOKS / "99-sunshine-bootmodes.hook").read_text()
    exe = re.search(r"(?m)^Exec\s*=\s*(.*)$", text).group(1)
    root = pathlib.Path(tempfile.mkdtemp())
    (root / "bin").mkdir(); (root / "boot/grub").mkdir(parents=True); (root / "etc/grub.d").mkdir(parents=True); (root / "var/lib/sunshine").mkdir(parents=True)
    (root / "var/lib/sunshine/flavor").write_text("sol\n")
    (root / "boot/grub/grub.cfg").write_text("")
    (root / "etc/grub.d/11_sunshine_modes").write_text("#!/bin/sh\n"); (root / "etc/grub.d/11_sunshine_modes").chmod(0o755)
    (root / "bin/grub-mkconfig").write_text("#!/bin/sh\necho 'sunshine: bootstrap.sh is missing' >&2\nexit 4\n"); (root / "bin/grub-mkconfig").chmod(0o755)
    cmd = (exe.replace("/usr/local/lib/sunshine/hook-run", str(HOOKRUN))
              .replace("/boot/grub", f"{root}/boot/grub").replace("/etc/grub.d", f"{root}/etc/grub.d"))
    env = dict(os.environ, PATH=f"{root}/bin:" + os.environ["PATH"], SUN_ROOT=str(root))
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, env=env)
    assert p.returncode == 0, (p.returncode, p.stderr)
    assert "hook boot-menu failed (exit 4)" in p.stderr
    # and the old form of the hook did fail, which is what the owner saw
    old = f"sh -c 'grub-mkconfig -o {root}/boot/grub/grub.cfg'"
    assert subprocess.run(old, shell=True, capture_output=True, env=env).returncode == 4
    shutil.rmtree(root)


# --- grub.d scripts of the profile: no "command not found", no stray output, always exit 0 -------------------

def grub_env(tmp):
    bind = tmp / "bin"; bind.mkdir()
    for n in ("lsblk", "blkid", "findmnt", "mount", "umount"):
        (bind / n).write_text("#!/bin/sh\nexit 0\n"); (bind / n).chmod(0o755)
    (tmp / "var/lib/sunshine").mkdir(parents=True); (tmp / "var/lib/sunshine/flavor").write_text("sol\n")
    return dict(os.environ, PATH=f"{bind}:/usr/bin:/bin", SUNSHINE_FLAVOR=str(tmp / "var/lib/sunshine/flavor"),
                SUNSHINE_10_LINUX=str(tmp / "no-10_linux"), SUNSHINE_SYS=str(tmp / "sys"), SUNSHINE_MODULES=str(tmp / "mods"),
                GRUB_CMDLINE_LINUX_DEFAULT="quiet")


def test_every_profile_grub_script_is_clean_under_a_stub_grub_environment():
    scripts = sorted(p for p in GRUBD.iterdir() if p.is_file())
    assert scripts
    for s in scripts:
        assert subprocess.run(["bash", "-n", str(s)], capture_output=True).returncode == 0, s.name
        assert subprocess.run(["sh", "-n", str(s)], capture_output=True).returncode == 0, s.name
        tmp = pathlib.Path(tempfile.mkdtemp())
        env = grub_env(tmp)
        for variant in ("normal", "unset"):
            e = dict(env)
            if variant == "unset":
                e.pop("GRUB_CMDLINE_LINUX_DEFAULT")
            p = subprocess.run(["sh", "-u", str(s)] if variant == "unset" else ["sh", str(s)], capture_output=True, text=True, env=e)
            assert p.returncode == 0, (s.name, variant, p.stderr)
            assert "not found" not in p.stderr and "unary operator" not in p.stderr and "unbound" not in p.stderr, (s.name, variant, p.stderr)
            # stdout is pasted into grub.cfg: only menu entries / grub commands, never a shell warning
            assert not re.search(r"(?i)warning|error|command not found", p.stdout), (s.name, p.stdout)
        shutil.rmtree(tmp)


def test_grub_scripts_use_no_grub_only_commands_at_top_level():
    """terminal_output, set i=0 loops and insmod run by the shell are what 05_galaxy_anim did; menu text belongs inside heredocs and menuentry bodies"""
    for s in GRUBD.iterdir():
        t = s.read_text()
        body = re.sub(r"<<'?(\w+)'?\n.*?\n\1\n", "", t, flags=re.S)             # heredoc content is output, not code
        assert not re.search(r"(?m)^\s*(terminal_output|terminal_input|insmod|set gfxpayload)\b", body), s.name
