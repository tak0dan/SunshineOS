{ pkgs, ... }:
{
  # Calamares replaces this locked placeholder with its chosen account and
  # installs the account's password hash outside the Nix store.
  users.users.eirwen = {
    isNormalUser = true;
    description = "Eirwen";
    extraGroups = [ "wheel" "networkmanager" "audio" "video" "storage" ];
    shell = pkgs.fish;
    hashedPassword = "!";
  };
}
