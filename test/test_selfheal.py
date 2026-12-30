"""sunshine-selfheal, hook-run, bootstrap, manifests and the generated hooks/units: faults are injected into a fake root (SUN_ROOT) and must be repaired."""
import json
import os
import pathlib
import re
import shutil
import subprocess
import tomllib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / "overlay/system/usr/local/bin"
LIB = ROOT / "overlay/system/usr/local/lib/sunshine"
SHARE = ROOT / "overlay/system/usr/share/sunshine"
FILES = {"usr/bin/sunshine-x": ("#!/bin/sh\necho x\n", 0o755), "usr/lib/sunshine/common.sh": ("ok() { :; }\n", 0o644), "usr/lib/sunshine/ui.sh": ("# ui\n", 0o644), "etc/sunshine/x.conf": ("a=1\n", 0o644)}


def sh(*a, env=None, inp=None):
    return subprocess.run(list(map(str, a)), capture_output=True, text=True, env={**os.environ, **(env or {})}, input=inp)


@pytest.fixture
def fake(tmp_path):
    tree = tmp_path / "pkgtree"
    for rel, (txt, mode) in FILES.items():
        f = tree / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(txt)
        f.chmod(mode)
    assert sh(ROOT / "tools/make-manifest.sh", "sunshine-base", tree).returncode == 0
    root = tmp_path / "root"
    shutil.copytree(tree, root, symlinks=True)
    cache = root / "var/cache/pacman/pkg"
    cache.mkdir(parents=True)
    r = subprocess.run(["tar", "--zstd", "-C", str(tree), "-cf", str(cache / "sunshine-base-1-1-any.pkg.tar.zst"), "usr", "etc"], capture_output=True)
    assert r.returncode == 0, r.stderr
    (root / "var/lib/sunshine").mkdir(parents=True)
    (root / "var/lib/sunshine/flavor").write_text("sol\n")   # hook-run only acts on a Sunshine system
    env = {"SUN_ROOT": str(root), "SUN_OFFLINE": "1", "SUN_PAYLOAD": str(tmp_path / "payload")}
    return root, env, tmp_path


def heal(env, *a):
    return sh(BIN / "sunshine-selfheal", *a, env=env)


def test_manifest_lists_every_file(fake):
    m = (fake[0] / "usr/share/sunshine/integrity/sunshine-base.manifest").read_text()
    assert all(p in m for p in FILES) and '"package":"sunshine-base"' in m and '"kind":"config","repair":"ignore"' in m


def test_verify_clean_and_json(fake):
    r = heal(fake[1], "verify", "--json")
    d = json.loads(r.stdout)
    assert r.returncode == 0 and d["ok"] and d["intact"] == 3 and d["missing"] == []


def test_missing_file_restored_from_cache(fake):
    root, env, _ = fake
    (root / "usr/lib/sunshine/common.sh").unlink()
    assert heal(env, "verify").returncode == 1
    d = json.loads(heal(env, "verify", "--json").stdout)
    assert d["missing"] == ["usr/lib/sunshine/common.sh"]
    r = heal(env, "repair")
    assert r.returncode == 0 and "pacman cache" in r.stdout
    assert heal(env, "verify").returncode == 0
    assert oct((root / "usr/bin/sunshine-x").stat().st_mode & 0o777) == "0o755"


def test_modified_file_restored_and_journalled(fake):
    root, env, _ = fake
    (root / "usr/lib/sunshine/ui.sh").write_text("broken\n")
    assert json.loads(heal(env, "verify", "--json").stdout)["modified"] == ["usr/lib/sunshine/ui.sh"]
    assert heal(env, "repair").returncode == 0
    assert (root / "usr/lib/sunshine/ui.sh").read_text() == "# ui\n"
    assert "selfheal-repair" in (root / "var/lib/sunshine/care/journal/selfheal.jsonl").read_text()


