# `modules/virtualization.nix`

*Back to the [reference index](../README.md). Written from reading `modules/virtualization.nix`.*

## What it is for

It enables VirtualBox on the host, with its extension pack, and puts every account in the `vboxusers` group.

## Why it exists

The comments say "Enable VirtualBox host service" and "Add users to the vboxusers group"; no other reason is given.

## What it reads and what it produces

It reads `userList` ([`configuration.nix`](../configuration.nix.md)). It sets `virtualisation.virtualbox.host.enable` and `enableExtensionPack`, adds `userList` as members of `users.groups.vboxusers`, and installs `pkgs.virtualbox` system-wide.

## Who depends on it

Nothing: no host or module imports it today ([status](../../status.md#known-gaps)).

## How to change it safely

To use it, add `../../modules/virtualization.nix` to a host's `imports`. Build with `nixos-rebuild build --flake ".#<host>"` before anything else.

## Known traps

It gives the group to every account, with no way to leave one out ([status](../../status.md#known-gaps)). What it does when it runs is in [status](../../status.md#not-verified).
