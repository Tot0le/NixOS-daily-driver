# What is installed

*Before: [first login](first-login.md). A short tour of what this configuration puts on the machine and on each account. Each item links to its reference page, written for whoever maintains the repository.*

There are two kinds of pieces:

- **features**, in `/etc/nixos/users/features/`, set up one account. An account has a feature when its own file, `~/.config/home-manager/flake.nix`, lists it. To see yours: `grep features/ ~/.config/home-manager/flake.nix`. To add or remove one: [add software](add-software.md#remove-or-add-a-feature-or-an-application).
- **modules**, in `/etc/nixos/modules/`, set up the whole machine, for every account. Only the administrator changes them.

## Features (one account)

All features are described on [one reference page](../dev/reference/users/features/README.md). A new account with the `all-Feature` layout starts with all of them except `curseforge`, and gets `lunar-client` through `lunar-azerty`, which includes it; one with the `simple` layout starts with `base` only.

- **`base`** — required in every account: the shared application shortcuts, the choice of [file manager](customize.md#choose-your-file-manager), and two fan keys (under GNOME, on a machine with fan control). Every feature that adds shortcuts needs it.
- **`git`** — Git, with the name and e-mail read from `~/.config/git/identity`, and `micro` as the text editor Git opens.
- **`gnome-custom`** — the look of GNOME: theme, cursor, extensions, wallpaper ([theme](../dev/reference/conf/theme.md)). For those who use GNOME.
- **`kitty-terminal`** — the kitty terminal and `fastfetch`, with the shortcut that opens a terminal, right-click entries that open a folder in kitty ("Open in terminal" in Ski; "Open in Kitty" or "Open Kitty Here" in Nautilus, where "Execute in Kitty" runs the file instead), and the `switch_theme` and `set_opacity` commands ([kitty](../dev/reference/conf/kitty.md), [fastfetch](../dev/reference/conf/fastfetch.md), [switch_theme](../dev/reference/scripts/switch_theme.sh.md), [set_opacity](../dev/reference/scripts/set_opacity.sh.md)).
- **`zsh-shell`** — the zsh shell, with oh-my-zsh, the Starship prompt, the `toggle_prompt` command to switch between the two prompts ([page](../dev/reference/scripts/toggle_prompt.sh.md)) and the `gittree` alias. kitty opens zsh; without this feature, the shell is bash.
- **`hyprland-custom`** — the Hyprland desktop with the Serpantinum shell, the Ski file manager, and the tools its shortcuts call ([GNOME or Hyprland](desktop.md)). For those who want Hyprland.
- **`hyprland-drawers`** — drawers to put windows aside under Hyprland ([shortcuts](shortcuts.md#drawers)). It needs `hyprland-custom`.
- **`hyprland-overview`** — every workspace and drawer at a glance under Hyprland, to click or drag windows ([shortcuts](shortcuts.md#overview)). It needs `hyprland-custom`.
- **`kathara`** — Kathará, a network emulator built on Docker, for networking labs.
- **`curseforge`** — the CurseForge Minecraft mod manager. Unfinished: no layout lists it.
- **`lunar-client`** — Lunar Client, a Minecraft launcher ([Lunar Client](lunar-client.md)).
- **`lunar-azerty`** — Lunar Client with a fix that, under Hyprland and GNOME, makes the number keys of a French (AZERTY) keyboard work everywhere in Minecraft 1.8. No rule of Lunar or of Hypixel explicitly allows it: [read this first](lunar-client.md).
- **`pick-color`** — a shortcut that picks a colour on screen and copies its code ([page](../dev/reference/scripts/pick_color.sh.md)).
- **`git-token`** — `copyGitToken`, which keeps a GitHub token and copies it to the clipboard after an access code ([page](../dev/reference/scripts/copy_git_token.sh.md)).
- **`setup-db`, `setup-php`, `setup-java`, `setup-minecraft-server`** — one command each that prepares a work folder for a project (PostgreSQL, PHP, Java, a Minecraft server) in the current directory ([setup-db](../dev/reference/scripts/setup_db.sh.md), [setup-php](../dev/reference/scripts/setup_php.sh.md), [setup-java](../dev/reference/scripts/setup_java.sh.md), [setup-minecraft-server](../dev/reference/scripts/setup_minecraft_server.py.md)). `setup-minecraft-server` also installs the server itself: see [run a Minecraft server](minecraft-server.md).
- **`fan-shortcuts`** — the other fan shortcuts, under GNOME. They only do something on a machine with fan control (below).

## Modules (the whole machine)

On every machine:

- **[`users`](../dev/reference/modules/users.nix.md)** — the list of accounts, with their full name, whether they are administrators, and their layout.
- **[`docker`](../dev/reference/modules/docker.nix.md)** — Docker, for every account. It starts the first time something uses it, such as a `docker` command, not with the computer. So a container set to restart by itself does not come back with the computer: run a `docker` command first, such as `docker ps`. In practice, being in the `docker` group gives full control of the machine, and every account is in it.
- **[`keyd`](../dev/reference/modules/keyd.nix.md)** — remaps the keyboard: Caps Lock held with the arrows gives Home, End, Page Up and Page Down.
- **[`monitoring`](../dev/reference/modules/monitoring.nix.md)** — the CPU temperature and the fan speed, in the GNOME top bar.

On the maintainer's two machines (each machine chooses in its `hosts/<machine>/default.nix`):

- **[`syncthing`](../dev/reference/modules/syncthing.nix.md)** — Syncthing, which keeps folders in sync with other devices, runs under the maintainer's account; configured in its web interface, `http://127.0.0.1:8384`.
- **[`avahi`](../dev/reference/modules/avahi.nix.md)** — lets every program reach devices on the local network by their `.local` name.
- **[`memory-safety`](../dev/reference/modules/memory-safety.nix.md)** — keeps the machine usable when memory runs out: compressed swap, a program that stops the biggest process before a freeze, and the emergency keys ([the machine freezes](troubleshooting.md#the-machine-freezes)).
- **[`cooling`](../dev/reference/modules/cooling.nix.md)** — fan control, on the laptop only.
- **[`server-backup`](../dev/reference/modules/server-backup.nix.md)** — a daily copy of the home server's backups, on the desktop only.
- **[`minecraft-backup`](../dev/reference/modules/minecraft-backup.nix.md)** — a copy of a Minecraft server to another computer at every start of the PC, on the desktop only ([set it up for yours](minecraft-server.md#send-a-copy-to-another-computer-at-every-start)).

Not imported by any machine, for a machine that needs them:

- **[`corsair`](../dev/reference/modules/corsair.nix.md)** — support for Corsair keyboards and mice.
- **[`virtualization`](../dev/reference/modules/virtualization.nix.md)** — VirtualBox, for every account.
