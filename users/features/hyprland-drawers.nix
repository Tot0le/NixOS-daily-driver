# Drawers under Hyprland: SUPER + S shows or hides the drawer of the current
# workspace, SUPER + the key above Tab the one shared by all workspaces; with
# SHIFT, the active window goes in or out. Does nothing without
# hyprland-custom.nix.
{ lib, ... }:

{
  xdg.configFile."hypr/drawers.lua".source = ../../conf/hypr/drawers.lua;

  my.hyprland.luaBinds = {
    "SUPER + S" = ''require("drawers").toggle'';
    "SUPER + SHIFT + S" = ''require("drawers").move'';
    # By position: the key above Tab is "twosuperior" on AZERTY, "grave" on QWERTY
    "SUPER + code:49" = ''require("drawers").toggle_common'';
    "SUPER + SHIFT + code:49" = ''require("drawers").move_common'';
  };

  # Serpantinum's calendar, which gives its key up
  my.serpantinum.shortcuts."SUPER + S" = lib.mkDefault "SUPER + ALT + S";
}
