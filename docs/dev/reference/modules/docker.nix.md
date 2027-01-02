# `modules/docker.nix`

*Back to the [reference index](../README.md). Written from reading `modules/docker.nix` and nixpkgs' `nixos/modules/virtualisation/docker.nix`, at the locked revision `2b3e32f`.*

## What it is for

It enables Docker, started on demand, and adds the group `docker` to the accounts of the machine. The comments in the file say "Enable Docker virtualization", "Start Docker at the first docker command instead of at boot" and "Grant docker permissions to all primary users".

## Why it exists

The file does not state a reason beyond those comments.

## What it reads and what it produces

It reads the module argument `userList` (the names of the accounts, defined in [`configuration.nix`](../configuration.nix.md)). It sets `virtualisation.docker.enable` and sets `virtualisation.docker.enableOnBoot` to `false`, adds `"docker"` to the `extraGroups` of each account in `userList`, and installs `docker-compose` system-wide.

With `enableOnBoot = false`, nixpkgs no longer makes `multi-user.target` start `docker.service`. `docker.socket` still starts with the machine: systemd listens on `/run/docker.sock` and starts Docker when a program first connects to it, whether that is the `docker` command or a tool that talks to Docker directly.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) imports it, so every machine gets it.

## How to change it safely

The group is given to every name in `userList`, with no distinction between administrators and others; the known gap on per-user opt-out is in [status](../../status.md#known-gaps). Check with `nixos-rebuild build --flake ".#nixos-desktop"` from `/etc/nixos`.

## Known traps

- **A container set to restart by itself (`--restart=always`) does not come back with the computer.** Docker is what restarts it, and Docker is not running yet: the container waits until something uses Docker. nixpkgs' description of `enableOnBoot` says that such containers need it on. A machine that runs one can set `virtualisation.docker.enableOnBoot = lib.mkForce true;` in its `hosts/<name>/default.nix`, with `lib` among the arguments of that file; without `mkForce`, the two values conflict and the build stops.
- The comment says "primary users"; the code gives the group to every account of `userList`.
- What membership of the `docker` group allows is in [status](../../status.md#known-gaps), not here.
