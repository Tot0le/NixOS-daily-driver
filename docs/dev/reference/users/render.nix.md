# `users/render.nix`

*Back to the [reference index](../README.md). Written from reading `users/render.nix`, `users/templates/home-flake.nix`, `users/layouts/*.nix` and `configuration.nix`.*

## What it is for

It writes the text of a new account's flake: the template [`home-flake.nix`](templates/home-flake.nix.md) with its placeholders filled, the module list taken from the account's [layout](layouts/README.md).

## Why it exists

An account's flake lists its own features and applications, one per line, so that the account can drop any of them by deleting a line; Nix has no way to remove a module once another module imports it. The layout only supplies the starting lists. The header comment says that [`tools/migrate-home-flake.sh`](../tools/migrate-home-flake.sh.md) uses `modulesBlock` too, so that an older flake moved to this format gets the same lines as a new account, and that the file uses builtins only so that the script can evaluate it without nixpkgs.

## What it reads and what it produces

It is a plain attribute set of two functions, not a module:

- `modulesBlock layout` returns the lines that go in the flake's `modules` list: a comment, one `"${etc-nixos}/users/features/<name>.nix"` line per entry of `layout.features`, with the lines of `layout.notes.<name>` above it, each written as a comment, if the layout has any ([`notes`](layouts/README.md#notes)), then a comment (which points to <https://search.nixos.org/packages> to find package names, rather than `nix search nixpkgs`, which is slow; it names no release, since the release is written only in `flake.nix`) and an inline module `({ pkgs, ... }: { home.packages = with pkgs; [ ... ]; })` with one name per line from `layout.packages`. `${etc-nixos}` is written literally, for the account's flake to resolve. The lines are indented with ten spaces, the indentation of the list in the template.
- `flake { template, username, layout }` replaces `@USERNAME@` and the whole line `# @MODULES@` (with its ten-space indent) in `template` with the account name and `modulesBlock layout`.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) calls `flake` for each account of `my.users` and writes the result to the Nix store, which `setupUserHomes` copies into a new account's home. [`tools/migrate-home-flake.sh`](../tools/migrate-home-flake.sh.md) calls `modulesBlock`.

## How to change it safely

A change here only affects accounts created afterwards, and flakes migrated afterwards: existing flakes are never rewritten. Check a change with `nix eval --raw --impure --expr` on `(import ./users/render.nix).flake { ... }` and `nix-instantiate --parse` on the output, then build the system: the rendered flakes appear in `nix store diff-closures` against the running system as `home-flake-<name>.nix`.

## Known traps

- The `#` is written once per string of `notes`, so a line break inside a string leaves its second half outside the comment, and the flake is no longer valid Nix. The system still builds ([layouts](layouts/README.md#known-traps)).
- A placeholder written anywhere in the template is replaced, comments included. The module placeholder is a comment line, so that the template stays valid Nix; if its indentation changes, `indent` here must change too, or the line is left as a comment and the flake has no features.
- Package names are written bare inside `with pkgs; [ ... ]`, so a name that is not a valid Nix identifier or attribute path (`eclipses.eclipse-java` is one) would not parse. The layouts are checked by `configuration.nix` against nixpkgs, not against this syntax.
