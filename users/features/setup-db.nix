# setup-db: copies a PostgreSQL shell.nix into the current folder
{ pkgs, ... }:

{
  home.packages = [
    (pkgs.writeShellScriptBin "setup-db" (builtins.readFile ../../scripts/setup_db.sh))
  ];
}
