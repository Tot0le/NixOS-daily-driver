# What a new account's flake starts with, read once when the account is
# created (users/render.nix). Afterwards the account's own flake is what counts.
{
  # Names of files in users/features/, without .nix. Left out: curseforge,
  # which is unfinished.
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
    "lunar-azerty"
  ];

  # Comments written above a feature in the account's flake, one string per line
  notes = {
    lunar-azerty = [
      "Lunar Client, with a fix for AZERTY keyboards (does nothing with another one)."
      "Lunar without the fix: replace lunar-azerty.nix with lunar-client.nix."
      "No rule of Lunar or Hypixel clearly allows the fix: read /etc/nixos/docs/user/lunar-client.md."
    ];
  };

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
