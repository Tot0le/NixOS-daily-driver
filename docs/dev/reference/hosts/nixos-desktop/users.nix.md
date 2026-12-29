# `hosts/nixos-desktop/users.nix`

*Back to the [reference index](../../README.md). Written from reading the file, `modules/users.nix` and `configuration.nix`. The accounts are described, not named: this repository is public.*

## What it is for

The list of accounts of this machine. Each entry gives an account name, its full name, whether it is an administrator, and the layout it starts with. At the moment two accounts are declared: one administrator with the `all-Feature` layout, and one ordinary account with `simple`.

## Why it exists

Accounts differ from one machine to the next, so they live in the host's directory and not in `configuration.nix`. `configuration.nix` derives the system users, `userList` and the seeded flakes from `my.users`.

## What it reads and what it produces

It sets the option `my.users`, declared in [`modules/users.nix`](../../../../../modules/users.nix) as a set of accounts. Each account has three fields: `fullName` (a string, required), `isAdmin` (a boolean, `false` by default) and `layout` (a string, `"simple"` by default).

Everything is derived from it in [`configuration.nix`](../../configuration.nix.md): the system users (the full name becomes the description, `wheel` is added only for administrators), the `userList` that other modules use (for example to give every account the `docker` group), and the seeding of each account's Home Manager flake with the lists of its layout.

## Who depends on it

`configuration.nix` and, through `userList`, the modules that take that argument. [`default.nix`](default.nix.md) imports it. [`add_user.sh`](../../add_user.sh.md) inserts a line into it, and [`install.sh`](../../install.sh.md) generates one with the same shape for other machines.

## How to change it safely

- The simplest way to add an account is `add_user.sh` ([add an account](../../../../user/add-account.md)). By hand, add a line of the same shape and rebuild.
- Keep the line `  my.users = {` as it is, alone on its line with two spaces: `add_user.sh` finds its insertion point by that exact text.
- `fullName` is written inside a Nix string; the scripts refuse `"`, `\`, `$` and backticks in it, and a hand edit must do the same.
- The administrator flag is read at every rebuild, so changing it takes effect. The layout is not: see below.

## Known traps

- **Changing `layout` here does nothing for an existing account.** The layout is only used once, to write the lists of features and applications of the account's own flake when it is created; after that the file in the account's home belongs to the user, who adds or removes lines ([add an account](../../../../user/add-account.md#changing-an-account-later)).
- **Removing a line:** what happens to the account on the system is in [status](../../../status.md#not-verified).
