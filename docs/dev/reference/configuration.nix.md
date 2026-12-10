# `configuration.nix`

*Back to the [reference index](README.md). Written from reading `configuration.nix` and the files it imports or reads: `modules/users.nix`, `modules/docker.nix`, `modules/keyd.nix`, `users/templates/home-flake.nix`, `users/render.nix`, `users/layouts/*.nix`.*

## What it is for

Everything that is true of **every** machine built from this repository: desktop environments, sound, networking basics, system-wide applications, the creation of accounts from the machine's own list, and the seeding of each account's Home Manager flake. What differs from one machine to another lives in `hosts/<name>/` ([`default.nix`](hosts/nixos/default.nix.md)).

## Why it exists

[`flake.nix`](flake.nix.md) builds every machine from this file plus its own directory. Keeping shared settings here is what lets a new machine be only a few lines of its own.

## What it reads

- **The machine's account list**, `config.my.users`, an option defined by [`modules/users.nix`](../../../modules/users.nix) and filled by `hosts/<name>/users.nix`. Each account has `fullName`, `isAdmin` and `layout`.
- **`inputs`**, passed by `flake.nix`, only for `inputs.nixpkgs.rev`.
- **`users/templates/home-flake.nix`** and **`users/layouts/<layout>.nix`**, turned into each account's flake by [`users/render.nix`](users/render.nix.md) (see below).

## What it produces

