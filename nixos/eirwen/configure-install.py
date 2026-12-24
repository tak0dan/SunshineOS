#!/usr/bin/env python3
"""Generate host-specific NixOS modules from Calamares' installed target."""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

target = os.path.realpath(sys.argv[1])
username = sys.argv[2]
selected_options = set(sys.argv[3].split(",")) if len(sys.argv) > 3 and sys.argv[3] else set()
extra_args = sys.argv[4:]
test_disk_id_arg = next((arg for arg in extra_args if arg.startswith("--test-disk-by-id-dir=")), None)
if test_disk_id_arg:
    extra_args.remove(test_disk_id_arg)
    if os.geteuid() == 0:
        raise SystemExit("Eirwen: test disk-ID override is disabled for privileged installs")
    test_disk_by_id_dir = test_disk_id_arg.split("=", 1)[1]
else:
    test_disk_by_id_dir = "/dev/disk/by-id"
allowed_options = {"allow-unfree", "experimental-features"}
if selected_options - allowed_options:
    raise SystemExit("Eirwen: invalid star-map option")
if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", username):
    raise SystemExit("Eirwen: invalid installed username")


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def nix_string(s):
    return json.dumps(s)


def root_disk(source):
    try:
        parent = run("lsblk", "-nro", "PKNAME", source)
    except subprocess.CalledProcessError:
        parent = ""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", parent):
        raise SystemExit("Eirwen: root storage must resolve to one supported parent disk")
    device = "/dev/" + parent
    by_id_dir = test_disk_by_id_dir
    for candidate in sorted(glob.glob(os.path.join(by_id_dir, "*"))):
        if os.path.realpath(candidate) == os.path.realpath(device):
            return "/dev/disk/by-id/" + os.path.basename(candidate)
    raise SystemExit("Eirwen: no persistent whole-disk ID is available for GRUB; refusing a device-name-dependent install")


