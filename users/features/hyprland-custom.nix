args@{ config, options, pkgs, lib, ... }:

let
  # Source tree the serpantinum package is built from. It also carries the
  # compositors/ examples, which the package itself does not install.
  upstream = config.programs.serpantinum.package.src;
  upstreamConfig = "${upstream}/compositors/hyprland/config";

  # Catalog entries upstream already covers: volume and media keys go through
  # the shell so its on-screen display stays in sync. They stay in the catalog
  # for GNOME but are not pushed to Hyprland.
  coveredByUpstream = [ "volUp" "volDown" "mute" "play" "next" "prev" ];

  # Each account pins its own Serpantinum, so an older one can still need a tool
  # that newer versions replaced
  serpantinumOlderThan = lib.versionOlder config.programs.serpantinum.package.version;

  # The shortcuts the account's features declared (see base.nix), so that a
  # dropped feature takes its shortcut with it. Fans were never bound here.
  hyprlandShortcuts = removeAttrs (
    lib.foldl' (acc: group: acc // group) { }
      (lib.attrValues (removeAttrs config.my.shortcuts [ "fans" ]))
  ) coveredByUpstream;

  # Upstream shortcuts moved (new key) or disabled (null): the defaults of
  # conf/hyprland-shortcuts.nix merged with the account's my.serpantinum.shortcuts.
  # A key mapped to itself only cancels a default, so it is not a remap at all.
  remaps = lib.filterAttrs (from: to: to != from) config.my.serpantinum.shortcuts;
  movedRemaps = lib.filterAttrs (_: to: to != null) remaps;
  disabledKeys = lib.attrNames (lib.filterAttrs (_: to: to == null) remaps);

  # keybinds.lua writes a key either as `mainMod .. " + Q"` or as a plain string
  superPrefix = "SUPER + ";
  luaKeyForms = key:
    (lib.optional (lib.hasPrefix superPrefix key)
      ''mainMod .. " + ${lib.removePrefix superPrefix key}"'')
    ++ [ ''"${key}"'' ];

  upstreamKeybinds = builtins.readFile "${upstreamConfig}/keybinds.lua";

  isBoundUpstream = key:
    lib.any (form: lib.hasInfix form upstreamKeybinds) (luaKeyForms key);

  # Drop the whole bind line of every disabled shortcut
  keptLines = lib.filter
    (line: !(lib.hasPrefix "hl.bind(" line
      && lib.any (key: lib.any (form: lib.hasInfix form line) (luaKeyForms key)) disabledKeys))
    (lib.splitString "\n" upstreamKeybinds);

  # Rewrite the key of every moved shortcut. One single pass, so swapping two
  # keys is safe.
  keyRewrites = lib.concatLists (lib.mapAttrsToList (from: to:
    (lib.optional (lib.hasPrefix superPrefix from) {
      pattern = ''mainMod .. " + ${lib.removePrefix superPrefix from}"'';
      replacement =
        if lib.hasPrefix superPrefix to
        then ''mainMod .. " + ${lib.removePrefix superPrefix to}"''
        else ''"${to}"'';
    })
    ++ [ { pattern = ''"${from}"''; replacement = ''"${to}"''; } ]
  ) movedRemaps);

  patchedKeybinds = builtins.replaceStrings
    (map (r: r.pattern) keyRewrites)
    (map (r: r.replacement) keyRewrites)
    (lib.concatStringsSep "\n" keptLines);

  # Upstream configuration directory with only keybinds.lua replaced
  hyprConfig = pkgs.runCommand "serpantinum-hyprland-config" { } ''
    cp -r ${upstreamConfig} $out
    chmod -R u+w $out
    cp ${pkgs.writeText "keybinds.lua" patchedKeybinds} $out/keybinds.lua
  '';

  # GNOME accelerator ("<Super><Shift>f", ", XF86AudioStop") to a Hyprland Lua
  # key string ("SUPER + SHIFT + F", "XF86AudioStop"). Single letters are
  # upper-cased because hl.unbind is case-sensitive and upstream binds "SUPER + F".
  toLuaKey = accel:
    let
      modTokens = [ "<Super>" "<Ctrl>" "<Shift>" "<Alt>" ];
      modNames = [ "SUPER" "CTRL" "SHIFT" "ALT" ];
      mods = lib.concatLists (lib.zipListsWith
        (token: name: lib.optional (lib.hasInfix token accel) name)
        modTokens modNames);
      rawKey = lib.removePrefix ", "
        (builtins.replaceStrings modTokens (map (_: "") modTokens) accel);
      key = if builtins.stringLength rawKey == 1 then lib.toUpper rawKey else rawKey;
    in lib.concatStringsSep " + " (mods ++ [ key ]);

  keyOf = data: toLuaKey (builtins.elemAt data 2);
  cmdOf = data: builtins.elemAt data 1;
  luaBinds = config.my.hyprland.luaBinds;
  allKeys = (lib.attrValues movedRemaps) ++ lib.mapAttrsToList (_: keyOf) hyprlandShortcuts
    ++ lib.attrNames luaBinds;

  # A block written inline in a flake's module list has no file name of its own
  fileName = file:
    if file == "<unknown-file>"
    then "an inline block of the account's flake.nix"
    else file;
  # The files that set a key of my.serpantinum.shortcuts, so that a failed
  # assertion says which file to fix: the account's flake or upstream's defaults
  filesSetting = key: lib.unique (map (def: fileName def.file)
    (lib.filter (def: def.value ? ${key})
      options.my.serpantinum.shortcuts.definitionsWithLocations));
  describeRemap = from:
    "  \"${from}\" (set in ${lib.concatStringsSep ", " (filesSetting from)})";

  # What breaks each rule, checked on the merged result
  duplicateKeys = lib.filter (key: lib.count (k: k == key) allKeys > 1) (lib.unique allKeys);
  describeDuplicate = key:
    "  \"${key}\", the target of:\n"
    + lib.concatMapStringsSep "\n" (from: "  ${describeRemap from}")
        (lib.attrNames (lib.filterAttrs (_: to: to == key) movedRemaps))
    + lib.concatMapStrings (name: "\n    catalog entry ${name} (conf/shortcuts.list.nix)")
        (lib.attrNames (lib.filterAttrs (_: data: keyOf data == key) hyprlandShortcuts))
    + lib.optionalString (luaBinds ? ${key}) "\n    a feature's shortcut (my.hyprland.luaBinds)";
  unboundKeys = lib.filter (key: !(isBoundUpstream key)) (lib.attrNames remaps);
  takenTargets = lib.attrNames (lib.filterAttrs
    (_: to: isBoundUpstream to && !(remaps ? ${to})) movedRemaps);
  coveredByLuaBinds = lib.filter (key: isBoundUpstream key && !(remaps ? ${key}))
    (lib.attrNames luaBinds);

  # Upstream's defaults, one mkDefault per key: a whole-set mkDefault would be
  # dropped entirely as soon as an account set any key. _file makes errors
  # point at the defaults file rather than at this one.
  upstreamDefaults = {
    _file = toString ../../conf/hyprland-shortcuts.nix;
    my.serpantinum.shortcuts =
      lib.mapAttrs (_: lib.mkDefault) (import ../../conf/hyprland-shortcuts.nix);
  };

  # Each catalog shortcut replaces any upstream bind on the same key.
  # pcall: unbinding a key nothing is bound to must not abort the config.
  catalogBinds = lib.concatStringsSep "\n" (lib.mapAttrsToList (_: data: ''
    pcall(hl.unbind, ${builtins.toJSON (keyOf data)})
    hl.bind(${builtins.toJSON (keyOf data)}, hl.dsp.exec_cmd(${builtins.toJSON (cmdOf data)}))
  '') hyprlandShortcuts);

  # An error in one of them is shown, and must not take the rest of the file
  # down, local.lua included
  featureBinds = lib.concatStringsSep "\n" (lib.mapAttrsToList (key: action: ''
    do
      local ok, err = pcall(function() hl.bind(${builtins.toJSON key}, ${action}) end)
      if not ok then
        hl.notification.create({ text = ${builtins.toJSON key} .. ": " .. tostring(err), duration = 15000, icon = "error" })
      end
    end
  '') luaBinds);
