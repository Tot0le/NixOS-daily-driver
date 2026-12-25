# `conf/hyprland-shortcuts.nix`

*Back to the [reference index](../README.md). Written from reading `conf/hyprland-shortcuts.nix`, `users/features/hyprland-custom.nix` and `users/features/base.nix`.*

## What it is for

Upstream's defaults for the option `my.serpantinum.shortcuts`, and the reference list of Serpantinum's own shortcuts. Every upstream shortcut appears once as a line: left commented out it keeps Serpantinum's key; uncommented, with a new key on the right it would be moved, with `null` disabled, for every Hyprland account that does not override it. The header names the version it was written against, v2.7.4, says it was generated from Serpantinum's `keybinds.lua`, and tells the reader not to edit the file for one machine or account but to copy a line into their own flake. Workspaces are not listed: they are bound in `hyprland-custom.nix` by key code.

## Why it exists

The repository never copies or edits Serpantinum's code ([concepts](../../concepts.md#the-desktop-shell)). `hyprland-custom.nix` patches upstream's `keybinds.lua` at build time from the merged option, whose defaults come from this file ([settings levels](../../settings-levels.md)). The commented list also gives each user the exact spelling of the keys to copy.

## What it contains

No active entry since 16 December 2026: every line is commented, so the file ships Serpantinum's shortcuts unchanged. The four entries it used to move or disable (`SUPER + Q` to `SUPER + X`, `SUPER + R` to `SUPER + SHIFT + R`, `SUPER + C` to `SUPER + V`, `SUPER + V` disabled) are now set in the maintainer's own flake; the block an account adds to keep them is in [updating](../../../user/updating.md#serpantinum-shortcuts-now-live-in-your-own-flake). The commented lines show each key mapped to itself.

## Who reads it

`users/features/hyprland-drawers.nix` moves one more key, `SUPER + S`, by default, for the accounts that list it. `users/features/hyprland-custom.nix` imports the file in a small module, `upstreamDefaults`, which sets each entry with `lib.mkDefault` and whose `_file` is this file, so that an error message names it. The feature then reads the merged `config.my.serpantinum.shortcuts`, drops the keys mapped to themselves, and from the upstream `keybinds.lua`:

- drops every `hl.bind(` line that binds a disabled key;
- rewrites the key of every moved shortcut in one pass, so that two keys can be swapped;
- builds the Hyprland configuration directory as a copy of upstream's with only `keybinds.lua` replaced.

Four build assertions check the merged result: two shortcuts on the same key (catalog entries and `my.hyprland.luaBinds` included); a key that upstream does not bind; and a shortcut moved onto a key upstream already uses without that key being moved or disabled too; and a key of `my.hyprland.luaBinds` that upstream still uses. Each message lists the keys at fault and the files that set them.

Only accounts whose flake lists `hyprland-custom.nix` are affected: those created with the `all-Feature` layout, unless they removed the line, and any account that added it.

## How to change it safely

- An administrator does not edit this file for one machine: it is upstream, and an edit conflicts with every later update ([maintenance](../../maintenance.md#keep-receiving-upstream-updates)). An account moves its own shortcuts in its flake ([shortcuts](../../../user/shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself)).
- Uncommenting a line here makes it a default for every Hyprland account of every machine. An account that set the same key keeps its own value; any other account gets the new one at its next `nix flake update etc-nixos`.
- Write the key exactly as the upstream line writes it: `hyprland-custom.nix` matches the keys as literal text in `keybinds.lua`.
- Keep each default wrapped in `lib.mkDefault` one value at a time: a single `lib.mkDefault` around the whole set would be dropped entirely as soon as an account sets any key ([settings levels](../../settings-levels.md#how-it-is-built-serpantinum-shortcuts)).
- Check with `home-manager build --flake .` in `~/.config/home-manager`; the assertions run at build time.

## Known traps

- After a Serpantinum update, the second assertion fails if a key moved here or in an account's flake is no longer bound upstream.
- The patched result is the generated `~/.config/hypr/config/keybinds.lua` ([shortcuts](../../../user/shortcuts.md#check-what-is-bound)).
