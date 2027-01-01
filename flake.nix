{
  description = "Personal NixOS configuration";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-26.11";

    # Not used by the system: the accounts' flakes follow these two, so that
    # every version is written here and nowhere else
    home-manager = {
      url = "github:nix-community/home-manager/release-26.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # v2.7.4, the version this configuration was tested with
    serpantinum.url = "github:ilyamiro/serpantinum/1ef8f80b86c7c11413aaea291e3cceaefe6d51bf";
  };

  outputs = { self, nixpkgs, ... }@inputs:
    let
      lib = nixpkgs.lib;

      # One directory per machine under hosts/. Its name is the host name, so
      # `nixos-rebuild --flake /etc/nixos` selects the right configuration alone.
      hostNames = builtins.attrNames
        (lib.filterAttrs (_: type: type == "directory") (builtins.readDir ./hosts));
    in {
      nixosConfigurations = lib.genAttrs hostNames (host: lib.nixosSystem {
        system = "x86_64-linux";
        # Exposes `inputs` as an argument of every NixOS module
        specialArgs = { inherit inputs; };
        modules = [
          ./configuration.nix
          ./hosts/${host}
          { networking.hostName = host; }
        ];
      });
    };
}
