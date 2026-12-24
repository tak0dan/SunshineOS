import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def eirwen_disk_id_fixture(tmp_path, monkeypatch):
    by_id = tmp_path / "disk-by-id"
    by_id.mkdir()
    (by_id / "virtio-test-disk").symlink_to("/dev/vda")
    monkeypatch.setenv("SUNSHINE_EIRWEN_DISK_BY_ID_DIR", str(by_id))


def make_command(folder, name, body):
    path = folder / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


def make_eirwen_app_inputs(tmp_path, selected, package_overrides=None, dependencies=None):
    catalogue = tmp_path / "apps.json"
    subprocess.run([sys.executable, str(ROOT / "tools/catalogue.py"), "app-data", str(catalogue)], check=True, capture_output=True)
    data = json.loads(catalogue.read_text())
    for app in data["apps"]:
        if package_overrides and app["id"] in package_overrides:
            app["packages"]["nixos"] = package_overrides[app["id"]]
        if dependencies and app["id"] in dependencies:
            app["depends_on"] = dependencies[app["id"]]
    catalogue.write_text(json.dumps(data))
    app_map = {app["id"]: app for app in data["apps"]}
    packages = sorted({package for app_id in selected for package in app_map[app_id]["packages"]["nixos"]})
    selection = tmp_path / "apps-selection.json"
    selection.write_text(json.dumps({"sun": "eirwen", "platform": "nixos", "moons": [], "selected": selected, "packages": packages}))
    selection.chmod(0o600)
    return selection, catalogue


def run_eirwen_configure(tmp_path, selected, package_overrides=None, dependencies=None, create_home=False, root_parent="vda"):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "boot/efi").mkdir(parents=True)
    if create_home:
        (target / "home").mkdir()
    selection, catalogue = make_eirwen_app_inputs(tmp_path, selected, package_overrides, dependencies)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "findmnt", f'case "$*" in *TARGET*) echo {target};; *OPTIONS*) echo rw;; *SOURCE*boot/efi*) echo /dev/vda1;; *FSTYPE*boot/efi*) echo vfat;; *SOURCE*) echo /dev/vda2;; *FSTYPE*) echo ext4;; esac\n')
    make_command(fakebin, "blkid", 'echo "ROOT-UUID"\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    make_command(fakebin, "lsblk", f'printf "%s\\n" "{root_parent}"\n')
    result = subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "", str(selection), str(catalogue),
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    return result, target


def test_eirwen_refuses_grub_install_without_a_persistent_disk_id(tmp_path, monkeypatch):
    by_id = tmp_path / "empty-by-id"
    by_id.mkdir()
    monkeypatch.setenv("SUNSHINE_EIRWEN_DISK_BY_ID_DIR", str(by_id))
    result, _ = run_eirwen_configure(tmp_path, ["firefox"])
    assert result.returncode != 0
    assert "no persistent whole-disk ID" in result.stderr


def test_eirwen_rejects_unsupported_multi_parent_root_storage(tmp_path):
    result, _ = run_eirwen_configure(tmp_path, ["firefox"], root_parent="vda\\nvdb")
    assert result.returncode != 0
    assert "root storage must resolve to one supported parent disk" in result.stderr


def test_eirwen_preflight_rejects_offline_before_partitioning_or_nix_build(tmp_path):
    choice = tmp_path / "choice"
    choice.write_text("eirwen\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    for tool in ("bash", "head"):
        (fakebin / tool).symlink_to(shutil.which(tool))
    make_command(fakebin, "nix", "exit 0\n")
    curl_log = tmp_path / "curl.log"
    make_command(fakebin, "curl", f'echo called >> "{curl_log}"\nexit 7\n')
    build_log = tmp_path / "nix-build.log"
    make_command(fakebin, "nix-build", f'echo called >> "{build_log}"\nexit 99\n')
    target_marker = tmp_path / "target-partitioned"

    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-preflight")],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin", SUNSHINE_FLAVOR_FILE=str(choice)),
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "the selected disk has not been changed" in result.stderr
    assert curl_log.read_text().splitlines() == ["called"]
    assert not build_log.exists()
    assert not target_marker.exists()


def test_eirwen_preflight_is_a_noop_when_another_sun_is_selected(tmp_path):
    choice = tmp_path / "choice"
    choice.write_text("sol\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    (fakebin / "head").symlink_to(shutil.which("head"))
    curl_log = tmp_path / "curl.log"
    make_command(fakebin, "curl", f'echo called >> "{curl_log}"\nexit 7\n')

    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-preflight")],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin", SUNSHINE_FLAVOR_FILE=str(choice)),
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert not curl_log.exists()


def test_eirwen_installer_fails_closed_when_verified_backend_record_is_missing(tmp_path):
    target = tmp_path / "target"
    (target / "var/lib/sunshine").mkdir(parents=True)
    (target / "etc").mkdir()
    choice = tmp_path / "choice"
    choice.write_text("eirwen\n")
    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-install"), str(target)],
        env=dict(os.environ, SUNSHINE_FLAVOR_FILE=str(choice)),
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "verified NixOS app selection is missing" in result.stderr
    assert list((target / "var/lib/sunshine").iterdir()) == []


@pytest.mark.parametrize("sun", ["sirius", "eirwen"])
def test_nix_suns_fail_preflight_offline_before_disk_changes(tmp_path, sun):
    choice = tmp_path / "choice"
    choice.write_text(sun + "\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "curl", "exit 7\n")
    run = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-nix-preflight")],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin", SUNSHINE_FLAVOR_FILE=str(choice)),
        capture_output=True,
        text=True,
    )
    assert run.returncode != 0
    assert "the selected disk has not been changed" in run.stderr


