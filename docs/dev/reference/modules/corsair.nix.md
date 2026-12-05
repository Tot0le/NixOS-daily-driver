# `modules/corsair.nix`

*Back to the [reference index](../README.md). Written from reading `modules/corsair.nix`.*

## What it is for

It sets `hardware.ckb-next.enable = true`. The comment in the file says: "Enable the ckb-next daemon and GUI for Corsair devices".

## Why it exists

The file does not say.

## What it reads and what it produces

It reads nothing and sets that single option. The module argument `pkgs` is declared and not used.

## Who depends on it

Nothing: no host or module imports it today ([status](../../status.md#known-gaps)).

## How to change it safely

To use it, add `../../modules/corsair.nix` to a host's `imports` and build with `nixos-rebuild build --flake ".#<host>"`.

## Known traps

What it does when it runs is in [status](../../status.md#not-verified).
