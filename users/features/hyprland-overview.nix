# Overview of the workspaces under Hyprland: SUPER + Tab shows them all, with
# their windows and the drawers. A program of its own, quickshell-overview, next
# to Serpantinum: neither needs the other to run. Does nothing without
# hyprland-custom.nix.
args@{ config, lib, pkgs, ... }:

let
  # Fetched here rather than through an input of the account's flake, so that
  # this file is the only line to add or delete. The patch is written for this
  # revision: a build fails when it no longer applies.
  upstream = pkgs.fetchFromGitHub {
    owner = "Shanu-Kumawat";
    repo = "quickshell-overview";
    rev = "4fc131d7eedb594cf9b4c2a081e65b82a036751f";
    hash = "sha256-L4kGuFhn7Sq2JEIiQEblS6GV1KQbOhs4e5iiPj9Mw+w=";
  };

  shell = pkgs.runCommand "hyprland-overview" { } ''
    cp -r ${upstream} $out
    chmod -R u+w $out
    patch -d $out -p1 < ${../../conf/overview/overview.patch}
    cp ${../../conf/overview/Appearance.colors.qml} $out/common/Appearance.colors.qml
  '';

  # The Quickshell that Serpantinum runs on, already installed with it, when the
  # account's flake hands Serpantinum over
  quickshell =
    args.serpantinum.inputs.nixpkgs.legacyPackages.${pkgs.stdenv.hostPlatform.system}.quickshell
      or pkgs.quickshell;

  toggle = pkgs.writeShellApplication {
    name = "hyprland-overview-toggle";
    runtimeInputs = [ quickshell pkgs.coreutils pkgs.util-linux pkgs.gnugrep ];
    text = builtins.readFile ../../conf/overview/toggle.sh;
  };

  hasDrawers = config.xdg.configFile ? "hypr/drawers.lua";
in
{
  my.hyprland.luaBinds."SUPER + TAB" =
    ''hl.dsp.exec_cmd("${lib.getExe toggle} ${shell}")'';

  # The program reads its settings here and nowhere else
  xdg.configFile."quickshell/overview/config.json".text = builtins.toJSON {
    # Appearance.colors.qml, which follows Serpantinum's theme
    appearance.colorSource = "matugen";
    overview = {
      # Without them, no window can be dropped on workspaces 6 to 10
      hideEmptyRows = false;
      # Shown even when empty, to have somewhere to drop a window
      specialWorkspaces = lib.optional hasDrawers "drawer-common";
    };
    # Windows of the other screen: paler, but still readable
    windowPreview.inactiveMonitorOpacity = 0.7;
  };
}
