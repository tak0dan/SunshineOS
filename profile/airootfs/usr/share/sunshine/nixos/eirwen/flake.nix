{
  description = "Eirwen, a SunshineOS NixOS system shaped by the Tak_OS manifesto";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs, ... }:
  let system = "x86_64-linux";
  in {
    nixosConfigurations.eirwen = nixpkgs.lib.nixosSystem {
      inherit system;
      modules = [ ./configuration.nix ];
    };
  };
}
