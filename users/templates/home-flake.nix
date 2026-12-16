# Seeded once into ~/.config/home-manager/flake.nix by the system activation
# script, then owned by the user: it is never overwritten afterwards.
# Written from /etc/nixos/users/templates/home-flake.nix by users/render.nix,
# with the features and applications of the account's layout.
{
  description = "Home Manager configuration for @USERNAME@";

  inputs = {
    # Same nixpkgs revision as the system when the account was created, so that a
    # newer revision cannot break a package the system builds fine
    nixpkgs.url = "github:nixos/nixpkgs/@NIXPKGS_REV@";
    home-manager = {
      url = "github:nix-community/home-manager/release-26.05";
      # Same nixpkgs everywhere, to avoid downloading a second copy
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # Shared features: this repository at its last commit on the
    # branch checked out in /etc/nixos; uncommitted changes are not
    # seen. Take newer commits with: nix flake update etc-nixos
    etc-nixos = {
      # The lock records a commit, not a hash of the whole folder, so
      # that the administrator's work does not break this flake. Reading
      # another account's repository relies on the system's
      # safe.directory setting (configuration.nix).
      url = "git+file:///etc/nixos?ref=HEAD";
      # Used as a plain source tree, not as a flake
      flake = false;
    };
    # Serpantinum at the revision this configuration was tested with (v2.3.0):
    # without a revision, each new account would get whatever upstream has that
    # day, which nobody has built here. `nix flake update serpantinum` does not
    # move it. To update, put another revision in place of this one and build
    # before switching: see /etc/nixos/docs/user/updating.md (Update Serpantinum).
    serpantinum.url = "github:ilyamiro/serpantinum/e0c1d79375bc7adfd01fecb8a4e319d521df1ea9";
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