def make_payload(root, *rels, where="usr/share/sunshine/fallback"):
    """framework.tar.zst with the given files, its hash in ROOT.sha256 (what stage-base does)."""
    d = root / where
    d.mkdir(parents=True, exist_ok=True)
    assert subprocess.run(["tar", "--zstd", "-C", str(root), "-cf", str(d / "framework.tar.zst"), *rels]).returncode == 0
    h = subprocess.run(["sha256sum", "framework.tar.zst"], cwd=d, capture_output=True, text=True).stdout
    (root / "usr/share/sunshine/integrity/ROOT.sha256").write_text(h)
    return d / "framework.tar.zst"


def test_fallback_payload_when_cache_is_gone(fake):
    root, env, _ = fake
    shutil.rmtree(root / "var/cache/pacman/pkg")
    make_payload(root, "usr/lib/sunshine/common.sh")
    (root / "usr/lib/sunshine/common.sh").unlink()
    r = heal(env, "repair")
    assert r.returncode == 0 and "fallback payload" in r.stdout


def test_second_payload_copy_survives_damage_to_usr_share(fake):
    root, env, _ = fake
    shutil.rmtree(root / "var/cache/pacman/pkg")
    t = make_payload(root, "usr/lib/sunshine/ui.sh")
    (root / "var/lib/sunshine/fallback").mkdir(parents=True)
    shutil.copy(t, root / "var/lib/sunshine/fallback/framework.tar.zst")
    t.unlink()
    (root / "usr/lib/sunshine/ui.sh").unlink()
    r = heal(env, "repair")
    assert r.returncode == 0 and "second fallback copy" in r.stdout


def test_a_payload_that_does_not_match_root_hash_is_refused(fake):
    root, env, _ = fake
    shutil.rmtree(root / "var/cache/pacman/pkg")
    t = make_payload(root, "usr/lib/sunshine/common.sh")
    (root / "usr/lib/sunshine/common.sh").unlink()
    t.write_bytes(t.read_bytes() + b"tamper")
    r = heal(env, "repair", "--json")
    assert r.returncode == 1 and json.loads(r.stdout)["failed"] == ["usr/lib/sunshine/common.sh"]
    assert not (root / "usr/lib/sunshine/common.sh").exists()


def test_a_member_with_the_wrong_hash_is_never_used(fake):
    root, env, _ = fake
    shutil.rmtree(root / "var/cache/pacman/pkg")
    (root / "usr/lib/sunshine/common.sh").write_text("evil\n")
    make_payload(root, "usr/lib/sunshine/common.sh")
    (root / "usr/lib/sunshine/common.sh").unlink()
    assert heal(env, "repair").returncode == 1
    assert not (root / "usr/lib/sunshine/common.sh").exists()


def test_offline_payload_is_the_last_source(fake):
    root, env, tmp = fake
    payload = tmp / "payload"
    payload.mkdir()
    shutil.move(str(root / "var/cache/pacman/pkg/sunshine-base-1-1-any.pkg.tar.zst"), payload)
    (root / "usr/bin/sunshine-x").unlink()
    r = heal({**env, "SUNSHINE_PAYLOAD": str(payload)}, "repair")
    assert r.returncode == 0 and "offline payload" in r.stdout


def test_fast_verify_sees_size_full_verify_sees_content(fake):
    root, env, _ = fake
    f = root / "usr/lib/sunshine/ui.sh"
    f.write_text("# xx\n")  # same size as "# ui\n"
    assert heal(env, "verify").returncode == 0
    assert heal(env, "verify", "--full").returncode == 1
    f.write_text("longer content\n")
    assert heal(env, "verify").returncode == 1


def test_config_files_are_reported_never_overwritten(fake):
    root, env, _ = fake
    (root / "etc/sunshine/x.conf").write_text("a=2\n")
    assert heal(env, "verify", "--full").returncode == 0
    assert heal(env, "repair").returncode == 0 and (root / "etc/sunshine/x.conf").read_text() == "a=2\n"


def test_no_manifest_exit_3(tmp_path):
    assert heal({"SUN_ROOT": str(tmp_path)}, "verify").returncode == 3


