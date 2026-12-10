# `tools/migrate-home-flake.sh`

*Back to the [reference index](../README.md). Written from reading `tools/migrate-home-flake.sh`, `users/render.nix` and `users/templates/home-flake.nix`.*

## What it is for

It brings an account's flake up to the current format of the [template](../users/templates/home-flake.nix.md), in two steps, each skipped when the flake does not need it:

1. a whole layout imported as one module (`"${daily-driver}/users/layouts/<name>.nix"`) becomes one line per feature and application;
2. the input that reads this repository, `daily-driver` at `path:/etc/nixos`, becomes `etc-nixos` at the template's `git+file:` address, and every use of the name in the file is renamed.

How a person uses it is in [updating](../../../user/updating.md#move-an-older-flake-to-the-current-format).

## Why it exists

Its header comment says that only those lines change and that everything else in the file, personal inputs and additions included, is kept as it is, "because a program cannot tell which of them the account still wants". Regenerating the whole file from the template would lose them. The second step exists because a `path:` input locks a hash of the whole folder, so that any change in `/etc/nixos` broke the account's builds; the comment says the new address makes the lock record a commit instead ([concepts](../../concepts.md#two-levels-two-flakes)).

## What it reads and what it produces

- **Arguments:** `--apply` to write, anywhere on the line; otherwise it only shows the change. At most one other argument, the flake folder (default `~/.config/home-manager`). Any other option is refused with a usage line, so that a mistyped `--apply` never quietly becomes a dry run.
- **Checks before anything:** it refuses to run as root (the flake belongs to the account); the folder must contain `flake.nix`, readable and writable (checked first, so that a refusal never leaves a `.bak` behind).
- **Step 1:** with exactly one line that is only `"${daily-driver}/users/layouts/<name>.nix"`, and `users/layouts/<name>.nix` present in the repository the script lives in, it replaces that line, by line number, with `nix eval --raw --impure` of `modulesBlock` from [`users/render.nix`](../users/render.nix.md) on that layout; those lines already use the name `etc-nixos`. The repository path and the layout name reach the expression through environment variables (`MIGRATE_REPO`, `MIGRATE_LAYOUT`, read with `builtins.getEnv`), so that a path with spaces or quotes cannot break or change it. With no such line, it goes on only if the file has a line for `users/features/base.nix`; with more than one, it stops.
- **Step 2:** when the name `daily-driver` appears as a whole identifier (a letter, digit, `_`, `'` or `-` on either side means another name, so the address `NixOS-daily-driver` is left alone), it requires exactly one line that is only `url = "path:/etc/nixos";` and refuses a file that already used the name `etc-nixos` before step 1. It replaces that address with the first `"git+file://…"` string of the template, replaces the two comment lines the older templates wrote above the input (either wording, `Shared features` or `Shared layouts and features`) with the current template's three, and then renames every whole-identifier `daily-driver` to `etc-nixos`: the input, the argument of `outputs`, the `${…}` references, comments. With neither name in the file, it stops.
- **Output:** with nothing to change, it says so and exits. Otherwise the result must pass `nix-instantiate --parse`, or nothing is written; it lists the steps made and prints a unified `diff`. With `--apply`, it refuses before showing anything if `flake.nix.bak` already exists; otherwise it copies `flake.nix` to `flake.nix.bak` with its mode and dates, writes the new content into the existing `flake.nix` (its comment: so that its mode, owner and a symbolic link in its place are kept), and prints the next commands, `nix flake update etc-nixos` and `home-manager build --flake .`. Its temporary folder (`mktemp -d`) is deleted on exit.

It does not touch `flake.lock`, and reads the layout and the template as they are in the repository at the time it runs. `nix flake update etc-nixos` afterwards removes the `daily-driver` entry of the lock and adds `etc-nixos`.

## Who depends on it

Nothing calls it; an account runs it once. It depends on `users/render.nix`, `users/layouts/` and the `url` line of `users/templates/home-flake.nix`.

## How to change it safely

Try it on copies of flakes in a temporary folder (the folder argument): one in the oldest format (a layout line and `daily-driver`), one with only `daily-driver`, one already current; without `--apply`, then with it, then a second time, which must print `nothing to do`; also from a copy of the repository whose path contains a space. Build a migrated copy, with its `flake.lock`, with `nix flake update etc-nixos` and `home-manager build --flake .`, and compare it with the account's current generation using `nix store diff-closures`.

## Known traps

- The new lines of step 1 always use the template's indentation, whatever the indentation of the old line was.
- The lines come from the layout as it is now, not as it was when the account was created: a feature added to the layout since then appears in the migrated flake.
- A layout line written differently from the older template (another quoting, two modules on one line) is not recognised; neither is an input address written on the same line as other settings (`daily-driver = { url = "path:/etc/nixos"; … };`) or followed by a comment. A migrated flake does not get the template's comment lines about the lock and `safe.directory`, only the three above the input. The script then asks for a change by hand.
- Step 2 renames `daily-driver` everywhere as a whole identifier, including in a personal comment or in a path of the account's own that happens to be named that way; the `diff` shows it before `--apply`.
