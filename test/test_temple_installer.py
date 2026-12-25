"""The installer path of the Temple sun: preflight, image install, launcher, live-image wiring. No VM: QEMU, curl and the image builder are stubs."""
import os
import shlex
import shutil
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "profile/airootfs/usr/local/bin"


def stub(folder, name, body):
    f = folder / name
    f.write_text("#!/bin/sh\n" + body)
    f.chmod(0o755)
    return f


def tools(tmp, *names):
    fake = tmp / "bin"
    fake.mkdir(exist_ok=True)
    for n in ("bash", "head", "cp", "mv", "rm", "install", "mkdir", "dirname", "printf", "cat", "env"):
        if not (fake / n).exists():
            (fake / n).symlink_to(shutil.which(n))
    return fake


def run(script, tmp, fake, **env):
    return subprocess.run([str(BIN / script), *env.pop("args", [])], capture_output=True, text=True,
                          env=dict(PATH=str(fake), HOME=str(tmp), **env))


def test_preflight_ignores_other_suns(tmp_path):
    choice = tmp_path / "c"; choice.write_text("sol\n")
    fake = tools(tmp_path)
    stub(fake, "curl", "exit 7\n")
    assert run("sunshine-temple-preflight", tmp_path, fake, SUNSHINE_FLAVOR_FILE=str(choice)).returncode == 0


def test_preflight_needs_qemu_before_the_disk_is_touched(tmp_path):
    choice = tmp_path / "c"; choice.write_text("temple\n")
    fake = tools(tmp_path)
    r = run("sunshine-temple-preflight", tmp_path, fake, SUNSHINE_FLAVOR_FILE=str(choice))
    assert r.returncode != 0 and "QEMU" in r.stderr and "has not been changed" in r.stderr


def test_preflight_needs_the_network_before_the_disk_is_touched(tmp_path):
    choice = tmp_path / "c"; choice.write_text("temple\n")
    fake = tools(tmp_path)
    stub(fake, "qemu-system-x86_64", "exit 0\n"); stub(fake, "qemu-img", "exit 0\n"); stub(fake, "curl", "exit 7\n")
    r = run("sunshine-temple-preflight", tmp_path, fake, SUNSHINE_FLAVOR_FILE=str(choice))
    assert r.returncode != 0 and "Connect to the internet" in r.stderr


def test_preflight_passes_with_qemu_and_network(tmp_path):
    choice = tmp_path / "c"; choice.write_text("temple\n")
    fake = tools(tmp_path)
    for n in ("qemu-system-x86_64", "qemu-img", "curl"):
        stub(fake, n, "exit 0\n")
    assert run("sunshine-temple-preflight", tmp_path, fake, SUNSHINE_FLAVOR_FILE=str(choice)).returncode == 0


def make_src(tmp, body):
    src = tmp / "src/temple"
    src.mkdir(parents=True)
    (src / "image.py").write_text(body)
    return tmp / "src"


def install_env(tmp, builder, sun="temple"):
    (tmp / "flavor").write_text(sun + "\n")
    fake = tools(tmp)
    stub(fake, "python3", f'echo "$TEMPLE_CACHE" > "{tmp}/cache-seen"\nexec /usr/bin/python3 "$@"\n')
    stub(fake, "assets", f'echo "$SUNSHINE_TEMPLE_ASSET_ROOT" > "{tmp}/assets-seen"\n')
    target = tmp / "target"; (target / "etc").mkdir(parents=True)
    return fake, target, dict(SUNSHINE_TEMPLE_SRC=str(make_src(tmp, builder)), SUNSHINE_TEMPLE_ASSETS_CMD=str(fake / "assets"),
                              SUNSHINE_TEMPLE_TOOM_FLAG=str(tmp / "no-toom"), SUNSHINE_FLAVOR_FILE=str(tmp / "flavor"))


GOOD = 'import sys, pathlib\npathlib.Path(sys.argv[1]).write_bytes(b"disk")\nprint(sys.argv[2:])\n'


def test_install_does_nothing_for_other_suns(tmp_path):
    # Calamares runs this step for every Sun
    fake, target, env = install_env(tmp_path, GOOD)
    choice = tmp_path / "c"; choice.write_text("sol\n")
    r = run("sunshine-temple-install", tmp_path, fake, args=[str(target)], **{**env, "SUNSHINE_FLAVOR_FILE": str(choice)})
    assert r.returncode == 0
    assert not (target / "var/lib/sunshine").exists() and not (tmp_path / "cache-seen").exists()


