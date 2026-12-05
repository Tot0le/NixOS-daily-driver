# `scripts/pick_color.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/pick_color.sh`, `users/layouts/all-Feature.nix` and `conf/shortcuts.list.nix`.*

## What it is for

It asks GNOME Shell's `org.gnome.Shell.Screenshot.PickColor` D-Bus method for a colour and copies it, as a hexadecimal code, to the clipboard.

## Why it exists

The file does not state a reason; the catalog calls it `picker`.

## What it reads and what it produces

It calls `gdbus call --session --dest org.gnome.Shell.Screenshot --object-path /org/gnome/Shell/Screenshot --method org.gnome.Shell.Screenshot.PickColor`, keeps the answer in `RAW_DATA`, and runs a short inline Python program that finds three numbers in parentheses, multiplies each by 255, truncates, and prints `#rrggbb`. If a code results, it runs `wl-copy` on it and `notify-send "Color Picker" "Copied: <code>"`.

## Who depends on it

`all-Feature.nix` installs it as the command `pick_color.sh`, and `conf/shortcuts.list.nix` lists it as `picker` with the binding `<Super>ugrave` in `graphicTools`. `hyprland-custom.nix` reads `graphicTools`, so the shortcut is bound under Hyprland as well; `simple.nix` does not read that group.

## How to change it safely

Keep the command name, since the catalog calls it by that name. A change reaches accounts through the layout, after `nix flake update daily-driver`.

## Known traps

- It calls `gdbus`, `python3`, `wl-copy` and `notify-send`. `configuration.nix` installs `python3`, `wl-clipboard` and `libnotify` system-wide; no file of the repository installs `gdbus`.
- What the script does under Hyprland, where the catalog also binds it, and whether the answer of `PickColor` matches the pattern of the script, are in [status](../../status.md#not-verified).
