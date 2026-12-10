# `add_user.sh`

*Back to the [reference index](README.md). Written from reading `add_user.sh`; run on a virtual machine on 7 December 2026 (see [status](../status.md#verified)).*

## What it is for

Adds an account to a machine that is already installed: it creates the system user, declares it in `hosts/<machine>/users.nix`, and rebuilds. How to use it is in [add an account](../../user/add-account.md).

## Why it exists

An account has to exist in two places, the system (`useradd`, a password) and the machine's list in `users.nix`, and the rebuild has to follow so that the account's Home Manager flake is seeded. The script does the three in the right order.

## What it reads

- **The machine name**, from `hostname`. It must equal the directory name under `hosts/`, which `flake.nix` guarantees for a machine built from this repository. The script stops with a pointer to `install.sh` if `hosts/<hostname>/users.nix` does not exist.
- **Questions:** username, full name (default: the username), administrator or not (default no), starting layout, described in the question as the features and applications the account starts with (the `*.nix` files in `users/layouts`, default `simple`).
- The existing `users.nix`, to refuse a name that is already declared (a line that starts with whitespace, then `<name> = `). The refusal also prints `sudo nixos-rebuild switch --flake /etc/nixos#<machine>`, because the usual cause is an earlier run whose rebuild was interrupted: the line is already written and only the rebuild is missing.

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

- **`switch` from inside a graphical session.** On a virtual machine, a `switch` from a terminal in the GNOME session once ended on a black screen ([troubleshooting](../troubleshooting.md#system)). The troubleshooting entry says the risk is mostly when the release changes. On 7 December 2026 its own `switch`, run from the GNOME session of a virtual machine, did not freeze it.
- **The closing message separates the two settings.** Admin rights are read from `users.nix` at every rebuild, so the message says to edit that file and rebuild. The layout only fills the account's flake when it is created: afterwards its lines of features and applications in `~/.config/home-manager/flake.nix` count, which the account edits itself, and the message points there and to [add software](../../user/add-software.md#remove-or-add-a-feature-or-an-application).
- **`chown -R` covers the whole home folder.** It is meant for a newly created account; on an account that already existed (the "already exists" case), it also resets the owner of every file in its home.
- What has been run of this script is in [status](../status.md#not-verified).