def test_dry_run_changes_nothing(fake):
    root, env, _ = fake
    (root / "usr/lib/sunshine/ui.sh").unlink()
    assert "would restore" in heal(env, "repair", "--dry-run").stdout
    assert not (root / "usr/lib/sunshine/ui.sh").exists()


def test_repair_one_path_only(fake):
    root, env, _ = fake
    (root / "usr/lib/sunshine/ui.sh").unlink()
    (root / "usr/lib/sunshine/common.sh").unlink()
    assert heal(env, "repair", "--quiet", "--path", "usr/lib/sunshine/ui.sh").returncode == 0
    assert (root / "usr/lib/sunshine/ui.sh").exists() and not (root / "usr/lib/sunshine/common.sh").exists()


def test_preflight_names_the_package_and_restores_files(fake):
    root, env, _ = fake
    d = root / "usr/share/sunshine/tools.d"
    d.mkdir(parents=True)
    (d / "demo.toml").write_text('commands = ["no-such-cmd-xyz=fantasy-pkg"]\nfiles = ["usr/lib/sunshine/common.sh"]\n')
    (root / "usr/lib/sunshine/common.sh").unlink()
    r = heal(env, "preflight", "demo", "--json")
    j = json.loads(r.stdout)
    assert r.returncode == 1 and "fantasy-pkg" in j["problems"][0] and len(j["problems"]) == 1
    assert (root / "usr/lib/sunshine/common.sh").exists(), "a missing file is restored by preflight"


def test_status_json_and_manual(fake):
    assert json.loads(heal(fake[1], "status", "--json").stdout)["manifests"] == 1
    assert "pacman -U" in heal(fake[1], "manual").stdout


def test_auto_respects_care_conf(fake):
    root, env, _ = fake
    (root / "usr/lib/sunshine/ui.sh").unlink()
    (root / "etc/sunshine/care.conf").write_text("[automation]\nauto_selfheal = off\n")
    heal(env, "auto", "--quiet")
    assert not (root / "usr/lib/sunshine/ui.sh").exists()
    (root / "etc/sunshine/care.conf").write_text("[automation]\nauto_selfheal = on\n")
    heal(env, "auto", "--quiet")
    assert (root / "usr/lib/sunshine/ui.sh").exists()


TOOL = '#!/usr/bin/env bash\n. "$(dirname "$(readlink -f "$0")")/../lib/sunshine/bootstrap.sh"\nsc_need common.sh\necho fine\n'


def mktool(root):
    libdir = root / "usr/lib/sunshine"
    shutil.copy(LIB / "bootstrap.sh", libdir / "bootstrap.sh")
    t = root / "usr/bin/sunshine-t"
    t.write_text(TOOL)
    t.chmod(0o755)
    (libdir / "common.sh").unlink()
    return t, libdir


def test_bootstrap_restores_a_missing_library_through_selfheal(fake):
    root, env, _ = fake
    shutil.copy(BIN / "sunshine-selfheal", root / "usr/bin/sunshine-selfheal")
    t, libdir = mktool(root)
    r = sh("bash", t, env={**env, "PATH": f"{root}/usr/bin:{os.environ['PATH']}"})
    assert r.stdout.strip() == "fine" and (libdir / "common.sh").exists()


def test_bootstrap_embedded_repair_without_selfheal(fake):
    root, env, _ = fake
    shutil.rmtree(root / "var/cache/pacman/pkg")
    make_payload(root, "usr/lib/sunshine/common.sh")
    t, libdir = mktool(root)
    r = sh("bash", t, env={**env, "PATH": "/usr/bin:/bin"})
    assert r.stdout.strip() == "fine" and (libdir / "common.sh").exists()


def test_bootstrap_exit_4_with_commands_and_no_no_such_file(fake):
    root, env, tmp = fake
    t, _ = mktool(root)
    # The test is about a system where selfheal is missing too; shield it from an installed copy on the host.
    bin = tmp / "no-selfheal"
    bin.mkdir()
    stub = bin / "sunshine-selfheal"
    stub.write_text("#!/bin/sh\nexit 1\n")
    stub.chmod(0o755)
    r = sh("bash", t, env={**env, "PATH": f"{bin}:/usr/bin:/bin"})
    assert r.returncode == 4 and "pacman -S sunshine-base" in r.stderr and "No such file" not in r.stderr