**Module arguments.** `_module.args` gives every other module two values: `usersConfigs` (the account set) and `userList` (the account names). `modules/docker.nix` uses `userList` to put every account in the `docker` group, which is equivalent to root access ([known gaps](../status.md#known-gaps)).

**Imports.** `modules/users.nix`, `modules/monitoring.nix`, `modules/docker.nix`, `modules/keyd.nix`. The comment above them says the optional modules (cooling, corsair, virtualization) are imported from a host's `default.nix` by a machine that needs them, and that no host imports them at the moment.

**System settings**, grouped by purpose:

- Desktops: GNOME with GDM, and Hyprland enabled system-wide (`programs.hyprland.enable`).
- Sound: PipeWire with its ALSA and PulseAudio compatibility, `security.rtkit.enable`, the PulseAudio daemon off.
- Network and printing: NetworkManager, CUPS, TCP port 25565 open (the default Minecraft server port).
- Applications for everyone: Firefox, Steam (with the firewall openings for Remote Play, dedicated servers and local game transfers), Flatpak, LibreOffice, Lunar Client, `git`, `micro`, `btop`, `python3`, `nbfc-linux`, `wl-clipboard`, `libnotify`, `gnome-text-editor`. `allowUnfree` is on.
- Editor: the file sets neither `EDITOR` nor `VISUAL`. `EDITOR` is `nano`, NixOS's own default (`lib.mkDefault` in nixpkgs' `nixos/modules/programs/environment.nix`, with nano installed by `programs.nano.enable`, on by default), and `VISUAL` is unset, so a `VISUAL` found in a shell was set by the account itself, for instance by the `git.nix` feature, which sets both to `micro`. `micro` stays installed for everyone, with `/etc/micro/settings.json` set to use the system clipboard.
- Keyring: the GNOME keyring is unlocked at a text-console login (`security.pam.services.login.enableGnomeKeyring`).
- Nix itself: `nix-command` and `flakes` enabled; a weekly garbage collection that deletes versions older than 14 days; `auto-optimise-store` on.

**Layout checks.** For each account of the machine, `assertions` stop the build, with a message naming the account, when its layout file does not exist, is not an attribute set with `features` and `packages` (a layout still written as a module), does not list `base`, names a feature with no file in `users/features/`, or names a package that is not an attribute of the system's nixpkgs (`lib.hasAttrByPath` on the name split at dots). A layout no account uses is not checked. A layout is otherwise only read when an account is created, so a mistake would surface at someone's first login.

**System users.** One normal user per account, with the description taken from `fullName`, in the `networkmanager` group, plus `wheel` only when `isAdmin` is true.

**The first-terminal hook (`environment.interactiveShellInit`).** In an interactive bash whose standard input is a terminal, if `~/.config/home-manager/flake.nix` exists and belongs to the user running the shell (`-O`, so that a root shell that kept a user's `HOME` does not install into it), either `home-manager` is not yet on the `PATH` or `~/.config/home-manager/flake.lock` does not exist (the flake was never built: on a machine moved from the older `home.nix` setup, the old installation already provides a `home-manager` command), and `HM_IS_INSTALLING` is not set, it exports `HM_IS_INSTALLING=1` (so that a shell started from this one does not ask again), prints the path of the flake and the three choices, and waits with `read`. An empty line (Enter alone) installs; `e` or `E` opens the flake in an editor and installs once it exits with status 0 (otherwise it says so and installs nothing). The editor is picked, before the question so that the question can name it and its keys, from what exists rather than from the session type: `$VISUAL` if set (left unquoted, so it may carry options such as `code --wait`); otherwise `gnome-text-editor --standalone` if the command exists and `WAYLAND_DISPLAY` or `DISPLAY` is set, with its standard error sent to `/dev/null` because it prints GTK warnings even when nothing is wrong; otherwise `$EDITOR`, or `nano` if that is empty. `--standalone` starts a new process that only exits when its window closes: without it, a window of the editor already open would take the file and the command would return at once, starting the installation before the user is done. The keys are spelled out for GNOME Text Editor, `nano` and `micro`; any other editor gets "save, then close it"; any other text installs nothing, so that a command typed ahead of the question is not taken as a yes; end of input (Ctrl+D) prints that nothing was installed; Ctrl+C at the question is not trapped, so it ends the start-up files there. Installing runs `nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak` in the background with standard input from `/dev/null`, after `set -m`, and waits for it with `INT` trapped: Ctrl+C then reaches the shell, which records it and sends `INT` to the job's process group. While the job is still there after `wait` returns, it sends `INT` again if Ctrl+C was pressed, `CONT` in case the job was suspended for touching the terminal, and `KILL` after ten rounds. Afterwards it prints one of three messages: ready (status 0, with a request to reopen the terminal, checked first), stopped (Ctrl+C was pressed; with the manual command, since a late stop can leave `home-manager` installed so that no terminal asks again), or failed (any other status, pointing at the flake). The variables it uses are unset afterwards. Without a terminal the hook prints and sets nothing. This is how an account gets its personal environment the first time it opens a terminal ([first login](../../user/first-login.md)). The hook only runs in bash: `programs.zsh.enable` is off at system level.

**The activation script `setupUserHomes`.** It runs after the `users` activation step, so the accounts and homes exist. For each account whose `~/.config/home-manager/flake.nix` is missing, it creates the directory, copies that account's flake into it with mode 644 (the copy in the store is read-only), and gives `~/.config` to the account. The flake is rendered at build time, in the `let` block, by `users/render.nix` from the template, the account name, the revision of the system's nixpkgs and the account's layout; it appears in the system closure as `home-flake-<name>.nix`. An existing file is never touched, so the file belongs to the user after the first time and changing `layout` in `users.nix` later has no effect on it ([add an account](../../user/add-account.md#changing-an-account-later)).

## Who depends on it

Every machine, through `flake.nix`. [`install.sh`](install.sh.md) and [`add_user.sh`](add_user.sh.md) both end by building the system, and rely on this file to create the accounts they declare. The modules that take `userList` (`docker.nix`, and `cooling.nix` and `virtualization.nix` when imported) depend on the argument defined here.

## How to change it safely

- Put something here only if every machine should have it; otherwise put it in `hosts/<name>/default.nix`.
- Build before anything else: `nixos-rebuild build --flake ".#nixos"` from `/etc/nixos`, then `rm -f result` (the `.gitignore` of the repository lists `result` for this reason, and `.claude/settings.local.json`, which is not tracked).
- Any change to `/etc/nixos`, committed or not, breaks each user's flake with `NAR hash mismatch` until they run `nix flake update daily-driver` ([updating](../../user/updating.md#apply-a-change-made-in-this-repository)).
- A change that affects the running desktop session is safer applied with `nixos-rebuild boot` and a reboot than with `switch` ([troubleshooting](../troubleshooting.md#system)).

## Known traps

- **Two modules are imported by nobody.** `modules/corsair.nix` and `modules/virtualization.nix` exist for machines that need them, and nothing in the repository imports them. `modules/cooling.nix`, the third optional module, is imported by `hosts/nixos-victus/default.nix` only. Noted in [status](../status.md#known-gaps).
- **The first-terminal hook takes `flake.lock` as the sign that the flake was built.** Nix writes that file when it locks the inputs, before building, so on an account that already has a `home-manager` command a failed installation is not asked again: the failure message then gives the command to run by hand. Before the question, when `~/.config/home-manager/home.nix` exists and `XDG_CURRENT_DESKTOP` contains `Hyprland`, the hook advises installing from GNOME instead, without refusing. Deleting `flake.lock` makes the question come back in every terminal until the next build; and on a machine moved from the older `home.nix` setup, a `nix flake lock` or `home-manager build` run before the first installation creates the lock, so the question no longer comes and the installation has to be started by hand ([first login](../../user/first-login.md#the-first-terminal)).
- **The release 26.05 is written in four places**: `release-26.05` here (the first-terminal hook) and in `users/templates/home-flake.nix` (the `home-manager` input), and `channel=26.05` in the package-search comment of `users/render.nix` and in [add software](../../user/add-software.md#a-package-from-nixpkgs). Moving to a newer release needs all four.
- **Ctrl+C at the first-terminal question skips the rest of the start-up files** of that terminal: in `/etc/bashrc`, what comes after the hook is the reading of `/etc/bashrc.local`. The comment above the hook gives the reason: with `INT` trapped, bash 5.3 did not end `read`, and the next line typed became the answer, which installed anyway. Tested in a pseudo-terminal with a stand-in `nix`, not in a real graphical terminal ([status](../status.md#not-verified)).
- **Why the installation runs in the background.** Interrupted, `home-manager` prints `error: interrupted by the user` and exits with status 1, like a failure; in the foreground, Ctrl+C only reaches its process group, and bash does not run its own `INT` trap when the child exits normally. In the background, the shell stays in the foreground and sees Ctrl+C. During the start-up files bash 5.3 shows `m` in `$-` but still starts background jobs in its own process group, where they ignore `INT`; the explicit `set -m` gives the job its own group. A job that read the terminal would be stopped, hence `< /dev/null`; an installation that needs to ask a question gets end of input instead.
- **The hook only runs once `flake.nix` exists in the home folder**, which the activation script creates. An account created with `useradd` but not declared in `users.nix` gets no flake.
- **Accounts are the whole list.** `users.users` is built from `config.my.users` alone, and an account that exists on the machine without being declared gets neither a flake nor the groups set here. `install.sh` warns that NixOS "normally removes" such an account; see [status](../status.md#not-verified).
- **Steam, Lunar Client, LibreOffice, Flatpak and port 25565 are system-wide.** There is no way yet to leave them out for one account ([known gaps](../status.md#known-gaps)).
- **Leftovers.** The comment lines at the top (three `TODO`s, partly in French) and the block of commented-out options from the NixOS template are not read by anything.
