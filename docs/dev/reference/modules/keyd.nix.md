# `modules/keyd.nix`

*Back to the [reference index](../README.md). Written from reading `modules/keyd.nix`.*

## What it is for

It sets `services.keyd.enable` and one keyboard entry, `keyboards.default`, with `ids = [ "*" ]`. Its `settings` have two sections: `main`, with `capslock = "overload(navigation, capslock)"`, and `navigation`, which maps `left`, `right`, `up` and `down` to `home`, `end`, `pageup` and `pagedown`.

## Why it exists

The file states no reason.

## What it reads and what it produces

It reads nothing and produces that service configuration. Enabling `services.keyd` also sets `hardware.uinput.enable` with `mkDefault` (nixpkgs `nixos/modules/services/hardware/keyd.nix`), which creates the `uinput` group and a udev rule giving it `/dev/uinput` (`GROUP="uinput"`, `MODE="0660"`); this is where that group on every machine comes from.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) imports it, so every machine that uses `configuration.nix` gets it.

## How to change it safely

The mapping is the `settings` set of the file. Build with `nixos-rebuild build --flake ".#nixos-desktop"` from `/etc/nixos` before applying.

## Known traps

What this mapping does when `keyd` runs, and for which keyboards and sessions, is in [status](../../status.md#not-verified), not here.

- **Magic SysRq goes through `keyd`.** With `ids = [ "*" ]`, `keyd` takes every keyboard for itself and sends their keys again through its own virtual keyboard (`keyd virtual keyboard` in `/proc/bus/input/devices`), so the kernel only sees `Alt+SysRq` if `keyd` is running and responsive. When memory is exhausted it may not be; whether this is why `Alt+SysRq+S` did nothing during the freeze of 12 December 2026 is not established ([status](../../status.md#not-verified), [`modules/memory-safety.nix`](memory-safety.nix.md)). `Alt+SysRq+E` and `I` stop `keyd` too, until systemd restarts it; this is why [the user page](../../../user/troubleshooting.md#the-machine-freezes) recommends `F`, then `S`, `U`, `B` without them.
