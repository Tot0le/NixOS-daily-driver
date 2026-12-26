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

  # Lunar belongs to the system (configuration.nix). An account's profile comes
  # before the system's in PATH, and Lunar's menu entry starts "lunarclient" by
  # that name, so this one command covers the menus and the terminal.
  lunarclient = pkgs.writeShellScriptBin "lunarclient" ''
    # Whatever becomes of the fix, Lunar opens
    ${pkgs.coreutils}/bin/timeout 25 ${lunar-azerty}/bin/lunar-azerty prepare || true
    exec /run/current-system/sw/bin/lunarclient "$@"
  '';
in
{
  # hiPrio: an account may also list lunar-client among its own packages
  home.packages = [ lunar-azerty (lib.hiPrio lunarclient) ];
}
