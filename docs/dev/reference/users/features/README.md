# `users/features/`

*Back to the [reference index](../../README.md). Folder page for the Home Manager modules in `users/features/`. Written from reading each file.*

## What it is for

Each file is a Home Manager module with one concern. An account has a feature when its own flake lists the file, one line per feature, written from its [layout](../layouts/README.md) when the account was created ([`users/render.nix`](../render.nix.md)).

## Why it exists

One file per concern is what lets an account drop a feature: Nix cannot un-import a module, so the account's flake has to import each one itself. Shortcuts follow the same rule: a feature adds to `my.shortcuts` only the catalog entries that call its own commands, so that dropping it does not leave a shortcut that calls nothing.

## What it reads and what it produces

| File | What it adds |
| --- | --- |
| `base.nix` | Required by every account. `home.stateVersion`; the option `my.fileManager` (`"nautilus"` or `"ski"`, [below](#myfilemanager)); the option `my.shortcuts` with `commonApps`, `fanMinus10` and `fanPlus10`; the GNOME shortcut bridge ([`conf/shortcuts.list.nix`](../../conf/shortcuts.list.nix.md)); the declaration of `my.serpantinum.shortcuts`, and of `my.hyprland.luaBinds`, which only `hyprland-custom.nix` reads, declared here so that an account without that feature can set them without failing ([settings levels](../../../settings-levels.md)). |
| `git.nix` | Git with the identity read from `~/.config/git/identity` and `user.useConfigOnly`; `micro` as Git's editor and as `EDITOR`/`VISUAL`; `GIT_ASKPASS` and `SSH_ASKPASS` set empty. |
| `gnome-custom.nix` | GNOME theme, the `Adwaita` cursor theme (dconf), extensions, wallpaper and the wallpaper tutorial in `~/Pictures`, with the options `my.gnome.wallpaper`, `my.gnome.desktopIcons` and `my.gnome.taskbar` ([`conf/theme/`](../../conf/theme.md)). |
| `kitty-terminal.nix` | kitty and fastfetch with their files ([`conf/kitty/`](../../conf/kitty.md), [`conf/fastfetch/`](../../conf/fastfetch.md)); the `terminal` shortcut; the entry that opens a folder in kitty in the context menu of the file managers ([below](#open-a-folder-in-kitty)). |
| `zsh-shell.nix` | zsh with oh-my-zsh, Starship and `toggle_prompt`; the `togglePrompt` shortcut; the alias `gittree` (`git ls-files \| tree --fromfile .`: the files Git tracks, drawn as a tree; with `--fromfile`, `.` makes `tree` read the list from standard input); and installs `tree`, which the alias calls. |
| `hyprland-custom.nix` | Serpantinum and the Hyprland configuration ([concepts](../../../concepts.md#the-desktop-shell)). Loads Serpantinum's module itself when the account's flake hands over the `serpantinum` input with `extraSpecialArgs`, and then makes `"ski"` the default of `my.fileManager` if that Serpantinum provides Ski. Sets the defaults of `my.serpantinum.shortcuts` from [`conf/hyprland-shortcuts.nix`](../../conf/hyprland-shortcuts.nix.md), one `lib.mkDefault` per key, and patches Serpantinum's `keybinds.lua` from the merged option, which the account's flake overrides key by key. Installs `easyeffects` and `cliphist` only for an account whose Serpantinum is older than v2.3.2 and v2.6.4 respectively. A new account's `settings.json` starts with the automatic suspend off. It also starts with the daily request to Serpantinum's author off. |
| `hyprland-drawers.nix` | The drawers of [`conf/hypr/drawers.lua`](../../conf/hypr.md), on `SUPER + S` and `SUPER` + the key above Tab, with `SHIFT` to move a window; Serpantinum's calendar moves to `SUPER + ALT + S`. Does nothing without `hyprland-custom.nix`. |
| `hyprland-overview.nix` | The overview of the workspaces on `SUPER + TAB`: [quickshell-overview](https://github.com/Shanu-Kumawat/quickshell-overview) at a fixed revision, with the patch, the colours and the starter of [`conf/overview/`](../../conf/overview.md). Fetches it itself, so that no input is added to the account's flake. Runs it on Serpantinum's own Quickshell when the flake hands `serpantinum` over, on nixpkgs' otherwise. Writes `~/.config/quickshell/overview/config.json`. Does nothing without `hyprland-custom.nix`. |
| `kathara.nix` | Kathará, built from PyPI. |
| `curseforge.nix` | CurseForge as an AppImage. No layout lists it. |
| `lunar-azerty.nix` | Lunar Client on an AZERTY keyboard, under Hyprland and GNOME: a command `lunarclient` that loads the fix of [`lunar_azerty.py`](../../scripts/lunar_azerty.py.md), then starts Lunar, whatever happened; and the command `lunar-azerty`. Includes `lunar-client.nix` ([below](#lunar-client-with-or-without-the-fix)). |
| `lunar-client.nix` | Lunar Client and its icon ([below](#lunar-client-with-or-without-the-fix)). |
| `pick-color.nix` | `pick_color.sh` and the `picker` shortcut ([page](../../scripts/pick_color.sh.md)). |
| `git-token.nix` | `copyGitToken` ([page](../../scripts/copy_git_token.sh.md)). |
| `setup-db.nix`, `setup-php.nix`, `setup-java.nix` | One `setup-*` command each ([`scripts/setup_db.sh`](../../scripts/setup_db.sh.md) and its neighbours). |
| `setup-minecraft-server.nix` | The command `setup-minecraft-server`: a `writeShellApplication` that runs [`scripts/setup_minecraft_server.py`](../../scripts/setup_minecraft_server.py.md) with nixpkgs' `python3 -I`, `cacert`'s certificates, and the Minecraft templates, Discord bot included, as store paths. |
| `fan-shortcuts.nix` | The six `fans` shortcuts `base.nix` leaves out. |

### `my.fileManager`

The file manager of one account, under GNOME as under Hyprland. The default is `"nautilus"`, which writes nothing: Nautilus and its registrations come from the system's GNOME. `"ski"` takes Ski from `serpantinum.packages.<system>.ski` and:

- installs it, which also puts it in the launchers;
- makes `ski` the command of the `explorer` shortcut, by name rather than by store path, because GNOME saves the command in `~/.config/shortcuts-override.json`, where a store path would outlive the package;
- links Ski's D-Bus services into `~/.local/share/dbus-1/services` (Home Manager's `dbus.packages`), which the session bus reads before the system's, so that `org.freedesktop.FileManager1` ("show in folder") starts Ski;
- writes `gnome-mimeapps.list` and `hyprland-mimeapps.list` in `~/.config`, with the handler of folders alone. They are read before `mimeapps.list`, which applications rewrite and which stays the account's.

When the flake provides no Ski (no `extraSpecialArgs`, or a Serpantinum without it, such as v2.3.0), the default stays `"nautilus"`, and `"ski"` written by hand keeps Nautilus with a warning at each build. The dialogs that open or save a file are not changed: Ski can provide them, but the desktop portal only reads the system's list of providers (`NIX_XDG_DESKTOP_PORTAL_DIR`).

### Open a folder in kitty

`kitty-terminal.nix` sets it up in both file managers:

- **Ski** has an "Open in terminal" entry of its own, but tries GNOME Console before kitty. The feature writes `~/.config/ski/managed.json` with `terminal` alone, when `my.fileManager` is `"ski"`. Ski reads that file over its own `settings.json`, so this one setting can no longer be changed for good from Ski's window; the others can.
- **Nautilus** gets "Open in Kitty" on a folder, "Open Kitty Here" on the background of the open folder, and "Execute in Kitty" on an executable file, which **runs** that file. They come from `nautilus-open-any-terminal`, installed for the account and set to kitty through dconf. It is an extension in Python, loaded by `nautilus-python`, which [`configuration.nix`](../../configuration.nix.md) installs for the whole machine because Nautilus only looks for it there (`NAUTILUS_4_EXTENSION_DIR`). The labels stay in English. An account without this feature gets no entry. "Open in Console" is written in Nautilus itself and stays next to it.

### Lunar Client, with or without the fix

`lunar-client.nix` installs nixpkgs' `lunar-client`, which was in `configuration.nix`, for every account, until 2 January 2027. The package puts its icon directly in `share/icons`, outside any icon theme, so the feature also installs a copy as `hicolor/512x512/apps/lunarclient.png`, under the name its menu entry asks for (`Icon=lunarclient`). The image is 1024 × 1024 pixels.

`lunar-azerty.nix` imports `lunar-client.nix` and adds a second command named `lunarclient`, which loads the fix, then starts the package's own by its store path. `lib.hiPrio` makes that one win in the account's profile. Lunar's menu entry starts `lunarclient` by name, so the menus use it too. An account lists one of the two; listing both gives the same as `lunar-azerty.nix` alone.

Before 2 January 2027, the command of `lunar-azerty.nix` started `/run/current-system/sw/bin/lunarclient`, the system's Lunar. A generation of an account built before then therefore opens Lunar only on a system that still has it: update the accounts before the system, and expect the same when going back to such a generation ([user page](../../../../user/lunar-client.md#if-lunar-disappeared-or-no-longer-opens)).

## Who depends on it

Each account's `~/.config/home-manager/flake.nix`, through the `etc-nixos` input. `configuration.nix` checks that every feature named by a layout an account of the machine uses has a file here.

## How to change it safely

- A new feature is a new file here; it reaches an account once it is committed in `/etc/nixos` and that account adds its line and runs `nix flake update etc-nixos` ([updating](../../../../user/updating.md#apply-a-change-made-in-this-repository)).
- Renaming or deleting a file breaks every account that lists it, until the account removes the line.
- A feature that sets `my.shortcuts` needs `base.nix`: without it, the evaluation stops because the option is not declared.

## Known traps

- `org.freedesktop.FileManager1` belongs to the first program that asks for it. Nautilus asks for it when it starts, so while it runs, "show in folder" may open Nautilus although `my.fileManager` is `"ski"`. It runs without a window too: started as a service (`--gapplication-service`, which its D-Bus files ask for), it kept the name for about ten seconds, then exited (tried on a private bus, 25 December 2026). A newly chosen file manager is only sure to answer after logging out and back in.
- The same shortcut name may be defined only once: within a group the option type refuses a second definition, and across groups an assertion in `base.nix` stops the build.
- An alias can be set by several modules only if they all give it the same value. An account whose own flake sets `programs.zsh.shellAliases.gittree` to a different value stops building with ``The option `programs.zsh.shellAliases.gittree' has conflicting definition values`` once its lock reaches the commit that added the alias (`nix flake update etc-nixos`). This happened on 16 December 2026; what an account does about it: [one setting, one place](../../../../user/customize.md#one-setting-one-place).
- When Ski has no `settings.json` yet, it copies kitty's command from `managed.json` into the one it creates. An account that then drops `kitty-terminal.nix` has to empty the terminal field in Ski's settings, or "Open in terminal" fails.
- `my.hyprland.luaBinds` takes the key as Hyprland's Lua writes it (`SUPER + SHIFT + S`, letter in upper case). Its value is not checked by the build: an error in it shows on screen when Hyprland loads its configuration.
- `hyprland-custom.nix` binds every group of `my.shortcuts` except `fans`, so a new group would be bound under Hyprland as well.
