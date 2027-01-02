# Concepts

*Read this first. Next: [install](../user/install.md) to set up a machine, [updating](../user/updating.md) to use your account, [maintenance](maintenance.md) to administer the machine.*

This page explains how the pieces fit together and why. It contains no procedures and no status: those live in the other pages.

## Why flakes

A flake is a directory with a `flake.nix` that declares where its dependencies come from (`inputs`) and what it produces (`outputs`), plus a `flake.lock` that pins the exact revision of every input. It plays the same role as a `package.json` with its lock file: the system builds the same way tomorrow as today, and an update is a deliberate act (`nix flake update <input>`), never a surprise.

One rule explains several oddities in these pages: **a flake that lives in a Git repository only sees files tracked by Git.** Anything in `.gitignore` is invisible to it. The `etc-nixos` input described below is stricter still: it reads a commit, so it sees neither uncommitted changes nor files only added to the index.

## The path of a change

```text
/etc/nixos                          this repository
  flake.nix, configuration.nix      the system
  users/                            layouts, features, templates
     |
     |-- nixos-rebuild ---------------------> the system          (sudo)
     |
     `-- pinned at a commit, as input "etc-nixos", in each user's flake.lock
            |
   ~/.config/home-manager/flake.nix           one per user, created once
     inputs: etc-nixos; nixpkgs, home-manager and serpantinum
             follow the versions etc-nixos records
            |
            `-- home-manager switch --------> that user's home    (no sudo)
                  |-- packages, dotfiles, zsh, kitty, ...
                  `-- if the flake lists hyprland-custom.nix:
                        Serpantinum and ~/.config/hypr/
