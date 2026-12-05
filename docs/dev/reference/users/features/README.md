# `users/features/`

*Back to the [reference index](../../README.md). A stub, not a per-file page.*

This folder holds the Home Manager modules, one concern each: `base.nix` (required: state version and GNOME shortcut bridge), `git.nix`, `gnome-custom.nix`, `kitty-terminal.nix`, `zsh-shell.nix`, `hyprland-custom.nix`, `kathara.nix`, `curseforge.nix`, one file per script (`pick-color.nix`, `git-token.nix`, `setup-db.nix`, `setup-php.nix`, `setup-java.nix`, `setup-minecraft-server.nix`) and `fan-shortcuts.nix` at the time of writing. Each feature adds its own shortcuts to the option `my.shortcuts` declared in `base.nix` ([`conf/shortcuts.list.nix`](../../conf/shortcuts.list.nix.md)). They have no page of their own on purpose: the way features are chosen is going to change (the per-user opt-out, item 3 of the [maintainer notes](../../../maintainer-notes.md), design decided and not written), so no page is written for them for now.

What is documented today is in [concepts](../../../concepts.md#layouts-and-features) and, for the files in `conf/` that features install, in the pages of [`conf/kitty/`](../../conf/kitty.md) and [`conf/fastfetch/`](../../conf/fastfetch.md).