def test_common_sh_brings_back_its_companions(fake):
    root, env, _ = fake
    shutil.copy(BIN / "sunshine-selfheal", root / "usr/bin/sunshine-selfheal")
    t, libdir = mktool(root)
    (libdir / "ui.sh").unlink()
    r = sh("bash", t, env={**env, "PATH": f"{root}/usr/bin:{os.environ['PATH']}"})
    assert r.stdout.strip() == "fine" and (libdir / "ui.sh").exists() and (libdir / "common.sh").exists()


def test_sc_require_names_the_package(fake):
    root, env, _ = fake
    shutil.copy(LIB / "bootstrap.sh", root / "usr/lib/sunshine/bootstrap.sh")
    r = sh("bash", "-c", f". {root}/usr/lib/sunshine/bootstrap.sh; sc_require no-such-cmd-xyz fantasy-pkg", env={**env, "PATH": "/usr/bin:/bin"})
    assert r.returncode == 1 and "fantasy-pkg" in r.stderr


@pytest.mark.parametrize("tool", sorted(p.name for p in BIN.glob("sunshine-*") if "lib/sunshine/bootstrap.sh" in p.read_text()))
def test_every_tool_with_the_stub_exits_4_not_no_such_file(tool, tmp_path):
    """The owner's bug: a tool whose library is missing must say what to do, never 'No such file'."""
    text = (BIN / tool).read_text()
    if "sudo" in text[: text.index("lib/sunshine/bootstrap.sh")]:
        pytest.skip("escalates before it sources; the stub is checked by test_existing_hooks_are_wrapped (not run: it would call sudo)")
    (tmp_path / "bin").mkdir()
    shutil.copy(BIN / tool, tmp_path / "bin" / tool)
    r = sh("bash", tmp_path / "bin" / tool, "--help", env={"PATH": "/usr/bin:/bin", "SUNSHINE_LIB": str(tmp_path / "no-lib")})   # the fallback dir must not find the host's own
    assert "No such file" not in r.stderr
    assert r.returncode == (0 if tool == "sunshine-nvidia-initramfs" else 4) and "pacman -S sunshine-base" in r.stderr   # that one is a hook: it never fails a transaction


def hook(env, *a, inp=None):
    return sh(LIB / "hook-run", *a, env=env, inp=inp)


def test_hook_switches(fake):
    root, env, _ = fake
    assert hook(env, "--status", "post-state").returncode == 0
    assert hook(env, "--disable", "post-state").returncode == 0
    assert hook(env, "--status", "post-state").returncode == 1
    assert "off" in hook(env, "--list").stdout
    hook(env, "--enable", "post-state")
    assert hook(env, "--status", "post-state").returncode == 0
    assert (root / "etc/sunshine/care.conf").read_text().count("post-state") == 1
    assert hook(env, "--enable", "nonsense").returncode == 2


def test_hook_run_never_fails_and_journals(fake):
    root, env, _ = fake
    j = root / "var/lib/sunshine/care/journal/hooks.jsonl"
    r = hook(env, "post-state", "--", "false")
    assert r.returncode == 0 and "the transaction goes on" in r.stderr
    assert "hook-failed" in j.read_text() and "post-state" in (root / "run/sunshine/hook-failures").read_text()
    assert hook(env, "post-state", "--", "nonexistent-cmd-xyz").returncode == 0
    assert hook(env, "no-such-id", "--", "true").returncode == 0
    hook(env, "--disable", "post-state")
    assert hook(env, "post-state", "--", "echo", "ran").stdout == ""
    assert hook({**env, "SUNSHINE_NO_HOOKS": "1"}, "readonly", "--", "echo", "ran").stdout == ""


def test_hook_timeout_kills_a_hung_command(fake):
    r = hook(fake[1], "--timeout", "1", "post-state", "--", "sleep", "30")
    assert r.returncode == 0 and "failed" in r.stderr


