# `modules/keyd.nix`

*Back to the [reference index](../README.md). Written from reading `modules/keyd.nix`.*

## What it is for

It sets `services.keyd.enable` and one keyboard entry, `keyboards.default`, with `ids = [ "*" ]`. Its `settings` have two sections: `main`, with `capslock = "overload(navigation, capslock)"`, and `navigation`, which maps `left`, `right`, `up` and `down` to `home`, `end`, `pageup` and `pagedown`.

## Why it exists

The file states no reason.

## What it reads and what it produces

It reads nothing and produces that service configuration.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) imports it, so every machine that uses `configuration.nix` gets it.

## How to change it safely

The mapping is the `settings` set of the file. Build with `nixos-rebuild build --flake ".#nixos"` from `/etc/nixos` before applying.

## Known traps

What this mapping does when `keyd` runs, and for which keyboards and sessions, is in [status](../../status.md#not-verified), not here.