def test_install_puts_image_autostart_and_assets_on_the_target_and_cleans_the_cache(tmp_path):
    fake, target, env = install_env(tmp_path, GOOD)
    r = run("sunshine-temple-install", tmp_path, fake, args=[str(target)], **env)
    assert r.returncode == 0, r.stderr
    assert (target / "var/lib/sunshine/temple/temple.img").read_bytes() == b"disk"
    assert "Exec=sunshine-temple" in (target / "etc/xdg/autostart/sunshine-temple.desktop").read_text()
    assert (tmp_path / "assets-seen").read_text().strip() == f"{target}/usr/share/sunshine/temple/assets"
    assert (tmp_path / "cache-seen").read_text().strip() == f"{target}/var/cache/sunshine-temple"   # the disk, not the live RAM
    assert not (target / "var/cache/sunshine-temple").exists()
    assert "--with-toom" not in r.stdout


def test_install_adds_toom_only_when_the_user_asked(tmp_path):
    fake, target, env = install_env(tmp_path, GOOD)
    (tmp_path / "no-toom").write_text("")
    r = run("sunshine-temple-install", tmp_path, fake, args=[str(target)], **env)
    assert "--with-toom" in r.stdout


def test_a_failed_image_build_leaves_no_half_image(tmp_path):
    fake, target, env = install_env(tmp_path, 'import sys, pathlib\npathlib.Path(sys.argv[1]).write_bytes(b"half")\nsys.exit(3)\n')
    r = run("sunshine-temple-install", tmp_path, fake, args=[str(target)], **env)
    assert r.returncode != 0
    assert not list((target / "var/lib/sunshine/temple").glob("temple.img*"))
    assert not (target / "etc/xdg/autostart/sunshine-temple.desktop").exists()


def test_launcher_has_no_network_card_unless_asked_and_uses_the_users_copy(tmp_path):
    fake = tools(tmp_path)
    base = tmp_path / "base.img"; base.write_bytes(b"x")
    common = dict(SUNSHINE_TEMPLE_IMAGE=str(base), SUNSHINE_TEMPLE_HOME=str(tmp_path / "home"))
    off = run("sunshine-temple", tmp_path, fake, args=["--dry-run"], **common).stdout
    on = run("sunshine-temple", tmp_path, fake, args=["--dry-run", "--net"], **common).stdout
    off, on = " ".join(shlex.split(off)), " ".join(shlex.split(on))
    assert "-nic none" in off and "pcnet" not in off
    assert "-nic user,model=pcnet" in on
    assert f"file={tmp_path}/home/temple.img" in off and "-accel tcg" in off     # falls back when there is no /dev/kvm
    assert "full-screen=on" in off and "grab-on-hover=on" in off


def test_launcher_copies_the_disk_once_and_reset_restores_it(tmp_path):
    fake = tools(tmp_path)
    stub(fake, "qemu", "exit 0\n")
    base = tmp_path / "base.img"; base.write_bytes(b"installed")
    env = dict(SUNSHINE_TEMPLE_IMAGE=str(base), SUNSHINE_TEMPLE_HOME=str(tmp_path / "home"), SUNSHINE_TEMPLE_QEMU=str(fake / "qemu"))
    mine = tmp_path / "home/temple.img"
    assert run("sunshine-temple", tmp_path, fake, **env).returncode == 0
    assert mine.read_bytes() == b"installed"
    mine.write_bytes(b"played"); assert run("sunshine-temple", tmp_path, fake, **env).returncode == 0
    assert mine.read_bytes() == b"played" and base.read_bytes() == b"installed"
    assert run("sunshine-temple", tmp_path, fake, args=["--reset"], **env).returncode == 0
    assert mine.read_bytes() == b"installed"


FAKE_QEMU = r'''#!/usr/bin/env python3
import json, os, socket, sys
a = sys.argv
path = [x for x in a if x.startswith("unix:")][0][5:].split(",")[0]
srv = socket.socket(socket.AF_UNIX); srv.bind(path); srv.listen(1)
c = srv.accept()[0]; f = c.makefile("rw")
f.write(json.dumps({"QMP": {}}) + "\n"); f.flush()
for line in f:
    cmd = json.loads(line)
    open(os.environ["FAKE_QEMU_LOG"], "a").write(json.dumps(cmd) + "\n")
    f.write(json.dumps({"return": {}}) + "\n"); f.flush()
    if cmd["execute"] == "send-key":
        break
'''


