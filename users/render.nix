# Writes a new account's flake from users/templates/home-flake.nix and a
# layout, for configuration.nix. tools/migrate-home-flake.sh uses modulesBlock
# too, so that an older flake moved to this format gets the same lines as a
# new account. Builtins only: the script evaluates it without nixpkgs.
let
  # Indentation of the module list in the template
  indent = "          ";
  # ${daily-driver} stays literal: the account's flake resolves it
  featureLine = name: ''${indent}"''${daily-driver}/users/features/${name}.nix"'';
  packageLine = name: "${indent}    ${name}";
in
rec {
  # The lines that replace the module placeholder line of the template
  modulesBlock = layout: builtins.concatStringsSep "\n" (
    [ "${indent}# Features: delete a line to drop one. base.nix is required." ]
    ++ map featureLine layout.features
    ++ [
      "${indent}# Applications: delete a name to drop one, or add any nixpkgs name"
      "${indent}# (search with: nix search nixpkgs <word>)"
      "${indent}({ pkgs, ... }: {"
      "${indent}  home.packages = with pkgs; ["
    ]
    ++ map packageLine layout.packages
    ++ [
      "${indent}  ];"
      "${indent}})"
    ]
  );

  flake = { template, username, nixpkgsRev, layout }:
    builtins.replaceStrings
      [ "@USERNAME@" "@NIXPKGS_REV@" "${indent}# @MODULES@" ]
      [ username nixpkgsRev (modulesBlock layout) ]
      template;
}