def atomic_write(path, content):
    directory = os.path.dirname(path)
    fd, temporary = tempfile.mkstemp(prefix=".sunshine-", dir=directory, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def selected_nix_packages(selection_path, catalogue_path):
    with open(selection_path, encoding="utf-8") as source:
        selection = json.load(source)
    with open(catalogue_path, encoding="utf-8") as source:
        catalogue = json.load(source)
    if selection.get("sun") != "eirwen" or selection.get("platform") != "nixos":
        raise SystemExit("Eirwen: app selection must target Eirwen's native NixOS backend")
    selected = selection.get("selected")
    if not isinstance(selected, list) or not all(isinstance(app_id, str) for app_id in selected):
        raise SystemExit("Eirwen: app selection has an invalid ID list")
    if len(selected) != len(set(selected)):
        raise SystemExit("Eirwen: app selection contains duplicate IDs")
    selected_ids = set(selected)
    by_id = {app.get("id"): app for app in catalogue.get("apps", [])}
    packages = set()
    for app_id in selected:
        app = by_id.get(app_id)
        if app is None:
            raise SystemExit(f"Eirwen: unknown selected app: {app_id}")
        attrs = app.get("packages", {}).get("nixos", [])
        if not attrs:
            raise SystemExit(f"Eirwen: app {app_id} has no Nixpkgs package mapping")
        for attr in attrs:
            if not isinstance(attr, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)*", attr):
                raise SystemExit(f"Eirwen: unsafe Nixpkgs package attribute for {app_id}: {attr!r}")
            packages.add(attr)
        for dependency in app.get("depends_on", []):
            if dependency not in selected_ids:
                raise SystemExit(f"Eirwen: app {app_id} is missing required app {dependency}")
    if selection.get("packages") != sorted(packages):
        raise SystemExit("Eirwen: selected app IDs and saved Nixpkgs attributes do not match")
    return sorted(packages)


app_packages = []
if len(extra_args) not in (0, 2):
    raise SystemExit("Eirwen: expected both app selection and catalogue paths")
if extra_args:
    app_packages = selected_nix_packages(extra_args[0], extra_args[1])

configuration = os.path.join(target, "etc/nixos/configuration.nix")
with open(configuration, encoding="utf-8") as source:
    text = source.read()
app_begin = "    # SUNSHINE_APP_PACKAGES_BEGIN"
app_end = "    # SUNSHINE_APP_PACKAGES_END"
marker = "  # Install-time opt-ins from the SunshineOS star map are inserted below."
if text.count(app_begin) != 1 or text.count(app_end) != 1 or text.index(app_begin) > text.index(app_end):
    raise SystemExit("Eirwen: configuration.nix is missing its app package insertion points")
if marker not in text:
    raise SystemExit("Eirwen: configuration.nix is missing its opt-in insertion point")


root_source = run("findmnt", "-nro", "SOURCE", "-T", target).split("[", 1)[0]
root_fs = run("findmnt", "-nro", "FSTYPE", "-T", target)
root_uuid = run("blkid", "-s", "UUID", "-o", "value", root_source)
if not root_uuid:
    raise SystemExit("Eirwen: could not identify the installed root filesystem")
opts = run("findmnt", "-nro", "OPTIONS", "-T", target).split(",")
subvol = next((o for o in opts if o.startswith("subvol=")), None)

root_lines = [
    f'  fileSystems."/" = {{ device = "/dev/disk/by-uuid/{root_uuid}"; fsType = {nix_string(root_fs)};'
]
if root_fs == "btrfs" and subvol:
    root_lines.append(f"    options = [ {nix_string(subvol)} ];")
root_lines.append("  };")
root_lines.append('  boot.initrd.availableKernelModules = [ "ahci" "nvme" "xhci_pci" "usbhid" "sd_mod" "virtio_pci" "virtio_blk" ];')

# Calamares can mount /home on a separate filesystem. The Arch staging root is
# removed before NixOS is installed, so carry that mount into NixOS explicitly
# and leave its user data intact.
home_path = os.path.join(target, "home")
if os.path.lexists(home_path) and (os.path.islink(home_path) or not os.path.isdir(home_path)):
    raise SystemExit("Eirwen: target /home is not a directory")
try:
    home_mount = run("findmnt", "-nro", "TARGET", "-T", home_path) if os.path.isdir(home_path) else ""
except subprocess.CalledProcessError as error:
    raise SystemExit("Eirwen: could not resolve target /home mount") from error
if os.path.isdir(home_path) and home_mount not in {target, home_path}:
    raise SystemExit(f"Eirwen: unexpected target /home mount: {home_mount}")
if home_mount == home_path:
    home_source = run("findmnt", "-nro", "SOURCE", "-T", home_path).split("[", 1)[0]
    home_fs = run("findmnt", "-nro", "FSTYPE", "-T", home_path)
    home_uuid = run("blkid", "-s", "UUID", "-o", "value", home_source)
    if not home_uuid:
        raise SystemExit("Eirwen: could not identify the separate /home filesystem")
    home_line = f'  fileSystems."/home" = {{ device = "/dev/disk/by-uuid/{home_uuid}"; fsType = {nix_string(home_fs)};'
    home_options = run("findmnt", "-nro", "OPTIONS", "-T", home_path).split(",")
    home_subvol = next((option for option in home_options if option.startswith("subvol=")), None)
    if home_fs == "btrfs" and home_subvol:
        home_line += f' options = [ {nix_string(home_subvol)} ];'
    root_lines.append(home_line + " };")

# Calamares' default btrfs layout also mounts @root, @srv, @cache, @log and @tmp. The install writes into them (channel
# links, logs), so declare each one that is really a separate mount; plain directories and ordinary roots add nothing.
for relative in ("root", "srv", "var/cache", "var/log", "var/tmp"):
    path = os.path.join(target, relative)
    if os.path.islink(path) or not os.path.isdir(path):
        continue
    try:
        if run("findmnt", "-nro", "TARGET", "-T", path) != path:
            continue
        source = run("findmnt", "-nro", "SOURCE", "-T", path).split("[", 1)[0]
        fs = run("findmnt", "-nro", "FSTYPE", "-T", path)
        uuid = run("blkid", "-s", "UUID", "-o", "value", source)
        mount_options = run("findmnt", "-nro", "OPTIONS", "-T", path).split(",")
    except subprocess.CalledProcessError:
        continue
    if not uuid or fs != "btrfs":
        continue
    subvolume = next((option for option in mount_options if option.startswith("subvol=")), None)
    if subvolume:
        root_lines.append(f'  fileSystems."/{relative}" = {{ device = "/dev/disk/by-uuid/{uuid}"; fsType = "btrfs"; options = [ {nix_string(subvolume)} ]; }};')

crypt = subprocess.run(["cryptsetup", "status", os.path.basename(root_source)], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
raw_root = root_source
if crypt.returncode == 0:
    backing = re.search(r"^\s*device:\s+(\S+)", crypt.stdout, re.M)
    if not backing:
        raise SystemExit("Eirwen: encrypted root backing device is unknown")
    luks_uuid = run("blkid", "-s", "UUID", "-o", "value", backing.group(1))
    if not luks_uuid:
        raise SystemExit("Eirwen: encrypted root UUID is unknown")
    raw_root = backing.group(1)
    root_lines += [
        '  boot.initrd.luks.devices.cryptroot.device = "/dev/disk/by-uuid/' + luks_uuid + '";',
        '  boot.loader.grub.enableCryptodisk = true;',
    ]

esp_path = os.path.join(target, "boot/efi")
esp_mount = subprocess.run(["findmnt", "-nro", "SOURCE", "-T", esp_path], text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
esp_source = esp_mount.stdout.strip().split("[", 1)[0]
esp_fs = subprocess.run(["findmnt", "-nro", "FSTYPE", "-T", esp_path], text=True,
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.strip()
esp_uuid = run("blkid", "-s", "UUID", "-o", "value", esp_source) if esp_fs == "vfat" else ""
if esp_uuid:
    root_lines += [
        f'  fileSystems."/boot/efi" = {{ device = "/dev/disk/by-uuid/{esp_uuid}"; fsType = "vfat"; }};',
        f'  boot.loader.grub.device = {nix_string(root_disk(raw_root))};',
        '  boot.loader.grub.efiSupport = true;',
        '  boot.loader.grub.efiInstallAsRemovable = true;',
        '  boot.loader.efi.canTouchEfiVariables = false;',
        '  boot.loader.efi.efiSysMountPoint = "/boot/efi";',
    ]
else:
    root_lines.append(f"  boot.loader.grub.device = {nix_string(root_disk(raw_root))};")

hardware_configuration = "{ ... }: {\n" + "\n".join(root_lines) + "\n}\n"
sunshine_user = (
    "{ pkgs, ... }: {\n"
    f"  users.users.{username} = {{ isNormalUser = true; description = {nix_string(username)};\n"
    "    extraGroups = [ \"wheel\" \"networkmanager\" \"audio\" \"video\" \"storage\" ];\n"
    "    shell = pkgs.fish; hashedPasswordFile = \"/etc/sunshine/user-hash\";\n"
    "  };\n"
    "}\n"
)

app_lines = [app_begin, *(f"    {package}" for package in app_packages), app_end]
text = re.sub(re.escape(app_begin) + r".*?" + re.escape(app_end), "\n".join(app_lines), text, count=1, flags=re.S)
generated = [
    "  nixpkgs.config.allowUnfree = true;",
    '  nix.settings.experimental-features = [ "nix-command" ];',
]
for line in generated:
    text = text.replace("\n" + line, "", 1)
lines = []
if "allow-unfree" in selected_options:
    lines.append(generated[0])
if "experimental-features" in selected_options:
    lines.append(generated[1])
if lines:
    text = text.replace(marker, marker + "\n" + "\n".join(lines), 1)

atomic_write(os.path.join(target, "etc/nixos/hardware-configuration.nix"), hardware_configuration)
atomic_write(os.path.join(target, "etc/nixos/sunshine-user.nix"), sunshine_user)
atomic_write(configuration, text)
