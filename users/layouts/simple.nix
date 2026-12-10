# What a new account's flake starts with, read once when the account is
# created (users/render.nix). Afterwards the account's own flake is what counts.
{
  # Names of files in users/features/, without .nix
  features = [ "base" ];
  # nixpkgs attribute names
  packages = [ ];
}