def test_core_hook_ignores_its_switch_and_stdin_is_not_read(fake):
    root, env, _ = fake
    hook(env, "--disable", "readonly")
    assert hook(env, "--core", "readonly", "--", "echo", "ran").stdout.strip() == "ran"
    assert hook(env, "readonly", "--", "echo", "ran").stdout == ""
    assert hook(env, "--core", "readonly", "--", "cat", inp="secret").stdout == ""


def test_partial_guard_warns_but_never_fails(fake):
    root, env, _ = fake
    r = hook({**env, "SUN_PENDING": "glibc 1 -> 2\nfoo 1 -> 2\n"}, "--stdin", "--builtin", "partial-upgrade-guard", inp="foo\n")
    assert r.returncode == 0 and "1 installed package" in r.stderr
    assert "partial-upgrade" in (root / "var/lib/sunshine/care/journal/hooks.jsonl").read_text()
    r = hook({**env, "SUN_PENDING": "foo 1 -> 2\n"}, "--stdin", "--builtin", "partial-upgrade-guard", inp="foo\n")
    assert r.returncode == 0 and r.stderr == ""
    hook(env, "--disable", "partial-upgrade-guard")
    assert hook({**env, "SUN_PENDING": "x 1 -> 2"}, "--stdin", "--builtin", "partial-upgrade-guard", inp="y\n").stderr == ""


def test_post_state_and_restart_check(fake):
    root, env, _ = fake
    care = root / "var/lib/sunshine/care"
    assert hook(env, "--stdin", "--builtin", "post-state", inp="linux\nfoo\n").returncode == 0
    assert json.loads((care / "last-transaction.json").read_text())["packages"] == ["linux", "foo"]
    hook(env, "--stdin", "--builtin", "post-restart-check", inp="linux\nfoo\n")
    r = json.loads((care / "restart.json").read_text())
    assert r["reboot"] is True and r["reasons"] == ["linux"]
    r = hook(env, "--stdin", "--builtin", "post-restart-check", inp="foo\n")
    assert json.loads((care / "restart.json").read_text())["reboot"] is False
    assert r.returncode == 0 and r.stderr == ""   # an ordinary transaction is not a hook failure
    assert "post-restart-check: exit" not in (root / "var/lib/sunshine/care/journal/hooks.jsonl").read_text()
    hook(env, "--builtin", "care-boot-ok")
    assert (care / "boot-ok").exists()
    hook(env, "--builtin", "care-boot")
    assert not (care / "boot-ok").exists()


def test_bootguard_status_json_is_the_read_only_boot_counter(tmp_path):
    (tmp_path / "boot/efi/sunshine").mkdir(parents=True)
    r = sh(BIN / "sunshine-bootguard", "status", "--json", env={"SUNSHINE_ROOT": str(tmp_path)})
    j = json.loads(r.stdout)
    assert set(j) == {"state", "tries", "last_good", "rollback_available"} and j["state"] == "off" and j["tries"] == 0 and j["rollback_available"] is False
    (tmp_path / "fake-slot").mkdir()
    assert json.loads(sh(BIN / "sunshine-bootguard", "status", "--json", env={"SUNSHINE_ROOT": str(tmp_path)}).stdout)["rollback_available"] is True


def test_unattended_update_switch_writes_the_care_conf_update_section(fake):
    root, env, _ = fake
    conf = root / "etc/sunshine/care.conf"
    conf.write_text("[automation]\nx = on\n[notify]\nlevel = all\n")
    assert hook(env, "--enable", "update-unattended").returncode == 0
    t = conf.read_text()
    assert "[update]\nunattended = on" in t and "level = all" in t
    hook(env, "--disable", "update-unattended")
    t = conf.read_text()
    assert t.count("unattended") == 2 and "unattended = off" in t and "unattended = on" not in t
    assert hook(env, "--status", "update-unattended").returncode == 1


def test_events_are_json_lines(fake):
    root, env, _ = fake
    hook(env, "--event", "x", 'say "hi"')
    assert json.loads(hook(env, "--events", "1").stdout)["msg"] == 'say "hi"'


