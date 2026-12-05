# `add_user.sh`

*Back to the [reference index](README.md). Written from reading `add_user.sh`; the script has not been re-run for this page (see [status](../status.md#not-verified)).*

## What it is for

Adds an account to a machine that is already installed: it creates the system user, declares it in `hosts/<machine>/users.nix`, and rebuilds. How to use it is in [add an account](../../user/add-account.md).

## Why it exists

An account has to exist in two places, the system (`useradd`, a password) and the machine's list in `users.nix`, and the rebuild has to follow so that the account's Home Manager flake is seeded. The script does the three in the right order.

## What it reads

- **The machine name**, from `hostname`. It must equal the directory name under `hosts/`, which `flake.nix` guarantees for a machine built from this repository. The script stops with a pointer to `install.sh` if `hosts/<hostname>/users.nix` does not exist.
- **Questions:** username, full name (default: the username), administrator or not (default no), layout (the `*.nix` files in `users/layouts`, default `simple`).
- The existing `users.nix`, to refuse a name that is already declared (the line pattern `<name> = ` at the start of a line).

## What it produces

1. The system user with `useradd -m` and `passwd`, unless it already exists, in which case the script says so and skips the creation.
2. One line inserted in `hosts/<machine>/users.nix`, right after the line `  my.users = {` (two spaces, exactly): `<name> = { fullName = "..."; isAdmin = ...; layout = "..."; };`. It is written through a temporary file, checked for presence, then copied over the original.
3. `git config --global --add safe.directory /etc/nixos` for root and `git add` of that file, then `nixos-rebuild switch --flake /etc/nixos#<machine>`.
4. `chown -R <name>:users /home/<name>`, because the activation creates the account's flake as root.

## Who depends on it

[`docs/user/add-account.md`](../../user/add-account.md), and [`install.sh`](install.sh.md) in the sense that it expects the `hosts/<machine>/users.nix` which `install.sh` generates, with the `my.users = {` line in that shape. The option itself is defined in `modules/users.nix`, and the activation that seeds the flake is in [`configuration.nix`](configuration.nix.md).

## How to change it safely

- Keep the insertion point and the generated file in step: `install.sh` writes `users.nix` with `  my.users = {` on its own line, and this script finds it with that exact text. Change one, change the other. A `users.nix` edited by hand to another shape makes the script stop with "has no '  my.users = {' line" instead of writing something wrong.
- Keep the username and full-name checks, as in `install.sh`, since both end up in Nix source.
- It runs `switch`, unlike `install.sh`, which uses `boot`. The reason `install.sh` avoids `switch` is in its page.

## Known traps

- **`switch` from inside a graphical session.** On a virtual machine, a `switch` from a terminal in the GNOME session once ended on a black screen ([troubleshooting](../troubleshooting.md#system); the cause is not established). The risk is higher when the release changes at the same time; adding an account does not change it.
- **The closing message is only half right.** It says to edit `users.nix` and rebuild to change the layout or the admin rights of an account later. Admin rights are read from `users.nix` at every rebuild, so that part holds. The layout is only used when the account is created: for an existing account it is the line in its own `~/.config/home-manager/flake.nix` that counts ([add an account](../../user/add-account.md#changing-an-account-later)). The message does not say so.
- **`chown -R` covers the whole home folder.** It is meant for a newly created account; on an account that already existed (the "already exists" case), it also resets the owner of every file in its home.
- **Never tested end to end:** this script and a second account are on the [not verified](../status.md#not-verified) list.
