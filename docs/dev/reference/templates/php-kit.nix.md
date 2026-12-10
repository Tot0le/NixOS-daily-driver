# `templates/php-kit.nix`

*Back to the [reference index](../README.md). Written from reading `templates/php-kit.nix`, `scripts/setup_php.sh`, `users/features/setup-php.nix` and `users/layouts/all-Feature.nix`.*

## What it is for

A `shell.nix` for PHP work with a local MariaDB database.

## Why it exists

The file does not state a reason.

## What it reads and what it produces

It takes `pkgs`. The shell contains PHP with the extensions `pdo_mysql` and `mysqli` added to the enabled ones, `composer`, and `mariadb`. On entering it:

- sets `MYSQL_DATADIR` to `$PWD/.mysql` and `MYSQL_SOCKET` to `$PWD/mysql.sock`;
- if the data directory does not exist, runs `mariadb-install-db --auth-root-authentication-method=normal` on it;
- starts `mariadbd` in the background on port 3306 with that directory and socket, and keeps its process number;
- defines `serve [port]` (runs `php -S localhost:<port>`, default 8000) and `help-env`, and an alias `mysql` that runs `mariadb` on the socket as `root`;
- sets a trap that, on exit, prints a message, kills the `mariadbd` process and waits for it;
- prints the help and a line saying that DBeaver connects to `localhost`, port 3306, user `root`, no password.

## Who depends on it

[`scripts/setup_php.sh`](../scripts/setup_php.sh.md) copies it to `./shell.nix`; the command is `setup-php`, installed by the feature `setup-php.nix`. The `all-Feature` layout installs `dbeaver-bin`, the client the last message mentions.

## How to change it safely

Edit the extension list or the shell hook. A `shell.nix` already copied into a project is not updated.

## Known traps

- The shell's last message says `root` has no password; the install option used is `--auth-root-authentication-method=normal`.
- What the shell does when entered is in [status](../../status.md#not-verified).
