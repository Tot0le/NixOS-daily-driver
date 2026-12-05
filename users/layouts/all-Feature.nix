# Transitional: still a module, so that existing flakes keep building
{ pkgs, ... }:

{
  imports = [
    ../features/base.nix
    ../features/git.nix
    ../features/gnome-custom.nix
    ../features/kitty-terminal.nix
    ../features/zsh-shell.nix
    ../features/hyprland-custom.nix
    ../features/kathara.nix
    ../features/pick-color.nix
    ../features/git-token.nix
    ../features/setup-db.nix
    ../features/setup-php.nix
    ../features/setup-java.nix
    ../features/setup-minecraft-server.nix
    ../features/fan-shortcuts.nix
  ];

  home.packages = with pkgs; [
    gitkraken
    vscode
    obsidian
    pinta
    jdk21
    eclipses.eclipse-java
    scenebuilder
    plantuml
    graphviz
    sonar-scanner-cli
    dbeaver-bin
  ];
}