@pytest.mark.parametrize("sun", ["sirius", "eirwen"])
def test_nix_preflight_download_failure_leaves_target_untouched(tmp_path, sun):
    choice = tmp_path / "choice"
    choice.write_text(sun + "\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    for tool in ("bash", "head"):
        (fakebin / tool).symlink_to(shutil.which(tool))
    make_command(fakebin, "curl", "exit 0\n")
    make_command(fakebin, "pacman", 'echo called >> "$PACMAN_LOG"\nexit 7\n')
    pacman_log = tmp_path / "pacman.log"
    run = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-nix-preflight")],
        env=dict(os.environ, PATH=str(fakebin), SUNSHINE_FLAVOR_FILE=str(choice), PACMAN_LOG=str(pacman_log)),
        capture_output=True,
        text=True,
    )
    assert run.returncode != 0
    assert "could not download Nix" in run.stderr
    assert pacman_log.read_text().splitlines() == ["called"]


@pytest.mark.parametrize("sun", ["sirius", "eirwen"])
def test_nix_preflight_accepts_bundled_nix_without_pacman(tmp_path, sun):
    choice = tmp_path / "choice"
    choice.write_text(sun + "\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    for tool in ("bash", "head"):
        (fakebin / tool).symlink_to(shutil.which(tool))
    make_command(fakebin, "curl", "exit 0\n")
    make_command(fakebin, "nix", "exit 0\n")
    make_command(fakebin, "fetch-assets", "exit 0\n")
    make_command(fakebin, "pacman", 'echo called >> "$PACMAN_LOG"\nexit 0\n')
    pacman_log = tmp_path / "pacman.log"
    run = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-nix-preflight")],
        env=dict(os.environ, PATH=str(fakebin), SUNSHINE_FLAVOR_FILE=str(choice), SUNSHINE_EIRWEN_FETCHER=str(fakebin / "fetch-assets"), PACMAN_LOG=str(pacman_log)),
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr
    assert not pacman_log.exists()


@pytest.mark.parametrize("sun", ["sirius", "eirwen"])
def test_nix_preflight_installs_nix_into_live_session_before_using_it(tmp_path, sun):
    choice = tmp_path / "choice"
    choice.write_text(sun + "\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    for tool in ("bash", "head"):
        (fakebin / tool).symlink_to(shutil.which(tool))
    make_command(fakebin, "curl", "exit 0\n")
    make_command(fakebin, "fetch-assets", "exit 0\n")
    make_command(fakebin, "pacman", 'echo "$*" >> "$PACMAN_LOG"\nprintf \'#!/bin/sh\\nexit 0\\n\' > "$FAKEBIN/nix"\n' + shutil.which("chmod") + ' +x "$FAKEBIN/nix"\n')
    pacman_log = tmp_path / "pacman.log"
    run = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-nix-preflight")],
        env=dict(os.environ, PATH=str(fakebin), FAKEBIN=str(fakebin), SUNSHINE_FLAVOR_FILE=str(choice),
                 SUNSHINE_EIRWEN_FETCHER=str(fakebin / "fetch-assets"), PACMAN_LOG=str(pacman_log)),
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr
    assert pacman_log.read_text().splitlines() == ["-Sy --needed --noconfirm nix"]


@pytest.mark.parametrize("efi,encrypted", [(True, False), (False, False), (True, True), (False, True)])
@pytest.mark.parametrize("root_fstype", ["ext4", "btrfs"])
@pytest.mark.parametrize("options,allow_unfree,experimental", [
    ("", False, False),
    ("allow-unfree", True, False),
    ("experimental-features", False, True),
    ("allow-unfree,experimental-features", True, True),
])
def test_eirwen_hardware_config_tracks_calamres_mounts(tmp_path, efi, encrypted, root_fstype, options, allow_unfree, experimental):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "boot/efi").mkdir(parents=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    root = "/dev/mapper/cryptroot" if encrypted else "/dev/vda2"
    make_command(
        fakebin,
        "findmnt",
        'case "$*" in *OPTIONS*) echo rw;; *SOURCE*boot/efi*) echo ' + ('/dev/vda1' if efi else root) + ';; *FSTYPE*boot/efi*) echo ' + ('vfat' if efi else 'ext4') + ';; *SOURCE*) echo ' + root + ';; *FSTYPE*) echo ' + root_fstype + ';; esac\n',
    )
    make_command(fakebin, "blkid", 'case "$*" in *vda1*) echo ESP-UUID;; *) echo ROOT-UUID;; esac\n')
    if encrypted:
        make_command(fakebin, "cryptsetup", 'echo "  device: /dev/vda2"\n')
    else:
        make_command(fakebin, "cryptsetup", "exit 1\n")
    make_command(fakebin, "lsblk", 'echo vda\n')
    env = dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin")
    subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", options,
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        check=True,
        env=env,
    )
    hardware = (target / "etc/nixos/hardware-configuration.nix").read_text()
    assert 'fileSystems."/home"' not in hardware
    configuration = (target / "etc/nixos/configuration.nix").read_text()
    assert ('nixpkgs.config.allowUnfree = true;' in configuration) is allow_unfree
    if experimental:
        assert 'nix.settings.experimental-features = [ "nix-command" ];' in configuration
    else:
        assert 'nix.settings.experimental-features = [ "nix-command" ];' not in configuration
    assert "flakes" not in configuration
    assert f'fileSystems."/" = {{ device = "/dev/disk/by-uuid/ROOT-UUID"; fsType = "{root_fstype}";' in hardware
    assert 'fileSystems."/"' in hardware and "ROOT-UUID" in hardware
    if efi:
        assert "ESP-UUID" in hardware
        assert 'boot.loader.grub.device = "/dev/disk/by-id/virtio-test-disk";' in hardware
        assert 'boot.loader.grub.efiSupport = true;' in hardware
        assert 'boot.loader.grub.efiInstallAsRemovable = true;' in hardware
        assert 'boot.loader.efi.efiSysMountPoint = "/boot/efi";' in hardware
    else:
        assert 'boot.loader.grub.device = "/dev/disk/by-id/virtio-test-disk";' in hardware
        assert "efiSupport = true" not in hardware
    if encrypted:
        assert "boot.initrd.luks.devices.cryptroot.device" in hardware
        assert "boot.loader.grub.enableCryptodisk = true;" in hardware
    else:
        assert "boot.loader.grub.enableCryptodisk" not in hardware
    nix_instantiate = shutil.which("nix-instantiate")
    if nix_instantiate:
        subprocess.run([nix_instantiate, "--parse", str(target / "etc/nixos/hardware-configuration.nix")], check=True, capture_output=True, text=True)
    user = (target / "etc/nixos/sunshine-user.nix").read_text()
    assert "users.users.demo_user" in user
    assert 'hashedPasswordFile = "/etc/sunshine/user-hash"' in user


def test_eirwen_preserves_and_declares_a_separate_btrfs_home_mount(tmp_path):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "home").mkdir()
    (target / "boot/efi").mkdir(parents=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    findmnt = (
        'case "$*" in '
        '*TARGET*home*) echo HOME_TARGET;; *TARGET*) echo ROOT_TARGET;; '
        '*OPTIONS*home*) echo rw,subvol=@home;; *OPTIONS*) echo rw,subvol=@;; '
        '*SOURCE*boot/efi*) echo /dev/vda1;; *FSTYPE*boot/efi*) echo vfat;; '
        '*SOURCE*home*) echo /dev/vda3;; *FSTYPE*home*) echo btrfs;; '
        '*SOURCE*) echo /dev/vda2;; *FSTYPE*) echo btrfs;; esac\n'
    ).replace("HOME_TARGET", str(target / "home")).replace("ROOT_TARGET", str(target))
    make_command(fakebin, "findmnt", findmnt)
    make_command(fakebin, "blkid", 'case "$*" in *vda1*) echo ESP-UUID;; *vda3*) echo HOME-UUID;; *) echo ROOT-UUID;; esac\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    make_command(fakebin, "lsblk", "echo vda\n")
    subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "",
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        check=True,
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"),
    )
    hardware = (target / "etc/nixos/hardware-configuration.nix").read_text()
    assert 'fileSystems."/home" = { device = "/dev/disk/by-uuid/HOME-UUID"; fsType = "btrfs";' in hardware
    assert 'options = [ "subvol=@home" ];' in hardware
    nix_instantiate = shutil.which("nix-instantiate")
    if nix_instantiate:
        subprocess.run([nix_instantiate, "--parse", str(target / "etc/nixos/hardware-configuration.nix")], check=True, capture_output=True, text=True)


def test_eirwen_does_not_declare_an_ordinary_home_directory_as_a_mount(tmp_path):
    result, target = run_eirwen_configure(tmp_path, ["firefox"], create_home=True)
    assert result.returncode == 0, result.stderr
    hardware = (target / "etc/nixos/hardware-configuration.nix").read_text()
    assert 'fileSystems."/home"' not in hardware


def test_eirwen_rejects_ambiguous_successful_home_mount_lookup_before_writing(tmp_path):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "boot/efi").mkdir(parents=True)
    (target / "home").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    findmnt = (
        f'case "$*" in *TARGET*home*) echo /unexpected;; *TARGET*) echo {target};; '
        '*OPTIONS*) echo rw;; *SOURCE*boot/efi*) echo /dev/vda1;; *FSTYPE*boot/efi*) echo vfat;; '
        '*SOURCE*) echo /dev/vda2;; *FSTYPE*) echo ext4;; esac\n'
    )
    make_command(fakebin, "findmnt", findmnt)
    make_command(fakebin, "blkid", 'echo ROOT-UUID\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    result = subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "",
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "unexpected target /home mount" in result.stderr
    assert not (target / "etc/nixos/hardware-configuration.nix").exists()
    assert not (target / "etc/nixos/sunshine-user.nix").exists()


def test_eirwen_refuses_efi_install_when_root_disk_cannot_be_identified(tmp_path):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "boot/efi").mkdir(parents=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(
        fakebin,
        "findmnt",
        'case "$*" in *SOURCE*boot/efi*) echo /dev/vda1;; *FSTYPE*boot/efi*) echo vfat;; *SOURCE*) echo /dev/vda2;; *FSTYPE*) echo ext4;; *OPTIONS*) echo rw;; esac\n',
    )
    make_command(fakebin, "blkid", 'echo TEST-UUID\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    make_command(fakebin, "lsblk", "exit 1\n")
    result = subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "",
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "root storage must resolve to one supported parent disk" in result.stderr
    assert not (target / "etc/nixos/hardware-configuration.nix").exists()


def test_eirwen_invalid_configuration_markers_do_not_leave_partial_generated_files(tmp_path):
    target = tmp_path / "target"
    nixos = target / "etc/nixos"
    nixos.mkdir(parents=True)
    configuration = nixos / "configuration.nix"
    configuration.write_text("{ ... }: { }\n")
    (target / "boot/efi").mkdir(parents=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "findmnt", (
        'case "$*" in *OPTIONS*) echo rw;; *SOURCE*boot/efi*) echo /dev/vda1;; '
        '*FSTYPE*boot/efi*) echo vfat;; *SOURCE*) echo /dev/vda2;; *FSTYPE*) echo ext4;; esac\n'
    ))
    make_command(fakebin, "blkid", 'echo ROOT-UUID\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    result = subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "",
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "configuration.nix is missing its app package insertion points" in result.stderr
    assert configuration.read_text() == "{ ... }: { }\n"
    assert not (nixos / "hardware-configuration.nix").exists()
    assert not (nixos / "sunshine-user.nix").exists()


def test_eirwen_rejects_unsafe_home_path_before_writing_configuration(tmp_path):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "boot/efi").mkdir(parents=True)
    (target / "home").symlink_to(tmp_path, target_is_directory=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "findmnt", 'echo /dev/vda2\n')
    make_command(fakebin, "blkid", 'echo ROOT-UUID\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    result = subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "",
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "target /home is not a directory" in result.stderr
    assert not (target / "etc/nixos/hardware-configuration.nix").exists()


def test_eirwen_apps_are_declared_in_plain_configuration_without_network_or_arch_operations(tmp_path):
    selected = ["firefox", "libreoffice", "vlc", "gwenview"]
    result, target = run_eirwen_configure(tmp_path, selected, dependencies={"firefox": ["vlc"]})
    assert result.returncode == 0, result.stderr
    configuration = (target / "etc/nixos/configuration.nix").read_text()
    block = configuration.split("# SUNSHINE_APP_PACKAGES_BEGIN", 1)[1].split("# SUNSHINE_APP_PACKAGES_END", 1)[0]
    assert {"firefox", "libreoffice-stable", "vlc", "kdePackages.gwenview"} == {line.strip() for line in block.splitlines() if line.strip() and not line.strip().startswith("#")}
    assert "zen-browser" not in block and "flake" not in configuration
    assert "NIX_CONFIG" not in configuration
    nix_instantiate = shutil.which("nix-instantiate")
    if nix_instantiate:
        subprocess.run([nix_instantiate, "--parse", str(target / "etc/nixos/configuration.nix")], check=True, capture_output=True, text=True)


@pytest.mark.parametrize("selected,package_overrides,dependencies,error", [
    (["zen"], None, None, "has no Nixpkgs package mapping"),
    (["firefox"], {"firefox": ["firefox; abort()"]}, None, "unsafe Nixpkgs package attribute"),
    (["firefox"], None, {"firefox": ["vlc"]}, "missing required app vlc"),
])
def test_eirwen_rejects_incompatible_unsafe_or_incomplete_app_selection(tmp_path, selected, package_overrides, dependencies, error):
    result, _ = run_eirwen_configure(tmp_path, selected, package_overrides, dependencies)
    assert result.returncode != 0
    assert error in result.stderr


def test_eirwen_flavor_has_nixos_and_five_artworks():
    flavor = json.loads((ROOT / "pkgs/sunshine-starmap/flavors/eirwen.json").read_text())
    assert flavor["available"] is True
    assert "primary system" in flavor["description"]
    assert "sunshine-art-eirwen" not in flavor["sunshine"]
    assert set(flavor["apps"]) == {"firefox", "libreoffice", "vlc", "gwenview"}


def test_eirwen_runtime_configurator_matches_maintained_source():
    source = ROOT / "nixos/eirwen/configure-install.py"
    runtime = ROOT / "profile/airootfs/usr/share/sunshine/nixos/eirwen/configure-install.py"
    assert runtime.read_bytes() == source.read_bytes()
    for n in range(1, 6):
        assert (ROOT / f"nixos/eirwen/assets/wallpaper-{n}-3840x2160.jpg").is_file()
        assert (ROOT / f"nixos/eirwen/assets/wallpaper-{n}-1920x1080.jpg").is_file()
    assert (ROOT / "nixos/eirwen/assets/logo.png").is_file()
    config = (ROOT / "nixos/eirwen/configuration.nix").read_text()
    for style in ("professional", "ascii", "minimal", "abstract", "unique"):
        assert f"collection/$style-3840x2160.jpg" in config
        assert f"collection/$style-1920x1080.jpg" in config
        assert f"Sunshine-Eirwen-$style" in config


def test_calamares_preflights_eirwen_before_partition_and_installs_it_last():
    settings = (ROOT / "profile/airootfs/etc/calamares/settings.conf").read_text()
    sequence = settings.split("sequence:", 1)[1].split("- exec:\n", 1)[1]
    assert sequence.index("shellprocess@eirwen-preflight") < sequence.index("  - partition")
    assert sequence.index("shellprocess@apps-preflight") < sequence.index("shellprocess@eirwen-preflight")
    assert sequence.index("  - bootloader") < sequence.index("  - shellprocess@eirwen\n") < sequence.index("  - umount")
    assert (ROOT / "profile/airootfs/etc/calamares/modules/shellprocess-eirwen-preflight.conf").is_file()
    assert (ROOT / "profile/airootfs/etc/calamares/modules/shellprocess-eirwen.conf").is_file()
    preflight = (ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-preflight").read_text()
    installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-install").read_text()
    nix_channel = (ROOT / "profile/airootfs/usr/local/lib/sunshine/eirwen-nix-channel.sh").read_text()
    assert "experimental-features = nix-command" in nix_channel
    assert "http2 = false" in nix_channel
    assert "systemctl restart nix-daemon.service" in installer
    assert '[ -d "$target/etc" ] && [ -d "$target/boot" ]' in installer
    assert '[ -d "$target/boot/efi" ]' not in installer
    assert "mount -t devpts -o newinstance,mode=620,ptmxmode=666,gid=5 devpts /dev/pts" in nix_channel
    assert "pty.openpty()" in nix_channel
    assert 'mktemp -d /run/sunshine-eirwen-target.XXXXXX' in installer
    assert 'mount --rbind "$target" "$install_root"' in installer
    assert '"$nixos_tools/bin/nixos-install" --root "$install_root" --no-root-passwd' in installer
    assert '"$app_selection" "$app_catalogue"' in installer
    assert "NIX_CONFIG=$'max-jobs = 1\\ncores = 1'" in installer
    assert 'chroot "$install_root" /nix/var/nix/profiles/system/init --version' in installer
    assert 'test -e "$install_root/nix/var/nix/profiles/system/sw/bin/systemd"' not in installer
    assert "nix-build '<nixpkgs>' -A nixos-install-tools --no-out-link" in installer
    assert "--flake" not in installer
    assert "flakes" not in installer
    assert "nix-channel --update nixos" in nix_channel
    assert "nix flake" not in preflight
    assert "nix-instantiate --eval --strict --expr" in preflight
    assert "builtins.hasAttr" in preflight
    assert "builtins.isAttrs pkgs." not in preflight
    assert 'path = f"(builtins.getAttr {quoted} {path})"' in preflight
    nix_preflight = (ROOT / "profile/airootfs/usr/local/bin/sunshine-nix-preflight").read_text()
    assert "sirius|eirwen" in nix_preflight
    assert "cache.nixos.org/nix-cache-info" in nix_preflight
    assert "command -v nix" in nix_preflight
    assert "pacman -Sy --needed --noconfirm nix" in nix_preflight
    assert "sunshine-fetch-eirwen-assets" in nix_preflight
    configure = (ROOT / "nixos/eirwen/configure-install.py").read_text()
    assert 'if os.geteuid() == 0:' in configure
    assert 'test disk-ID override is disabled for privileged installs' in configure
    assert 'if len(extra_args) not in (0, 2):' in configure
    assert "selected_options" in configure
    assert 'nix.settings.experimental-features = [ "nix-command" ];' in configure
    assert not (ROOT / "nixos/eirwen/flake.nix").exists()
    assert not (ROOT / "nixos/eirwen/flake.lock").exists()
    config = (ROOT / "nixos/eirwen/configuration.nix").read_text()
    assert "system.defaultChannel = nixpkgsChannel;" in config
    assert 'nix.settings.experimental-features' not in config
    assert "Install-time opt-ins from the SunshineOS star map are inserted below." in config
    assert "SUNSHINE_APP_PACKAGES_BEGIN" in config and "SUNSHINE_APP_PACKAGES_END" in config
    assert "flakes" not in config
    assert "nix-gui" not in config
    assert 'Exec=eirwen-config-editor' in config
    assert 'Exec=konsole -e eirwen-config-apply' in config
    assert 'exec kate /etc/nixos/configuration.nix' in config


def test_text_installer_never_installs_eirwen_as_arch():
    installer = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
    reject = installer.index('if [ "$FLAVOR" = eirwen ]; then')
    partition = installer.index("# ---------- partition ----------")
    assert reject < partition
    assert "no disk changes have been made" in installer[reject:partition]


def test_eirwen_skips_the_arch_btrfs_bootguard(tmp_path):
    target = tmp_path / "target"
    (target / "usr/local/bin").mkdir(parents=True)
    (target / "usr/local/bin/sunshine-bootguard").write_text("#!/bin/sh\nexit 1\n")
    (target / "usr/local/bin/sunshine-bootguard").chmod(0o755)
    choice = tmp_path / "flavor"
    choice.write_text("eirwen\n")
    subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-calamares-bootguard"), str(target)],
        check=True,
        env=dict(os.environ, SUNSHINE_FLAVOR_FILE=str(choice)),
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("flavor,keep_nix", [("sol", False), ("eliz", False), ("sirius", True), ("eirwen", True)])
def test_nix_only_remains_in_nixos_flavors(tmp_path, flavor, keep_nix):
    target = tmp_path / "target"
    (target / "nix/store").mkdir(parents=True)
    (target / "var/log").mkdir(parents=True)
    wants = target / "etc/systemd/system/multi-user.target.wants"
    wants.mkdir(parents=True)
    (wants / "nix-daemon.service").symlink_to("/usr/lib/systemd/system/nix-daemon.service")
    socket_wants = target / "etc/systemd/system/sockets.target.wants"
    socket_wants.mkdir(parents=True)
    (socket_wants / "nix-daemon.socket").symlink_to("/usr/lib/systemd/system/nix-daemon.socket")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "chroot", "exit 0\n")
    make_command(fakebin, "sunshine-flavor", "exit 0\n")
    env = dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin")
    subprocess.run([str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), flavor], check=True, env=env)
    assert (target / "nix").exists() is keep_nix
    assert (wants / "nix-daemon.service").is_symlink() is keep_nix
    assert (socket_wants / "nix-daemon.socket").is_symlink() is keep_nix


def test_eirwen_skips_arch_identity_and_visuals_on_nixos_staging_root(tmp_path):
    target = tmp_path / "target"
    (target / "etc").mkdir(parents=True)
    (target / "var/lib/sunshine").mkdir(parents=True)
    (target / "var/lib/sunshine/installer-backend").write_text("nixos\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    calls = tmp_path / "calls"
    make_command(fakebin, "sunshine-flavor", "exit 0\n")
    for command in ("sunshine-identity", "sunshine-visuals"):
        make_command(fakebin, command, f"echo {command} >> '{calls}'; exit 1\n")
    subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), "eirwen"],
        check=True,
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"),
        capture_output=True,
        text=True,
    )
    assert not calls.exists()


