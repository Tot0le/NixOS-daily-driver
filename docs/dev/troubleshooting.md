# Troubleshooting (hardware and administration)

*Needs `sudo` and, in places, hands-on partition work. Background: [concepts](concepts.md), [maintenance](maintenance.md). Everyday failures a user can hit while running `home-manager` or editing their own flake: [user/troubleshooting](../user/troubleshooting.md), starting with its rollback ladder.*

## Rolling back the repository

The system and user rollbacks are in the [rollback ladder](../user/troubleshooting.md#rollback-ladder). The repository in `/etc/nixos` has its own:

| What went wrong | Way back |
| --- | --- |
| A commit removed something | Everything is in Git. `git log --diff-filter=D --oneline -- <path>` finds the commit that deleted a file, and `git show <commit>^:<path>` prints it as it was |
| A local commit should disappear | Only if it was never pushed, nor fetched by an account with `nix flake update etc-nixos` ([maintenance](maintenance.md#deliver-a-change-to-the-accounts)): `git reset --hard <hash>` (see the warning below). A `git revert` keeps both commits in the history |

**Before `git reset --hard`, `git status` must be empty.** It discards all uncommitted changes and nothing in Git can bring them back. A shell does not read comments: in a block of commands, a "must print nothing" comment does not stop the next line. Chain with `&&` when one command must gate the next.

## Known pitfalls

### Flakes and Git

- **`error: Path '...' in the repository "/etc/nixos" is not tracked by Git`.** Flakes only see tracked files, and a file that was just created is not tracked yet: `git add <file>`. The files of a machine, `hosts/<host>/`, are tracked like the rest.
- **Evaluation fails with `path ... does not exist`.** A module references a file that was deleted. Search for leftovers before committing a deletion, for example `grep -rn 'conf/hypr' /etc/nixos --include='*.nix'`.
- **A package fails the `noBrokenSymlinks` check** (it happened to `tela-circle-icon-theme` on a newer nixpkgs). The usual cause and fix are in the [user page](../user/troubleshooting.md#flakes-and-git). As a last resort, `overrideAttrs { dontCheckForBrokenSymlinks = true; }` silences the check at the price of missing icons.

### Home Manager

- **Nautilus reports a missing `gtk-4.0/gtk.css`.** Home Manager's legacy default imported the GTK 3 theme into GTK 4. `gtk4.theme = null;` in `users/features/gnome-custom.nix` adopts the new behaviour.

### Hyprland and Serpantinum

- **`serpantinum msg workspace N` does nothing before Serpantinum v2.6.0.** Under a Lua configuration, its script (`qs_manager.sh`) runs the legacy `hyprctl dispatch workspace N` first. That prints a syntax error but exits with status 0, so the Lua form after the `||` never runs. Workspaces are bound directly in `hyprland-custom.nix`. The legacy `hyprctl dispatch workspace 2` also fails by hand, with a Lua syntax error. Since v2.6.0 the script checks the answer of the first command: see [status](status.md#not-verified).
- **`hash mismatch` in `serpantinum-gamma-0.7.1-vendor`.** Upstream moved gamma to 0.7.1 and updated the hash of its sources but not `cargoHash`, the hash of its Rust dependencies, whose vendored copy contains `Cargo.lock` and so gamma's own version. Only commits of `master` between `c14c324` (5 December 2026) and the fix, `cdcef2f` (6 December 2026), are affected; no published version is. Lock a published version ([updating](../user/updating.md#update-serpantinum)).
- **A service started by systemd lacks the graphical environment.** Home Manager's Hyprland module used to export the session variables to systemd, and it is no longer used here. See [status](status.md#not-verified).

### System

- **`No space left on device` during `switch`.** When `/boot` is a small EFI system partition (96 MB on the maintainer's machine, shared with Windows), GRUB copies the new kernel and initrd (about 40 MB) **before** deleting the old ones, so two sets cannot fit as soon as the kernel changes. Any nixpkgs update that moves the kernel is expected to hit this; the flake setup is not the cause.
  - The current generation keeps working: the installer copies kernels first and writes the menu afterwards, so a failed copy leaves the menu intact, and the old kernel and initrd stay in `/boot/kernels`.
  - Deleting the half-copied `*.tmp` kernel that the failed run leaves behind gives a little room, which also matters for Windows updates.
  - `boot.loader.grub.configurationLimit` is expected not to help (all entries share one kernel), and neither is `copyKernels = false` (the copy is automatic with a separate `/boot`). Neither has been tried.
  - **Durable fix, applied and verified on the maintainer's machine on 29 November 2026:** put `/boot` on the main partition and mount the EFI partition at `/boot/efi` (`boot.loader.efi.efiSysMountPoint`, see `hosts/nixos-desktop/default.nix`). `sudo nixos-rebuild boot --flake /etc/nixos#nixos` (the machine's name then; `#nixos-desktop` now) followed by a reboot was enough: no live USB or `nixos-enter` was needed. After the reboot the machine started on the flake generation, with the kernel and initrd on the root partition, and Windows still started from the regenerated GRUB menu. See [status](status.md#verified). The old GRUB installation (`EFI/NixOS-boot`, `kernels/`, `grub/` on the EFI partition) is left in place as a fallback and still needs to be removed by hand.
  - **Not done, and not tested on this machine:** the `dd`/`sfdisk` backups and the `nixos-enter` repair path below. They stay here as the fallback plan for a machine where a direct `nixos-rebuild boot` does not come back cleanly. It reinstalls the bootloader, and a mistake can prevent the machine from booting, so it needs a dedicated session: prepare a NixOS live USB stick (start from it, mount the partitions, run `nixos-enter`, then `nixos-rebuild boot`), keep the BitLocker recovery key if Windows is encrypted, and take backups **copied off the disk**:

    ```bash
    sudo dd if=<EFI partition> of=<backup>/esp-backup.img bs=1M status=progress
    sudo sfdisk -d <disk> | sudo tee <backup>/partition-table.txt > /dev/null
    ```

    `dd` copies the EFI partition (it restores a failed bootloader repair), `sfdisk` dumps the partition table (it restores a resize that went wrong). **Neither backs up personal files:** copy those separately with `rsync`, checking sizes with `du -sh` first.
- **A black screen, then the boot messages that never end, after a `switch` or `test` from the desktop.** Seen on a virtual machine, with `nixos-rebuild switch` run from a terminal inside the GNOME session: the activation stopped `org.gnome.Shell@wayland.service` and the session's target, the screen went black, and the machine stayed on its boot messages until it was restarted (a forced power-off if it does not respond). The cause is not established. Two things may have added up: the system moved to a newer NixOS release in the same switch, and the account in use was not declared in the new configuration. `nixos-rebuild boot` does not touch the running session, which is why `install.sh` uses it. The risk remains for a later `switch` under GNOME, mostly when the release changes, since the mechanism is the same. For a release upgrade, use `boot` then reboot; `switch` or `test` are for small changes. If the screen stays frozen, try a text console before cutting the power: `Ctrl+Alt+F3`, log in, `sudo reboot`. Whether the console answers in that state was not checked.
- **Emergency mode at boot after `install.sh`, with a failed mount.** `nixos-generate-config` records every file system mounted when it runs. On the maintainer's laptop (10 December 2026), a running Docker container had an overlay mount under `/var/lib/docker/rootfs/overlayfs/`, which ended up in `hosts/<machine>/hardware-configuration.nix`; at the next boot it did not exist, the mount failed and the machine stopped in emergency mode. Removing that `fileSystems."…"` block by hand, then `sudo nixos-rebuild boot --flake /etc/nixos#<machine>`, fixed it. `install.sh` now leaves out overlay mounts and mounts under `/var/lib/docker` and `/var/lib/containers`, prints what it left out, and asks to confirm the list of file systems it keeps. Anything else mounted by hand when it runs (a USB disk under `/mnt`) is still recorded: unmount it first.
- **USB devices misbehave after resuming from suspend (AMD A520 chipset).** The maintainer's machine installs a workaround, `/etc/systemd/system-sleep/xhci-fix`, in `hosts/nixos-desktop/default.nix`: it unbinds and rebinds the XHCI controller around suspend, with the PCI address `0000:04:00.0` written in it. Other machines do not have it. Copy it into the host of a machine with the same chipset and check the address (`lspci`).
- **The machine freezes completely when memory runs out.** With no swap and only the kernel's OOM killer, a machine whose RAM fills up can stop responding to the mouse and keyboard, even to `Alt+SysRq`; the maintainer's desktop froze this way on 12 December 2026, with a Minecraft server and client running together ([status](status.md#not-verified)). Both versioned hosts now import [`modules/memory-safety.nix`](reference/modules/memory-safety.nix.md): zram swap, `earlyoom`, and `kernel.sysrq = 244`. After a freeze, `journalctl -b -1 -u earlyoom` shows whether `earlyoom` killed something during the previous boot, and `journalctl -b -1 -k | grep -i oom` whether the kernel did. The SysRq keys go through `keyd` ([`modules/keyd.nix`](reference/modules/keyd.nix.md#known-traps)). The steps for users are in [the machine freezes](../user/troubleshooting.md#the-machine-freezes).
- **`switch` or `test` ends with `warning: the following units failed: nbfc_service.service` and exit status 4.** A host that imports `modules/cooling.nix` starts the fan-control service. On the maintainer's desktop, when it did, the service itself exited with status 3 and systemd gave up after five restarts, which `switch-to-configuration` reports as status 4. The rest of the configuration was activated normally. Only import that module on a machine that has a supported fan controller.

### Testing in a virtual machine

- **The machine hangs at boot with `rcu_preempt detected expedited stalls` messages.** Seen with VirtualBox on a Windows host, where VirtualBox runs on top of Hyper-V (the green turtle icon in the status bar of the machine's window): with 4 virtual processors the machine hung, with 2 it started ([status](status.md#verified), 10 December 2026). Give the machine 2 virtual processors (Settings, System, Processor) before suspecting the configuration or the installer's release.
- **Hyprland does not start**: use GNOME there ([user troubleshooting](../user/troubleshooting.md#hyprland-serpantinum-and-shortcuts)).
