# `conf/overview/`

*Back to the [reference index](../README.md). Folder page for `overview.patch`, `Appearance.colors.qml` and `toggle.sh`. Written from reading them, `users/features/hyprland-overview.nix` and the source of quickshell-overview at `ae9670b`.*

## What it is for

What `users/features/hyprland-overview.nix` adds to [quickshell-overview](https://github.com/Shanu-Kumawat/quickshell-overview), the program behind the [overview](../../../user/shortcuts.md#overview). That program is by Shanu Kumawat, under the MIT licence, which the installed copy keeps in its `LICENSE` file.

## Why it exists

The program works unmodified, but knows nothing of the [drawers](hypr.md), of an AZERTY keyboard or of Serpantinum's theme.

## What it reads and what it produces

**`overview.patch`** changes the program's QML files:

- the special workspaces become "Drawers": each tile has its name, the shared drawer comes first, those of every screen are shown, and the tile that creates a special workspace no shortcut opens is gone;
- the number of a workspace that holds windows, which they hid, is shown on a small label like the drawers' names;
- a click on a drawer calls `reveal` of [`drawers.lua`](hypr.md) instead of opening it over the current workspace;
- the digit row is read by position;
- a floating window dropped on a drawer of the other screen is placed on that screen;
- a click sends its order to Hyprland once the overview has gone: Hyprland then focuses the window under the pointer, and could undo it.

Four corrections it used to hold are upstream since `ae9670b` ([pull request 59](https://github.com/Shanu-Kumawat/quickshell-overview/pull/59)): a floating window keeps that state when dragged, a refresh asked for during another one is no longer lost, names are quoted for Lua, and releasing `SUPER` no longer goes back to the workspace chosen earlier with the arrows or the digits.

**`Appearance.colors.qml`** is the file the program loads when its `colorSource` is `"matugen"`. It reads `~/.local/state/serpantinum/qs_colors.json`, which Serpantinum rewrites at each change of theme, and watches it. Without that file, it uses Serpantinum's default colours.

**`toggle.sh`** is what `SUPER + TAB` runs, with the program's folder as argument. It asks the running overview to open or close; without an answer within two seconds, it kills what is left of it and starts a new one, without Quickshell's own crash handler, which would show a report window and restart the program under a command line the script does not recognise. Its lock and the number of the process are in Hyprland's own folder, `$XDG_RUNTIME_DIR/hypr/<session>/`, which disappears with the session.

## Who depends on it

`hyprland-overview.nix` alone. It fetches the program at a fixed revision, applies the patch, adds the colours, and writes the program's settings in `~/.config/quickshell/overview/config.json`.

## How to change it safely

- To take a newer revision, replace `rev` and `hash` in the feature. The build stops if the patch no longer applies. To write it again: clone the program, check out the revision, make the changes and save `git diff`.
- `config.example.json`, in the program's repository, lists the settings. An account changes them with `xdg.configFile."quickshell/overview/config.json".text = lib.mkForce ...`.
- The build does not check QML or Lua. Try a change in a virtual machine, as for the [drawers](hypr.md#how-to-change-it-safely).

## Known traps

- A click on a drawer leaves `hl.dispatch: expected a dispatcher` in `hyprctl configerrors`: `reveal` does its work and returns nothing, while Hyprland expects an action. Nothing is shown on screen, and the next command clears it.
- After an update of the feature, the overview already running stays the old one until `hyprctl reload`; the next `SUPER + TAB` then replaces it.
- A change of resolution or scale while it runs leaves its tiles at the old size, until it is started again. A screen plugged in later is shown right.
- It takes the keyboard while it is open. Hyprland's shortcuts go on working, which is what lets `SUPER + TAB` replace a frozen one.
