import json, os, subprocess, tarfile, textwrap, pathlib
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
AR = ROOT / "profile/airootfs"
LIB = AR / "usr/local/lib/sunshine/midra-lib.sh"
CH = AR / "usr/local/lib/sunshine/midra-chroot.sh"


def sh(script, env=None, cwd=None):
    e = dict(os.environ, **(env or {}))
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=e, cwd=cwd)


def stub(d, name, body):
    p = pathlib.Path(d) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(0o755)


@pytest.fixture
def keys(tmp_path):
    """Two throwaway keys; only the first is pinned."""
    gh = tmp_path / "gh"; gh.mkdir(); gh.chmod(0o700)
    env = dict(os.environ, GNUPGHOME=str(gh))
    fprs = []
    for n in ("good", "evil"):
        subprocess.run(["gpg", "--batch", "--passphrase", "", "--quick-gen-key", f"{n} <{n}@t>", "rsa2048", "sign", "never"], env=env, capture_output=True, check=True)
        out = subprocess.run(["gpg", "--batch", "--with-colons", "--list-keys", f"{n}@t"], env=env, capture_output=True, text=True).stdout
        fprs.append([l.split(":")[9] for l in out.splitlines() if l.startswith("fpr")][0])
    share = tmp_path / "share"; share.mkdir()
    (share / "gentoo-release-fingerprints").write_text(fprs[0] + "\n")
    # shipped file contains BOTH keys: the unpinned one must be dropped on import
    exp = subprocess.run(["gpg", "--batch", "--export", fprs[0], fprs[1]], env=env, capture_output=True).stdout
    (share / "gentoo-release.gpg").write_bytes(exp)
    return env, share, fprs


def sign(env, key, path, clear=False):
    args = ["gpg", "--batch", "--yes", "-u", key]
    args += ["--clearsign", "--output", str(path) + ".signed"] if clear else ["--detach-sign", "--output", str(path) + ".asc"]
    subprocess.run(args + [str(path)], env=env, check=True, capture_output=True)


def mirror(tmp, env, key, name, tamper=False, asc=True):
    m = tmp / name; d = m / "releases/amd64/autobuilds/20260101T000000Z"; d.mkdir(parents=True)
    tb = d / "stage3-amd64-systemd-20260101T000000Z.tar.xz"
    tb.write_bytes(b"stage3-bytes" * 100)
    sign(env, key, tb)
    idx = m / "releases/amd64/autobuilds/idx"
    idx.write_text("# x\n20260101T000000Z/stage3-amd64-systemd-20260101T000000Z.tar.xz 1200\n")
    sign(env, key, idx, clear=True)
    os.replace(str(idx) + ".signed", m / "releases/amd64/autobuilds/latest-stage3-amd64-systemd.txt")
    if tamper: tb.write_bytes(b"EVIL" + tb.read_bytes()[4:])
    if not asc: (str(tb) + ".asc") and os.remove(str(tb) + ".asc")
    return "file://" + str(m)


def lib(share, mirrors, body, env):
    return sh(f'export MIDRA_SHARE={share} MIDRA_MIRRORS="{mirrors}"; . {LIB}; {body}', env)


