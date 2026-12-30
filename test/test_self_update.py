"""The updater updates itself first (pacman/vercmp shims, no real package manager) and the modules-cleanup files ship in sunshine-base."""
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN = (ROOT / "overlay/system/usr/local/bin/sunshine-update-run").read_text()
LIB = (ROOT / "overlay/system/usr/local/lib/sunshine/update-lib.sh").read_text()


def func(text, name):
    start = text.index(f"\n{name}() {{") + 1
    line_end = text.index("\n", start)
    if text[start:line_end].endswith("}"):
        return text[start:line_end]
    return text[start:text.index("\n}\n", start) + 2]


def scenario(tmp, *, installed="1.0.0-15", repo="1.0.0-16", install_ok=True, conflict=False, env="", conf="", report=False):
    bindir = tmp / "bin"; bindir.mkdir()
    state = tmp / "ver"; state.write_text(installed)
    log = tmp / "log"; log.write_text("")
    up = "0" if repo != installed else "1"
    (bindir / "pacman").write_text(f'''#!/bin/bash
echo "pacman $*" >> {log}
case "$1" in
  -Q) echo "sunshine-update $(cat {state})";;
  -Qq) exit 0;;
  -Quq) [ "$2" = sunshine-update ] && exit {up}; exit 1;;
  -Si) printf 'Repository : sunshine\\nName : sunshine-update\\nVersion : {repo}\\n';;
  -Sw) exit 0;;
  -S) {"case \"$*\" in *--ask=4*) ;; *) echo 'Remove sunshine-modules-cleanup? [y/N] n'; exit 1;; esac; " if conflict else ''}{'echo ' + repo + ' > ' + str(state) if install_ok else 'exit 1'};;
esac
''')
    (bindir / "vercmp").write_text('#!/bin/bash\n[ "$1" = "$2" ] && echo 0 || { [ "$(printf "%s\\n%s\\n" "$1" "$2" | sort -V | tail -1)" = "$1" ] && echo 1 || echo -1; }\n')
    for f in bindir.iterdir():
        f.chmod(0o755)
    (tmp / "self").write_text("runner")
    body = "\n".join([func(LIB, "ul_self_update_off"), func(LIB, "ul_self_update_newer"), func(LIB, "ul_self_update_line"),
                      func(LIB, "ul_self_update_report"), func(RUN, "base_adoption_args"), func(RUN, "self_update")])
    tail = "ul_self_update_report" if report else "self_update; echo rc=$?"
    script = f'''
say() {{ echo "SAY $*"; }}; bad() {{ echo "BAD $*"; }}; ok() {{ echo "OK $*"; }}; loc() {{ printf "%s" "$*"; }}
ul_say() {{ say "$@"; }}; ul_conf() {{ printf "%s" "{conf or 1}"; }}; ul_sync() {{ echo "pacman -Sy" >> {log}; }}
exec() {{ echo "EXEC $* REEXECED=${{SUNSHINE_UPDATE_REEXECED:-}}"; }}
SELF={tmp}/self; SELF_HASH=$(sha256sum < $SELF); SUN_ARGS=(--yes "two words")
{env}
{body}
{tail}
'''
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=20,
                       env={"PATH": f"{bindir}:/usr/bin:/bin", "SUNSHINE_IN_RESCUE": ""})
    return r.stdout + r.stderr, log.read_text()


def test_newer_updater_installs_only_itself_then_reexecs_with_the_same_arguments(tmp_path):
    out, log = scenario(tmp_path)
    assert "sunshine-update 1.0.0-15 -> 1.0.0-16: updating itself first, then continuing" in out
    installs = [l for l in log.splitlines() if l.startswith("pacman -S ")]
    assert installs == ["pacman -S --noconfirm --ask=4 sunshine-update"]
    assert f"EXEC {tmp_path}/self --yes two words REEXECED=1" in out


def test_conflict_prompt_is_answered_yes_so_the_old_modules_cleanup_is_replaced(tmp_path):
    out, log = scenario(tmp_path, conflict=True)
    assert "--ask=4" in log and "could not be updated" not in out
    assert f"EXEC {tmp_path}/self" in out


def test_no_newer_updater_installs_nothing_and_does_not_restart(tmp_path):
    out, log = scenario(tmp_path, repo="1.0.0-15")
    assert "pacman -S " not in log and "EXEC" not in out and "rc=0" in out


def test_failed_install_continues_with_the_current_version(tmp_path):
    out, log = scenario(tmp_path, install_ok=False)
    assert "going on with the installed one" in out and "EXEC" not in out and "rc=0" in out


def test_restart_guard_and_switch_prevent_loops_and_installs(tmp_path):
    for kw in ({"env": "export SUNSHINE_UPDATE_REEXECED=1"}, {"conf": "0"}):
        sub = tmp_path / str(len(list(tmp_path.iterdir()))); sub.mkdir()
        out, log = scenario(sub, **kw)
        assert "pacman -S" not in log and "pacman -Sy" not in log and "EXEC" not in out


def test_report_mode_never_syncs_or_installs(tmp_path):
    out, log = scenario(tmp_path, report=True)
    assert "a newer sunshine-update is available" in out and "1.0.0-15 -> 1.0.0-16" in out
    assert not [l for l in log.splitlines() if l.split()[1] in ("-S", "-Sy", "-Sw")]


def test_modules_cleanup_is_folded_into_sunshine_base():
    pkg = (ROOT / "pkgs/sunshine-base/PKGBUILD").read_text()
    assert not (ROOT / "pkgs/sunshine-modules-cleanup").exists()
    depends = re.search(r"^depends=\((.*)\)$", pkg, re.M).group(1)
    assert "sunshine-modules-cleanup" not in depends
    for field in ("provides", "conflicts"):
        assert re.search(rf"^{field}=\('kernel-modules-hook' 'sunshine-modules-cleanup'[ )]", pkg, re.M)
    assert re.search(r"^replaces=\('sunshine-modules-cleanup'[ )]", pkg, re.M)
    stage = (ROOT / "tools/stage-base.sh").read_text()
    for dest in ("usr/bin/sunshine-modules-cleanup", "libalpm/hooks/10-sunshine-modules-pre.hook", "libalpm/hooks/10-sunshine-modules-post.hook",
                 "systemd/system/linux-modules-cleanup.service", "tmpfiles.d/linux-modules-cleanup.conf"):
        assert dest in stage
    assert "sunshine-update" in (ROOT / "pkgs/sunshine-update/PKGBUILD").read_text() and "'sunshine-base>=0.9'" in (ROOT / "pkgs/sunshine-update/PKGBUILD").read_text()
