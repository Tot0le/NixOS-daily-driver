# Troubleshooting and rollback

*Read the rollback ladder **before** a risky change. The first rung that applies is usually enough. Background: [concepts](../dev/concepts.md). Procedures: [updating](updating.md), [maintenance](../dev/maintenance.md). Hardware and partition-level failures: [dev/troubleshooting](../dev/troubleshooting.md).*

## Rollback ladder

The system and the user environment roll back independently.

| What went wrong | Way back |
| --- | --- |
| A system change activated with `nixos-rebuild test` misbehaves | Reboot. `test` is not permanent: the machine returns to the previous generation. Files that Home Manager already wrote in a home directory stay |
| A system change activated with `switch` misbehaves | `sudo nixos-rebuild switch --rollback`, or pick the previous generation in the GRUB menu |
| A Home Manager change misbehaves | Home Manager has no `test` mode: every `switch` is permanent, but earlier generations stay available. Before a risky change run `home-manager generations \| head -3` and note the line of the current generation, which ends in a store path. Going back is running `<that path>/activate` |
| Hyprland starts without shortcuts, bar or keyboard layout | Do not stay in that session. `Ctrl+Alt+F3` opens a text console (`Ctrl+Alt+F2` goes back to the graphical one); log in and run the `activate` script of the earlier generation, or `pkill Hyprland`. In GDM the gear icon at the bottom right offers the GNOME session, which is the safety net: check it is offered before changing the Hyprland configuration |
| The bar is missing inside a working Hyprland session | `SUPER+Return` opens a terminal; `serpantinumd start` starts the shell by hand. To stop it, always use `serpantinum kill` |
| Home Manager overwrote a file you cared about | Files it replaces are renamed with the `.bak` extension (`-b bak`). A `~/.config/home-manager/home.nix` left by the earlier setup is never touched: the system only creates `flake.nix`, and only when it is missing |
| A commit removed something | Everything is in Git. `git log --diff-filter=D --oneline -- <path>` finds the commit that deleted a file, and `git show <commit>^:<path>` prints it as it was |
| A local commit should disappear | Only if it was never pushed: `git reset --hard <hash>` (see the warning below). A `git revert` keeps both commits in the history |

**Rollback points do not last forever.** `configuration.nix` runs a garbage collection every week that deletes generations older than 14 days (`nix.gc`), so a generation you may want back must be younger than that. **Never run `nix-collect-garbage -d`** on a machine you may need to roll back: it deletes every old generation at once.

**Before `git reset --hard`, `git status` must be empty.** It discards all uncommitted changes and nothing in Git can bring them back. A shell does not read comments: in a block of commands, a "must print nothing" comment does not stop the next line. Chain with `&&` when one command must gate the next.

## Known pitfalls

### Flakes and Git

- **`daily-driver does not match any input`.** The update was run in `/etc/nixos`. Run it in `~/.config/home-manager`.
- **A change in `/etc/nixos` has no effect in the user environment.** The user flake pins the repository: [updating](updating.md#apply-a-change-made-in-this-repository).
- **`error: NAR hash mismatch in input 'path:/etc/nixos'`.** The repository changed on disk since the user's lock was last updated. A `path:` input pins a content hash of the whole directory, not a revision, so building or activating the user flake (`home-manager build`/`switch`) fails until the pin catches up — `nix flake update daily-driver` itself is unaffected, since updating the pin is exactly what makes it match again. Run it in `~/.config/home-manager`: [updating](updating.md#apply-a-change-made-in-this-repository).
- **A change of `layout` in `hosts/<host>/users.nix` has no effect on an existing account.** The layout is only written when the account's flake is created: [add an account](add-account.md).
- **`home-manager` or `nix flake` refuse to run: flakes are disabled.** This only happens when the system's default generation predates the flake setup: a reboot from a `test` activation returns to that default, not to the generation you just tried. Run `nixos-rebuild test` again, or enable flakes for one account in `~/.config/nix/nix.conf` (`experimental-features = nix-command flakes`).
- **A package fails the `noBrokenSymlinks` check** (it happened to `tela-circle-icon-theme` on a newer nixpkgs). Usually the user flake locked a newer nixpkgs than the system: [maintenance](../dev/maintenance.md#move-to-a-newer-nixpkgs). As a last resort, `overrideAttrs { dontCheckForBrokenSymlinks = true; }` silences the check at the price of missing icons.
- **zsh expands a glob before the command runs.** `sudo du -sh /boot/EFI/*` fails for lack of permission, and `grep --include=*.qml` fails with `no matches found`. Quote the pattern (`--include='*.qml'`) or use `sudo sh -c '...'`.

### Home Manager

- **`xdg.configFile."<path>".source` has conflicting definition values.** The same file is defined twice, for example in the user flake's personal section and in a feature. Keep it in one place.
- **A setting changed in `programs.serpantinum.settings` does nothing.** `settings.json` is only written when it does not exist. Change it in the application, or delete the file to apply the Nix value.
- **Nautilus reports a missing `gtk-4.0/gtk.css`.** Home Manager's legacy default imported the GTK 3 theme into GTK 4. `gtk4.theme = null;` in `users/features/gnome-custom.nix` adopts the new behaviour.
- **An error bar appears for a few seconds during `home-manager switch`.** Probably Hyprland reloading while its files are being replaced. `hyprctl configerrors` must print nothing afterwards.

### Hyprland, Serpantinum and shortcuts

- **Serpantinum seems to crash when started in the background (`Daemon is already running. Exiting...`).** A previous daemon is still alive. `pkill quickshell` leaves its helper scripts running; use `serpantinum kill`, then start again.
- **Shortcuts stop working after an update.** A running shell keeps the version it was started with and the `serpantinum` command is now newer: log out and back in.
- **`serpantinum msg workspace N` does nothing.** Under a Lua configuration, its script (`qs_manager.sh`) runs the legacy `hyprctl dispatch workspace N` first. That prints a syntax error but exits with status 0, so the Lua form after the `||` never runs. Workspaces are bound directly in `hyprland-custom.nix`. The legacy `hyprctl dispatch workspace 2` also fails by hand, with a Lua syntax error.
- **A screenshot reports `missing dependencies`.** `pactl` is not on the `PATH`: the `pulseaudio` package must be installed for the user. Serpantinum's Nix package does not provide it.
- **Two bars, or two volume pop-ups, or the volume moves by 10.** Two shells run (an old autostart line launching another `quickshell -p`: `pgrep -af 'quickshell -p'` must show one line), or two bindings act on the same key (a catalog entry such as `pamixer -i 5` plus upstream's `serpantinum volume raise`). Keep volume and media keys in `coveredByUpstream`.
- **A shortcut you moved or disabled has no effect.** `hl.unbind` needs exactly the same string as the original binding, including upper case. `hyprctl binds` does not show commands under Lua: read the generated `~/.config/hypr/config/keybinds.lua` ([shortcuts](shortcuts.md#check-what-is-bound)).
- **Hyprland does not start in a virtual machine.** Observed on a virtual machine where GNOME worked. Hyprland generally needs 3D acceleration from the virtual graphics card; the cause was not established.
- **A service started by systemd (for example `easyeffects`) lacks the graphical environment.** Home Manager's Hyprland module used to export the session variables to systemd, and it is no longer used here. See [status](../dev/status.md#not-verified).

### Applications

- **Every new kitty window opens maximized and hides the others.** kitty stores the last window state in `~/.cache/kitty/main.json` and restores it. `remember_window_size no` in `conf/kitty/kitty.conf` stops that; the stale file can stay.