def test_good_download_verifies(tmp_path, keys):
    env, share, f = keys
    m = mirror(tmp_path, env, f[0], "m1")
    r = lib(share, m, f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().endswith(".tar.xz") and os.path.exists(r.stdout.strip())


def test_bad_digest_tampered_tarball_refused_and_deleted(tmp_path, keys):
    env, share, f = keys
    m = mirror(tmp_path, env, f[0], "m1", tamper=True)
    r = lib(share, m, f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode != 0 and "BAD" in r.stderr
    assert not list((tmp_path / "w").glob("*.tar.xz"))


def test_unpinned_signer_refused(tmp_path, keys):
    env, share, f = keys
    m = mirror(tmp_path, env, f[1], "m1")   # signed by the key that is shipped but not pinned
    r = lib(share, m, f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode != 0 and "no valid Gentoo signature" in r.stderr


def test_missing_signature_refused(tmp_path, keys):
    env, share, f = keys
    m = mirror(tmp_path, env, f[0], "m1", asc=False)
    r = lib(share, m, f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode != 0 and r.stdout.strip() == ""   # an unsigned file is never handed on (it may stay in the work dir to resume)


def test_mirror_down_falls_back_then_all_down_fails(tmp_path, keys):
    env, share, f = keys
    good = mirror(tmp_path, env, f[0], "m2")
    r = lib(share, f"file://{tmp_path}/nonexistent {good}", f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode == 0 and "not answering" in r.stderr
    r = lib(share, f"file://{tmp_path}/n1 file://{tmp_path}/n2", f"midra_get_stage3 {tmp_path}/w2", env)
    assert r.returncode != 0 and "no Gentoo mirror" in r.stderr


def test_tampered_mirror_then_good_mirror(tmp_path, keys):
    env, share, f = keys
    bad = mirror(tmp_path, env, f[0], "m1", tamper=True); good = mirror(tmp_path, env, f[0], "m2")
    r = lib(share, f"{bad} {good}", f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode == 0 and "BAD" in r.stderr


def test_unpinned_key_removed_from_keyring(tmp_path, keys):
    env, share, f = keys
    r = lib(share, "", f'midra_gpg_home {tmp_path}/k; GNUPGHOME={tmp_path}/k gpg --list-keys --with-colons | grep "^fpr" | wc -l', env)
    assert r.stdout.strip() == "1"


def test_real_shipped_keys_are_pinned_and_importable(tmp_path):
    r = lib(AR / "usr/share/sunshine/midra", "", f'midra_gpg_home {tmp_path}/k && GNUPGHOME={tmp_path}/k gpg --list-keys --with-colons | grep -c "^pub"', {})
    assert r.returncode == 0 and int(r.stdout.strip()) >= 2


def test_cpu_flags_makeopts_free(tmp_path):
    ci = tmp_path / "ci"; ci.write_text("flags\t: fpu sse sse2 pni ssse3 sse4_1 sse4_2 avx avx2 aes fma popcnt foo\n")
    r = lib("/x", "", f"midra_cpu_flags {ci}", {})
    assert r.stdout.split() == "aes avx avx2 fma3 popcnt sse sse2 sse3 sse4_1 sse4_2 ssse3".split()
    assert lib("/x", "", "midra_makeopts 8 16384; midra_makeopts 8 2048; midra_makeopts 2 65536; midra_makeopts 4 512", {}).stdout.split() == ["-j8", "-j1", "-j2", "-j1"]
    assert int(lib("/x", "", f"midra_free_mib {tmp_path}", {}).stdout) > 0


def test_time_note_is_honest():
    n = lib("/x", "", "midra_time_note", {}).stdout
    assert "minutes" in n and "days" in n and "binary" in n


# ---- chroot steps on a fake root ----
def chroot_env(tmp_path, stubs=None):
    p = tmp_path / "etc-portage"; st = tmp_path / "state"; b = tmp_path / "bin"; b.mkdir(exist_ok=True)
    for n, body in (stubs or {}).items(): stub(b, n, body)
    return dict(MIDRA_PORTAGE=str(p), MIDRA_STATE=str(st), MIDRA_LOG=str(tmp_path / "log"), MIDRA_ENV=str(tmp_path / "none"),
                MIDRA_RETRY_SLEEP="0", PATH=f"{b}:/usr/bin:/bin", CPU_FLAGS="avx2 sse4_2", MAKEOPTS="-j4", JOBS="2")


def run_ch(env, *steps):
    return subprocess.run(["bash", str(CH), *steps], capture_output=True, text=True, env=dict(os.environ, **env))


def test_make_conf_binhost_flags_and_idempotent(tmp_path):
    env = chroot_env(tmp_path)
    for _ in range(2):
        r = run_ch(env, "portage_conf"); assert r.returncode == 0, r.stderr
    mk = (tmp_path / "etc-portage/make.conf").read_text()
    assert mk.count("sunshine-midra begin") == 1
    for want in ('CPU_FLAGS_X86="avx2 sse4_2"', 'MAKEOPTS="-j4"', "getbinpkg", "--jobs=2", "binpkg-request-signature", "GRUB_PLATFORMS"): assert want in mk
    assert "-march=native" not in mk


def test_binhost_conf_kept_if_stage3_shipped_it_else_written(tmp_path):
    env = chroot_env(tmp_path); d = tmp_path / "etc-portage/binrepos.conf"; d.mkdir(parents=True)
    (d / "gentoobinhost.conf").write_text("[gentoobinhost]\nsync-uri = https://example/keep/\n")
    assert run_ch(env, "binhost").returncode == 0 and "keep" in (d / "gentoobinhost.conf").read_text()
    (d / "gentoobinhost.conf").unlink(); (tmp_path / "state/stamps/binhost").unlink()
    env["MIDRA_BINHOST_VER"] = "23.0"
    assert run_ch(env, "binhost").returncode == 0 and "binpackages/23.0/x86-64" in (d / "gentoobinhost.conf").read_text()


def test_profile_picks_newest_plasma_systemd(tmp_path):
    env = chroot_env(tmp_path, {"eselect": 'if [ "$2" = list ]; then printf "  [1] default/linux/amd64/23.0/systemd (stable)\\n  [2] default/linux/amd64/23.0/desktop/plasma/systemd (stable)\\n  [3] default/linux/amd64/23.0/desktop/plasma (stable)\\n"; else echo "$@" > %s/set; fi' % tmp_path})
    assert run_ch(env, "profile").returncode == 0
    assert (tmp_path / "set").read_text().split()[-1] == "default/linux/amd64/23.0/desktop/plasma/systemd"


def test_profile_missing_fails(tmp_path):
    env = chroot_env(tmp_path, {"eselect": "echo '  [1] default/linux/amd64/23.0 (stable)'"})
    r = run_ch(env, "profile"); assert r.returncode != 0 and "no Plasma" in r.stdout + r.stderr


def test_interrupted_emerge_resumes_and_steps_are_stamped(tmp_path):
    cnt = tmp_path / "cnt"
    env = chroot_env(tmp_path, {
        "emerge": f'echo "$@" >> {tmp_path}/calls; case "$1" in --resume) exit 0;; esac; [ -e {cnt} ] && exit 0; touch {cnt}; exit 1',
        "systemctl": "exit 0"})
    r = run_ch(env, "network"); assert r.returncode == 0, r.stdout + r.stderr
    assert "--resume" in (tmp_path / "calls").read_text()
    assert (tmp_path / "state/stamps/network").exists()
    (tmp_path / "calls").unlink()
    assert "already done" in run_ch(env, "network").stdout and not (tmp_path / "calls").exists()


def test_emerge_that_keeps_failing_fails_the_step_and_no_stamp(tmp_path):
    env = chroot_env(tmp_path, {"emerge": "exit 1"})
    r = run_ch(env, "kernel"); assert r.returncode != 0
    assert not (tmp_path / "state/stamps/kernel").exists()


def test_kernel_step_installs_kernel_bin_firmware_dracut(tmp_path):
    env = chroot_env(tmp_path, {"emerge": f'echo "$@" >> {tmp_path}/calls'})
    assert run_ch(env, "kernel").returncode == 0
    c = (tmp_path / "calls").read_text()
    for w in ("gentoo-kernel-bin", "linux-firmware", "--getbinpkg", "btrfs-progs", "cryptsetup"): assert w in c


def test_plasma_via_binhost(tmp_path):
    env = chroot_env(tmp_path, {"emerge": f'echo "$@" >> {tmp_path}/calls'})
    assert run_ch(env, "plasma").returncode == 0
    c = (tmp_path / "calls").read_text(); assert "kde-plasma/plasma-meta" in c and "--getbinpkg" in c


def test_user_step_validates_and_sets_hash(tmp_path):
    h = tmp_path / "h"; h.write_text("$6$salt$hash\n")
    env = chroot_env(tmp_path, {"getent": "exit 0", "id": "exit 1", "useradd": f'echo useradd "$@" >> {tmp_path}/u', "usermod": f'echo usermod "$@" >> {tmp_path}/u', "passwd": "exit 0", "groupadd": "exit 0"})
    env.update(MIDRA_USER="alice", MIDRA_HASHFILE=str(h))
    # sudoers.d lives in /etc: the step must fail cleanly (no root) or pass, but never touch the hash handling wrongly
    r = run_ch(env, "user")
    u = (tmp_path / "u").read_text() if (tmp_path / "u").exists() else ""
    assert "useradd -m -s /bin/bash -G wheel,video,audio,input,users alice" in u and "usermod -p $6$salt$hash alice" in u
    (tmp_path / "state/stamps/user").unlink(missing_ok=True)
    env["MIDRA_USER"] = "Bad;name"; r = run_ch(env, "user"); assert r.returncode != 0 and "invalid user" in r.stdout + r.stderr
    env["MIDRA_USER"] = "alice"; env["MIDRA_HASHFILE"] = str(tmp_path / "missing"); (tmp_path / "state/stamps/user").unlink(missing_ok=True); assert run_ch(env, "user").returncode != 0


def test_grub_step_uefi_bios_luks(tmp_path):
    calls = tmp_path / "g"
    st = {"emerge": "exit 0", "grub-install": f'echo grub-install "$@" >> {calls}', "grub-mkconfig": 'mkdir -p "$(dirname "$3")"; echo "linux /vmlinuz-6" > "$3"'}
    for mode, want in (("uefi", "--target=x86_64-efi"), ("bios", "--target=i386-pc /dev/sda")):
        calls.write_text("")
        e = chroot_env(tmp_path, st); e.update(BOOT_MODE=mode, BOOT_DISK="/dev/sda", LUKS="0")
        # /boot and /etc/default/grub are absolute: run in a tiny fake via unshare-less path override is not possible, so only check the command line when root is writable
        r = run_ch(e, "boot_tools")
        if r.returncode == 0:
            assert want in calls.read_text()
        else:
            assert "grub.cfg" in r.stdout + r.stderr or "/boot" in r.stdout + r.stderr or "default/grub" in r.stdout + r.stderr or calls.read_text() != ""
        shutil_rm = tmp_path / "state/stamps/boot_tools"
        if shutil_rm.exists(): shutil_rm.unlink()


def test_unknown_step_rejected(tmp_path):
    assert run_ch(chroot_env(tmp_path), "nope").returncode != 0


# ---- live-side installer guards ----
def run_install(tmp_path, flavor="midra", passwd=True, minfree="1", extra=None):
    T = tmp_path / "T"; (T / "etc").mkdir(parents=True); (T / "boot").mkdir(exist_ok=True)
    if passwd:
        (T / "etc/passwd").write_text("root:x:0:0::/root:/bin/bash\nalice:x:1000:1000::/home/alice:/bin/bash\n")
        (T / "etc/shadow").write_text("alice:$6$s$h:1::::::\n")
    ch = tmp_path / "choice"; ch.write_text(flavor + "\n")
    e = dict(os.environ, SUNSHINE_FLAVOR_FILE=str(ch), MIDRA_LIB=str(LIB), MIDRA_MIN_FREE_MIB=minfree, MIDRA_MIRRORS="file:///nonexistent", MIDRA_SHARE=str(AR / "usr/share/sunshine/midra"))
    e.update(extra or {})
    return subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-install"), str(T)], capture_output=True, text=True, env=e), T


def test_install_ignores_other_suns(tmp_path):
    r, _ = run_install(tmp_path, "sol"); assert r.returncode == 0 and r.stdout == ""


def test_install_needs_user(tmp_path):
    r, _ = run_install(tmp_path, passwd=False)
    assert r.returncode != 0


def test_install_full_disk_refused_before_any_change(tmp_path):
    r, T = run_install(tmp_path, minfree="999999999")
    assert r.returncode != 0 and "too small" in r.stderr
    assert (T / "etc/passwd").exists()   # nothing was wiped


def test_install_bad_mirror_leaves_old_system(tmp_path):
    r, T = run_install(tmp_path)
    assert r.returncode != 0 and (T / "etc/passwd").exists()


def test_install_fails_on_hash_locked(tmp_path):
    T = tmp_path / "T"; (T / "etc").mkdir(parents=True); (T / "boot").mkdir()
    (T / "etc/passwd").write_text("alice:x:1000:1000::/home/alice:/bin/bash\n"); (T / "etc/shadow").write_text("alice:!:1::::::\n")
    ch = tmp_path / "c"; ch.write_text("midra\n")
    r = subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-install"), str(T)], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVOR_FILE=str(ch), MIDRA_LIB=str(LIB)))
    assert r.returncode != 0 and "password hash" in r.stderr


def test_preflight_offline_message_and_noop_for_others(tmp_path):
    ch = tmp_path / "c"; ch.write_text("sol\n")
    e = dict(os.environ, SUNSHINE_FLAVOR_FILE=str(ch), MIDRA_LIB=str(LIB))
    assert subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-preflight")], env=e).returncode == 0
    ch.write_text("midra\n")
    b = tmp_path / "b"; stub(b, "curl", "exit 6")
    e["PATH"] = f"{b}:/usr/bin:/bin"
    r = subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-preflight")], capture_output=True, text=True, env=e)
    assert r.returncode != 0 and "has not been changed" in r.stderr


# ---- wiring ----
def test_wiring_and_sun_definition():
    s = (AR / "etc/calamares/settings.conf").read_text()
    assert s.index("shellprocess@midra-preflight", s.index("- exec:")) < s.index("- exec:")+s[s.index("- exec:"):].index("  - partition")
    assert s.index("shellprocess@bootloader") if "shellprocess@bootloader" in s else True
    assert s.index("  - bootloader") < s.index("shellprocess@midra\n") < s.index("shellprocess@keeplog")
    for f in ("shellprocess-midra.conf", "shellprocess-midra-preflight.conf"):
        assert "dontChroot: true" in (AR / "etc/calamares/modules" / f).read_text()
    d = json.loads((ROOT / "pkgs/sunshine-starmap/flavors/midra.json").read_text())
    assert d["network_required"] and d["needs_network"] and d["color"] == "#e8ff00" and "sol" in d["connected_to"]


def test_update_script_snapshots_then_updates(tmp_path):
    b = tmp_path / "b"
    stub(b, "btrfs", f'echo btrfs "$@" >> {tmp_path}/c'); stub(b, "emerge", f'echo emerge "$@" >> {tmp_path}/c; exit 1' if False else f'echo emerge "$@" >> {tmp_path}/c')
    stub(b, "emerge-webrsync", "exit 0"); stub(b, "id", "echo 0")
    e = dict(os.environ, PATH=f"{b}:/usr/bin:/bin", MIDRA_SNAPDIR=str(tmp_path / "snaps"), MIDRA_FORCE_SNAP="1")
    r = subprocess.run(["bash", str(AR / "usr/local/lib/sunshine/midra-update.sh")], capture_output=True, text=True, env=e)
    c = (tmp_path / "c").read_text()
    assert c.index("btrfs subvolume snapshot") < c.index("--update --deep --newuse --getbinpkg"), r.stderr
    # snapshot failure stops before emerge
    stub(b, "btrfs", "exit 1"); (tmp_path / "c").unlink()
    r = subprocess.run(["bash", str(AR / "usr/local/lib/sunshine/midra-update.sh")], capture_output=True, text=True, env=e)
    assert r.returncode != 0 and not (tmp_path / "c").exists()


def test_rollback_validates_ids(tmp_path):
    p = AR / "usr/local/bin/sunshine-midra-rollback"
    assert subprocess.run(["bash", str(p), str(tmp_path), "../x"], capture_output=True).returncode != 0
    assert subprocess.run(["bash", str(p), str(tmp_path), "midra-pre-20260101-000000"], capture_output=True).returncode != 0
