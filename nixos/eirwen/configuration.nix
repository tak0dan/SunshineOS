{ config, lib, pkgs, ... }:
let
  nixpkgsRevision = lib.removeSuffix "\n" (builtins.readFile ./nixpkgs-revision);
  nixpkgsChannel = "https://github.com/NixOS/nixpkgs/archive/${nixpkgsRevision}.tar.gz";
  eirwenAssets = ./assets;
  eirwenWallpapers = pkgs.runCommand "sunshine-eirwen-wallpapers" {} ''
    for n in 1 2 3 4 5; do
      d="$out/share/wallpapers/Sunshine-Eirwen-$n/contents"
      mkdir -p "$d/images"
      cp ${eirwenAssets}/wallpaper-$n-3840x2160.jpg "$d/images/3840x2160.jpg"
      cp ${eirwenAssets}/wallpaper-$n-1920x1080.jpg "$d/images/1920x1080.jpg"
      cp ${eirwenAssets}/wallpaper-$n-1920x1080.jpg "$d/screenshot.jpg"
      printf '{ "KPlugin": { "Id": "Sunshine-Eirwen-%s", "Name": "Sunshine Eirwen %s", "Authors": [ { "Name": "SunshineOS" } ] } }\\n' "$n" "$n" > "$d/metadata.json"
    done
  '';
  firstLoginWallpaper = pkgs.writeShellApplication {
    name = "sunshine-eirwen-wallpaper";
    runtimeInputs = [ pkgs.kdePackages.plasma-workspace ];
    text = ''
      marker="$HOME/.config/sunshine/eirwen-wallpaper-initialized"
      if [[ ! -e "$marker" ]]; then
        mkdir -p "$(dirname "$marker")"
        plasma-apply-wallpaperimage /run/current-system/sw/share/wallpapers/Sunshine-Eirwen-1/contents/images/3840x2160.jpg
        touch "$marker"
      fi
    '';
  };
in
{
  imports = [ ./hardware-configuration.nix ./sunshine-user.nix ];

  # This is the complete, plain NixOS configuration. Edit it with Nix GUI,
  # then apply changes with `sudo nixos-rebuild switch`.
  networking.hostName = "eirwen";
  networking.networkmanager.enable = true;
  programs.fish.enable = true;
  time.timeZone = "Europe/Madrid";
  i18n.defaultLocale = "en_US.UTF-8";
  services.xserver.enable = true;
  services.displayManager.sddm.enable = true;
  services.desktopManager.plasma6.enable = true;
  services.xserver.xkb.layout = "us";
  services.printing.enable = true;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    alsa.support32Bit = true;
    pulse.enable = true;
  };

  boot.loader.grub = {
    enable = true;
    configurationLimit = 8;
  };
  boot.tmp.cleanOnBoot = true;
  zramSwap.enable = true;
  nix.settings.experimental-features = [ "nix-command" ];
  system.defaultChannel = nixpkgsChannel;
  nix.gc = { automatic = true; dates = "weekly"; options = "--delete-older-than 14d"; };
  system.autoUpgrade.enable = false;
  security.sudo.enable = true;
  security.polkit.enable = true;
  services.openssh.enable = false;
  services.fstrim.enable = true;
  services.fwupd.enable = true;
  networking.firewall.enable = true;

  environment.systemPackages = with pkgs; [
    firefox libreoffice-stable vlc kdePackages.kate kdePackages.gwenview kdePackages.ark git fastfetch eirwenWallpapers firstLoginWallpaper
    nixos-install-tools nixos-rebuild nix
    (writeShellApplication {
      name = "nix-gui";
      runtimeInputs = [ nix pkgs.polkit ];
      text = ''
        if [[ $EUID -ne 0 ]]; then
          exec /run/wrappers/bin/pkexec env DISPLAY="''${DISPLAY:-}" \
            WAYLAND_DISPLAY="''${WAYLAND_DISPLAY:-}" XDG_RUNTIME_DIR="''${XDG_RUNTIME_DIR:-}" \
            DBUS_SESSION_BUS_ADDRESS="''${DBUS_SESSION_BUS_ADDRESS:-}" "$0" "$@"
        fi
        # Nix-GUI defaults to saving into a private copy under ~/.config. Eirwen
        # runs it elevated so its Save action edits the actual system manifesto.
        export NIXGUI_CONFIGURATION_PATH_CAN_BE_CORRUPTED=true
        exec nix --experimental-features 'nix-command flakes' run --accept-flake-config \
          github:nix-gui/nix-gui/f463b3e9683e3f3341bb0778c8f215de45441a92 \
          -- --config-path /etc/nixos/configuration.nix "$@"
      '';
    })
  ];
  environment.etc."xdg/applications/nix-gui.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Nix GUI
    Comment=Graphically edit the Eirwen NixOS manifesto
    Exec=nix-gui
    Icon=preferences-system
    Categories=System;Settings;
  '';
  environment.etc."xdg/autostart/sunshine-eirwen-wallpaper.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Eirwen wallpaper setup
    Exec=sunshine-eirwen-wallpaper
    NoDisplay=true
  '';
  environment.etc."sunshine/eirwen".source = ./assets;
  environment.etc."fastfetch/config.jsonc".text = ''
    { "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
      "logo": { "type": "kitty", "source": "/etc/sunshine/eirwen/logo.png" },
      "display": { "separator": "  " },
      "modules": [ "title", "os", "host", "kernel", "uptime", "packages", "shell", "display", "de", "wm", "theme", "icons", "terminal", "cpu", "gpu", "memory", "disk", "break", "colors" ] }
  '';
  services.snapper.configs = lib.mkIf (config.fileSystems."/".fsType == "btrfs") {
    root = {
      SUBVOLUME = "/";
      ALLOW_USERS = [ "@wheel" ];
      TIMELINE_CREATE = true;
      TIMELINE_CLEANUP = true;
      NUMBER_CLEANUP = true;
      NUMBER_LIMIT = "10";
      NUMBER_LIMIT_IMPORTANT = "5";
    };
  };

  system.stateVersion = "26.11";
}
