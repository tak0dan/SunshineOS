#!/usr/bin/env bash

eirwen_prepare_nix_channel() {
  local revision channel_path
  local revision_file=/usr/share/sunshine/nixos/eirwen/nixpkgs-revision
  revision=$(tr -d '\n' < "$revision_file")
  [[ "$revision" =~ ^[0-9a-f]{40}$ ]] || {
    echo "Eirwen: invalid pinned Nixpkgs revision" >&2
    return 1
  }

  # Calamares shellprocess jobs can run in a mount namespace where /dev/pts
  # exists as a path but its inherited devpts mount is not usable by Nix's
  # installer. Mount a fresh devpts instance and verify PTY allocation before
  # starting nixos-install; otherwise Nix can fail with "No such device".
  mkdir -p /dev/pts
  mount -t devpts -o newinstance,mode=620,ptmxmode=666,gid=5 devpts /dev/pts || {
    echo "Eirwen: could not mount a usable devpts instance" >&2
    return 1
  }
  python3 -c 'import pty; master, slave = pty.openpty(); pty.close(master); pty.close(slave)' || {
    echo "Eirwen: pseudoterminal allocation failed after mounting devpts" >&2
    return 1
  }
  systemctl start nix-daemon.socket || {
    echo "Eirwen: could not start the Nix daemon" >&2
    return 1
  }

  # The Calamares job cannot use Nix's build sandbox; a live system that can (the NixOS ISO used by tools/eirwen-e2e) sets
  # SUNSHINE_EIRWEN_NIX_SANDBOX=true.
  export NIX_CONFIG="experimental-features = nix-command
http2 = false
sandbox = ${SUNSHINE_EIRWEN_NIX_SANDBOX:-false}"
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
