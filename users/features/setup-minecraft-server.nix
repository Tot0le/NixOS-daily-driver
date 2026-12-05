# setup-minecraft-server: prepares a Minecraft server folder
{ pkgs, ... }:

{
  home.packages = [
    (pkgs.writeShellScriptBin "setup-minecraft-server" (builtins.readFile ../../scripts/setup_minecraft_server.sh))
  ];
}
