# `conf/kitty/`

*Back to the [reference index](../README.md). Folder page for `kitty.conf` and the four `catppuccin-*.conf` files. Written from reading them, `users/features/kitty-terminal.nix`, `scripts/switch_theme.sh` and `scripts/set_opacity.sh`.*

## What it is for

The configuration of the kitty terminal and its four colour themes (the Catppuccin flavours `mocha`, `macchiato`, `frappe` and `latte`).

## Why it exists

Every account whose flake lists `users/features/kitty-terminal.nix` gets the same terminal. The files do not state a reason for being kept as plain kitty files.

## What it reads and what it produces

**`kitty.conf`** (88 lines). It includes `theme.conf` and `~/.config/kitty/opacity-state.conf`; sets the font `Departure Mono` at size 11, `cursor_shape beam`, `cursor_trail 1`, `window_margin_width 21.75`, and `shell zsh`; and binds:

- `ctrl+shift+o` and `ctrl+shift+p` to run `set_opacity 1.0` and `set_opacity 0.5` in the background;
- `ctrl+shift+n` to a new window in the same directory;
- `ctrl+c` to copy if there is a selection and interrupt otherwise, `ctrl+v` to paste, and `ctrl+shift+c` and `ctrl+shift+v` to nothing;
- `page_up`, `page_down` and `ctrl+shift+f` (scrollback).

It ends with `remember_window_size no`, with a comment saying that once the window state has been saved as "maximized" in `~/.cache/kitty/main.json`, every new terminal opens maximized. Between them, a block of commented-out options, then one line that is **not** commented, `include current-theme.conf`, inside a block marked `BEGIN_KITTY_THEME` and labelled "Base2Tone Suburb Dark".

**The four theme files** (84 lines each) start with a header giving the theme name, an author, a licence and an upstream address.

## Who depends on it

`kitty-terminal.nix` links `kitty.conf` to `~/.config/kitty/kitty.conf` and the four themes to `~/.config/kitty/themes/catppuccin-<flavor>.conf`. At activation it creates `opacity-state.conf` (`background_opacity 1.0`) and a symbolic link `theme.conf` to the `mocha` theme, each only if missing. `scripts/switch_theme.sh` repoints `theme.conf` to another flavour (with no argument, `mocha` when GNOME's colour scheme is `'prefer-dark'` and `latte` otherwise) and runs `kill -SIGUSR1 $(pgrep kitty)` when the theme file exists; `scripts/set_opacity.sh` rewrites `opacity-state.conf` and sends the same signal. A user service, `kitty-theme-sync`, wanted by `graphical-session.target`, runs `switch_theme` once, then again each time `dconf watch` on `/org/gnome/desktop/interface/color-scheme` prints a line.

## How to change it safely

Edit the files here, commit, then `nix flake update etc-nixos` and apply in `~/.config/home-manager` ([updating](../../../user/updating.md#apply-a-change-made-in-this-repository)). Changes reach every account of a layout that imports the feature. A new flavour needs a file here, a line in `kitty-terminal.nix`, and the completion list in the zsh `initContent`.

## Known traps

- `theme.conf` and `opacity-state.conf` are created in the account's own `~/.config/kitty`, not by the files in this folder; `scripts/switch_theme.sh` and `scripts/set_opacity.sh` rewrite them.
- The service `kitty-theme-sync` starts `switch_theme` by its bare name; whether that resolves is in [status](../../status.md#not-verified).
- No `.nix` file of the repository installs the font `Departure Mono`; only two Nerd Fonts are installed, by `hyprland-custom.nix` ([status](../../status.md#known-gaps)).
- Nothing in the repository creates `current-theme.conf`, which `kitty.conf` includes ([status](../../status.md#known-gaps)).
