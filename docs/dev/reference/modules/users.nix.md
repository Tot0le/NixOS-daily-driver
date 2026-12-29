# `modules/users.nix`

*Back to the [reference index](../README.md). Written from reading `modules/users.nix`, `configuration.nix` and `hosts/nixos-desktop/users.nix`.*

## What it is for

It declares the option `my.users`: the list of accounts of a machine, and for each one its full name, whether it is an administrator, and its layout. It defines the option only; it sets no value.

## Why it exists

The account list has to be declared by each host and read by the shared configuration. An option is the contract between the two: `hosts/<host>/users.nix` fills it, `configuration.nix` reads it.

## What it reads and what it produces

It reads nothing. It produces `options.my.users`, typed as a set of accounts (`attrsOf (submodule ...)`) whose default is an empty set. Each account has three fields:

- `fullName`: a string, no default.
- `isAdmin`: a boolean, default `false`.
- `layout`: a string, default `"simple"`, the name of a file in `users/layouts/`. The type does not check that the file exists; `configuration.nix` does, with an assertion.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) imports it and reads `config.my.users`. [`hosts/nixos-desktop/users.nix`](../hosts/nixos-desktop/users.nix.md) sets it. [`add_user.sh`](../add_user.sh.md) and [`install.sh`](../install.sh.md) write lines of that shape.

## How to change it safely

A new field has no effect until something reads it: `configuration.nix` today reads `fullName`, `isAdmin` and `layout`, and the scripts that generate `users.nix` write exactly those three. Give a new field a default, or update every host's `users.nix` and both scripts.

## Known traps

- The type is a plain string: the check that a layout of that name exists is in [`configuration.nix`](../configuration.nix.md), not here.
- The default layout is `simple` here, while `install.sh` proposes `all-Feature` for the first account and `add_user.sh` proposes `simple`.
