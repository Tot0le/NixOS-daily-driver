# NixOS daily driver

A declarative NixOS setup for a machine shared by several people: GNOME for everyone, an optional Hyprland session running the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell, and one Home Manager environment per user that each user can edit and apply without `sudo`.

> **Status.** The work lives on the `flake-migration` branch and is not merged into `main` yet. The system flake builds, and `install.sh`/`add_user.sh` have been rewritten for it. An earlier version of the installer ran end to end on a virtual machine; the current `install.sh` has not been re-run there yet. What is verified and what is not is listed in [docs/dev/status.md](docs/dev/status.md).

## Where to start

| You are | Read |
| --- | --- |
| Setting this up on a machine | [install](docs/user/install.md), then [concepts](docs/dev/concepts.md) |
| Using this machine with your own account | [concepts](docs/dev/concepts.md) for the picture, then [add software](docs/user/add-software.md), [updating](docs/user/updating.md) and [shortcuts](docs/user/shortcuts.md) |
| Administering it (anything that needs `sudo`) | [concepts](docs/dev/concepts.md), then [maintenance](docs/dev/maintenance.md) and [status](docs/dev/status.md) |
| Facing a problem | [troubleshooting](docs/user/troubleshooting.md), starting with its rollback ladder |
| Contributing here or to Serpantinum | [CONTRIBUTING](CONTRIBUTING.md) |
| Maintaining this repository | [maintainer notes](docs/dev/maintainer-notes.md) |

## Repository layout

```text
flake.nix, flake.lock    system flake (input: nixpkgs 26.05)
configuration.nix        accounts, services, GNOME, the Hyprland session entry
modules/                 system modules (cooling, docker, keyd, monitoring, ...)
users/layouts/           what each kind of account gets
users/features/          building blocks the layouts import
users/templates/         files copied once into a new user's home
conf/                    shortcut catalog, Hyprland shortcut remaps, application settings
scripts/                 helper commands installed for users
templates/               Nix environment kits for development projects
install.sh, add_user.sh  setup scripts for installing and adding accounts (see docs/install.md)
docs/                    documentation
```
