#!/usr/bin/env bash

eirwen_prepare_nix_channel() {
  local revision channel_path
  local revision_file=/usr/share/sunshine/nixos/eirwen/nixpkgs-revision
  revision=$(tr -d '\n' < "$revision_file")
  [[ "$revision" =~ ^[0-9a-f]{40}$ ]] || {
    echo "Eirwen: invalid pinned Nixpkgs revision" >&2
    return 1
  }

  if mountpoint -q /dev/pts; then
    # Calamares may run this hook in a mount namespace where the inherited
    # devpts mount cannot be remounted. Nix's networked builds do not need
    # this adjustment, so keep it best-effort instead of aborting the install.
    mount -o remount,ptmxmode=666 /dev/pts ||
      echo "Eirwen: devpts remount unavailable; continuing with the live mount" >&2
  fi
  systemctl start nix-daemon.socket || {
    echo "Eirwen: could not start the Nix daemon" >&2
    return 1
  }

  export NIX_CONFIG="experimental-features = nix-command
http2 = false
sandbox = false"
  nix-channel --remove nixos >/dev/null 2>&1 || true
  nix-channel --add "https://github.com/NixOS/nixpkgs/archive/${revision}.tar.gz" nixos
  nix-channel --update nixos

  channel_path=/nix/var/nix/profiles/per-user/root/channels/nixos
  if [[ ! -e "$channel_path/default.nix" ]]; then
    channel_path=/root/.nix-defexpr/channels/nixos
  fi
  [[ -e "$channel_path/default.nix" ]] || {
    echo "Eirwen: the pinned Nixpkgs channel did not produce a package tree" >&2
    return 1
  }
  export NIX_PATH="nixpkgs=$channel_path"
  export EIRWEN_NIXPKGS_PATH="$channel_path"
}
