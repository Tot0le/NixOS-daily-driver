# Troubleshooting and rollback

*Read the rollback ladder **before** a risky change: the first line that matches your situation is usually enough. Problems that need the administrator, with the hardware or the repository itself: [dev/troubleshooting](../dev/troubleshooting.md).*

## Rollback ladder

Every time the system or your account is changed, the previous version is kept, so you can go back to it. The system and your own account go back separately.

| What went wrong | Way back |
| --- | --- |
| A system change activated with `nixos-rebuild test` misbehaves | Restart the computer. A change applied with `test` only lasts until the next restart, then the machine returns to the previous version. Files already written into home folders stay |
| A system change activated with `switch` misbehaves | Run `sudo nixos-rebuild switch --rollback`, or, when the computer starts, choose a previous version in the boot menu shown when the computer starts (GRUB or systemd-boot depending on the machine; both list the previous versions) |
| A change to your own account misbehaves | There is no trial mode for your account: every change you apply is permanent. What stays available are the previous versions, which you can go back to. Before a risky change, run `home-manager generations \| head -3` and note the path at the end of the newest line, starting with `/nix/store/`. To go back, run `<that path>/activate` |
| Hyprland starts without shortcuts, bar or keyboard layout | Do not stay in that session. `Ctrl+Alt+F3` opens a text screen (`Ctrl+Alt+F2` goes back to the graphical one); log in there and run the `activate` command of the version you noted, or `pkill Hyprland` to close Hyprland. At the login screen, the gear icon at the bottom right offers GNOME, which is your safety net: check that it is there before changing anything about Hyprland |
| The bar is missing inside a working Hyprland session | `SUPER+Return` opens a terminal; `serpantinumd start` starts the shell by hand. To stop it, always use `serpantinum kill` |
| Applying a change replaced a file you cared about | The old file was kept next to it with `.bak` added to its name (that is what `-b bak` does). A `~/.config/home-manager/home.nix` left by an older setup is never touched: only `flake.nix` is created, and only when it is missing |

**Old versions do not last forever.** Once a week, versions more than 14 days old are deleted, so the version you want back must be younger than that. **Never run `nix-collect-garbage -d`** on a machine you may need to roll back: it deletes every old version at once.

