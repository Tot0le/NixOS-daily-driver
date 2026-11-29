# NixOS daily driver

A shared NixOS setup: one machine, several accounts. Everyone gets GNOME; anyone who wants it can also use Hyprland with the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell. Each account has its own space to add software and change settings, without needing administrator access.

## Where to start

- **Setting up a machine, or adding an account:** [install](docs/user/install.md).
- **Using your own account day to day:** [docs/user](docs/user/README.md) — first login, GNOME or Hyprland, adding software, shortcuts, updating.
- **Something not working?** [troubleshooting](docs/user/troubleshooting.md), starting with its rollback ladder.
- **Contributing, or administering this repository:** [CONTRIBUTING](CONTRIBUTING.md) and [docs/dev](docs/dev/concepts.md) (architecture, status, maintenance).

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
install.sh, add_user.sh  setup scripts for installing and adding accounts
docs/                    documentation: docs/user (everyone), docs/dev (architecture, maintenance)
```
