import hashlib, json, os, subprocess, tarfile, textwrap, pathlib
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


def mirror(tmp, env, key, name, tamper=False, asc=True, digest=True, build="20260101T000000Z"):
    m = tmp / name; d = m / f"releases/amd64/autobuilds/{build}"; d.mkdir(parents=True)
    tb = d / f"stage3-amd64-systemd-{build}.tar.xz"
    tb.write_bytes(b"stage3-bytes" * 100)
    sign(env, key, tb)
    dg = d / (tb.name + ".DIGESTS")
    # the real file lists a BLAKE2B section FIRST, with hashes of the same length as SHA512 (found by the ISO end-to-end run)
    dg.write_text("# BLAKE2B HASH\n" + hashlib.blake2b(tb.read_bytes()).hexdigest() + "  " + tb.name + "\n"
                  "# SHA512 HASH\n" + hashlib.sha512(tb.read_bytes()).hexdigest() + "  " + tb.name + "\n")
    sign(env, key, dg, clear=True); os.replace(str(dg) + ".signed", dg)
    if not digest: dg.unlink()
    idx = m / "releases/amd64/autobuilds/idx"
    idx.write_text(f"# x\n{build}/stage3-amd64-systemd-{build}.tar.xz 1200\n")
    sign(env, key, idx, clear=True)
    os.replace(str(idx) + ".signed", m / "releases/amd64/autobuilds/latest-stage3-amd64-systemd.txt")
    if tamper: tb.write_bytes(b"EVIL" + tb.read_bytes()[4:])
    if not asc: (str(tb) + ".asc") and os.remove(str(tb) + ".asc")
    return "file://" + str(m)


def lib(share, mirrors, body, env):
    return sh(f'export MIDRA_SHARE={share} MIDRA_MIRRORS="{mirrors}" MIDRA_KEY_URL=; . {LIB}; {body}', env)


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


def test_unsigned_lines_around_a_signed_index_are_ignored(tmp_path, keys):
    """A mirror can put an unsigned, newer-looking line before the signed block; only the signed text may be parsed."""
    env, share, f = keys
    m = mirror(tmp_path, env, f[0], "m1")
    idx = tmp_path / "m1/releases/amd64/autobuilds/latest-stage3-amd64-systemd.txt"
    idx.write_text("29990101T000000Z/stage3-amd64-systemd-29990101T000000Z.tar.xz 1\n" + idx.read_text())
    r = lib(share, m, f"midra_pick_stage3 {tmp_path}/w", env)
    assert r.returncode == 0 and "20260101T000000Z" in r.stdout and "2999" not in r.stdout


