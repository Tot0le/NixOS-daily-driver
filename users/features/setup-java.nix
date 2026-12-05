# setup-java: copies a Java shell.nix into the current folder
{ pkgs, ... }:

{
  home.packages = [
    (pkgs.writeShellScriptBin "setup-java" (builtins.readFile ../../scripts/setup_java.sh))
  ];
}
