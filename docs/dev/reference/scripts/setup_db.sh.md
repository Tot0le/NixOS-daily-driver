# `scripts/setup_db.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/setup_db.sh`, `users/features/setup-db.nix` and `templates/postgres-kit.nix`.*

## What it is for

It prepares a PostgreSQL work folder in the current directory: it copies a template to `shell.nix` if there is none, opens it in `nano`, then runs `nix-shell`.

## Why it exists

The file does not state a reason.

## What it reads and what it produces

It reads `/etc/nixos/templates/postgres-kit.nix` ([page](../templates/postgres-kit.nix.md)), and, in the current directory, tests for `shell.nix`. If the file is missing it copies the template and prints `PostgreSQL template copied to current directory.` It then always runs `nano shell.nix` and `nix-shell`.

## Who depends on it

The feature `users/features/setup-db.nix` installs it as the command `setup-db`, for the accounts whose flake lists that feature. Nothing else calls it.

## How to change it safely

The template path is absolute, `/etc/nixos/templates/...`. A change here reaches accounts through that feature.

## Known traps

- It always opens `nano` and runs `nix-shell`, even when `shell.nix` already existed.
- No `.nix` file of the repository installs `nano`; the script relies on a NixOS default ([status](../../status.md#known-gaps)).
