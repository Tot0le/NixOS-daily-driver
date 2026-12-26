# `users/templates/hypr-local.lua`

*Back to the [reference index](../../README.md). Written from reading `users/templates/hypr-local.lua` and `users/features/hyprland-custom.nix`.*

## What it is for

The starting point of one account's own Hyprland overrides, `~/.config/hypr/local.lua`. Its header says "Personal Hyprland overrides, loaded last. Apply with: hyprctl reload". All 17 lines are comments or blank: five examples, each commented out, which are to add a shortcut (`hl.bind`), move one (`pcall(hl.unbind, ...)` then a new `hl.bind`), disable one (`pcall(hl.unbind, ...)`), change a Hyprland setting for this account only (`hl.config`), and let Hyprland move the mouse pointer again (`cursor.no_warps`).

## Why it exists

The header calls its content "Personal Hyprland overrides, loaded last", and `hyprland-custom.nix` labels the `require("local")` line "Per-user overrides". [Shortcuts](../../../../user/shortcuts.md) describes this file, `conf/hyprland-shortcuts.nix` and `conf/shortcuts.list.nix` as the places to put shortcuts.

## What it reads and what it produces

It reads nothing and does nothing as it stands. `hyprland-custom.nix` ends the generated `~/.config/hypr/hyprland.lua` with `require("local")`, after the upstream modules, the catalog shortcuts and the workspace bindings, so what is written in `local.lua` comes last.

## Who depends on it

The home activation step `ensureHyprLocalLua` in `hyprland-custom.nix` copies it to `~/.config/hypr/local.lua` with `install -Dm644`, only if that path does not exist, and runs after `linkGeneration`. Only accounts whose flake lists `hyprland-custom.nix` get it.

## How to change it safely

A change here reaches only accounts that do not have a `local.lua` yet. Keep the examples commented out: they would apply to every new account otherwise.

## Known traps

- The file is never overwritten, so an account's copy and the template drift apart by design.
- Moving or disabling a shortcut from `local.lua`, and the seeding of the file on a new account, are on the [not verified](../../../status.md#not-verified) list.
