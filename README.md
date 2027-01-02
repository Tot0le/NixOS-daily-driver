# NixOS daily driver

A shared NixOS setup: one machine, several accounts. Everyone gets GNOME; anyone who wants it can also use Hyprland with the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell. Each account has its own space to add software and change settings, without needing administrator access.

The maintainer uses this setup day to day, but it has not yet been installed on another real machine. Details are in [docs/dev/status.md](docs/dev/status.md).

## Using your account

**A question about a program? A setting that does not work? Need some advice?** Look here first: there may already be a page about it.

- [Lunar Client](docs/user/lunar-client.md): number keys that do nothing in the inventory (Minecraft 1.8, French keyboard), or a bar that stays over the game.
- [Minecraft server](docs/user/minecraft-server.md): create one, play with friends, back up the world.
- [Keyboard shortcuts](docs/user/shortcuts.md): move one, turn one off, or add your own.

Something else? [Find it by program or by problem](docs/user/README.md#find-your-answer).

For everyday use, such as your first login, adding software or updating, follow the [user guide](docs/user/README.md#all-the-pages).

## Where to start

- **Setting up a machine, or adding an account:** [install](docs/user/install.md) or [add an account](docs/user/add-account.md).
- **Administering a machine installed from this repository:** never edit the files that came with it, or every update you fetch will conflict with your edits. Put your settings in your accounts' own flakes, and fetch updates with `git -C /etc/nixos pull --ff-only`: [keep receiving upstream updates](docs/dev/maintenance.md#keep-receiving-upstream-updates).
- **What this configuration installs**, feature by feature and module by module: [what is installed](docs/user/installed.md).
- **Common tasks on an account that is already installed:**
  - [add software for yourself](docs/user/add-software.md#a-package-from-nixpkgs);
  - [add an alias for yourself](docs/user/customize.md#add-an-alias-for-yourself);
  - [apply a change to your own environment](docs/user/customize.md#apply-a-change) (build, compare, switch);
  - [pick up a change made in `/etc/nixos`](docs/user/updating.md#apply-a-change-made-in-this-repository);
  - [your own file or a shared feature?](docs/user/customize.md#your-file-or-a-shared-feature)
- **Something not working?** [troubleshooting](docs/user/troubleshooting.md), including how to undo a change.
- **Contributing, or administering this repository:** [CONTRIBUTING](CONTRIBUTING.md) and [docs/dev](docs/dev/concepts.md) (architecture, status, maintenance). To know what one file does, the [reference](docs/dev/reference/README.md) has a page for each.

## For developers

```text
flake.nix, flake.lock    system flake (input: nixpkgs 26.11); discovers one host per hosts/<name>/
configuration.nix        services, GNOME, the Hyprland session entry, shared by every host
hosts/<host>/            one machine: hardware, accounts (the my.users option), boot loader, locale
modules/                 system modules (avahi, cooling, corsair, docker, keyd, memory-safety, minecraft-backup, monitoring, server-backup, syncthing, users, virtualization)
users/layouts/           what a new account starts with
users/features/          building blocks an account's flake lists
users/templates/         files copied once into a new user's home
conf/                    shortcut catalog, Hyprland shortcut remaps, application settings
scripts/                 helper commands installed for users
templates/               Nix environment kits for development projects
install.sh, add_user.sh  setup scripts for installing and adding accounts
tools/                   check-docs.py, the documentation link checker
docs/                    documentation: docs/user (everyone), docs/dev (architecture, maintenance)
```
