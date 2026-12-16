# Shortcuts

*Before: [change your own environment](customize.md). Most of this page is about Hyprland; the GNOME part is at [the GNOME side](#the-gnome-side). Changing your own shortcuts needs no `sudo`; changing them for everyone means editing files in `/etc/nixos`, which is the administrator's job, and reaches your account once committed, fetched and applied ([pick up a change made in `/etc/nixos`](updating.md#apply-a-change-made-in-this-repository)).*

Under Hyprland, the shortcuts you start with are Serpantinum's own. On top of them, three places can change shortcuts. Pick the one that matches who should get the change:

| You want to | Edit | Applies to | Then |
| --- | --- | --- | --- |
| Move or disable a Serpantinum shortcut | `conf/hyprland-shortcuts.nix` | every user whose flake lists `hyprland-custom.nix` | apply the change ([updating](updating.md#apply-a-change-made-in-this-repository)), then `hyprctl reload` |
| Change an application shortcut that GNOME shows too | `conf/shortcuts.list.nix` | every account that has the feature bringing it, under GNOME and Hyprland | apply the change ([updating](updating.md#apply-a-change-made-in-this-repository)), then `hyprctl reload` |
| Add, move or disable a shortcut for one user only | `~/.config/hypr/local.lua` | that user | `hyprctl reload` |

In that table, "every user whose flake lists `hyprland-custom.nix`" means every account created with the `all-Feature` layout that kept that line, plus any account that added it ([GNOME or Hyprland](desktop.md)). For a change that only concerns you, go straight to [personal shortcuts](#personal-shortcuts-locallua).

## Move or disable a Serpantinum shortcut

*This changes the shortcut for every Hyprland account.*

`conf/hyprland-shortcuts.nix` lists every Serpantinum shortcut, as of version 2.3.0. A line that starts with `#` is left as Serpantinum defines it. To change one, remove the `#` at the start of its line, then put the new key on the right, or `null` to disable the shortcut. Leave the left side exactly as it is, capital letters included: it is how Serpantinum writes the key. The comment at the end of each line shows what the shortcut does.

```nix
  "SUPER + R" = "SUPER + SHIFT + R";  # hl.dsp.exec_cmd("serpantinum reload")
  "SUPER + V" = null;                 # hl.dsp.exec_cmd("serpantinum msg toggle volume")
```

Mistakes are caught before anything reaches your desktop: applying the change **stops with a message explaining the problem**, instead of creating a wrong shortcut, when:

- a key you changed no longer exists in Serpantinum (renamed or removed in a newer version);
- the new key is already taken by another Serpantinum shortcut that you did not also move or disable;
- two shortcuts end up on the same key.

The shortcuts that switch workspace are not in this list: they are set up separately so that they work on a French (AZERTY) keyboard (see [how this works](../dev/concepts.md#the-desktop-shell)).

This list is not updated by itself when Serpantinum is. A shortcut that a new version adds only appears in it once someone reads what changed ([updating](updating.md#update-serpantinum)) and adds a line.

## Application shortcuts: the catalog

*This changes the shortcut for every account that has it, under GNOME and under Hyprland.*

`conf/shortcuts.list.nix` lists shortcuts that open applications, in groups (`commonApps`, `terminalTools`, `graphicTools`, `fans`). Each entry reads `name = [ "Display name" "command" "binding" ]`. The binding is written the way GNOME writes it: `<Super>f`, `<Ctrl><Shift>o`, and `, XF86AudioStop` (a comma and a space first) for a key used without any modifier.

GNOME reads each entry when you log in; under Hyprland, an entry replaces any Serpantinum shortcut on the same key. Two kinds of entry only work under GNOME: the volume and media keys, which keep Serpantinum's own behaviour under Hyprland, and the `fans` group. How an entry is turned into a Hyprland shortcut: [how this works](../dev/concepts.md#the-desktop-shell).

An account only gets the entries its features bring: the `commonApps` group and two fan keys for everyone, the terminal shortcut with kitty, the prompt switch with zsh, the colour picker with its own feature, the other fan keys with `fan-shortcuts`. So a shortcut disappears with the feature whose command it calls. A **new** entry in the catalog reaches no account until a feature in `/etc/nixos/users/features/` adds it, which is a change for the administrator ([how the catalog is read](../dev/reference/conf/shortcuts.list.nix.md)) and reaches your account as in [pick up a change made in `/etc/nixos`](updating.md#apply-a-change-made-in-this-repository); the exception is a new entry in `commonApps`, which every account gets.

## Personal shortcuts: `local.lua`

`~/.config/hypr/local.lua` is your own file: nobody else's changes touch it, and it is read last, after every other shortcut, so what you write there wins. There is nothing to rebuild: edit it, then run `hyprctl reload`.

An account gets this file the first time its environment is set up, with every example below already written but turned off (each line starts with `--`). An account created before this was added keeps the one-line file it was given.

```lua
-- Add a shortcut
hl.bind("SUPER + P", hl.dsp.exec_cmd("firefox --private-window"))

-- Move a shortcut: free the old key, then bind the new one
pcall(hl.unbind, "SUPER + S")
hl.bind("SUPER + CTRL + S", hl.dsp.exec_cmd("serpantinum msg toggle calendar"))

-- Disable a shortcut
pcall(hl.unbind, "SUPER + A")
```

The `pcall(...)` around an unbind means that freeing a key that has no shortcut does nothing instead of stopping the rest of the file.

## Key strings

- The modifier keys are written `SUPER` (the Windows key), `CTRL`, `SHIFT` and `ALT`, joined with ` + `: `SUPER + SHIFT + R`.
- A key is written by its name (`Q`, `RETURN`, `Print`, `XF86AudioMute`) or by its physical position (`code:10`). A position stays the same whatever the keyboard layout: on a French keyboard the number keys need Shift, so the workspace shortcuts use `code:10` to `code:19`.
- To free a key with `hl.unbind`, write it exactly as the shortcut you are replacing wrote it, capital letters included. It removes every shortcut set on that key before it.

## Check what is bound

`hyprctl binds` lists the keys in use but not what they do (it shows `dispatcher: __lua`), so searching it for a command finds nothing. Read the files Hyprland actually loads instead; you can read them but not edit them:

```bash
less ~/.config/hypr/config/keybinds.lua
less ~/.config/hypr/hyprland.lua
hyprctl configerrors
```

After a `hyprctl reload`, `hyprctl configerrors` must print nothing.

## The GNOME side

- Shortcuts you change in GNOME's keyboard settings are saved in `~/.config/shortcuts-override.json` and applied to GNOME only. They do **not** carry over to Hyprland.
- That file also remembers entries that were removed from the catalog. After an entry is deleted from `conf/shortcuts.list.nix`, delete it in GNOME's keyboard settings too, otherwise GNOME keeps it.

## Do not make desktop-wide a shortcut that applications use

A shortcut set for the whole desktop takes the key away from every application. `Ctrl+Shift+O` and `Ctrl+Shift+P` (terminal transparency) used to be catalog entries, and they stopped Eclipse's "organize imports" from working. They now live in `conf/kitty/kitty.conf`, where they only act when the kitty terminal is the active window.
