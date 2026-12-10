# setup-php: copies a PHP shell.nix into the current folder
{ pkgs, ... }:

{
  home.packages = [
    (pkgs.writeShellScriptBin "setup-php" (builtins.readFile ../../scripts/setup_php.sh))
  ];
}
