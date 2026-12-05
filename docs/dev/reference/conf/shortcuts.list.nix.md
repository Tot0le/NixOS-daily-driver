# `conf/shortcuts.list.nix`

*Back to the [reference index](../README.md). Written from reading `conf/shortcuts.list.nix` and the three files that import it: `users/layouts/simple.nix`, `users/layouts/all-Feature.nix`, `users/features/hyprland-custom.nix`.*

## What it is for

The shared catalog of application shortcuts. It is a plain attribute set, not a module, and it feeds the keyboard shortcuts of GNOME and, for some layouts, of Hyprland. How a person uses and changes shortcuts is in [shortcuts](../../../user/shortcuts.md).

## Why it exists

One list serves both desktops: each entry is written once and converted by the layout or feature that reads it. The schema is in the first comment of the file: `name = [ "Display Name" "Command" "Binding" ];`, with the binding in GNOME accelerator syntax (`<Super>f`, `, XF86AudioMute`, `<Super><Ctrl>code:10`).

## What it contains

- `commonApps`: `browser` (`firefox`) and `explorer` (`nautilus`), then the volume keys, mute and the media keys (`pamixer` for volume, `playerctl` for the rest, including `stop`).
- `terminalTools`: `terminal` (`kitty`, `<Super>c`) and `togglePrompt` (command `toggle_prompt`, `<Super>t`).
- `adminApps`: empty.
- `graphicTools`: `picker` (command `pick_color.sh`, binding `<Super>ugrave`).
- `fans`: eight entries calling `fan_control.sh` (`minus 2`, `plus 2`, `minus 10`, `plus 10`, `set 50`, `set 80`, `set 100`, `auto`), on `<Super><Ctrl>` with the key codes 10 to 17.
- `systemOverrides`: two dconf paths and the values to give them (the two comments say "Release F1 key mapping" and "Override window group switching").

## Who reads it

- **`simple.nix`** builds the base set `commonApps` plus `fanMinus10` and `fanPlus10`, writes it to `~/.config/shortcuts-base.json`, and runs a small Python script from a user systemd service that writes the shortcuts into GNOME's dconf custom keybindings, merges `~/.config/shortcuts-override.json` on top, and watches dconf to write manual changes back to that override file.
- **`all-Feature.nix`** replaces the base file's content with `commonApps`, `adminApps`, `terminalTools`, `graphicTools` and `fans` together.
- **`hyprland-custom.nix`** takes `commonApps`, `terminalTools` and `graphicTools`, minus the names listed in its `coveredByUpstream` (`volUp`, `volDown`, `mute`, `play`, `next`, `prev`), converts each binding to a Hyprland key string (`<Super><Shift>f` becomes `SUPER + SHIFT + F`; a single letter is upper-cased), and for each writes `pcall(hl.unbind, key)` then `hl.bind(key, hl.dsp.exec_cmd(command))`. The `fans` entries are not read there. A build assertion stops the build when two shortcuts resolve to the same Hyprland key, counting the ones moved in [`conf/hyprland-shortcuts.nix`](hyprland-shortcuts.nix.md).
- No `.nix` or `.sh` file reads `systemOverrides`.

## How to change it safely

- Add an entry in the group that matches who should get it. Only the groups named above are read by the files listed in the previous section.
- The commands must exist for the account: `toggle_prompt` is installed by `users/features/zsh-shell.nix`, `pick_color.sh` by `all-Feature.nix`, `fan_control.sh` by `modules/cooling.nix`.
- Check with `home-manager build --flake .` from `~/.config/home-manager`, after `nix flake update daily-driver` ([updating](../../../user/updating.md#apply-a-change-made-in-this-repository)).

## Known traps

- The fan entries `fanMinus10` and `fanPlus10` are bound for GNOME in the base set, so every account has them, although no host imports `modules/cooling.nix` ([status](../../status.md#known-gaps)).
- `systemOverrides` is defined and read by nothing ([status](../../status.md#known-gaps)).
- Under Hyprland, `volUp`, `volDown`, `mute`, `play`, `next` and `prev` are left to upstream (`coveredByUpstream` in `hyprland-custom.nix`) and stay here for GNOME; `stop` is still bound from this catalog.
