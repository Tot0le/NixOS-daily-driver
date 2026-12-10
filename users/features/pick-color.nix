# pick_color.sh, a colour picker, with its shortcut
{ pkgs, ... }:

let
  shortcutCatalog = import ../../conf/shortcuts.list.nix;
in
{
  home.packages = [
    # The catalog's picker entry calls the command by this name
    (pkgs.writeShellScriptBin "pick_color.sh" (builtins.readFile ../../scripts/pick_color.sh))
  ];

  my.shortcuts.graphicTools.picker = shortcutCatalog.graphicTools.picker;
}
