# `modules/docker.nix`

*Back to the [reference index](../README.md). Written from reading `modules/docker.nix`.*

## What it is for

It enables Docker and adds the group `docker` to the accounts of the machine. The comments in the file say "Enable Docker virtualization" and "Grant docker permissions to all primary users".

## Why it exists

The file does not state a reason beyond those comments.

## What it reads and what it produces

It reads the module argument `userList` (the names of the accounts, defined in [`configuration.nix`](../configuration.nix.md)). It sets `virtualisation.docker.enable`, adds `"docker"` to the `extraGroups` of each account in `userList`, and installs `docker-compose` system-wide.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) imports it, so every machine gets it.

## How to change it safely

The group is given to every name in `userList`, with no distinction between administrators and others; the known gap on per-user opt-out is in [status](../../status.md#known-gaps). Check with `nixos-rebuild build --flake ".#nixos-desktop"` from `/etc/nixos`.

## Known traps

- The comment says "primary users"; the code gives the group to every account of `userList`.
- What membership of the `docker` group allows is in [status](../../status.md#known-gaps), not here.
