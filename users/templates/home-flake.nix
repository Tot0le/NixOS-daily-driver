# Seeded once into ~/.config/home-manager/flake.nix by the system activation
# script, then owned by the user: it is never overwritten afterwards.
# Written from /etc/nixos/users/templates/home-flake.nix by users/render.nix,
# with the features and applications of the account's layout.
{
  description = "Home Manager configuration for @USERNAME@";

  inputs = {
    # Shared features: this repository at its last commit on the branch checked
    # out in /etc/nixos; uncommitted changes are not seen. It also decides the
    # versions below. Take newer ones with: nix flake update etc-nixos
    # Reading another account's repository relies on the system's
    # safe.directory setting (configuration.nix).
    etc-nixos.url = "git+file:///etc/nixos?ref=HEAD";
    nixpkgs.follows = "etc-nixos/nixpkgs";
    home-manager.follows = "etc-nixos/home-manager";
    serpantinum.follows = "etc-nixos/serpantinum";
  };

  outputs = { nixpkgs, home-manager, etc-nixos, serpantinum, ... }:
    let
      pkgs = import nixpkgs {
        system = "x86_64-linux";
        config.allowUnfree = true;
      };
    in {
      homeConfigurations."@USERNAME@" = home-manager.lib.homeManagerConfiguration {
        inherit pkgs;
        # hyprland-custom.nix loads Serpantinum from this input, so deleting
        # that feature's line is enough to drop the shell
        extraSpecialArgs = { inherit serpantinum; };
        modules = [
          # @MODULES@
          {
            home.username = "@USERNAME@";
            home.homeDirectory = "/home/@USERNAME@";
            programs.home-manager.enable = true;
          }
          # Personal additions go below this line
          # Serpantinum shortcuts (does nothing without hyprland-custom.nix):
          # a new key moves one, null disables it. Every key, as written here:
          # /etc/nixos/conf/hyprland-shortcuts.nix
          {
            my.serpantinum.shortcuts = {
              # "SUPER + Q" = "SUPER + X"; "SUPER + V" = null;
            };
          }
        ];
      };
    };
}
