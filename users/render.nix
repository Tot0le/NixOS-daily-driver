# Writes a new account's flake from users/templates/home-flake.nix and a
# layout, for configuration.nix. tools/migrate-home-flake.sh uses modulesBlock
# too, so that an older flake moved to this format gets the same lines as a
# new account. Builtins only: the script evaluates it without nixpkgs.
let
  # Indentation of the module list in the template
  indent = "          ";
  # ${etc-nixos} stays literal: the account's flake resolves it
  featureLine = name: ''${indent}"''${etc-nixos}/users/features/${name}.nix"'';
  # Writes a feature's line, with the layout's comment above it if there is one
  featureLines = notes: name:
    map (line: "${indent}# ${line}") (notes.${name} or [ ])
    ++ [ (featureLine name) ];
  packageLine = name: "${indent}    ${name}";
in
rec {
  # The lines that replace the module placeholder line of the template
  modulesBlock = layout: builtins.concatStringsSep "\n" (
    [ "${indent}# Features: delete a line to drop one. base.nix is required." ]
    ++ builtins.concatMap (featureLines (layout.notes or { })) layout.features
    ++ [
      "${indent}# Applications: delete a name to drop one, or add any nixpkgs name"
      # The website rather than `nix search nixpkgs`, which evaluates the whole
      # of nixpkgs and is slow
      "${indent}# (find names on https://search.nixos.org/packages)"
      "${indent}({ pkgs, ... }: {"
      "${indent}  home.packages = with pkgs; ["
    ]
    ++ map packageLine layout.packages
    ++ [
      "${indent}  ];"
      "${indent}})"
    ]
  );

  flake = { template, username, layout }:
    builtins.replaceStrings
      [ "@USERNAME@" "${indent}# @MODULES@" ]
      [ username (modulesBlock layout) ]
      template;
}
