# Required by every account: the state version and the GNOME shortcut bridge.
# Other features add their shortcuts to my.shortcuts, so that dropping a
# feature also drops the shortcuts that would call its missing command.
args@{ config, pkgs, lib, ... }:

let
  shortcutCatalog = import ../../conf/shortcuts.list.nix;

  # Ski is not in nixpkgs: it comes with Serpantinum's flake, which the
  # account's flake hands over through extraSpecialArgs. null when it does not,
  # or when the account's Serpantinum is too old to have it.
  skiPackage = args.serpantinum.packages.${pkgs.stdenv.hostPlatform.system}.ski or null;
  useSki = config.my.fileManager == "ski" && skiPackage != null;

  commonApps = shortcutCatalog.commonApps // lib.optionalAttrs useSki {
    # By name, not by store path: GNOME saves the command in
    # shortcuts-override.json, where a store path would outlive the package
    explorer = lib.imap0 (i: field: if i == 1 then "ski" else field)
      shortcutCatalog.commonApps.explorer;
  };

  folderHandler = ''
    [Default Applications]
    inode/directory=ski.desktop
  '';

  # GNOME's list is flat: groups only exist so that a desktop can skip one
  allShortcuts = lib.foldl' (acc: group: acc // group) { } (lib.attrValues config.my.shortcuts);

  # Python script handling GNOME shortcuts sync.
  pythonSyncScript = pkgs.writeScript "convert-shortcuts.py" ''
    import sys
    import configparser
    import json
    import os
    import subprocess
    from typing import Dict, List

    def convertIniToJson() -> None:
        iniConfig: configparser.ConfigParser = configparser.ConfigParser(interpolation=None)
        iniConfig.read_string(sys.stdin.read())
        jsonOutput: Dict[str, List[str]] = {}
        
        for section in iniConfig.sections():
            shortcutName: str = iniConfig[section].get("name", "").strip("'")
            shortcutCommand: str = iniConfig[section].get("command", "").strip("'")
            shortcutBinding: str = iniConfig[section].get("binding", "").strip("'")
            jsonOutput[section] = [shortcutName, shortcutCommand, shortcutBinding]
            
        print(json.dumps(jsonOutput, indent=2))

    def applyJsonToGnome() -> None:
        # Read the generated base shortcuts JSON file.
        basePath: str = "/home/${config.home.username}/.config/shortcuts-base.json"
        with open(basePath, "r") as f:
            mergedShortcuts = json.load(f)
            
        overridePath: str = "/home/${config.home.username}/.config/shortcuts-override.json"
        if os.path.exists(overridePath):
            try:
                with open(overridePath, "r") as f:
                    overrides = json.load(f)
                    for k, v in overrides.items():
                        # my.fileManager picks between these two; the file
                        # still names the one in use when it was written
                        if k == "explorer" and k in mergedShortcuts and len(v) == 3 \
                                and os.path.basename(v[1]) in ("nautilus", "ski"):
                            v = [v[0], mergedShortcuts[k][1], v[2]]
                        if len(v) == 3 and v[1] != "":
                            mergedShortcuts[k] = v
            except Exception:
                pass

        pathBase = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
        pathsArray = "[" + ", ".join([f"'{pathBase}/{k}/'" for k in mergedShortcuts.keys()]) + "]"
        subprocess.run(["dconf", "write", pathBase, pathsArray])
            
        for key, data in mergedShortcuts.items():
            path: str = f"{pathBase}/{key}/"
            subprocess.run(["dconf", "write", f"{path}name", f"'{data[0]}'"])
            subprocess.run(["dconf", "write", f"{path}command", f"'{data[1]}'"])
            subprocess.run(["dconf", "write", f"{path}binding", f"'{data[2]}'"])

    if __name__ == "__main__":
        if len(sys.argv) > 1 and sys.argv[1] == "--apply":
            applyJsonToGnome()
        else:
            convertIniToJson()
  '';
