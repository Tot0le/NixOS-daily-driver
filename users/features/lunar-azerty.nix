# Lunar Client on an AZERTY keyboard: makes the digit row work everywhere in
# Minecraft 1.8 (scripts/lunar_azerty.py says how), under Hyprland and GNOME.
# Does nothing with another keyboard.
{ lib, pkgs, ... }:

let
  lunar-azerty = pkgs.writeShellApplication {
    name = "lunar-azerty";
    runtimeInputs = [ pkgs.xkbcomp pkgs.xprop pkgs.libnotify ];
    text = ''
      exec ${pkgs.python3}/bin/python3 -I ${../../scripts/lunar_azerty.py} "$@"
    '';
  };

  # Lunar's menu entry starts "lunarclient" by that name, so this one command
  # covers the menus and the terminal.
  lunarclient = pkgs.writeShellScriptBin "lunarclient" ''
    # Whatever becomes of the fix, Lunar opens
    ${pkgs.coreutils}/bin/timeout 25 ${lunar-azerty}/bin/lunar-azerty prepare || true
    exec ${pkgs.lunar-client}/bin/lunarclient "$@"
  '';
in
{
  imports = [ ./lunar-client.nix ];

  # hiPrio: lunar-client.nix installs a command of the same name
  home.packages = [ lunar-azerty (lib.hiPrio lunarclient) ];
}
