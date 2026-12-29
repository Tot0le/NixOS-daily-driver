# `hosts/nixos-victus/users.nix`

*Back to the [reference index](../../README.md). Written from reading the file. The account is described, not named: this repository is public.*

## What it is for

The accounts of the laptop: one, an administrator with the `all-Feature` layout.

## Why it exists

Accounts differ from one machine to the next, so they live in the host's directory. It was written by `install.sh` with the same shape as [`hosts/nixos-desktop/users.nix`](../nixos-desktop/users.nix.md), whose page describes the `my.users` option, what `configuration.nix` derives from it, and the traps (the `layout` field is only read when an account's flake is created).

## Who depends on it

[`default.nix`](default.nix.md) imports it; [`configuration.nix`](../../configuration.nix.md) reads `my.users`. [`add_user.sh`](../../add_user.sh.md) inserts lines into it when run on the laptop.

## How to change it safely

As for `hosts/nixos-desktop/users.nix`: keep the line `  my.users = {` as it is, and prefer `add_user.sh` to a hand edit.