```

| What changed | Who is affected | How it is applied |
| --- | --- | --- |
| A feature or a catalog file in `/etc/nixos` | Each user whose flake lists that feature, separately | The user, in their own flake: [updating](../user/updating.md#apply-a-change-made-in-this-repository) |
| A layout | Only accounts created afterwards | Nothing to apply: an existing account adds the line itself ([add software](../user/add-software.md)) |
| `configuration.nix` or `flake.nix` | The whole system | An administrator: [maintenance](maintenance.md#build-and-activate-the-system) |
| The versions of nixpkgs, Home Manager or Serpantinum, in `flake.nix` and `flake.lock` | The system at once; each account that follows them, once it fetches the commit | An administrator, then each account: [updating](../user/updating.md#new-versions-of-nixpkgs-home-manager-and-serpantinum) |
| `my.serpantinum.shortcuts` in a user's flake | That user's Hyprland | The user, as any change to their flake, then `hyprctl reload`: [shortcuts](../user/shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself) |
| `~/.config/hypr/local.lua` | That user's Hyprland | `hyprctl reload`: [shortcuts](../user/shortcuts.md#personal-shortcuts-locallua) |

A setting people are expected to change has a default in this repository and an override in each account's flake, so that nobody edits a file someone else maintains: [settings levels](settings-levels.md).

## Two levels, two flakes

| Level | File | Describes | Built with |
| --- | --- | --- | --- |
| System | `/etc/nixos/flake.nix` | Kernel, services, GNOME, the Hyprland session entry, system users. One `nixosConfigurations.<host>` | `nixos-rebuild` (needs `sudo`) |
| User | `~/.config/home-manager/flake.nix` | One account's packages, dotfiles and shell, through Home Manager | `home-manager` (no `sudo`) |

**System flake.** Its inputs are `nixpkgs` (`nixos-26.11`), which the system is built from, and `home-manager` (`release-26.11`, following that `nixpkgs`) and `serpantinum` (a fixed revision), which the system does not use: they are there so that every version the accounts use is written in this one file and recorded in its `flake.lock`. It produces one configuration per machine, named after the machine's directory under `hosts/` (see [machines](#machines)). Flakes are enabled system-wide with `nix.settings.experimental-features`; that setting only exists in a system generation that has been activated.

**User flake.** Home Manager is *not* a NixOS module here, on purpose: with that design a user could edit their configuration but could not apply it without `sudo`. Instead each user owns a small flake:

- It is created **once**, at system activation, by `system.activationScripts.setupUserHomes` in `configuration.nix`, from `users/templates/home-flake.nix`, whose placeholders `users/render.nix` fills with the account name and the lines of the account's layout (see [layouts and features](#layouts-and-features)). After that the file belongs to the user and is never overwritten. Anything personal goes below the line `Personal additions go below this line`.
- Its inputs are **`etc-nixos`**, and `nixpkgs`, `home-manager` and `serpantinum`, each declared as `follows = "etc-nixos/<name>"`: the account uses the version that the system flake recorded, in the commit the account reads. Its own additions (another nixpkgs, an application's flake) are inputs of its own, locked in its own `flake.lock`.
- `etc-nixos` is this repository, read from `/etc/nixos` as a Git repository and as a flake: `git+file:///etc/nixos?ref=HEAD`. Reading it as a flake is what lets the three `follows` reach its `flake.lock`; the account only evaluates the `inputs` of the system flake this way, never its machines. `ref=HEAD` means the branch checked out in `/etc/nixos`, at its last commit, so changes not committed are not seen, nor files only added to the index, such as a `hosts/<machine>/` kept local on a machine other than the maintainer's (no feature reads `hosts/`, so the accounts lose nothing by it). Without `?ref=`, Nix reads the working tree, uncommitted changes included, and records no commit when the tree has changes. The repository belongs to the administrator's account, and `git`, like Nix, refuses by default to work in a repository owned by someone else, because the repository's own `.git/config` can make whoever runs `git` in it run commands. The system therefore trusts exactly `/etc/nixos` (`safe.directory`, in [`configuration.nix`](reference/configuration.nix.md)), which lets the other accounts read it: its owner already has `sudo` and already writes the code every account builds.
- The user's `flake.lock` records a commit, so **a change reaches a user only once it is committed on the branch checked out in `/etc/nixos`, and the user runs `nix flake update etc-nixos`**. Until then the account keeps building the commit it recorded, whatever is committed or changed in `/etc/nixos` meanwhile. That command moves the `etc-nixos` pin and, with it, the versions of the three inputs that follow it, as the new commit records them; `nix flake lock` alone keeps the commit already recorded, and an input the account defines itself stays where it was. Accounts created before January 2027 name their own versions (`nixpkgs` at a revision, `home-manager` at a release, `serpantinum` at a revision, `etc-nixos` with `flake = false`); [updating](../user/updating.md#move-an-older-flake-to-the-current-format) moves them to the current form. Accounts seeded by a system activated before this configuration have the older form of this input, `daily-driver` at `path:/etc/nixos`, which records a hash of the whole folder, `.git` included, so that any change there made their builds fail with `NAR hash mismatch` until they updated: [updating](../user/updating.md#move-an-older-flake-to-the-current-format) moves them to the current one.
- The first activation is started by a hook in `environment.interactiveShellInit` when a user opens a terminal and finds a flake but no `home-manager` command, or a flake that was never built (no `flake.lock` next to it, as on a machine moved from the older `home.nix` setup, where a `home-manager` command already exists). It first shows the path of the flake and asks: Enter alone installs, `e` opens the flake in an editor and installs once it is closed, anything else installs nothing, and the question comes back in each new terminal opened from the desktop until the environment is installed (see [first login](../user/first-login.md)).

## Machines

Each machine has one directory under `hosts/`, and `flake.nix` finds them by itself: it lists the subdirectories of `hosts/` and builds one `nixosConfigurations.<name>` for each, from `configuration.nix` (what every machine shares) plus `hosts/<name>/` (what is specific to that machine). Adding a machine therefore means adding a directory; `flake.nix` is not edited.

The directory name is the host name. `flake.nix` sets `networking.hostName` from it, so `nixos-rebuild --flake /etc/nixos` with no `#<name>` selects the configuration of the machine it runs on. `install.sh` accepts lowercase letters, digits and `-`, starting with a letter, and refuses a name whose directory already exists.