Going back to an earlier state of the repository in `/etc/nixos`, with Git: [dev/troubleshooting](../dev/troubleshooting.md#rolling-back-the-repository).

## Known pitfalls

### The machine freezes

When memory runs out, the whole machine can stop responding: no mouse, no keyboard. On a machine that uses the [`memory-safety`](../dev/reference/modules/memory-safety.nix.md) module (both of the maintainer's machines import it), two things try to prevent it (what has been tried so far: [status](../dev/status.md#not-verified)):

- **zram**, a compressed swap kept in memory, which gives some extra room before memory is full;
- **earlyoom**, which watches memory and, when almost none is left, stops the program using the most of it (often a game or a Minecraft server). It asks the program to quit first, so it may have time to save. The desktop itself is spared as far as possible.

If the machine freezes anyway, use the emergency keys before holding the power button. Hold `Alt` and the `SysRq` key (usually `Print Screen`; on some laptops together with `Fn`), and while holding them, type one letter at a time. These letters are in the same place on AZERTY and QWERTY keyboards.

1. **`F`** first. It stops the program the kernel judges the biggest, usually the one using the most memory, without letting it save. Wait several seconds: if the machine comes back, you lose only that program.
2. If nothing comes back, **`S`, then `U`, then `B`**, slowly, waiting a few seconds after each letter, longer after `S`: `S` writes what is pending to the disk, `U` makes the disks read-only, `B` restarts. Skip `E` and `I`: they also stop `keyd`, the program that remaps the keyboard and that the keys go through on these machines, and while it restarts the next letters may be lost; `S`, `U`, `B` are enough to restart safely.

**Never type `K`**: it immediately closes your whole session, with everything open in it.

Elsewhere you may read the full sequence `R`, `E`, `I`, `S`, `U`, `B`, which also asks every program to quit (`E`) then forces them to stop (`I`) before the restart. It is meant for machines where the keyboard does not go through such a program; here, the reason above applies.

Because these keys go through `keyd`, they may also do nothing at all if `keyd` itself is stuck for lack of memory; only then hold the power button.

### Flakes and Git

- **`warning: 'etc-nixos' does not match any input of this flake`.** The update was run from `/etc/nixos`, whose own flake has no such input: run it from `~/.config/home-manager` instead. Run from there, it means your flake still calls that input `daily-driver`: move it to the [current format](updating.md#move-an-older-flake-to-the-current-format).
- **`warning: 'nixpkgs' does not match any input of this flake`** (or `'home-manager'`, `'serpantinum'`), after `nix flake update nixpkgs` in `~/.config/home-manager`. Your flake follows `/etc/nixos` for that input and has no version of its own to update: `nix flake update etc-nixos` is the command that brings new versions ([updating](updating.md#new-versions-of-nixpkgs-home-manager-and-serpantinum)).
- **`input 'home-manager' follows a non-existent input 'etc-nixos/home-manager'`.** Your flake follows `/etc/nixos`, but its `flake.lock` still records a commit of `/etc/nixos` from before the versions were held there: run `nix flake update etc-nixos` in `~/.config/home-manager`.
- **A change in `/etc/nixos` has no effect on your account.** Your account keeps the commit of `/etc/nixos` it last fetched, and only committed changes can be fetched: [updating](updating.md#apply-a-change-made-in-this-repository).
- **`error: NAR hash mismatch in input 'path:/etc/nixos'`.** Your flake still reads `/etc/nixos` through the older input, `daily-driver`, which records a hash of the whole folder: anything that changed there since your last update, even a commit alone, makes applying any change fail. `nix flake update daily-driver` in `~/.config/home-manager` still works and fixes it until the next change; moving the flake to the [current format](updating.md#move-an-older-flake-to-the-current-format) ends it. Why: [how this works](../dev/concepts.md#two-levels-two-flakes).
- **`repository path '/etc/nixos' is not owned by current user`.** The repository belongs to the administrator, and the system running now does not have the setting that lets other accounts read it, usually because it is older than this configuration. The administrator applies the system ([maintenance](../dev/maintenance.md#build-and-activate-the-system)). Do not add `safe.directory = *` to your own Git configuration instead: it would trust every repository on the machine, whoever owns it.
- **A change of `layout` in `hosts/<host>/users.nix` has no effect on an existing account.** The layout is only used when the account is created: [add an account](add-account.md).
- **`home-manager` or `nix flake` refuse to run: flakes are disabled.** This only happens when the system that starts by default is older than this configuration: restarting after a change applied with `test` goes back to that older system, not to the one that was being tried. Running `nixos-rebuild test` again only patches it until the next restart. The real fix is for the administrator to make this configuration permanent: `sudo nixos-rebuild switch`, or `sudo nixos-rebuild boot` followed by a restart when the change moves NixOS to a new version. Meanwhile, you can turn flakes on for your own account by putting the line `experimental-features = nix-command flakes` in `~/.config/nix/nix.conf`.
- **A package fails the `noBrokenSymlinks` check.** It happened to `tela-circle-icon-theme`. Usually your account uses another version of nixpkgs than the system: it has its own `nixpkgs` line, or has not fetched the commit of `/etc/nixos` the system was built from. Fetch it ([updating](updating.md#for-an-account)), or bring your own line back in line with the system ([maintenance](../dev/maintenance.md#move-to-a-newer-nixpkgs)). A last-resort workaround is in [dev/troubleshooting](../dev/troubleshooting.md#flakes-and-git).
- **zsh changes a pattern before the command runs.** In the zsh shell, a `*` in a command is replaced by matching file names before the command even starts. So `sudo du -sh /boot/EFI/*` fails for lack of permission, and `grep --include=*.qml` fails with `no matches found`. Put the pattern in single quotes (`--include='*.qml'`), or use `sudo sh -c '...'`.

### Home Manager

- **``The option `home.stateVersion' was accessed but has no value defined``.** Your `flake.nix` still names a whole layout (`"${daily-driver}/users/layouts/<name>.nix"`), a format the current `/etc/nixos` no longer reads: [move it to one line per feature](updating.md#move-an-older-flake-to-the-current-format).
- **The first installation fails while stopping `hypridle.service` (`NoSuchUnit`), and the session breaks.** Seen once, on a machine moved from an older setup, with the installation started from that setup's Hyprland session. Log out, choose GNOME at the login screen, open a terminal, run `systemctl --user daemon-reload` (it makes systemd read the list of your session's services again, as the installation left it), then start the installation again with the command in [first login](first-login.md#the-first-terminal). That is how it succeeded there.
- **``The option `…' has conflicting definition values``.** The same option is set in two places with different values, usually in your personal additions and by one of your features: an alias (`programs.zsh.shellAliases.<name>`), a file (`xdg.configFile."<path>".source`), a setting of a configured program. It often appears just after `nix flake update etc-nixos`, when a feature starts setting something your file already set. Keep it in one place only: [one setting, one place](customize.md#one-setting-one-place).
- **A setting changed in `programs.serpantinum.settings` does nothing.** Serpantinum's `settings.json` is only written when it does not exist yet. Change the setting in Serpantinum's own settings window, or delete the file so that your value is written again.
- **An error bar appears for a few seconds while a change is applied.** Probably Hyprland reloading while its files are being replaced. `hyprctl configerrors` must print nothing afterwards.

### Hyprland, Serpantinum and shortcuts

- **Serpantinum seems to crash when started in the background (`Daemon is already running. Exiting...`).** An earlier copy is still running. `pkill quickshell` leaves part of it running; use `serpantinum kill`, then start it again.
- **`hash mismatch in fixed-output derivation` after updating Serpantinum.** The new version could not be built, and the update has already changed `flake.lock`: until you undo that, every `home-manager switch` fails. The way back is in [updating](updating.md#update-serpantinum), step 2.
- **Shortcuts stop working after an update.** The panels that are running were started with the old version, and the `serpantinum` command is now the new one: log out and back in.
- **`serpantinum msg workspace N` does nothing.** This command does not work with this configuration before Serpantinum v2.6.0. The workspace shortcuts are already set up without it; do not use it in your own shortcuts. Why: [dev/troubleshooting](../dev/troubleshooting.md#hyprland-and-serpantinum).
- **A screenshot reports `missing dependencies`.** The `pulseaudio` package must be installed for your account; it provides `pactl`, which the screenshot tool needs and which Serpantinum does not bring by itself.
- **Two bars, or two volume pop-ups, or the volume moves by 10.** Either two copies of the shell are running (`pgrep -af 'quickshell -p'` must show a single line), or two shortcuts act on the same key, for example a catalog entry running `pamixer -i 5` plus Serpantinum's own `serpantinum volume raise`. The volume and media keys must stay in `coveredByUpstream` so that only Serpantinum handles them under Hyprland. `coveredByUpstream` is an administrator setting, found in `users/features/hyprland-custom.nix`.
- **A shortcut you moved or disabled has no effect.** `hl.unbind` needs the key written exactly as the original shortcut wrote it, capital letters included. `hyprctl binds` does not show what keys do here: read the generated `~/.config/hypr/config/keybinds.lua` ([shortcuts](shortcuts.md#check-what-is-bound)).
- **Hyprland does not start in a virtual machine.** Seen on a virtual machine where GNOME worked. Hyprland generally needs 3D acceleration from the virtual graphics card; use GNOME there.

### Applications

- **Every new kitty window opens maximized and hides the others.** kitty remembers the size of its last window in `~/.cache/kitty/main.json`. `remember_window_size no` in `conf/kitty/kitty.conf` stops that; the old file can stay.