def test_flavor_setup_failure_is_propagated_instead_of_succeeding(tmp_path):
    target = tmp_path / "target"
    (target / "etc").mkdir(parents=True)
    (target / "var").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "sunshine-flavor", "echo simulated package or disk failure >&2; exit 7\n")
    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), "sol"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode == 7
    assert "simulated package or disk failure" in result.stdout + result.stderr
    assert (target / "var/log").is_dir()
    assert not (target / "var/lib/sunshine/flavor").exists()


def test_priorus_bootstrap_failure_finishes_as_plain_sol_with_a_notice(tmp_path):
    target = tmp_path / "target"
    (target / "etc").mkdir(parents=True)
    (target / "var").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    calls = tmp_path / "arch-chroot.calls"
    make_command(fakebin, "sunshine-flavor", "exit 0\n")
    make_command(fakebin, "chroot", "exit 0\n")
    make_command(fakebin, "arch-chroot", f"printf '%s\\n' \"$*\" >> '{calls}'\necho simulated Portage bootstrap failure >&2; exit 9\n")
    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), "priorus"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin", SUNSHINE_PRIORUS_RETRY_SLEEP="0"), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert calls.read_text().count("setup --sync --webrsync") == 3          # the snapshot is tried three times
    assert "plain Sol" in result.stdout + result.stderr
    assert "simulated Portage bootstrap failure" in result.stdout + result.stderr
    assert (target / "var/lib/sunshine/flavor").read_text() == "sol\n"
    assert "plain Sol" in (target / "var/lib/sunshine/priorus-setup-failed").read_text()
    assert "plain Sol" in (target / "etc/motd").read_text()