in
{
  # Serpantinum's own module comes with this feature, so that deleting this one
  # line of an account's flake drops the whole shell. The flake hands its input
  # over through extraSpecialArgs: imports are resolved before config exists, so
  # an argument set in _module.args would silently not be seen here. Flakes
  # created before 9 December 2026 list the module themselves and hand nothing
  # over; loading it from both places would fail ("already declared").
  imports = [ upstreamDefaults ]
    ++ lib.optional (args ? serpantinum) args.serpantinum.homeManagerModules.default;

  # Serpantinum's own file manager, when the account's version provides it (see
  # base.nix); an account keeps Nautilus with my.fileManager = "nautilus"
  my.fileManager = lib.mkIf
    (args ? serpantinum && args.serpantinum.packages.${pkgs.stdenv.hostPlatform.system} ? ski)
    (lib.mkDefault "ski");

  programs.serpantinum = {
    enable = true;
    # The Hyprland autostart launches the daemon; the default systemd unit is
    # tied to graphical-session.target and would also start in a GNOME session
    systemd.enable = false;
    # Only the starting values of a new account: the module writes settings.json
    # once, and the shell owns the file afterwards
    settings = {
      # Upstream suspends after ten minutes by default, and suspend hard-locks
      # the desktop hosts/nixos-desktop (docs/dev/maintainer-notes.md)
      idle.actions.suspend.enabled = lib.mkDefault false;
      # Upstream counts its users with a daily request to its author's server;
      # opting in is left to each account
      general.dailyPing = lib.mkDefault false;
    };
  };

  assertions = [
    {
      assertion = duplicateKeys == [ ];
      message = "my.serpantinum.shortcuts: two shortcuts end up on the same Hyprland key:\n"
        + lib.concatMapStringsSep "\n" describeDuplicate duplicateKeys;
    }
    {
      assertion = unboundKeys == [ ];
      message = "my.serpantinum.shortcuts: serpantinum binds no such key (misspelt, or renamed or removed upstream; write it as conf/hyprland-shortcuts.nix does):\n"
        + lib.concatMapStringsSep "\n" describeRemap unboundKeys;
    }
    {
      assertion = takenTargets == [ ];
      message = "my.serpantinum.shortcuts: these shortcuts move onto a key serpantinum already uses; move or disable that key too:\n"
        + lib.concatMapStringsSep "\n" (from: "${describeRemap from} -> \"${movedRemaps.${from}}\"") takenTargets;
    }
    {
      assertion = coveredByLuaBinds == [ ];
      message = "my.hyprland.luaBinds: a feature binds a key serpantinum already uses; move or disable that key in my.serpantinum.shortcuts, or drop the feature:\n"
        + lib.concatMapStringsSep "\n" (key: "  \"${key}\"") coveredByLuaBinds;
    }
  ];

  # Compositor modules read from upstream, with the shortcut changes applied
  xdg.configFile."hypr/config".source = hyprConfig;

  # Upstream entry point, followed by this machine's overrides
  xdg.configFile."hypr/hyprland.lua".text =
    builtins.readFile "${upstream}/compositors/hyprland/hyprland.lua"
    + ''

      -- Machine overrides, placed after the upstream modules so they win.
      -- Upstream defaults to a US keyboard; this machine is AZERTY.
      hl.config({ input = { kb_layout = "fr" } })
      -- By default Hyprland moves the mouse pointer to the middle of a window or
      -- screen that a program or a shortcut focuses: each click in the overview
      -- sent it to the middle of the screen. An account that prefers that sets
      -- no_warps = false in its local.lua, which is read last.
      hl.config({ cursor = { no_warps = true } })

      -- Shortcuts from the shared catalog
      ${catalogBinds}

      -- Workspaces by physical key code, so they work on AZERTY, where the digit
      -- row needs Shift. Bound straight to Hyprland instead of going through
      -- `serpantinum msg workspace`, which does nothing under a Lua config
      -- before Serpantinum v2.6.0.
      -- Wrapped in pcall: a mistake here must not take the shortcuts above down.
      for i = 1, 10 do
        local code = "code:" .. (9 + i)
        local ws = tostring(i)
        pcall(hl.unbind, "SUPER + " .. (i % 10))
        pcall(hl.unbind, "SUPER + SHIFT + " .. (i % 10))
        pcall(function()
          hl.bind("SUPER + " .. code, hl.dsp.focus({ workspace = ws }))
          hl.bind("SUPER + SHIFT + " .. code, hl.dsp.window.move({ workspace = ws }))
        end)
      end

      -- Shortcuts of the features that need more than a command
      ${featureBinds}

      -- Per-user overrides: edit ~/.config/hypr/local.lua, then `hyprctl reload`
      require("local")
    '';

  # Each user gets a commented local.lua once, copied from the template; it is
  # never overwritten afterwards
  home.activation.ensureHyprLocalLua = lib.hm.dag.entryAfter [ "linkGeneration" ] ''
    if [ ! -e "$HOME/.config/hypr/local.lua" ]; then
      install -Dm644 ${../templates/hypr-local.lua} "$HOME/.config/hypr/local.lua"
    fi
  '';

  # Tools called by the upstream autostart and keybindings, plus what the
  # catalog shortcuts and the shell UI need
  home.packages = with pkgs; [
    playerctl                  # media keys
    pamixer                    # volume entries of the shared catalog (GNOME)
    pulseaudio                 # provides pactl, called by the shell (client tools only: the server stays disabled)
    nerd-fonts.iosevka         # shell UI icons
    nerd-fonts.jetbrains-mono  # same fonts the previous setup installed
    jq
    tree
    ripgrep
    fd
  ]
  # Started by the autostart of older versions; newer ones use their own programs
  ++ lib.optional (serpantinumOlderThan "2.3.2") easyeffects  # audio effects
  ++ lib.optional (serpantinumOlderThan "2.6.4") cliphist;    # clipboard history
}
