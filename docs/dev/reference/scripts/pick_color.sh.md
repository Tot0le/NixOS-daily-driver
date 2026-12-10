# `scripts/pick_color.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/pick_color.sh`, `users/features/pick-color.nix` and `conf/shortcuts.list.nix`.*

## What it is for

It asks GNOME Shell's `org.gnome.Shell.Screenshot.PickColor` D-Bus method for a colour and copies it, as a hexadecimal code, to the clipboard.

## Why it exists

The file does not state a reason; the catalog calls it `picker`.

## What it reads and what it produces

It calls `gdbus call --session --dest org.gnome.Shell.Screenshot --object-path /org/gnome/Shell/Screenshot --method org.gnome.Shell.Screenshot.PickColor`, keeps the answer in `RAW_DATA`, and runs a short inline Python program that finds three numbers in parentheses, multiplies each by 255, truncates, and prints `#rrggbb`. If a code results, it runs `wl-copy` on it and `notify-send "Color Picker" "Copied: <code>"`.

## Who depends on it

The feature `users/features/pick-color.nix` installs it as the command `pick_color.sh` and adds the catalog entry `picker` (binding `<Super>ugrave`, group `graphicTools` of `conf/shortcuts.list.nix`) to the account's shortcuts, so the shortcut exists exactly where the command does, under GNOME and, when the account also has `hyprland-custom.nix`, under Hyprland.

## How to change it safely

Keep the command name, since the catalog calls it by that name. A change reaches the accounts that have the feature once it is committed, after `nix flake update etc-nixos`.

## Known traps

- It calls `gdbus`, `python3`, `wl-copy` and `notify-send`. `configuration.nix` installs `python3`, `wl-clipboard` and `libnotify` system-wide; no file of the repository installs `gdbus`.
- What the script does under Hyprland, where the catalog also binds it, and whether the answer of `PickColor` matches the pattern of the script, are in [status](../../status.md#not-verified).