def test_selfheal_messages_are_translated(fake):
    root, env, _ = fake
    (root / "usr/share/sunshine/i18n").mkdir(parents=True)
    (root / "usr/share/sunshine/i18n/uk.tsv").write_text("nothing to repair\tнічого ремонтувати\n")
    assert "нічого ремонтувати" in heal({**env, "LANG": "uk_UA.UTF-8"}, "repair").stdout


def test_every_hook_and_unit_id_is_in_the_catalogue():
    ids = set(re.search(r'IDS="([^"]*)"', (LIB / "hook-run").read_text()).group(1).split())
    toml = tomllib.loads((SHARE / "automation.d/framework.toml").read_text())
    used = {h["id"] for h in toml["hook"]} | {u["id"] for u in toml["unit"]}
    for h in (ROOT / "overlay/system/usr/share/libalpm/hooks").glob("*.hook"):
        used |= set(re.findall(r"hook-run (?:--\S+ (?:\d+ )?)*([a-z-]+) --", h.read_text()))
    assert used <= ids, used - ids


def test_generated_hooks_and_units(tmp_path):
    assert subprocess.run([ROOT / "tools/gen-automation.py", SHARE / "automation.d", tmp_path]).returncode == 0
    hooks = {p.name: p.read_text() for p in (tmp_path / "usr/share/libalpm/hooks").glob("*.hook")}
    g = hooks["05-sunshine-care-partial-upgrade-guard.hook"]
    assert "NeedsTargets" in g and "hook-run --stdin" in g and "AbortOnFail" not in g
    assert "SUN_OFFLINE=1" in hooks["93-sunshine-care-post-selfheal.hook"]
    sd = tmp_path / "usr/lib/systemd/system"
    for n in ("light", "deep"):
        assert (sd / f"sunshine-care-{n}.timer").read_text().count("Persistent=true") == 1
        assert (sd / "timers.target.wants" / f"sunshine-care-{n}.timer").is_symlink()
    assert "--timeout 3600" in (sd / "sunshine-care-deep.service").read_text()
    assert "PathChanged=/usr/lib/sunshine" in (sd / "sunshine-care-selfheal.path").read_text()
    assert (sd / "graphical.target.wants/sunshine-care-boot-ok.service").is_symlink()
    for f in list(sd.glob("*.service")) + list((tmp_path / "usr/share/libalpm/hooks").glob("*.hook")):
        assert "/usr/lib/sunshine/hook-run" in f.read_text(), f.name


def test_existing_hooks_are_wrapped_and_stage_base_wires_everything():
    for h in (ROOT / "overlay/system/usr/share/libalpm/hooks").glob("*.hook"):
        t = h.read_text()
        if "/usr/bin/sync" not in t:
            assert "hook-run" in t, f"{h.name} can still fail a transaction"
    stage = (ROOT / "tools/stage-base.sh").read_text()
    for needle in (" selfheal;", "bootstrap.sh", "hook-run", 'make-manifest.sh" sunshine-base', 'make-manifest.sh" --root', "gen-automation.py", "framework.tar.zst"):
        assert needle in stage, needle


def test_make_manifest_refuses_odd_paths(tmp_path):
    (tmp_path / "usr").mkdir()
    (tmp_path / "usr/a b").write_text("x")
    assert sh(ROOT / "tools/make-manifest.sh", "p", tmp_path).returncode == 1


def test_hook_run_does_nothing_without_the_sunshine_marker(fake):
    root, env, _ = fake
    (root / "var/lib/sunshine/flavor").unlink()
    r = hook(env, "--core", "readonly", "--", "sh", "-c", f"echo ran > {root}/ran")
    assert r.returncode == 0 and not (root / "ran").exists()


# ---- 2026-12-30: 0.9-108 -> 0.9-109. The care path unit started sunshine-selfheal while pacman was still unpacking: /usr/bin already had the new files, the manifest
# (usr/share) still the old one, so selfheal "restored" 18 files back to 108 from the cache.