def test_priorus_bootstrap_that_fails_once_is_retried_and_stays_priorus(tmp_path):
    target = tmp_path / "target"
    (target / "etc").mkdir(parents=True)
    (target / "var").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    once = tmp_path / "once"
    make_command(fakebin, "sunshine-flavor", "exit 0\n")
    make_command(fakebin, "chroot", "exit 0\n")
    make_command(fakebin, "arch-chroot", f"if [[ \"$*\" == *webrsync* && ! -e '{once}' ]]; then touch '{once}'; exit 1; fi\nexit 0\n")
    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), "priorus"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin", SUNSHINE_PRIORUS_RETRY_SLEEP="0"), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert (target / "var/lib/sunshine/flavor").read_text() == "priorus\n"
    assert not (target / "var/lib/sunshine/priorus-setup-failed").exists()


def test_priorus_bootstrap_and_ownership_check_share_the_installer_target(tmp_path):
    target = tmp_path / "target"
    (target / "etc").mkdir(parents=True)
    (target / "var").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    calls = tmp_path / "arch-chroot.calls"
    make_command(fakebin, "sunshine-flavor", "exit 0\n")
    make_command(fakebin, "chroot", "exit 0\n")
    make_command(fakebin, "arch-chroot", f"printf '%s\\n' \"$*\" >> '{calls}'\nexit 0\n")
    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), "priorus"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert calls.read_text().splitlines() == [
        f"{target} sunshine-portage setup --sync --webrsync",
        f"{target} sunshine-portage check",
    ]
    assert (target / "var/lib/sunshine/flavor").read_text() == "priorus\n"


