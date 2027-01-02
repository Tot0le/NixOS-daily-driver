# Lunar Client, with its icon where the menus look for it.
# lunar-azerty.nix already includes this feature.
{ pkgs, ... }:

let
  # The package puts its icon outside any icon theme
  icon = pkgs.runCommand "lunar-client-icon" { } ''
    install -Dm444 ${pkgs.lunar-client}/share/icons/lunarclient.png \
      $out/share/icons/hicolor/512x512/apps/lunarclient.png
  '';
in
{
  home.packages = [ pkgs.lunar-client icon ];
}