def install_version_b(root, tmp_path):
    """what the transaction does to the fake root: new ui.sh, new manifest, and the new package in the cache"""
    tree = tmp_path / "tree-b"
    for rel, (txt, mode) in FILES.items():
        f = tree / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("# ui B\n" if rel.endswith("ui.sh") else txt)
        f.chmod(mode)
    assert sh(ROOT / "tools/make-manifest.sh", "sunshine-base", tree).returncode == 0
    subprocess.run(["tar", "--zstd", "-C", str(tree), "-cf", str(root / "var/cache/pacman/pkg/sunshine-base-1-2-any.pkg.tar.zst"), "usr", "etc"], check=True)
    os.utime(root / "var/cache/pacman/pkg/sunshine-base-1-2-any.pkg.tar.zst", None)
    return tree


def test_auto_waits_for_a_running_pacman_transaction(fake):
    import time
    root, env, tmp_path = fake
    lock = root / "var/lib/pacman/db.lck"
    lock.parent.mkdir(parents=True)
    lock.write_text("")
    tree = install_version_b(root, tmp_path)                       # packages are ready, nothing unpacked yet
    (root / "usr/lib/sunshine/ui.sh").write_text("# ui B\n")        # usr/bin and usr/lib are unpacked first ...
    p = subprocess.Popen([str(BIN / "sunshine-selfheal"), "auto"], env={**os.environ, **env, "SUN_LOCK_POLL": "1"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2.5)                                                 # ... a run that starts now sees a new file against the old manifest
    shutil.copy(tree / "usr/share/sunshine/integrity/sunshine-base.manifest", root / "usr/share/sunshine/integrity/sunshine-base.manifest.new")
    os.replace(root / "usr/share/sunshine/integrity/sunshine-base.manifest.new", root / "usr/share/sunshine/integrity/sunshine-base.manifest")
    lock.unlink()                                                   # transaction done
    out, err = p.communicate(timeout=60)
    assert p.returncode == 0, err
    assert (root / "usr/lib/sunshine/ui.sh").read_text() == "# ui B\n", "selfheal put the old version back"
    assert "restored" not in out


def test_auto_gives_up_while_pacman_is_stuck_and_repairs_nothing(fake):
    root, env, _ = fake
    lock = root / "var/lib/pacman/db.lck"
    lock.parent.mkdir(parents=True)
    lock.write_text("")
    (root / "usr/lib/sunshine/ui.sh").write_text("broken\n")
    r = heal({**env, "SUN_LOCK_WAIT": "2", "SUN_LOCK_POLL": "1"}, "auto")
    assert r.returncode == 0 and (root / "usr/lib/sunshine/ui.sh").read_text() == "broken\n"
    assert "selfheal-skipped" in (root / "var/lib/sunshine/care/journal/selfheal.jsonl").read_text()


def test_repair_rescans_when_a_manifest_changes_under_it(fake):
    root, env, tmp_path = fake
    tree = install_version_b(root, tmp_path)
    swap = tmp_path / "swap.sh"
    swap.write_text(f'cp {tree}/usr/lib/sunshine/ui.sh {root}/usr/lib/sunshine/ui.sh\n'
                    f'cp {tree}/usr/share/sunshine/integrity/sunshine-base.manifest {root}/usr/share/sunshine/integrity/m.new && mv {root}/usr/share/sunshine/integrity/m.new {root}/usr/share/sunshine/integrity/sunshine-base.manifest\n')
    (root / "usr/lib/sunshine/ui.sh").write_text("broken\n")       # the scan finds this file broken against manifest A
    r = heal({**env, "SUN_AFTER_SCAN": f"bash {swap}"}, "repair")  # ... then the transaction lands
    assert r.returncode == 0, r.stderr
    assert (root / "usr/lib/sunshine/ui.sh").read_text() == "# ui B\n"
    assert "selfheal-rescan" in (root / "var/lib/sunshine/care/journal/selfheal.jsonl").read_text()
    assert heal(env, "verify").returncode == 0
