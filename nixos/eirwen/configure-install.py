#!/usr/bin/env python3
"""Generate host-specific NixOS modules from Calamares' installed target."""
import json
import os
import re
import subprocess
import sys

target = os.path.realpath(sys.argv[1])
username = sys.argv[2]
selected_options = set(sys.argv[3].split(",")) if len(sys.argv) > 3 and sys.argv[3] else set()
allowed_options = {"allow-unfree", "experimental-features"}
if selected_options - allowed_options:
    raise SystemExit("Eirwen: invalid star-map option")
if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", username):
    raise SystemExit("Eirwen: invalid installed username")


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def nix_string(s):
    return json.dumps(s)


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
        '  boot.loader.grub.device = "nodev";',
        '  boot.loader.grub.efiSupport = true;',
        '  boot.loader.grub.efiInstallAsRemovable = true;',
        '  boot.loader.efi.canTouchEfiVariables = false;',
        '  boot.loader.efi.efiSysMountPoint = "/boot/efi";',
    ]
else:
    parent = run("lsblk", "-nro", "PKNAME", raw_root)
    if not parent:
        raise SystemExit("Eirwen: Calamares target is neither EFI-booted nor on a discoverable BIOS disk")
    root_lines.append(f"  boot.loader.grub.device = {nix_string('/dev/' + parent)};")

open(os.path.join(target, "etc/nixos/hardware-configuration.nix"), "w").write(
    "{ ... }: {\n" + "\n".join(root_lines) + "\n}\n"
)
open(os.path.join(target, "etc/nixos/sunshine-user.nix"), "w").write(
    "{ pkgs, ... }: {\n"
    f"  users.users.{username} = {{ isNormalUser = true; description = {nix_string(username)};\n"
    "    extraGroups = [ \"wheel\" \"networkmanager\" \"audio\" \"video\" \"storage\" ];\n"
    "    shell = pkgs.fish; hashedPasswordFile = \"/etc/sunshine/user-hash\";\n"
    "  };\n"
    "}\n"
)

configuration = os.path.join(target, "etc/nixos/configuration.nix")
with open(configuration) as f:
    text = f.read()
marker = "  # Install-time opt-ins from the SunshineOS star map are inserted below."
if marker not in text:
    raise SystemExit("Eirwen: configuration.nix is missing its opt-in insertion point")
generated = [
    "  nixpkgs.config.allowUnfree = true;",
    '  nix.settings.experimental-features = [ "nix-command" "flakes" ];',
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
    with open(configuration, "w") as f:
        f.write(text)