The desktop is called `nixos-desktop`, not `nixos`, on purpose (renamed on 29 December 2026). `nixos` is the host name NixOS gives by default, so with a `hosts/nixos/` in the repository, someone installing by hand, without `install.sh`, could have built and activated the maintainer's settings, disks included, without having chosen them. For the same reason, do not version a machine under that name.

After a machine is renamed, the first build needs the new name in full (`--flake /etc/nixos#<new name>`), since the running system still has the old one. If the machine uses `modules/minecraft-backup.nix`, its older copies also have to be renamed, or they are never deleted ([known traps](reference/modules/minecraft-backup.nix.md#known-traps)).

A directory under `hosts/` holds three files:

- `default.nix` imports the two others and sets what the NixOS installer decided for this machine: the boot loader, the time zone, locale and keyboard, and `system.stateVersion`, the release the machine was first installed with, which never changes afterwards. Machine-specific workarounds and modules go here too: `hosts/nixos-desktop/default.nix` mounts the EFI partition at `/boot/efi` and installs the `xhci-fix` suspend hook for its chipset, and imports `modules/server-backup.nix` for the daily copy of the home server's backups and `modules/minecraft-backup.nix` for the copy of a Minecraft server to it at every boot, `hosts/nixos-victus/default.nix` imports `modules/cooling.nix` for its fans, both hosts import `modules/syncthing.nix` (each setting the account it runs as), `modules/avahi.nix` for `.local` names and `modules/memory-safety.nix` (zram swap, `earlyoom`, Magic SysRq); `configuration.nix` notes that `modules/cooling.nix`, `modules/corsair.nix` and `modules/virtualization.nix` are meant to be imported from a host rather than from `configuration.nix`.
- `hardware-configuration.nix` is generated by `nixos-generate-config`: the disks, file systems and kernel modules of this hardware.
- `users.nix` declares the machine's accounts in the `my.users` option, each with a full name, `isAdmin` and a layout (see [layouts and features](#layouts-and-features)).

These settings live here rather than in `configuration.nix` because they differ from one machine to the next: another machine has other disks, possibly another boot loader, another first-install release, the language its owner chose in the installer, and other people. `install.sh` writes all three files from the running system: it copies the boot loader lines and `system.stateVersion` from the installer's configuration in `/etc/nixos.orig`, reads the time zone, locale and keyboard with `timedatectl` and `localectl`, and declares the first account as administrator. `add_user.sh` later adds lines to `users.nix`.

Because `flake.nix` takes every subdirectory as a machine, a half-written directory would be built as one. `install.sh` therefore writes into a temporary directory, checks that each generated file parses as Nix, and only then renames it to `hosts/<name>`.

Only the maintainer's machines are versioned: `hosts/nixos-desktop`, the desktop, and `hosts/nixos-victus`, the laptop. On any other machine, `install.sh` stages the new `hosts/<name>/` with `git add`, because a flake only sees files Git tracks, but does not commit it: that directory describes someone else's hardware and accounts, and it stays local, staged but never committed or pushed. This is why a build on such a machine warns that the Git tree is dirty.

## Layouts and features

Everything a user can have lives in this repository, under `users/`:

- `users/features/*.nix`: Home Manager modules, one concern each: `base` (required by every account), `git`, `gnome-custom`, `kitty-terminal`, `zsh-shell`, `hyprland-custom`, `hyprland-drawers`, `hyprland-overview`, `kathara`, `curseforge`, `lunar-client`, `lunar-azerty` (which includes `lunar-client`), one small feature per script (`pick-color`, `git-token`, `setup-db`, `setup-php`, `setup-java`, `setup-minecraft-server`) and `fan-shortcuts`. Each feature brings the shortcuts that call its own commands.
- `users/layouts/*.nix`: starting lists, not modules: a list of features and a list of nixpkgs package names, with optional comments for the features. `all-Feature.nix` names every feature but `curseforge` and `lunar-client`, which `lunar-azerty` includes, and eleven packages, `simple.nix` only `base`.
- `users/templates/`: files copied once, not modules: the skeleton of the user flake (`home-flake.nix`) and the starting point of a user's Hyprland overrides (`hypr-local.lua`).
- Each account is declared in `hosts/<host>/users.nix` (the `my.users` option) and mapped to a layout there; `configuration.nix` reads it, as `usersConfigs`, and checks at every build that each layout used by an account of the machine names features and packages that exist.

A new account's flake gets **one line per feature** and **one name per package** from its layout, written once by `users/render.nix`. From then on the account's own flake is what counts: a feature exists for a user only if their flake lists it, and deleting a line drops that feature or package. In particular **only accounts whose flake lists `hyprland-custom.nix` get the Hyprland configuration and Serpantinum**. Home Manager's own Hyprland module is not used. The Hyprland *session* is registered at system level (`programs.hyprland.enable`, which also provides polkit and portals), so it appears in the GDM login screen for every account.

This is why each feature is its own line rather than part of a bundle: Nix modules only add up, and a module imported by another cannot be removed. The cost is that a feature added to a layout later does not reach existing accounts; each adds the line itself. `base` is required: other features need the option `my.shortcuts` it declares.

## The desktop shell

Two different things are called a shell:

- The command-line shell (zsh) interprets what is typed in a terminal. It is configured by `users/features/zsh-shell.nix` and is unrelated to what follows.
- A desktop shell is the graphical layer around the windows: bar, launcher, notifications, volume popup, lock screen, system panel, wallpaper picker. GNOME Shell plays this role under GNOME. Hyprland only places and draws windows, so under Hyprland Serpantinum plays it.

Serpantinum is consumed as a flake input. Nothing of it is copied into this repository, so changing the revision an account locks updates the shell and the compositor configuration together. A new account's flake names that revision in Serpantinum's address ([updating](../user/updating.md#update-serpantinum)).

`users/features/hyprland-custom.nix` wires it in:

1. **Loads and enables the shell for the user.** It imports Serpantinum's Home Manager module from the `serpantinum` input, which the account's flake hands over with `extraSpecialArgs`, so that the feature's line is the only one to delete to drop the shell. It sets `programs.serpantinum.enable = true` with `systemd.enable = false`. The default systemd unit is tied to `graphical-session.target` and would also start in a GNOME session; the Hyprland autostart (`serpantinumd start`) launches it instead.
2. **Links the upstream compositor configuration.** `compositors/hyprland/config` is taken from the source tree the Serpantinum package was built from (`config.programs.serpantinum.package.src`, because the package itself does not install `compositors/`) and linked as `~/.config/hypr/config`. Its `keybinds.lua` is rewritten at build time according to `my.serpantinum.shortcuts`: the defaults of `conf/hyprland-shortcuts.nix`, which ship Serpantinum's shortcuts unchanged, overridden key by key by the account's flake (see [shortcuts](../user/shortcuts.md) and [settings levels](settings-levels.md)).
3. **Generates `~/.config/hypr/hyprland.lua`:** the upstream entry point followed by this repository's overrides, so that they win:
   - `kb_layout = "fr"`: upstream defaults to a US layout. This stays until upstream offers a setting for it.
   - `cursor.no_warps = true`: Hyprland no longer moves the mouse pointer to the middle of a window or screen it gives the focus to. An account changes it back in its `local.lua` ([shortcuts](../user/shortcuts.md#personal-shortcuts-locallua)).
   - One `hl.unbind` followed by `hl.bind` for each entry of `my.shortcuts`, the catalog entries that the account's features add (see [`conf/shortcuts.list.nix`](reference/conf/shortcuts.list.nix.md)). Each binding, written in GNOME's syntax, is converted to Lua key syntax (`<Super><Shift>f` becomes `SUPER + SHIFT + F`); a single letter is upper-cased because `hl.unbind` is case-sensitive and upstream writes `SUPER + F`. The entries listed in `coveredByUpstream` (volume and media keys) are not pushed: upstream sends them through the shell so that its on-screen display stays in sync, and with both bindings the volume rose by 10 per key press. The `fans` group is not pushed either.
   - Workspaces bound by **physical key code** (`code:10` to `code:19`) instead of digit names, because on an AZERTY keyboard the digit row needs Shift. They are bound straight to Hyprland (`hl.dsp.focus`, `hl.dsp.window.move`) and not through `serpantinum msg workspace N` (see [troubleshooting](../user/troubleshooting.md#hyprland-serpantinum-and-shortcuts)). The upstream digit bindings are unbound first.
   - The entries of `my.hyprland.luaBinds`, where a feature binds a key to a Lua expression instead of a command. `hyprland-drawers.nix` uses it for its [drawers](reference/conf/hypr.md), `hyprland-overview.nix` for the key of its [overview](reference/conf/overview.md).
   - `require("local")`, which loads the user's own overrides.
4. **Seeds `~/.config/hypr/local.lua`** from `users/templates/hypr-local.lua` when it does not exist. The file belongs to the user afterwards.
5. **Installs the tools the shell and the shortcuts call:** `playerctl` (upstream keybindings), `easyeffects` and `cliphist` (upstream autostart) only for an account whose Serpantinum is older than v2.3.2 and v2.6.4 respectively, the versions that replaced them with programs of its own, `pamixer` (the volume entries of the shared catalog, used by GNOME), `pulseaudio` (only for `pactl`, which `screenshot.sh` requires and the upstream Nix package does not put on its `PATH`; the server stays disabled), the command-line tools `jq`, `tree`, `ripgrep` and `fd`, and the Nerd Fonts used by the shell's icons.

Hyprland reads either `hyprland.lua` or `hyprland.conf`, not both, and a `hyprland.lua` wins when it exists: do not put one in `~/.config/hypr/` by hand. This setup uses Lua only.

The Serpantinum NixOS module is not used. It only enables NetworkManager, Bluetooth, `i2c`, `power-profiles-daemon`, PipeWire and one font, all as defaults; the system configuration already provides the services this machine needs. Add `hardware.i2c.enable = true;` only to control the brightness of an external monitor.

## Version pinning

The system and each user have their own `flake.lock`. Nothing changes until one of them is updated on purpose, which is also why a newer Serpantinum release never reaches a desktop by surprise. The versions are chosen in the **system** flake, `/etc/nixos/flake.nix` and its `flake.lock`; an account takes them when it fetches a new commit of `/etc/nixos`, and until then builds the versions of the commit it recorded.

An account that follows `/etc/nixos` cannot drift from it by more than the commits it has not fetched yet. One that defines an input itself keeps that version until it updates it; if that is nixpkgs, it may fail to build something the system builds. How the administrator moves the versions: [maintenance](maintenance.md#move-to-a-newer-nixpkgs).

Home Manager's `home.stateVersion` is kept at `25.11` on purpose: it records the release the user's data was created with, so that defaults changed by a later release do not apply silently to data that already exists.

## State that lives outside Nix

Some settings are deliberately not managed by Nix, because an application rewrites them or because they are personal:

- `~/.config/serpantinum/settings.json`: written by the Home Manager module **only if it does not exist yet**. Changing `programs.serpantinum.settings` later has no effect while the file exists; use the application's settings window, or delete the file to apply the Nix values again. `hyprland-custom.nix` sets two starting values: no automatic suspend, and no daily request to the server where Serpantinum's author counts the users (`general.dailyPing`, sent by default since v2.6.0).
- `~/.config/hypr/local.lua`: a user's own Hyprland overrides, never overwritten.
- `~/.config/shortcuts-override.json`: GNOME shortcut changes made in the GNOME settings (see [shortcuts](../user/shortcuts.md#the-gnome-side)).
- `~/.config/git/identity`: the Git name and e-mail, for accounts whose flake lists `users/features/git.nix`. The repository contains no identity; `user.useConfigOnly = true` makes Git refuse to commit without one instead of guessing.
- `hardware-configuration.nix`: machine-specific, generated once by `nixos-generate-config`, then committed like any other file under `hosts/<host>/`. It is not listed in `.gitignore`, which only excludes `.claude/settings.local.json` and the `result` link left by a build.

What is verified and what is not: [status](status.md).
