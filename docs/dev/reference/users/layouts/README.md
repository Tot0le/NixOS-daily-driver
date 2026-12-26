# `users/layouts/`

*Back to the [reference index](../../README.md). Folder page for `simple.nix` and `all-Feature.nix`. Written from reading both files, `users/render.nix` and `configuration.nix`.*

## What it is for

A layout is the starting point of a new account: the list of features and the list of nixpkgs packages its flake is written with. It is data, not a module: each file is an attribute set with two lists.

- `features`: names of files in `users/features/`, without `.nix`.
- `packages`: nixpkgs attribute names; a dot reaches into a package set (`eclipses.eclipse-java`).

## Why it exists

The two files say that they are read once, when the account is created, and that afterwards the account's own flake is what counts. Once written, the lists belong to the account, which can drop or add any line ([add software](../../../../user/add-software.md)).

## What it reads and what it produces

At the time of writing:

- `simple.nix`: the feature `base` and no package.
- `all-Feature.nix`: `base`, `git`, `gnome-custom`, `kitty-terminal`, `zsh-shell`, `hyprland-custom`, `hyprland-drawers`, `hyprland-overview`, `kathara`, `pick-color`, `git-token`, `setup-db`, `setup-php`, `setup-java`, `setup-minecraft-server` and `fan-shortcuts`, and eleven packages (`gitkraken`, `vscode`, `obsidian`, `pinta`, `jdk21`, `eclipses.eclipse-java`, `scenebuilder`, `plantuml`, `graphviz`, `sonar-scanner-cli`, `dbeaver-bin`). Its comment says what is left out: `curseforge`, because that feature is unfinished, and `lunar-azerty`, because its [reservations](../../../../user/lunar-client.md) are for each account to weigh.

## Who depends on it

[`configuration.nix`](../../configuration.nix.md) reads (`import`) the layout named for each account in `hosts/<host>/users.nix` and passes it to [`users/render.nix`](../render.nix.md). [`install.sh`](../../install.sh.md) and [`add_user.sh`](../../add_user.sh.md) offer the names of the files found here.

## How to change it safely

- Build the system after any change: `configuration.nix` checks, for each account, that its layout file exists, that each feature has a file and that each package exists in the system's nixpkgs, and the build stops with a message naming the problem.
- A change reaches only accounts created afterwards. An existing account adds the line to its own flake.

## Known traps

- Changing `layout` in `hosts/<host>/users.nix` does nothing for an existing account, for the same reason.
- `base` must stay in every layout: other features need the option it declares.
