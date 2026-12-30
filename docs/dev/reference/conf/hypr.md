# `conf/hypr/`

*Back to the [reference index](../README.md). Folder page for `drawers.lua`. Written from reading it, `users/features/hyprland-drawers.nix`, `users/features/hyprland-custom.nix` and the sources of Hyprland 0.55.4 and 0.57.2.*

## What it is for

`drawers.lua` is what the drawer shortcuts do under Hyprland. How a person uses them is in [shortcuts](../../../user/shortcuts.md#drawers).

## Why it exists

A drawer is one of Hyprland's *special workspaces*, which it can show over the current one without help. The file adds what no single Hyprland command does: one drawer per workspace, one key that puts a window in or takes it out, nothing opened when the drawer is empty, and a message saying how many windows it holds.

## What it reads and what it produces

The drawer of workspace 4 is `special:drawer-4`, the one of a workspace named `web` `special:drawer-name-web`, the shared one `special:drawer-common`. A workspace counts as numbered when it has a number above zero: a named one has a negative number in Hyprland 0.55, and none at all in 0.57. The file returns five functions. Four are bound to keys, all acting on the monitor that has the focus:

- `toggle` and `toggle_common` show or hide a drawer; an empty one is not opened, a message says so instead;
- `move` and `move_common` send the active window to a drawer, open that drawer on the screen of that window and give the window the keyboard; or, when it is already in that drawer, send it back to the workspace, which closes the drawer. A window of the other drawer changes drawer, and the new one takes the place of the other. No message is shown, since the drawer is.

The fifth, `reveal(name, address)`, is called by the [overview](overview.md) when a drawer is clicked. It first goes to the workspace the drawer belongs to, because `SUPER + S` acts on the drawer of the current workspace and could not close another one; the shared drawer opens where you are. With the address of a window, that window gets the focus; without, a drawer already open is hidden.

Loading it also:

- sets `binds.hide_special_on_workspace_change`, so that changing workspace with a shortcut closes the open drawer, whichever it is;
- listens to `workspace.active`, to close the drawer after a touchpad swipe, which does not go through that setting, and to show for two seconds how many windows the drawer of the new workspace holds. The shared drawer is not announced.

## Who depends on it

`users/features/hyprland-drawers.nix` links it to `~/.config/hypr/drawers.lua`, binds the first four functions through `my.hyprland.luaBinds`, and moves Serpantinum's calendar from `SUPER + S` to `SUPER + ALT + S` with a `lib.mkDefault` on `my.serpantinum.shortcuts`. `hyprland-custom.nix` writes the bindings in `hyprland.lua`.

## How to change it safely

- `Hyprland --verify-config --config <file>` reads a configuration without starting anything and names the line of an error. It does not show an error inside a function, nor one in a feature's binding, which is caught and shown on screen.
- The functions only run in a real Hyprland. Nested in `weston` or in `sway`, 0.55.4 did not start; in a virtual machine made with nixpkgs' `testers.runNixOSTest`, with `-vga none -device virtio-gpu-pci` as in Hyprland's own tests, it did, and real key presses can be sent (25 December 2026, and 0.57.2 on 30 December).

## Known traps

- The active screen is the one under the pointer, even when the keyboard stays in a window of the other one, which happens when that screen is empty. `move` and `move_common` go by the window's screen; `toggle` and `toggle_common` by the active one.
- Hyprland draws floating windows over tiled ones, in a drawer as elsewhere: a tiled window put in a drawer has the keyboard, but a large floating one can hide it.
- `hl.dsp.window.move` to a special workspace, even with `follow = false`, can give the focus to the screen that showed it last, or to the one under the pointer. `move` therefore puts the focus back on the screen in use before it opens the drawer. Opening the drawer first, then moving the window, is not a way round: once the drawer was hidden, the keyboard stayed in the hidden window.
- Hyprland shows one special workspace per monitor: opening a second one replaces the first, and closing it does not bring the first back.
- The setting closes any special workspace, including one an account binds in its `local.lua`.
- A pinned window cannot go in a drawer: Hyprland refuses, and a message says so.
- A window put away in full screen comes back at its normal size.
- The key above Tab is bound by position, `code:49`, whatever the layout.
