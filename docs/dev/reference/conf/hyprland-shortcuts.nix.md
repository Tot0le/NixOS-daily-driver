# `conf/hyprland-shortcuts.nix`

*Back to the [reference index](../README.md). Written from reading `conf/hyprland-shortcuts.nix` and `users/features/hyprland-custom.nix`.*

## What it is for

The list of Serpantinum's own shortcuts, with the ones this setup moves or disables. Every upstream shortcut appears once as a line: left commented out it is unchanged, uncommented with a new key on the right it is moved, uncommented with `null` it is disabled. The header names the version it was written against, v2.3.0, and says it was generated from Serpantinum's `keybinds.lua`. Workspaces are not listed: they are bound in `hyprland-custom.nix` by key code.

## Why it exists

The repository never copies or edits Serpantinum's code ([concepts](../../concepts.md#the-desktop-shell)). `hyprland-custom.nix` patches upstream's `keybinds.lua` at build time from the entries of this file.

## What it contains

Four active entries today: `SUPER + Q` moved to `SUPER + X` (comment: `hl.dsp.window.close()`), `SUPER + R` moved to `SUPER + SHIFT + R` (comment: `serpantinum reload`), `SUPER + C` moved to `SUPER + V` (comment: `serpantinum msg toggle clipboard`), and `SUPER + V` disabled (comment: `serpantinum msg toggle volume`). Everything else is a commented line.

## Who reads it

`users/features/hyprland-custom.nix` imports it as `remaps`. From the upstream `keybinds.lua` it:

- drops every `hl.bind(` line that binds a disabled key;
- rewrites the key of every moved shortcut in one pass, so that two keys can be swapped;
- builds the Hyprland configuration directory as a copy of upstream's with only `keybinds.lua` replaced.

Three build assertions use it: two shortcuts on the same key; a key listed here that upstream no longer binds; and a shortcut moved onto a key upstream already uses without that key being moved or disabled too.

Only accounts whose flake lists `hyprland-custom.nix` are affected: those created with the `all-Feature` layout, unless they removed the line, and any account that added it.

## How to change it safely

- Write the key exactly as the upstream line writes it: `hyprland-custom.nix` matches the keys as literal text in `keybinds.lua`.
- When a shortcut moves onto a key upstream uses, move or disable that one too (the third assertion).
- Your own application shortcuts are in [`conf/shortcuts.list.nix`](shortcuts.list.nix.md); one account's overrides are in `~/.config/hypr/local.lua`, seeded from `users/templates/hypr-local.lua` ([shortcuts](../../../user/shortcuts.md)).
- Check with `home-manager build --flake .` in `~/.config/home-manager`; the assertions run at build time.

## Known traps

- After a Serpantinum update, the second assertion fails if an active key of this file is no longer bound upstream.
- The patched result is the generated `~/.config/hypr/config/keybinds.lua` ([shortcuts](../../../user/shortcuts.md#check-what-is-bound)).
