# What a new account's flake starts with, read once when the account is
# created (users/render.nix). Afterwards the account's own flake is what counts.
{
  # Names of files in users/features/, without .nix. Left out: curseforge,
  # which is unfinished, and lunar-azerty, which each account chooses knowingly
  # (docs/user/lunar-client.md).
  features = [
    "base"
    "git"
    "gnome-custom"
    "kitty-terminal"
    "zsh-shell"
    "hyprland-custom"
    "hyprland-drawers"
    "hyprland-overview"
    "kathara"
    "pick-color"
    "git-token"
    "setup-db"
    "setup-php"
    "setup-java"
    "setup-minecraft-server"
    "fan-shortcuts"
  ];

  # nixpkgs attribute names; a dot reaches into a package set
  packages = [
    "gitkraken"
    "vscode"
    "obsidian"
    "pinta"
    "jdk21"
    "eclipses.eclipse-java"
    "scenebuilder"
    "plantuml"
    "graphviz"
    "sonar-scanner-cli"
    "dbeaver-bin"
  ];
}
