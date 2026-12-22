{ config, lib, pkgs, ... }:
let
  nixpkgsRevision = lib.removeSuffix "\n" (builtins.readFile ./nixpkgs-revision);
  nixpkgsChannel = "https://github.com/NixOS/nixpkgs/archive/${nixpkgsRevision}.tar.gz";
  # Sunshine command-line tools for NixOS (doctor, update, snapshot, backup, ...), pinned to a release
  sunshineTools = pkgs.callPackage ((builtins.fetchTarball {
    url = "https://github.com/tak0dan/sunshine-tools-nixos/archive/refs/tags/v0.1.1.tar.gz";
    sha256 = "0127zj9j1zi80kqjv4h9vnnd82laywvvpfarxawjg9ylsg7m0v6s";
  }) + "/nix/package.nix") { };
  eirwenAssets = ./assets;
  fastfetchLogoAliases = pkgs.runCommand "sunshine-eirwen-fastfetch-logo-aliases" {} ''
    mkdir -p "$out"
    for sun in sol sirius betelgeuse capella polaris canopus eirwen eliz; do
      ln -s ${./assets/fastfetch}/$sun.png "$out/$sun.png"
    done
    ln -s ${./assets/fastfetch}/sunshine_os.txt "$out/sunshineos.txt"
  '';
  # Keep upstream Fastfetch intact; resolve Sun aliases at the CLI boundary.
  sunshineFastfetch = pkgs.writeShellApplication {
    name = "fastfetch";
    runtimeInputs = [ pkgs.fastfetch ];
    text = ''
      export SUNSHINE_FASTFETCH_REAL="${pkgs.fastfetch}/bin/fastfetch"
      export FASTFETCH_LOGO_ALIAS_DIR="/etc/sunshine/fastfetch/logos"
      exec ${pkgs.bash}/bin/bash ${./sunshine-fastfetch} "$@"
    '';
  };
  eirwenWallpapers = pkgs.runCommand "sunshine-eirwen-wallpapers" {} ''
    for n in 1 2 3 4 5; do
      d="$out/share/wallpapers/Sunshine-Eirwen-$n/contents"
      mkdir -p "$d/images"
      cp ${eirwenAssets}/wallpaper-$n-3840x2160.jpg "$d/images/3840x2160.jpg"
      cp ${eirwenAssets}/wallpaper-$n-1920x1080.jpg "$d/images/1920x1080.jpg"
      cp ${eirwenAssets}/wallpaper-$n-1920x1080.jpg "$d/screenshot.jpg"
      printf '{ "KPlugin": { "Id": "Sunshine-Eirwen-%s", "Name": "Sunshine Eirwen %s", "Authors": [ { "Name": "SunshineOS" } ] } }\\n' "$n" "$n" > "$d/metadata.json"
    done
    for style in professional ascii minimal abstract unique; do
      d="$out/share/wallpapers/Sunshine-Eirwen-$style/contents"
      mkdir -p "$d/images"
      cp ${eirwenAssets}/collection/$style-3840x2160.jpg "$d/images/3840x2160.jpg"
      cp ${eirwenAssets}/collection/$style-1920x1080.jpg "$d/images/1920x1080.jpg"
      cp ${eirwenAssets}/collection/$style-1920x1080.jpg "$d/screenshot.jpg"
      printf '{ "KPlugin": { "Id": "Sunshine-Eirwen-%s", "Name": "Sunshine Eirwen %s", "Authors": [ { "Name": "SunshineOS" } ] } }\\n' "$style" "$style" > "$d/metadata.json"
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

  # This is the complete, plain NixOS configuration. Edit it with the GUI editor,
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
  # Install-time opt-ins from the SunshineOS star map are inserted below.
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
    # Optional applications selected in Calamares are declared as plain Nixpkgs attributes here.
    # SUNSHINE_APP_PACKAGES_BEGIN
    # SUNSHINE_APP_PACKAGES_END
    kdePackages.kate kdePackages.ark git sunshineTools sunshineFastfetch eirwenWallpapers firstLoginWallpaper
    nixos-install-tools nixos-rebuild nix
    (writeShellApplication {
      name = "eirwen-config-editor";
      runtimeInputs = [ kdePackages.kate pkgs.polkit ];
      text = ''
        if [[ $EUID -ne 0 ]]; then
          exec /run/wrappers/bin/pkexec env DISPLAY="''${DISPLAY:-}" \
            WAYLAND_DISPLAY="''${WAYLAND_DISPLAY:-}" XDG_RUNTIME_DIR="''${XDG_RUNTIME_DIR:-}" \
            DBUS_SESSION_BUS_ADDRESS="''${DBUS_SESSION_BUS_ADDRESS:-}" \
            QT_QPA_PLATFORM="''${QT_QPA_PLATFORM:-}" "$0" "$@"
        fi
        exec kate /etc/nixos/configuration.nix "$@"
      '';
    })
    (writeShellApplication {
      name = "eirwen-config-apply";
      runtimeInputs = [ nixos-rebuild pkgs.polkit ];
      text = ''
        if [[ $EUID -ne 0 ]]; then
          exec /run/wrappers/bin/pkexec "$0" "$@"
        fi
        exec nixos-rebuild switch "$@"
      '';
    })
  ];
  environment.sessionVariables.FASTFETCH_LOGO_ALIAS_DIR = "/etc/sunshine/fastfetch/logos";
  environment.etc."sunshine/fastfetch/logos".source = fastfetchLogoAliases;
  environment.etc."xdg/applications/eirwen-config-editor.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Edit Eirwen Configuration
    Comment=Edit the plain NixOS configuration.nix manifesto
    Exec=eirwen-config-editor
    Icon=preferences-system
    Categories=System;Settings;
  '';
  environment.etc."xdg/applications/eirwen-config-apply.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Apply Eirwen Configuration
    Comment=Rebuild Eirwen from /etc/nixos/configuration.nix
    Exec=konsole -e eirwen-config-apply
    Icon=system-software-update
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
  environment.etc."sunshine/sun".text = "eirwen\n";
  environment.etc."xdg/fastfetch/config.jsonc".text = ''
    { "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
      "logo": { "type": "auto", "source": "/etc/sunshine/fastfetch/logos/eirwen.png" },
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
