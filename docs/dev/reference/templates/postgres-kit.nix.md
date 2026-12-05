# `templates/postgres-kit.nix`

*Back to the [reference index](../README.md). Written from reading `templates/postgres-kit.nix`, `scripts/setup_db.sh` and `users/layouts/all-Feature.nix`.*

## What it is for

A `shell.nix` for work with PostgreSQL: the server tools and a VSCodium with a database extension, with the data kept in the project folder.

## Why it exists

The file does not state a reason; its comment calls the extension "the universal 'Database Client'".

## What it reads and what it produces

It takes `pkgs`. It builds a VSCodium (`vscode-with-extensions` on `pkgs.vscodium`) with two extensions: the French language pack from nixpkgs, and a marketplace extension named `vscode-mysql-client2` (version 8.4.5). The shell contains `postgresql_16` and that VSCodium. On entering it:

- sets `PGDATA` to `$PWD/.db` and `PGHOST` to the same directory;
- if `PGDATA` does not exist, runs `initdb` on it and appends `unix_socket_directories = '<PGDATA>'` to its `postgresql.conf`;
- sets a trap that, on exit, runs `pg_ctl stop` if `postmaster.pid` exists;
- prints the commands (`pg_ctl start -l logfile`, `codium .`, `pg_ctl stop`) and the connection details: host `127.0.0.1`, port `5432`, user `$USER`, no password, database `postgres`.

## Who depends on it

[`scripts/setup_db.sh`](../scripts/setup_db.sh.md) copies it to `./shell.nix`; the command is `setup-db`.

## How to change it safely

Edit the package list or the hook. A `shell.nix` already copied into a project is not updated.

## Known traps

- The shell does not start the server: the person runs `pg_ctl start`.
- The shell prints host `127.0.0.1` and port `5432` as connection details; it also sets `PGHOST` and `unix_socket_directories` to the data directory.
- What the shell does when entered is in [status](../../status.md#not-verified).
