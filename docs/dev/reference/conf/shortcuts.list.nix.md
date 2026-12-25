# `conf/shortcuts.list.nix`

*Back to the [reference index](../README.md). Written from reading `conf/shortcuts.list.nix` and the files that import it: `users/features/base.nix`, `kitty-terminal.nix`, `zsh-shell.nix`, `pick-color.nix` and `fan-shortcuts.nix` in the same folder.*

## What it is for

The shared catalog of application shortcuts. It is a plain attribute set, not a module, and it feeds the keyboard shortcuts of GNOME and, for the accounts that have `hyprland-custom.nix`, of Hyprland. How a person uses and changes shortcuts is in [shortcuts](../../../user/shortcuts.md).

## Why it exists

One list serves both desktops: each entry is written once and given to an account by the feature whose command it calls. The schema is in the first comment of the file: `name = [ "Display Name" "Command" "Binding" ];`, with the binding in GNOME accelerator syntax (`<Super>f`, `, XF86AudioMute`, `<Super><Ctrl>code:10`).

## What it contains

- `commonApps`: `browser` (`firefox`) and `explorer` (`nautilus`, replaced by `ski` in `base.nix` for an account whose `my.fileManager` is `"ski"`), then the volume keys, mute and the media keys (`pamixer` for volume, `playerctl` for the rest, including `stop`).
- `terminalTools`: `terminal` (`kitty`, `<Super>c`) and `togglePrompt` (command `toggle_prompt`, `<Super>t`).
- `adminApps`: empty.
- `graphicTools`: `picker` (command `pick_color.sh`, binding `<Super>ugrave`).
- `fans`: eight entries calling `fan_control.sh` (`minus 2`, `plus 2`, `minus 10`, `plus 10`, `set 50`, `set 80`, `set 100`, `auto`), on `<Super><Ctrl>` with the key codes 10 to 17.
- `systemOverrides`: two dconf paths and the values to give them (the two comments say "Release F1 key mapping" and "Override window group switching").

## Who reads it

The features pick entries from it into the option `my.shortcuts`, declared in `users/features/base.nix` and kept by group of the catalog. Each entry may be defined only once: a second definition stops the build instead of merging.

- **`base.nix`** adds `commonApps` plus `fanMinus10` and `fanPlus10`, writes every entry of `my.shortcuts` (all groups together) to `~/.config/shortcuts-base.json`, and runs a small Python script from a user systemd service that writes the shortcuts into GNOME's dconf custom keybindings, merges `~/.config/shortcuts-override.json` on top, and watches dconf to write manual changes back to that override file. That file keeps every shortcut, not only the ones changed by hand, so an `explorer` command saved as `nautilus` or `ski` (a store path ending in `ski` included) is replaced by the one `my.fileManager` picks; its key, and any other command, are kept.
- **`kitty-terminal.nix`** adds `terminal`, **`zsh-shell.nix`** `togglePrompt`, **`pick-color.nix`** `picker`, and **`fan-shortcuts.nix`** the six `fans` entries `base.nix` leaves out.
- **`hyprland-custom.nix`** takes every group of `my.shortcuts` except `fans`, minus the names listed in its `coveredByUpstream` (`volUp`, `volDown`, `mute`, `play`, `next`, `prev`), converts each binding to a Hyprland key string (`<Super><Shift>f` becomes `SUPER + SHIFT + F`; a single letter is upper-cased), and for each writes `pcall(hl.unbind, key)` then `hl.bind(key, hl.dsp.exec_cmd(command))`. The `fans` entries are not read there. A build assertion stops the build when two shortcuts resolve to the same Hyprland key, counting the ones moved in [`conf/hyprland-shortcuts.nix`](hyprland-shortcuts.nix.md).
- No `.nix` or `.sh` file reads `systemOverrides` or `adminApps`.

## How to change it safely

- An entry reaches no one until a feature adds it to `my.shortcuts`: add it in the feature that installs its command, so that dropping the feature drops the shortcut too.
- The commands must exist for the account: `toggle_prompt` is installed by `users/features/zsh-shell.nix`, `pick_color.sh` by `users/features/pick-color.nix`, `fan_control.sh` by `modules/cooling.nix`.
- Check with `home-manager build --flake . --override-input etc-nixos git+file:///etc/nixos` from `~/.config/home-manager`, which builds the uncommitted change without touching the account's lock ([maintenance](../../maintenance.md#deliver-a-change-to-the-accounts)); accounts get it once it is committed, after `nix flake update etc-nixos` ([updating](../../../user/updating.md#apply-a-change-made-in-this-repository)).

## Known traps

- The fan entries `fanMinus10` and `fanPlus10` are bound for GNOME in the base set, so every account has them, although only `hosts/nixos-victus` imports `modules/cooling.nix` ([status](../../status.md#known-gaps)).
- `systemOverrides` and `adminApps` (empty) are defined and read by nothing ([status](../../status.md#known-gaps)).
- Under Hyprland, `volUp`, `volDown`, `mute`, `play`, `next` and `prev` are left to upstream (`coveredByUpstream` in `hyprland-custom.nix`) and stay here for GNOME; `stop` is still bound from this catalog.
