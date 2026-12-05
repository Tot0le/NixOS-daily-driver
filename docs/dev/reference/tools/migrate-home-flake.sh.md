# `tools/migrate-home-flake.sh`

*Back to the [reference index](../README.md). Written from reading `tools/migrate-home-flake.sh` and `users/render.nix`.*

## What it is for

It moves an account's flake from the older format, which imported a whole layout as one module (`"${daily-driver}/users/layouts/<name>.nix"`), to the current one, which lists each feature and application on its own line. How a person uses it is in [updating](../../../user/updating.md#move-an-older-flake-to-one-line-per-feature).

## Why it exists

Its header comment says that only the layout line is replaced and that everything else in the file, personal inputs and additions included, is kept as it is, "because a program cannot tell which of them the account still wants". Regenerating the whole file from the template would lose them.

## What it reads and what it produces

- **Arguments:** `--apply` to write, anywhere on the line; otherwise it only shows the change. At most one other argument, the flake folder (default `~/.config/home-manager`). Any other option is refused with a usage line, so that a mistyped `--apply` never quietly becomes a dry run.
- **Checks before anything:** it refuses to run as root (the flake belongs to the account); the folder must contain `flake.nix`, readable and writable (checked first, so that a refusal never leaves a `.bak` behind); that file must contain exactly one line that is only `"${daily-driver}/users/layouts/<name>.nix"`, and `users/layouts/<name>.nix` must exist in the repository the script lives in. With no such line, it says the flake already lists its features when it finds `users/features/base.nix`, and otherwise asks for a change by hand.
- **The new text:** `nix eval --raw --impure` of `modulesBlock` from [`users/render.nix`](../users/render.nix.md) on that layout, written in place of the layout line by line number; the result must pass `nix-instantiate --parse`, or nothing is written. The repository path and the layout name reach the expression through environment variables (`MIGRATE_REPO`, `MIGRATE_LAYOUT`, read with `builtins.getEnv`), so that a path with spaces or quotes cannot break or change it.
- **Output:** a unified `diff` of the change. With `--apply`, it refuses before showing anything if `flake.nix.bak` already exists; otherwise it copies `flake.nix` to `flake.nix.bak` with its mode and dates, writes the new content into the existing `flake.nix` (its comment: so that its mode, owner and a symbolic link in its place are kept), and prints the next commands. Its temporary folder (`mktemp -d`) is deleted on exit.

It does not touch `flake.lock`, and reads the layout as it is in the repository at the time it runs.

## Who depends on it

Nothing calls it; an account runs it once. It depends on `users/render.nix` and `users/layouts/`.

## How to change it safely

Try it on a copy of a flake in a temporary folder (the folder argument): without `--apply`, then with it, then a second time, which must stop with "already lists its features"; also from a copy of the repository whose path contains a space. Build the copy with `nix flake update daily-driver` and `home-manager build --flake .` to check the result.

## Known traps

- The new lines always use the template's indentation, whatever the indentation of the old line was.
- The lines come from the layout as it is now, not as it was when the account was created: a feature added to the layout since then appears in the migrated flake.
- A layout line written differently from the older template (another quoting, two modules on one line) is not recognised; the script then asks for a change by hand.
