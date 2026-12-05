# `configuration.nix`

*Back to the [reference index](README.md). Written from reading `configuration.nix` and the files it imports or reads: `modules/users.nix`, `modules/docker.nix`, `modules/keyd.nix`, `users/templates/home-flake.nix`.*

## What it is for

Everything that is true of **every** machine built from this repository: desktop environments, sound, networking basics, system-wide applications, the creation of accounts from the machine's own list, and the seeding of each account's Home Manager flake. What differs from one machine to another lives in `hosts/<name>/` ([`default.nix`](hosts/nixos/default.nix.md)).

## Why it exists

[`flake.nix`](flake.nix.md) builds every machine from this file plus its own directory. Keeping shared settings here is what lets a new machine be only a few lines of its own.

## What it reads

- **The machine's account list**, `config.my.users`, an option defined by [`modules/users.nix`](../../../modules/users.nix) and filled by `hosts/<name>/users.nix`. Each account has `fullName`, `isAdmin` and `layout`.
- **`inputs`**, passed by `flake.nix`, only for `inputs.nixpkgs.rev`.
- **`users/templates/home-flake.nix`**, copied into each account's home (see below).

## What it produces

**Module arguments.** `_module.args` gives every other module two values: `usersConfigs` (the account set) and `userList` (the account names). `modules/docker.nix` uses `userList` to put every account in the `docker` group, which is equivalent to root access ([known gaps](../status.md#known-gaps)).

**Imports.** `modules/users.nix`, `modules/monitoring.nix`, `modules/docker.nix`, `modules/keyd.nix`. The comment above them says the optional modules (cooling, corsair, virtualization) are imported from a host's `default.nix` by a machine that needs them, and that no host imports them at the moment, which is what `hosts/nixos/default.nix` does today.

**System settings**, grouped by purpose:

- Desktops: GNOME with GDM, and Hyprland enabled system-wide (`programs.hyprland.enable`), so both sessions appear at the login screen whatever an account's layout contains.
- Sound: PipeWire with its ALSA and PulseAudio compatibility, `rtkit` for real-time scheduling, the PulseAudio daemon off.
- Network and printing: NetworkManager, CUPS, TCP port 25565 open (the default Minecraft server port).
- Applications for everyone: Firefox, Steam (with the firewall openings for Remote Play, dedicated servers and local game transfers), Flatpak, LibreOffice, Lunar Client, `git`, `micro`, `btop`, `python3`, `nbfc-linux`, `wl-clipboard`, `libnotify`, `gnome-text-editor`. `allowUnfree` is on.
- Editor: `micro` as `EDITOR` and `VISUAL`, and `/etc/micro/settings.json` set to use the system clipboard.
- Keyring: the GNOME keyring is unlocked at a text-console login (`security.pam.services.login.enableGnomeKeyring`).
- Nix itself: `nix-command` and `flakes` enabled; a weekly garbage collection that deletes versions older than 14 days; `auto-optimise-store` on.

**System users.** One normal user per account, with the description taken from `fullName`, in the `networkmanager` group, plus `wheel` only when `isAdmin` is true.

**The first-terminal hook (`environment.interactiveShellInit`).** In an interactive shell, if `~/.config/home-manager/flake.nix` exists, `home-manager` is not yet on the `PATH` and `HM_IS_INSTALLING` is not set, it runs `nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak`, then asks the user to reopen the terminal. This is how an account gets its personal environment the first time it opens a terminal ([first login](../../user/first-login.md)). `-b bak` renames a file in the way to `<name>.bak` instead of failing.

**The activation script `setupUserHomes`.** It runs after the `users` activation step, so the accounts and homes exist. For each account whose `~/.config/home-manager/flake.nix` is missing, it creates the directory, writes the template with `@USERNAME@`, `@LAYOUT@` and `@NIXPKGS_REV@` replaced (by the account name, its layout and the revision of the system's nixpkgs), and gives `~/.config` to the account. An existing file is never touched, so the file belongs to the user after the first time and changing `layout` in `users.nix` later has no effect on it ([add an account](../../user/add-account.md#changing-an-account-later)).

## Who depends on it

Every machine, through `flake.nix`. [`install.sh`](install.sh.md) and [`add_user.sh`](add_user.sh.md) both end by building the system, and rely on this file to create the accounts they declare. The modules that take `userList` (`docker.nix`, and `cooling.nix` and `virtualization.nix` when imported) depend on the argument defined here.

## How to change it safely

- Put something here only if every machine should have it; otherwise put it in `hosts/<name>/default.nix`.
- Build before anything else: `nixos-rebuild build --flake ".#nixos"` from `/etc/nixos`, then `rm -f result` (the `.gitignore` of the repository lists `result` for this reason, and `.claude/settings.local.json`, which is not tracked).
- Any change to `/etc/nixos`, committed or not, breaks each user's flake with `NAR hash mismatch` until they run `nix flake update daily-driver` ([updating](../../user/updating.md#apply-a-change-made-in-this-repository)).
- A change that affects the running desktop session is safer applied with `nixos-rebuild boot` and a reboot than with `switch` ([troubleshooting](../troubleshooting.md#system)).

## Known traps

- **Three modules are imported by nobody.** `modules/cooling.nix`, `modules/corsair.nix` and `modules/virtualization.nix` exist for machines that need them, but `hosts/nixos/default.nix` imports only its hardware file and `users.nix`, and nothing else in the repository imports them. Noted in [status](../status.md#known-gaps).
- **`release-26.05` appears twice**, here (the first-terminal hook) and in `users/templates/home-flake.nix` (the `home-manager` input). Moving to a newer release needs both.
- **The hook only runs once `flake.nix` exists in the home folder**, which the activation script creates. An account created with `useradd` but not declared in `users.nix` gets no flake.
- **Accounts are the whole list.** `users.users` is built from `config.my.users` alone, and an account that exists on the machine without being declared gets neither a flake nor the groups set here. `install.sh` warns that NixOS "normally removes" such an account; whether that happens was not checked, and one account no longer declared was still offered by a login screen ([status](../status.md#not-verified)).
- **Steam, Lunar Client, LibreOffice, Flatpak and port 25565 are system-wide.** There is no way yet to leave them out for one account ([known gaps](../status.md#known-gaps)).
- **Leftovers.** The comment lines at the top (three `TODO`s, partly in French) and the block of commented-out options from the NixOS template are not read by anything.