def test_launcher_presses_1_at_the_boot_loader_which_waits_for_a_key(tmp_path):
    # TempleOS's boot loader sits at "Selection:" for ever: an unattended start has to answer it
    fake = tools(tmp_path)
    for n in ("sleep",):
        (fake / n).symlink_to(shutil.which(n))
    (fake / "python3").symlink_to(shutil.which("python3"))
    q = fake / "qemu"; q.write_text(FAKE_QEMU); q.chmod(0o755)
    base = tmp_path / "base.img"; base.write_bytes(b"x")
    log = tmp_path / "qmp.log"
    r = run("sunshine-temple", tmp_path, fake, SUNSHINE_TEMPLE_IMAGE=str(base), SUNSHINE_TEMPLE_HOME=str(tmp_path / "home"),
            SUNSHINE_TEMPLE_QEMU=str(q), SUNSHINE_TEMPLE_BOOT_DELAY="0", FAKE_QEMU_LOG=str(log), XDG_RUNTIME_DIR=str(tmp_path))
    assert r.returncode == 0, r.stderr
    sent = [__import__("json").loads(l) for l in log.read_text().splitlines()]
    keys = [c for c in sent if c["execute"] == "send-key"]
    assert keys and keys[0]["arguments"]["keys"] == [{"type": "qcode", "data": "1"}]


def test_launcher_without_an_image_says_so(tmp_path):
    r = run("sunshine-temple", tmp_path, tools(tmp_path), SUNSHINE_TEMPLE_IMAGE=str(tmp_path / "none"))
    assert r.returncode == 1 and "no Temple disk image" in r.stderr


def test_live_image_carries_what_the_installer_runs():
    pk = (ROOT / "profile/packages.x86_64").read_text().split()
    for p in ("qemu-system-x86", "qemu-img", "qemu-ui-gtk", "git"):
        assert p in pk, p
    build = (ROOT / "build.sh").read_text()
    assert "/temple-src" in build and "usr/share/sunshine/temple/temple" in build


def test_every_temple_script_is_executable():
    for n in ("sunshine-temple", "sunshine-asmodeus", "sunshine-temple-install", "sunshine-temple-preflight", "sunshine-fetch-temple-assets"):
        assert (BIN / n).stat().st_mode & stat.S_IXUSR, n


# Asmodeus takes the Temple path (no new installer code): same scripts, its own image name, launcher link and asset set.
def test_preflight_applies_to_asmodeus(tmp_path):
    choice = tmp_path / "c"; choice.write_text("asmodeus\n")
    r = run("sunshine-temple-preflight", tmp_path, tools(tmp_path), SUNSHINE_FLAVOR_FILE=str(choice))
    assert r.returncode != 0 and "Asmodeus could not download QEMU" in r.stderr and "has not been changed" in r.stderr


def test_asmodeus_install_has_its_own_image_autostart_and_assets(tmp_path):
    fake, target, env = install_env(tmp_path, GOOD, sun="asmodeus")
    r = run("sunshine-temple-install", tmp_path, fake, args=[str(target)], **env)
    assert r.returncode == 0, r.stderr
    assert (target / "var/lib/sunshine/temple/asmodeus.img").read_bytes() == b"disk"
    assert not (target / "var/lib/sunshine/temple/temple.img").exists()
    desktop = (target / "etc/xdg/autostart/sunshine-asmodeus.desktop").read_text()
    assert "Exec=sunshine-asmodeus" in desktop and "Name=Asmodeus" in desktop
    assert (tmp_path / "assets-seen").read_text().strip() == f"{target}/usr/share/sunshine/asmodeus/assets"


def test_asmodeus_launcher_is_a_link_with_its_own_disk_and_name(tmp_path):
    assert os.readlink(BIN / "sunshine-asmodeus") == "sunshine-temple"
    base = tmp_path / "x/asmodeus.img"; base.parent.mkdir(); base.write_bytes(b"d")
    out = run("sunshine-asmodeus", tmp_path, tools(tmp_path), args=["--dry-run"], SUNSHINE_TEMPLE_IMAGE=str(base),
              SUNSHINE_TEMPLE_HOME=str(tmp_path / "home")).stdout
    assert "-name Asmodeus" in out and f"file={tmp_path}/home/asmodeus.img" in out
    r = run("sunshine-asmodeus", tmp_path, tools(tmp_path), SUNSHINE_TEMPLE_IMAGE=str(tmp_path / "none"))
    assert "no Asmodeus disk image" in r.stderr


def test_asset_fetch_pins_each_sun_and_refuses_others(tmp_path):
    f = (BIN / "sunshine-fetch-temple-assets").read_text()
    assert "asmodeus) ASSET_COMMIT=5e5281ba576951bc7186edc9d48b34ff0c661e19" in f and "temple) ASSET_COMMIT=7bf7906" in f
    r = subprocess.run([str(BIN / "sunshine-fetch-temple-assets")], capture_output=True, text=True,
                       env=dict(PATH=os.environ["PATH"], SUNSHINE_TEMPLE_SUN="nope", SUNSHINE_TEMPLE_ASSET_ROOT=str(tmp_path)))
    assert r.returncode == 2 and "unknown sun" in r.stderr


def test_text_installer_refuses_asmodeus_like_temple():
    s = (BIN / "sunshine-install").read_text()
    assert "temple|midra|asmodeus) die" in s and "graphical Calamares installer" in s
