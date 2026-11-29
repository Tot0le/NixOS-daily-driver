# Troubleshooting and rollback

*Read the rollback ladder **before** a risky change. The first rung that applies is usually enough. Background: [concepts](dev/concepts.md). Procedures: [updating](user/updating.md), [maintenance](maintenance.md).*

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

- **`error: Path '...' in the repository "/etc/nixos" is not tracked by Git`.** Flakes only see tracked files, and a file that was just created is not tracked yet: `git add <file>`. The files of a machine, `hosts/<host>/`, are tracked like the rest.
- **`daily-driver does not match any input`.** The update was run in `/etc/nixos`. Run it in `~/.config/home-manager`.
- **A change in `/etc/nixos` has no effect in the user environment.** The user flake pins the repository: [updating](user/updating.md#apply-a-change-made-in-this-repository).
- **`error: NAR hash mismatch in input 'path:/etc/nixos'`.** The repository changed on disk since the user's lock was last updated. A `path:` input pins a content hash of the whole directory, not a revision, so building or activating the user flake (`home-manager build`/`switch`) fails until the pin catches up — `nix flake update daily-driver` itself is unaffected, since updating the pin is exactly what makes it match again. Run it in `~/.config/home-manager`: [updating](user/updating.md#apply-a-change-made-in-this-repository).
- **A change of `layout` in `hosts/<host>/users.nix` has no effect on an existing account.** The layout is only written when the account's flake is created: [maintenance](maintenance.md#add-or-change-an-account).
- **`home-manager` or `nix flake` refuse to run: flakes are disabled.** This only happens when the system's default generation predates the flake setup: a reboot from a `test` activation returns to that default, not to the generation you just tried. Run `nixos-rebuild test` again, or enable flakes for one account in `~/.config/nix/nix.conf` (`experimental-features = nix-command flakes`).
- **Evaluation fails with `path ... does not exist`.** A module references a file that was deleted. Search for leftovers before committing a deletion, for example `grep -rn 'conf/hypr' /etc/nixos --include='*.nix'`.
- **A package fails the `noBrokenSymlinks` check** (it happened to `tela-circle-icon-theme` on a newer nixpkgs). Usually the user flake locked a newer nixpkgs than the system: [maintenance](maintenance.md#move-to-a-newer-nixpkgs). As a last resort, `overrideAttrs { dontCheckForBrokenSymlinks = true; }` silences the check at the price of missing icons.
- **zsh expands a glob before the command runs.** `sudo du -sh /boot/EFI/*` fails for lack of permission, and `grep --include=*.qml` fails with `no matches found`. Quote the pattern (`--include='*.qml'`) or use `sudo sh -c '...'`.

### System

- **`No space left on device` during `switch`.** When `/boot` is a small EFI system partition (96 MB on the maintainer's machine, shared with Windows), GRUB copies the new kernel and initrd (about 40 MB) **before** deleting the old ones, so two sets cannot fit as soon as the kernel changes. Any nixpkgs update that moves the kernel is expected to hit this; the flake setup is not the cause.
  - The current generation keeps working: the installer copies kernels first and writes the menu afterwards, so a failed copy leaves the menu intact, and the old kernel and initrd stay in `/boot/kernels`.
  - Deleting the half-copied `*.tmp` kernel that the failed run leaves behind gives a little room, which also matters for Windows updates.
  - `boot.loader.grub.configurationLimit` is expected not to help (all entries share one kernel), and neither is `copyKernels = false` (the copy is automatic with a separate `/boot`). Neither has been tried.
  - **Durable fix, applied and verified on the maintainer's machine on 29 November 2026:** put `/boot` on the main partition and mount the EFI partition at `/boot/efi` (`boot.loader.efi.efiSysMountPoint`, see `hosts/nixos/default.nix`). `sudo nixos-rebuild boot --flake /etc/nixos#nixos` followed by a reboot was enough: no live USB or `nixos-enter` was needed. After the reboot the machine started on the flake generation, with the kernel and initrd on the root partition, and Windows still started from the regenerated GRUB menu. See [status](dev/status.md#verified). The old GRUB installation (`EFI/NixOS-boot`, `kernels/`, `grub/` on the EFI partition) is left in place as a fallback and still needs to be removed by hand.
  - **Not done, and not tested on this machine:** the `dd`/`sfdisk` backups and the `nixos-enter` repair path below. They stay here as the fallback plan for a machine where a direct `nixos-rebuild boot` does not come back cleanly. It reinstalls the bootloader, and a mistake can prevent the machine from booting, so it needs a dedicated session: prepare a NixOS live USB stick (start from it, mount the partitions, run `nixos-enter`, then `nixos-rebuild boot`), keep the BitLocker recovery key if Windows is encrypted, and take backups **copied off the disk**:

    ```bash
    sudo dd if=<EFI partition> of=<backup>/esp-backup.img bs=1M status=progress
    sudo sfdisk -d <disk> | sudo tee <backup>/partition-table.txt > /dev/null
    ```

    `dd` copies the EFI partition (it restores a failed bootloader repair), `sfdisk` dumps the partition table (it restores a resize that went wrong). **Neither backs up personal files:** copy those separately with `rsync`, checking sizes with `du -sh` first.
- **A black screen, then the boot messages that never end, after a `switch` or `test` from the desktop.** Seen on a virtual machine, with `nixos-rebuild switch` run from a terminal inside the GNOME session: the activation stopped `org.gnome.Shell@wayland.service` and the session's target, the screen went black, and the machine stayed on its boot messages until it was restarted (a forced power-off if it does not respond). The cause is not established. Two things may have added up: the system moved to a newer NixOS release in the same switch, and the account in use was not declared in the new configuration. `nixos-rebuild boot` does not touch the running session, which is why `install.sh` uses it. The risk remains for a later `switch` under GNOME, mostly when the release changes, since the mechanism is the same. For a release upgrade, use `boot` then reboot; `switch` or `test` are for small changes. If the screen stays frozen, try a text console before cutting the power: `Ctrl+Alt+F3`, log in, `sudo reboot`. Whether the console answers in that state was not checked.
- **USB devices misbehave after resuming from suspend (AMD A520 chipset).** The maintainer's machine installs a workaround, `/etc/systemd/system-sleep/xhci-fix`, in `hosts/nixos/default.nix`: it unbinds and rebinds the XHCI controller around suspend, with the PCI address `0000:04:00.0` written in it. Other machines do not have it. Copy it into the host of a machine with the same chipset and check the address (`lspci`).
- **`switch` or `test` ends with `warning: the following units failed: nbfc_service.service` and exit status 4.** A host that imports `modules/cooling.nix` starts the fan-control service. On the maintainer's machine, when it did, the service itself exited with status 3 and systemd gave up after five restarts, which `switch-to-configuration` reports as status 4. The rest of the configuration was activated normally. Only import that module on a machine that has a supported fan controller.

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
- **A shortcut you moved or disabled has no effect.** `hl.unbind` needs exactly the same string as the original binding, including upper case. `hyprctl binds` does not show commands under Lua: read the generated `~/.config/hypr/config/keybinds.lua` ([shortcuts](user/shortcuts.md#check-what-is-bound)).
- **Hyprland does not start in a virtual machine.** Observed on a virtual machine where GNOME worked. Hyprland generally needs 3D acceleration from the virtual graphics card; the cause was not established.
- **A service started by systemd (for example `easyeffects`) lacks the graphical environment.** Home Manager's Hyprland module used to export the session variables to systemd, and it is no longer used here. See [status](dev/status.md#not-verified).

### Applications

- **Every new kitty window opens maximized and hides the others.** kitty stores the last window state in `~/.cache/kitty/main.json` and restores it. `remember_window_size no` in `conf/kitty/kitty.conf` stops that; the stale file can stay.