in
{
  options.my.shortcuts = lib.mkOption {
    # uniq: two features defining the same shortcut is a mistake, not a merge
    type = lib.types.attrsOf (lib.types.attrsOf (lib.types.uniq (lib.types.listOf lib.types.str)));
    default = { };
    description = ''
      Application shortcuts by group of conf/shortcuts.list.nix, as
      [ "Display Name" "Command" "Binding" ]. GNOME gets all of them,
      hyprland-custom.nix all groups but fans.
    '';
  };

  options.my.fileManager = lib.mkOption {
    type = lib.types.enum [ "nautilus" "ski" ];
    default = "nautilus";
    description = ''
      File manager of the account, under GNOME and Hyprland: the one SUPER + E
      starts and the one other applications open folders with. "ski" also
      installs Ski, which needs a flake that hands over the serpantinum input
      and a Serpantinum that provides it; hyprland-custom.nix then makes it the
      default. Nautilus belongs to the system and stays installed either way.
    '';
  };

  # Declared here rather than in hyprland-custom.nix so that an account without
  # Hyprland that sets it (copied from the docs, say) still builds: the option
  # is then simply unused.
  options.my.serpantinum.shortcuts = lib.mkOption {
    type = lib.types.attrsOf (lib.types.nullOr lib.types.str);
    default = { };
    example = { "SUPER + Q" = "SUPER + X"; "SUPER + V" = null; };
    description = ''
      Serpantinum shortcuts to move or disable, keyed by the key as upstream's
      keybinds.lua writes it: a new key, null to disable, or the key itself to
      keep it unchanged. Defaults come from conf/hyprland-shortcuts.nix, one
      mkDefault per key, so that an account overrides them key by key.
    '';
  };

  # Declared here for the same reason
  options.my.hyprland.luaBinds = lib.mkOption {
    type = lib.types.attrsOf lib.types.str;
    default = { };
    example = { "SUPER + O" = "hl.dsp.window.pin()"; };
    description = ''
      Hyprland shortcuts a feature adds, as the key and the Lua expression to
      bind: a dispatcher or a function. For what my.shortcuts cannot say, which
      only starts commands. Checked against every other shortcut.
    '';
  };

  config = {
    # Home Manager requires the state version to match the system installation
    home.stateVersion = "25.11";

    # Shortcuts every account gets, whatever else its flake lists
    my.shortcuts.commonApps = commonApps;
    my.shortcuts.fans = { inherit (shortcutCatalog.fans) fanMinus10 fanPlus10; };

    # Every feature's shortcuts, read by the bridge below. The file keeps the
    # name it had when it only held the base set, because the script reads it
    xdg.configFile."shortcuts-base.json".text = builtins.toJSON allShortcuts;

    home.packages = lib.optional useSki skiPackage;

    # "Show in folder": applications ask the session bus for
    # org.freedesktop.FileManager1. This writes Ski's service in
    # ~/.local/share, which the bus reads before the system's Nautilus one.
    dbus.packages = lib.optional useSki skiPackage;

    # Folders opened with xdg-open. One file per desktop, read before
    # mimeapps.list, which applications rewrite and Nix must not own.
    xdg.configFile."gnome-mimeapps.list" = lib.mkIf useSki { text = folderHandler; };
    xdg.configFile."hyprland-mimeapps.list" = lib.mkIf useSki { text = folderHandler; };

    warnings = lib.optional (config.my.fileManager == "ski" && skiPackage == null) ''
      my.fileManager is "ski", but this flake provides no Ski, so Nautilus is
      kept: it needs a recent Serpantinum, and extraSpecialArgs = { inherit
      serpantinum; } (see docs/user/updating.md in /etc/nixos).
    '';

    # Groups are flattened above, so a name used in two groups would silently
    # lose one of its definitions
    assertions = [
      {
        assertion =
          let names = lib.concatMap lib.attrNames (lib.attrValues config.my.shortcuts);
          in builtins.length names == builtins.length (lib.unique names);
        message = "The same shortcut name is used in two groups of my.shortcuts (see conf/shortcuts.list.nix).";
      }
    ];
  
    # Note: We removed dconf.settings keybindings to let the bridge manage them dynamically

    # Background service to sync GNOME changes back to the JSON file
    systemd.user.services.shortcut-sync-back = {
      Unit = {
        Description = "Sync manual GNOME shortcut changes to local JSON storage";
      };
      Install = {
        WantedBy = [ "graphical-session.target" ];
      };
      Service = {
        ExecStart = "${pkgs.writeShellScript "sync-shortcuts" ''
          # 1. First, apply existing overrides from JSON to GNOME
          ${pkgs.python3}/bin/python3 ${pythonSyncScript} --apply

          # Monitor dconf for changes in custom keybindings
          ${pkgs.dconf}/bin/dconf watch /org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ | while read -r line
          do
            # Process output with external Python script to avoid bash escaping issues
            ${pkgs.dconf}/bin/dconf dump /org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ | ${pkgs.python3}/bin/python3 ${pythonSyncScript} > $HOME/.config/shortcuts-override.json
          done
        ''}";
      };
    };
  };
}
