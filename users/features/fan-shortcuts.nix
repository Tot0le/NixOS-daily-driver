# The fan shortcuts base.nix leaves out. They call fan_control.sh, which only
# modules/cooling.nix installs, at system level.
{ ... }:

let
  shortcutCatalog = import ../../conf/shortcuts.list.nix;
in
{
  # base.nix already defines these two
  my.shortcuts.fans = removeAttrs shortcutCatalog.fans [ "fanMinus10" "fanPlus10" ];
}
