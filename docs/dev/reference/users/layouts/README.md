# `users/layouts/`

*Back to the [reference index](../../README.md). Folder page for `simple.nix` and `all-Feature.nix`. Written from reading both files, `users/render.nix` and `configuration.nix`.*

## What it is for

A layout is the starting point of a new account: the list of features and the list of nixpkgs packages its flake is written with. It is data, not a module: each file is an attribute set with two lists, and optional notes.

- `features`: names of files in `users/features/`, without `.nix`.
- `packages`: nixpkgs attribute names; a dot reaches into a package set (`eclipses.eclipse-java`).
- `notes`, optional: [comments](#notes) written above a feature in the account's flake.

## Why it exists

The two files say that they are read once, when the account is created, and that afterwards the account's own flake is what counts. Once written, the lists belong to the account, which can drop or add any line ([add software](../../../../user/add-software.md)).

## What it reads and what it produces

At the time of writing:

- `simple.nix`: the feature `base` and no package.
- `all-Feature.nix`: `base`, `git`, `gnome-custom`, `kitty-terminal`, `zsh-shell`, `hyprland-custom`, `hyprland-drawers`, `hyprland-overview`, `kathara`, `pick-color`, `git-token`, `setup-db`, `setup-php`, `setup-java`, `setup-minecraft-server`, `fan-shortcuts` and `lunar-azerty`, and eleven packages (`gitkraken`, `vscode`, `obsidian`, `pinta`, `jdk21`, `eclipses.eclipse-java`, `scenebuilder`, `plantuml`, `graphviz`, `sonar-scanner-cli`, `dbeaver-bin`). Its comment says what is left out: `curseforge`, because that feature is unfinished. `lunar-client` is not listed either, because `lunar-azerty` includes it. `lunar-azerty` is there by the maintainer's choice since 2 January 2027, although no rule of Lunar or of Hypixel explicitly allows its fix: a note above its line says so, points to the [warning](../../../../user/lunar-client.md) and says how to keep Lunar without the fix.

### `notes`

An account's flake is where its owner decides what to keep, and a file name says little. `notes` lets a layout explain a feature there, just above its line. Each name is a feature of the layout, and each string becomes one comment line:

```nix
  notes = {
    lunar-client = [
      "Lunar Client, a Minecraft launcher."
      "Delete the line below if you do not play."
    ];
  };
```

gives, in the account's flake:

```nix
          # Lunar Client, a Minecraft launcher.
          # Delete the line below if you do not play.
          "${etc-nixos}/users/features/lunar-client.nix"
```

The comments are written once, like the rest of the file: changing a note later reaches no existing account.

## Who depends on it

[`configuration.nix`](../../configuration.nix.md) reads (`import`) the layout named for each account in `hosts/<host>/users.nix` and passes it to [`users/render.nix`](../render.nix.md). [`install.sh`](../../install.sh.md) and [`add_user.sh`](../../add_user.sh.md) offer the names of the files found here.

## How to change it safely

- **The layouts that come with the repository are not meant to be edited.** On a machine installed from it, they are upstream files: an edit makes Git refuse the updates that touch them ([maintenance](../../../maintenance.md#keep-receiving-upstream-updates)). For another starting list, [add a layout](#add-a-layout).
- Build the system after any change: `configuration.nix` checks, for each account, that its layout file exists, that each feature has a file and that each package exists in the system's nixpkgs, and the build stops with a message naming the problem.
- A change reaches only accounts created afterwards. An existing account adds the line to its own flake.

### Add a layout

1. Copy one under a new name: `cp users/layouts/simple.nix users/layouts/<name>.nix`, in `/etc/nixos`, then change its lists.
2. Run `git add users/layouts/<name>.nix`. Without it, `install.sh` and `add_user.sh` offer the name, since they read the folder, but the flake does not see the file and the build stops with `layout '<name>' does not exist`.
3. Choose it for a new account, with [`add_user.sh`](../../add_user.sh.md) or in `hosts/<host>/users.nix`, and build.

On a machine that is not the maintainer's, leave the file staged without committing it, like `hosts/<machine>/`, so that `git pull --ff-only` keeps working.

## Known traps

- **Mistakes in `notes` are not checked by the build.** The name must be that of a feature listed in the same layout: otherwise the note is ignored, without a message. Each string must fit on one line: a line break inside it gives the account an invalid flake, while the system builds without error, so the mistake only shows at that account's first login. A string where a list is expected does stop the build.
- Changing `layout` in `hosts/<host>/users.nix` does nothing for an existing account, for the same reason.
- `base` must stay in every layout: other features need the option it declares.
