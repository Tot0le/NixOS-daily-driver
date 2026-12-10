# `scripts/switch_theme.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/switch_theme.sh` and `users/features/kitty-terminal.nix`.*

## What it is for

It points kitty at one of the four Catppuccin themes and asks the running kitty windows to reload.

## Why it exists

The file does not state a reason. `kitty-terminal.nix` runs it from a user service so that kitty follows GNOME's colour scheme.

## What it reads and what it produces

With an argument, it targets that flavour name; `kitty-terminal.nix` installs four theme files, `mocha`, `macchiato`, `frappe` and `latte`. With none, it reads `dconf read /org/gnome/desktop/interface/color-scheme`: `mocha` if the answer is `'prefer-dark'`, `latte` otherwise. If `~/.config/kitty/themes/catppuccin-<flavour>.conf` exists, it makes `~/.config/kitty/theme.conf` a symbolic link to it (`ln -sf`), sends `SIGUSR1` to every process `pgrep kitty` finds, and prints `Switched to <flavour>`. If the file does not exist, it does nothing and prints nothing.

## Who depends on it

`kitty-terminal.nix` installs it as the command `switch_theme`, adds a completion for the four flavours, and declares the user service `kitty-theme-sync`, which runs `switch_theme` once, then again after every change reported by `dconf watch` on the colour scheme. `kitty.conf` includes `theme.conf` ([`conf/kitty/`](../conf/kitty.md)).

## How to change it safely

Adding a flavour means a theme file under `conf/kitty/`, an `xdg.configFile` line and the `compdef` list in `kitty-terminal.nix`.

## Known traps

- What the signal does in kitty is in [status](../../status.md#not-verified).
- An unknown flavour name is silently ignored.
- The service calls it as `bash switch_theme`, by its bare name; whether that resolves is in [status](../../status.md#not-verified).