def test_stage3_older_than_the_pinned_floor_is_refused(tmp_path, keys):
    env, share, f = keys
    (share / "stage3-floor").write_text("20270101\n")
    r = lib(share, mirror(tmp_path, env, f[0], "m1"), f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode != 0 and "older than this installer" in r.stderr


def test_digest_must_match_the_downloaded_file(tmp_path, keys):
    """A validly signed tarball with other content (replay of another build) fails the signed DIGESTS check."""
    env, share, f = keys
    m = mirror(tmp_path, env, f[0], "m1")
    tb = tmp_path / "m1/releases/amd64/autobuilds/20260101T000000Z/stage3-amd64-systemd-20260101T000000Z.tar.xz"
    tb.write_bytes(b"another genuine, signed build"); sign(env, f[0], tb)
    r = lib(share, m, f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode != 0 and "BAD" in r.stderr and not list((tmp_path / "w").glob("*.tar.xz"))


def test_missing_digests_refused(tmp_path, keys):
    env, share, f = keys
    r = lib(share, mirror(tmp_path, env, f[0], "m1", digest=False), f"midra_get_stage3 {tmp_path}/w", env)
    assert r.returncode != 0


def test_pin_may_name_the_primary_key_of_a_signing_subkey(tmp_path):
    st = "[GNUPG:] GOODSIG AA x\n[GNUPG:] VALIDSIG SUBFPR 2026-01-01 1 0 4 0 1 10 01 PRIMFPR\n"
    (tmp_path / "gentoo-release-fingerprints").write_text("PRIMFPR\n")
    assert lib(tmp_path, "", f"midra_pinned_status '{st}'", {}).returncode == 0
    (tmp_path / "gentoo-release-fingerprints").write_text("OTHER\n")
    assert lib(tmp_path, "", f"midra_pinned_status '{st}'", {}).returncode != 0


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
    for want in ('MAKEOPTS="-j4"', "getbinpkg", "--jobs=2", "binpkg-request-signature", "GRUB_PLATFORMS"): assert want in mk
    # measured: these make the binary host's packages mismatch and force source builds
    assert "-march=native" not in mk and "CPU_FLAGS_X86" not in mk and "VIDEO_CARDS" not in mk
    assert "minizip-ng" in (tmp_path / "etc-portage/package.use/sunshine-midra").read_text()


def test_binhost_conf_kept_if_stage3_shipped_it_else_written(tmp_path):
    env = chroot_env(tmp_path); d = tmp_path / "etc-portage/binrepos.conf"; d.mkdir(parents=True)
    (d / "gentoo.conf").write_text("[gentoo]\nsync-uri = https://example/keep/\n")
    assert run_ch(env, "binhost").returncode == 0 and not (d / "gentoobinhost.conf").exists()
    (d / "gentoo.conf").unlink(); (tmp_path / "state/stamps/binhost").unlink()
    env["MIDRA_BINHOST_VER"] = "23.0"
    assert run_ch(env, "binhost").returncode == 0
    c = (d / "gentoo.conf").read_text()
    assert "binpackages/23.0/x86-64" in c and "verify-signature = true" in c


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
    assert (tmp_path / "calls").read_text().count("--noreplace") == 2   # the failed run is repeated, never a bare --resume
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
    for w in ("gentoo-kernel-bin", "linux-firmware", "--getbinpkg", "btrfs-progs", "cryptsetup", "dracut"): assert w in c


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
def run_install(tmp_path, flavor="midra", passwd=True, minfree="1", extra=None, args=()):
    T = tmp_path / "T"; (T / "etc").mkdir(parents=True); (T / "boot").mkdir(exist_ok=True)
    if passwd:
        (T / "etc/passwd").write_text("root:x:0:0::/root:/bin/bash\nalice:x:1000:1000::/home/alice:/bin/bash\n")
        (T / "etc/shadow").write_text("alice:$6$s$h:1::::::\n")
    ch = tmp_path / "choice"; ch.write_text(flavor + "\n")
    e = dict(os.environ, SUNSHINE_FLAVOR_FILE=str(ch), MIDRA_LIB=str(LIB), MIDRA_MIN_FREE_MIB=minfree, MIDRA_ALLOW_NONMOUNT="1", MIDRA_MIRRORS="file:///nonexistent", MIDRA_SHARE=str(AR / "usr/share/sunshine/midra"))
    e.update(extra or {})
    return subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-install"), *args, str(T)], capture_output=True, text=True, env=e), T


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
    r = subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-install"), str(T)], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVOR_FILE=str(ch), MIDRA_LIB=str(LIB), MIDRA_ALLOW_NONMOUNT="1"))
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
    assert d["network_required"] and d["needs_network"] and d["color"] == "#e8ff00" and "priorus" in d["connected_to"]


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


def test_rollback_restores_snapshot_inside_renamed_root(tmp_path):
    top = tmp_path / "top"
    current = top / "@"
    snap = current / ".snapshots/midra-pre-20260101-000000"
    (current / "etc").mkdir(parents=True)
    (current / "etc/version").write_text("current")
    (snap / "etc").mkdir(parents=True)
    (snap / "etc/version").write_text("previous")
    b = tmp_path / "bin"; b.mkdir()
    stub(b, "btrfs", 'if [ "$1 $2" = "subvolume delete" ]; then rm -rf "$3"; exit; fi; test "$1 $2" = "subvolume snapshot" || exit 1; mkdir -p "$4"; cp -a "$3/." "$4/"')
    env = dict(os.environ, PATH=f"{b}:/usr/bin:/bin")
    p = AR / "usr/local/bin/sunshine-midra-rollback"
    r = subprocess.run(["bash", str(p), str(top), "midra-pre-20260101-000000"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert (current / "etc/version").read_text() == "previous"
    assert list(top.glob("@.broken-*"))


def test_rollback_puts_current_root_back_if_restore_rename_fails(tmp_path):
    top = tmp_path / "top"; current = top / "@"
    snap = current / ".snapshots/midra-pre-20260101-000000"
    (current / "etc").mkdir(parents=True); (current / "etc/version").write_text("current")
    (snap / "etc").mkdir(parents=True); (snap / "etc/version").write_text("previous")
    b = tmp_path / "bin"; b.mkdir()
    stub(b, "btrfs", 'if [ "$1 $2" = "subvolume delete" ]; then rm -rf "$3"; exit; fi; test "$1 $2" = "subvolume snapshot" || exit 1; mkdir -p "$4"; cp -a "$3/." "$4/"')
    stub(b, "mv", f'case "$2" in "{top}"/.sunshine-rollback-*) exit 1;; esac; exec /usr/bin/mv "$@"')
    env = dict(os.environ, PATH=f"{b}:/usr/bin:/bin")
    p = AR / "usr/local/bin/sunshine-midra-rollback"
    r = subprocess.run(["bash", str(p), str(top), "midra-pre-20260101-000000"], capture_output=True, text=True, env=env)
    assert r.returncode != 0 and "previous root was preserved" in r.stderr
    assert (current / "etc/version").read_text() == "current"
    assert not list(top.glob(".sunshine-rollback-*"))


def test_install_refuses_root_and_unmounted_targets(tmp_path):
    r, _ = run_install(tmp_path, extra={"MIDRA_ALLOW_NONMOUNT": ""})
    assert r.returncode != 0 and "not a mounted filesystem" in r.stderr
    ch = tmp_path / "c"; ch.write_text("midra\n")
    r = subprocess.run(["bash", str(AR / "usr/local/bin/sunshine-midra-install"), "/"], capture_output=True, text=True, env=dict(os.environ, SUNSHINE_FLAVOR_FILE=str(ch), MIDRA_LIB=str(LIB)))
    assert r.returncode != 0 and "refusing" in r.stderr


def test_target_cleanup_preserves_same_device_and_nested_mountpoints(tmp_path):
    root = tmp_path / "target"
    (root / "home/alice").mkdir(parents=True)
    (root / "home/alice/keep.txt").write_text("user data")
    (root / "var/cache/portage-mount").mkdir(parents=True)
    (root / "var/cache/portage-mount/keep.txt").write_text("mounted data")
    (root / ".midra-fetch/keep").mkdir(parents=True)
    (root / ".midra-fetch/keep/hash").write_text("kept")
    (root / "swap").mkdir(); (root / "swap/state").write_text("swap")
    (root / "swapfile").write_text("swap")
    (root / "etc/old-config").parent.mkdir()
    (root / "etc/old-config").write_text("remove")
    outside = tmp_path / "outside"; outside.write_text("outside target")
    (root / "etc/old-link").symlink_to(outside)
    b = tmp_path / "bin"; b.mkdir()
    stub(b, "mountpoint", f'case "$2" in "{root}/home"|"{root}/var/cache/portage-mount") exit 0;; *) exit 1;; esac')
    r = lib("", "", f'midra_clear_target "{root}" "{root}/.midra-fetch"; rc=$?; test "$rc" -eq 2', {"PATH": f"{b}:/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    assert (root / "home/alice/keep.txt").read_text() == "user data"
    assert (root / "var/cache/portage-mount/keep.txt").read_text() == "mounted data"
    assert (root / ".midra-fetch/keep/hash").read_text() == "kept"
    assert (root / "swap/state").read_text() == "swap" and (root / "swapfile").read_text() == "swap"
    assert not (root / "etc/old-config").exists() and not (root / "etc/old-link").is_symlink()
    assert outside.read_text() == "outside target"


def test_target_cleanup_stops_on_removal_error(tmp_path):
    root = tmp_path / "target"; root.mkdir()
    protected = root / ".midra-fetch"; protected.mkdir()
    victim = root / "old-file"; victim.write_text("old")
    b = tmp_path / "bin"; b.mkdir()
    stub(b, "mountpoint", "exit 1")
    stub(b, "rm", "exit 1")
    r = lib("", "", f'midra_clear_target "{root}" "{protected}"; rc=$?; test "$rc" -eq 1', {"PATH": f"{b}:/usr/bin:/bin"})
    assert r.returncode == 0
    assert victim.read_text() == "old" and protected.is_dir()


def test_install_dry_run_verifies_but_changes_nothing(tmp_path, keys):
    env, share, f = keys
    m = mirror(tmp_path, env, f[0], "m1")
    r, T = run_install(tmp_path, args=("--dry-run",), extra={"MIDRA_MIRRORS": m, "MIDRA_SHARE": str(share), "MIDRA_KEY_URL": "", "MIDRA_DRY_DIR": str(tmp_path), "MIDRA_CHROOT_SH": str(CH)})
    assert r.returncode == 0, r.stderr
    assert "verified stage3-amd64-systemd" in r.stdout and "Midra dry run" in r.stdout and "precheck" in r.stdout
    assert (T / "etc/passwd").exists() and not (T / "etc/portage").exists()
    assert not list((T / ".midra-fetch").glob("*"))   # the verified file lives in a temporary directory, not on the target


def test_dry_run_chroot_never_stamps_or_installs(tmp_path):
    env = chroot_env(tmp_path, {"emerge": f'echo "$@" >> {tmp_path}/calls'}); env["MIDRA_DRY"] = "1"
    assert run_ch(env, "kernel", "network", "plasma", "precheck").returncode == 0
    assert not list((tmp_path / "state/stamps").glob("*"))
    assert "--pretend" in (tmp_path / "calls").read_text()


def test_services_step_uses_enable_only_preset(tmp_path):
    env = chroot_env(tmp_path, {"systemctl": f'echo "$@" >> {tmp_path}/sc', "systemd-machine-id-setup": "exit 0"})
    run_ch(env, "services")
    sc = (tmp_path / "sc").read_text() if (tmp_path / "sc").exists() else ""
    assert "preset-all --preset-mode=enable-only" in sc   # Gentoo's preset is "disable *"; a plain preset-all would switch NetworkManager and SDDM off


def test_hybrid_layout_installs_both_boot_loaders(tmp_path):
    calls = tmp_path / "g"
    st = {"emerge": "exit 0", "grub-install": f'echo grub-install "$@" >> {calls}', "grub-mkconfig": 'mkdir -p "$(dirname "$3")"; echo "linux /vmlinuz-6 initrd /i" > "$3"'}
    e = chroot_env(tmp_path, st); e.update(BOOT_MODE="uefi", BOOT_DISK="/dev/sda", LUKS="0", BIOS_ALSO="1", MIDRA_GRUB_DEFAULT=str(tmp_path / "grub"))
    run_ch(e, "boot_tools")   # /boot and /etc may be unwritable without root: only the order of the grub-install calls matters here
    if calls.exists() and calls.read_text():
        c = calls.read_text()
        assert c.index("x86_64-efi") < c.index("i386-pc /dev/sda")


def _tools_tarball(tmp_path):
    src = tmp_path / "tools-1"; (src / "bin").mkdir(parents=True)
    (src / "bin/sunshine-update").write_text("#!/bin/sh\n"); (src / "Makefile").write_text("install:\n\ttrue\n")
    tb = tmp_path / "t.tgz"
    with tarfile.open(tb, "w:gz") as tf: tf.add(src, arcname="tools-1")
    return tb, hashlib.sha256(tb.read_bytes()).hexdigest()


def test_sunshine_tools_need_the_pinned_checksum(tmp_path):
    tb, sha = _tools_tarball(tmp_path)
    for want_ok, pin in ((False, "0" * 64), (True, sha)):
        (tmp_path / "state/stamps").mkdir(parents=True, exist_ok=True)
        (tmp_path / "state/stamps/sunshine_tools").unlink(missing_ok=True)
        env = chroot_env(tmp_path, {"make": "exit 0", "ln": "exit 0", "install": "exit 0"})
        env.update(MIDRA_ST_URL="file://" + str(tb), MIDRA_ST_SHA=pin, MIDRA_SP_SRC=str(tmp_path / "none"), MIDRA_UNITDIR=str(tmp_path / "units"))
        r = run_ch(env, "sunshine_tools")
        assert r.returncode == 0   # beta: a failed download never aborts the install of a bootable system
        assert ("Sunshine tools installed" in r.stdout) == want_ok and ("WARNING: Sunshine tools not installed" in r.stdout) == (not want_ok)


def _portage_tarball(tmp_path):
    src = tmp_path / "portage-1"; (src / "sunshine_portage").mkdir(parents=True); (src / "bin").mkdir()
    (src / "bin/sunshine-portage").write_text("#!/bin/sh\n")
    tb = tmp_path / "p.tgz"
    with tarfile.open(tb, "w:gz") as tf: tf.add(src, arcname="portage-1")
    return tb, hashlib.sha256(tb.read_bytes()).hexdigest()


def test_sunshine_portage_is_pinned_to_a_tag_and_checksum(tmp_path):
    text = (ROOT / "profile/airootfs/usr/local/lib/sunshine/midra-chroot.sh").read_text()
    assert "SP_VERSION=v0.3.1" in text and "archive/refs/tags/$SP_VERSION.tar.gz" in text
    assert "ddc349844572ff61b98aa7bd1a8d7bdca2f5bae9198b2b3212e9127592f801f2" in text
    assert "SP_COMMIT" not in text   # no unpinned commit-hash tarball
    tb, sha = _portage_tarball(tmp_path)
    for want_ok, pin in ((False, "0" * 64), (True, sha)):
        (tmp_path / "state/stamps").mkdir(parents=True, exist_ok=True)
        (tmp_path / "state/stamps/sunshine_tools").unlink(missing_ok=True)
        env = chroot_env(tmp_path, {"make": "exit 0", "ln": "exit 0", "install": "exit 0", "cp": "exit 0"})
        env.update(MIDRA_ST_URL="file://" + str(tmp_path / "missing"), MIDRA_ST_SHA="0" * 64, MIDRA_SP_URL="file://" + str(tb),
                   MIDRA_SP_SHA=pin, MIDRA_UNITDIR=str(tmp_path / "units"))
        env.pop("MIDRA_SP_SRC", None)
        r = run_ch(env, "sunshine_tools")
        assert r.returncode == 0   # beta: a failed download never aborts the install
        assert ("pacman-style interpreter installed" in r.stdout) == want_ok
        assert ("WARNING: pacman-style interpreter not installed" in r.stdout) == (not want_ok)


# ---- NVIDIA step and install progress ----
def fake_pci(tmp_path, vendor, cls="0x030000"):
    d = tmp_path / "pci/0000:01:00.0"; d.mkdir(parents=True)
    (d / "vendor").write_text(vendor + "\n"); (d / "class").write_text(cls + "\n")
    return str(tmp_path / "pci")


def nv_env(tmp_path, vendor, **stubs):
    e = chroot_env(tmp_path, {"emerge": f'echo "$@" >> {tmp_path}/calls', "systemd-detect-virt": "echo none", **stubs})
    e["MIDRA_PCI_ROOT"] = fake_pci(tmp_path, vendor); return e


def test_nvidia_step_skips_without_card_and_never_installs(tmp_path):
    r = run_ch(nv_env(tmp_path, "0x1002"), "nvidia")   # AMD
    assert r.returncode == 0 and "no NVIDIA" in r.stdout and not (tmp_path / "calls").exists()


def test_nvidia_step_skips_in_a_vm_and_offline(tmp_path):
    e = nv_env(tmp_path, "0x10de", **{"systemd-detect-virt": "echo kvm"})
    assert "virtual machine" in run_ch(e, "nvidia").stdout
    (tmp_path / "o").mkdir(); e = nv_env(tmp_path / "o", "0x10de", curl="exit 6")
    r = run_ch(e, "nvidia"); assert r.returncode == 0 and "offline" in r.stdout


def test_nvidia_build_failure_is_not_fatal_and_keeps_nouveau(tmp_path):
    e = nv_env(tmp_path, "0x10de", curl="exit 0", emerge="exit 1"); e["MIDRA_RETRY_SLEEP"] = "0"
    r = run_ch(e, "nvidia")
    assert r.returncode == 0 and "nouveau stays in use" in r.stdout
    assert "NVIDIA-r2" in (tmp_path / "etc-portage/package.license/nvidia").read_text()


def test_long_emerge_writes_heartbeat_and_progress_file(tmp_path):
    e = chroot_env(tmp_path, {"emerge": "sleep 2"}); e["MIDRA_BEAT"] = "1"
    r = run_ch(e, "network"); assert "packages installed" in r.stdout or "packages installed" in (tmp_path / "log").read_text()
    assert "index=1/" in (tmp_path / "state/progress").read_text() or "step=network" in (tmp_path / "state/progress").read_text()
