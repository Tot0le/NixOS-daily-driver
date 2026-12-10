# `scripts/set_opacity.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/set_opacity.sh`, `users/features/kitty-terminal.nix` and `conf/kitty/kitty.conf`.*

## What it is for

It writes a new background opacity for kitty to a file and tells the running kitty windows to reload.

## Why it exists

The file does not state a reason. `kitty.conf` includes the file it writes.

## What it reads and what it produces

It takes the opacity as its first argument. It creates `~/.config/kitty` if missing, writes the line `background_opacity <value>` to `~/.config/kitty/opacity-state.conf`, then sends `SIGUSR1` to every process `pgrep kitty` finds. It does not check the value.

## Who depends on it

`kitty-terminal.nix` installs it as the command `set_opacity`. `kitty.conf` binds `ctrl+shift+o` to `set_opacity 1.0` and `ctrl+shift+p` to `set_opacity 0.5`, and includes `~/.config/kitty/opacity-state.conf`. The activation step in `kitty-terminal.nix` creates that file with `background_opacity 1.0` if it is missing ([`conf/kitty/`](../conf/kitty.md)).

## How to change it safely

Keep the file path in step with `kitty.conf` and the activation step.

## Known traps

- What the signal does in kitty is in [status](../../status.md#not-verified).
- The value is written as given: `set_opacity abc` writes `background_opacity abc`.
