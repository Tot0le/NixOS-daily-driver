# `users/templates/home-flake.nix`

*Back to the [reference index](../../README.md). Written from reading `users/templates/home-flake.nix`, `users/render.nix` and the activation script in `configuration.nix`.*

## What it is for

The skeleton of each account's personal flake, `~/.config/home-manager/flake.nix`. The header comment says it is "seeded once" by the system activation script, "then owned by the user: it is never overwritten afterwards".

## Why it exists

The file does not state a reason beyond its header comment. Each account has its own Home Manager flake in `~/.config/home-manager/flake.nix`, seeded from this file ([two levels, two flakes](../../../concepts.md#two-levels-two-flakes)).

## What it reads and what it produces

Three placeholders are replaced by [`users/render.nix`](../render.nix.md), called from `configuration.nix`: `@USERNAME@` (the account name), `@NIXPKGS_REV@` (the revision of the system's nixpkgs, `inputs.nixpkgs.rev`) and the comment line `# @MODULES@` (replaced by the account's feature lines and package list, from its layout). The header comment, which every account's flake keeps, says it was written by `users/render.nix` from the layout, without naming the placeholders, since a placeholder written there would be replaced too.

Inputs of the resulting flake:

- `nixpkgs` at `github:nixos/nixpkgs/@NIXPKGS_REV@`. The comment says this is the same revision as the system when the account was created, "so that a newer revision cannot break a package the system builds fine".
- `home-manager` at `github:nix-community/home-manager/release-26.05`, with `inputs.nixpkgs.follows = "nixpkgs"`.
- `etc-nixos` at `git+file:///etc/nixos?ref=HEAD` with `flake = false`: this repository at the last commit of the branch checked out in `/etc/nixos`, used as a plain source tree. The comment says that uncommitted changes are not seen, gives the update command, `nix flake update etc-nixos`, says that the lock records a commit rather than a hash of the whole folder so that the administrator's work does not break the flake, and that reading another account's repository relies on the system's `safe.directory` setting in [`configuration.nix`](../../configuration.nix.md).
- `serpantinum` at `github:ilyamiro/serpantinum/e0c1d79375bc7adfd01fecb8a4e319d521df1ea9`, the revision of v2.3.0 that this configuration was tested with. The comment says why (without a revision, a new account would get upstream's revision of that day), that `nix flake update serpantinum` does not move it, and points to [updating](../../../../user/updating.md#update-serpantinum) to change it. Accounts created before 9 December 2026 have the address without a revision.

Output: `homeConfigurations."@USERNAME@"`, built with `home-manager.lib.homeManagerConfiguration` on a `pkgs` for `x86_64-linux` with `allowUnfree`, and `extraSpecialArgs = { inherit serpantinum; }`, which hands the `serpantinum` input to every module as an argument: `users/features/hyprland-custom.nix` loads Serpantinum's module from it, so deleting that feature's line drops the shell. Its modules are, in order: the line `# @MODULES@`, which becomes a comment, one `"${etc-nixos}/users/features/<name>.nix"` line per feature, a comment and an inline module listing the packages under `with pkgs;`; a small module setting `home.username`, `home.homeDirectory` (`/home/@USERNAME@`) and `programs.home-manager.enable`. A comment after them marks where personal additions go. Under it, an inline module sets `my.serpantinum.shortcuts = { };`, empty, with a commented example line (`"SUPER + Q" = "SUPER + X"; "SUPER + V" = null;`) and a comment naming `/etc/nixos/conf/hyprland-shortcuts.nix` as the list of every key ([shortcuts](../../../../user/shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself)). The option is declared in `base.nix`, so the block evaluates for every account; empty, it changes nothing: on 16 December 2026, accounts rendered from the `simple` and `all-Feature` layouts built to the same generation with and without it, and the example line, uncommented, evaluated without error ([status](../../../status.md#verified)). Accounts created before that date do not have the block.

## Who depends on it

`configuration.nix`: the `setupUserHomes` script, which, for an account whose `flake.nix` does not exist, creates the directory with `mkdir -p`, copies the rendered flake with mode 644 and runs `chown -R <user>:users` on the whole `/home/<user>/.config`; and the first-terminal hook, which, when a terminal is opened, `~/.config/home-manager/flake.nix` exists and either no `home-manager` command is found or no `flake.lock` sits next to the flake, shows the path of this flake and runs `home-manager switch` on it once the user presses Enter. See also [add software](../../../../user/add-software.md) and [updating](../../../../user/updating.md).

## How to change it safely

A change here reaches only accounts created afterwards: an existing `flake.nix` is never rewritten, so each existing account has to receive the change by hand. A created account's flake was built on a virtual machine on 7 December 2026; whether the `nixpkgs` revision written in it was the system's was not checked: see [status](../../../status.md#not-verified).

## Known traps

- Accounts created before 9 December 2026 list `serpantinum.homeManagerModules.default` themselves and do not set `extraSpecialArgs`; `hyprland-custom.nix` then loads nothing. Adding `extraSpecialArgs` to such a flake without deleting that line loads the module twice, and the evaluation fails with ``The option `…' … is already declared``.
- `release-26.05` is written here and in the first-terminal hook of `configuration.nix`, and `channel=26.05` in the package-search comment of `users/render.nix` and in [add software](../../../../user/add-software.md#a-package-from-nixpkgs); all change together.
- Moving the Serpantinum revision here only changes accounts created afterwards; build it first with an existing account (see [updating](../../../../user/updating.md#update-serpantinum)), since the keys of `my.serpantinum.shortcuts` (the defaults in `conf/hyprland-shortcuts.nix` and each account's own) are checked against that revision's shortcuts.
- Accounts seeded by a system activated before this template changed have the older input, `daily-driver` at `path:/etc/nixos`; [`tools/migrate-home-flake.sh`](../../tools/migrate-home-flake.sh.md) renames it.
- A change to `/etc/nixos` reaches an account only once it is committed and the account runs `nix flake update etc-nixos` ([updating](../../../../user/updating.md#apply-a-change-made-in-this-repository)).