def test_calamares_does_not_ignore_required_flavor_setup_failure():
    config = (ROOT / "profile/airootfs/etc/calamares/modules/shellprocess-flavor.conf").read_text()
    assert 'command: "SUNSHINE_USE_APP_SELECTION=1 /usr/local/bin/sunshine-flavor-install ${ROOT}"' in config
    assert 'command: "-SUNSHINE_USE_APP_SELECTION' not in config


def test_priorus_declared_backend_dependencies_are_buildable_for_the_sunshine_repo():
    for package in ("portage-unprefixed", "gentoo-sandbox", "gemato", "openpgp-keys-gentoo-release"):
        assert (ROOT / "pkgs" / package / "PKGBUILD").is_file(), package


def test_priorus_art_package_reads_its_committed_license_from_recipe_root():
    recipe = (ROOT / "pkgs/sunshine-art-priorus/PKGBUILD").read_text()
    assert '"$startdir/IMAGES-LICENSE"' in recipe


def test_flavor_install_rejects_an_unavailable_target_root_before_running_packages(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    marker = tmp_path / "ran"
    make_command(fakebin, "sunshine-flavor", f"touch '{marker}'\n")
    result = subprocess.run(
        [str(ROOT / "profile/airootfs/usr/local/bin/sunshine-flavor-install"), str(target), "sol"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "target root is not available" in result.stderr
    assert not marker.exists()


def test_eirwen_assets_fetches_exact_published_commit_and_rejects_missing_file(tmp_path):
    helper = ROOT / "profile/airootfs/usr/local/bin/sunshine-fetch-eirwen-assets"
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    make_command(fakebin, "git", r'''
for last do :; done
case "$1" in
  clone)
    mkdir -p "$last/eirwen/fastfetch" "$last/eirwen/collection"
        printf 'SunshineOS image license\n' > "$last/LICENSE"
    printf x > "$last/eirwen/logo.png"; printf x > "$last/eirwen/logo-256.png"; printf x > "$last/eirwen/logo-mono.png"; printf x > "$last/eirwen/fastfetch/eirwen.png"
    for n in 1 2 3 4 5; do printf x > "$last/eirwen/wallpaper-$n-3840x2160.jpg"; printf x > "$last/eirwen/wallpaper-$n-1920x1080.jpg"; done
    for style in professional ascii minimal abstract unique; do printf x > "$last/eirwen/collection/$style-3840x2160.jpg"; printf x > "$last/eirwen/collection/$style-1920x1080.jpg"; done
    ;;
esac
exit 0
''')
    dest = tmp_path / "assets"
    result = subprocess.run([str(helper)], env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin", SUNSHINE_EIRWEN_ASSET_ROOT=str(dest), SUNSHINE_EIRWEN_ASSET_TMP=str(tmp_path)), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (dest / "logo.png").is_file()
    assert (dest / "LICENSE").read_text() == "SunshineOS image license\n"
    assert (dest / "wallpaper-5-3840x2160.jpg").is_file()
    assert "22568dd30751289445407643e0339fd95c5cf35d" in result.stdout
    for style in ("professional", "ascii", "minimal", "abstract", "unique"):
        assert (dest / "collection" / f"{style}-3840x2160.jpg").is_file()
        assert (dest / "collection" / f"{style}-1920x1080.jpg").is_file()

    brokenbin = tmp_path / "brokenbin"
    brokenbin.mkdir()
    make_command(brokenbin, "git", r'''
for last do :; done
case "$1" in
  clone)
    mkdir -p "$last/eirwen/fastfetch" "$last/eirwen/collection"
        printf 'SunshineOS image license\n' > "$last/LICENSE"
    touch "$last/eirwen/logo.png" "$last/eirwen/fastfetch/eirwen.png"
    for n in 1 2 3 4 5; do printf x > "$last/eirwen/wallpaper-$n-3840x2160.jpg"; printf x > "$last/eirwen/wallpaper-$n-1920x1080.jpg"; done
    for style in professional ascii minimal abstract unique; do printf x > "$last/eirwen/collection/$style-3840x2160.jpg"; printf x > "$last/eirwen/collection/$style-1920x1080.jpg"; done
    rm "$last/eirwen/collection/abstract-1920x1080.jpg"
    ;;
esac
exit 0
''')
    broken = subprocess.run([str(helper)], env=dict(os.environ, PATH=f"{brokenbin}:/usr/bin:/bin", SUNSHINE_EIRWEN_ASSET_ROOT=str(tmp_path / "broken"), SUNSHINE_EIRWEN_ASSET_TMP=str(tmp_path)), capture_output=True, text=True)
    assert broken.returncode != 0
    assert "missing collection wallpaper" in broken.stderr


def test_eirwen_declares_every_subvolume_of_calamares_default_btrfs_layout(tmp_path):
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    for directory in ("home", "root", "srv", "var/cache", "var/log", "var/tmp", "boot/efi", "var/lib"):
        (target / directory).mkdir(parents=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    # findmnt -T answers with the longest mount containing the path: /var/lib is not a mount, so it resolves to the root.
    subvolumes = {"home": "@home", "root": "@root", "srv": "@srv", "var/cache": "@cache", "var/log": "@log", "var/tmp": "@tmp"}
    cases = "".join(
        f'{target}/{path}) case "$what" in TARGET) echo {target}/{path};; SOURCE) echo /dev/vda3[/{sv}];; FSTYPE) echo btrfs;; '
        f'OPTIONS) echo rw,noatime,compress=zstd:3,subvol=/{sv};; esac;; '
        for path, sv in subvolumes.items())
    make_command(fakebin, "findmnt",
                 'what=$2; last=$4\n'
                 f'case "$last" in {cases}'
                 f'{target}/boot/efi) case "$what" in SOURCE) echo /dev/vda1;; FSTYPE) echo vfat;; TARGET) echo {target}/boot/efi;; OPTIONS) echo rw;; esac;; '
                 f'*) case "$what" in TARGET) echo {target};; SOURCE) echo /dev/vda3[/@];; FSTYPE) echo btrfs;; OPTIONS) echo rw,subvol=/@;; esac;; esac\n')
    make_command(fakebin, "blkid", 'case "$*" in *vda1*) echo ESP-UUID;; *) echo BTRFS-UUID;; esac\n')
    make_command(fakebin, "cryptsetup", "exit 1\n")
    make_command(fakebin, "lsblk", "echo vda\n")
    subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "",
         f"--test-disk-by-id-dir={os.environ['SUNSHINE_EIRWEN_DISK_BY_ID_DIR']}"],
        check=True, env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"))
    hardware = (target / "etc/nixos/hardware-configuration.nix").read_text()
    assert 'fileSystems."/" = { device = "/dev/disk/by-uuid/BTRFS-UUID"; fsType = "btrfs";' in hardware
    for path, sv in subvolumes.items():
        assert f'fileSystems."/{path}" = {{ device = "/dev/disk/by-uuid/BTRFS-UUID"; fsType = "btrfs"; options = [ "subvol=/{sv}" ]; }};' in hardware
    assert 'fileSystems."/var/lib"' not in hardware
    assert hardware.count('fileSystems."/boot/efi"') == 1
    nix_instantiate = shutil.which("nix-instantiate")
    if nix_instantiate:
        subprocess.run([nix_instantiate, "--parse", str(target / "etc/nixos/hardware-configuration.nix")], check=True, capture_output=True, text=True)
