# `hosts/nixos-desktop/default.nix`

*Back to the [reference index](../../README.md). Written from reading `hosts/nixos-desktop/default.nix`, `hosts/nixos-desktop/hardware-configuration.nix`, `install.sh`, `modules/syncthing.nix`, `modules/avahi.nix`, `modules/memory-safety.nix` and `modules/server-backup.nix`, and from `nix eval` of the host on 11 and 16 December 2026. This is the maintainer's desktop; the maintainer's laptop, [`hosts/nixos-victus`](../nixos-victus/default.nix.md), is the other versioned host.*

## What it is for

Everything that is specific to this machine and not shared: the boot loader and how the disk is laid out for it, a suspend workaround for its chipset, Syncthing and `.local` name resolution, what keeps it usable when memory runs out, the daily copy of the home server's backups, its time zone, locale and keyboard, and the release it was first installed with. What every machine shares is in [`configuration.nix`](../../configuration.nix.md).

## Why it exists

[`flake.nix`](../../flake.nix.md) builds one system per directory of `hosts/`, from `configuration.nix` plus that directory's `default.nix`. This file is the host's side of it. The directory name, `nixos-desktop`, is also the host name; it was `nixos` until 29 December 2026 ([why it changed](../../../concepts.md#machines)).

## What it reads and what it produces

It reads nothing; it names the account the machine belongs to (`owner`, used below for Syncthing and the backups), declares settings, and imports two siblings, [`hardware-configuration.nix`](hardware-configuration.nix.md) and [`users.nix`](users.nix.md), and four modules, [`../../modules/syncthing.nix`](../../modules/syncthing.nix.md), [`../../modules/avahi.nix`](../../modules/avahi.nix.md), [`../../modules/memory-safety.nix`](../../modules/memory-safety.nix.md) and [`../../modules/server-backup.nix`](../../modules/server-backup.nix.md).

- **Boot loader.** GRUB for UEFI, with `boot.loader.grub.device = "nodev"`, with `os-prober` on so that the Windows entry appears (the machine is a dual boot). The EFI system partition is small and shared with Windows, which cannot hold two sets of kernels; so it is mounted on `/boot/efi` (`boot.loader.efi.efiSysMountPoint`), which keeps `/boot` (kernels, `grub.cfg`) on the root partition and leaves only the GRUB binary on the EFI partition. `boot.loader.efi.canTouchEfiVariables` is set to `true`.
- **`xhci-fix`.** A script installed as `/etc/systemd/system-sleep/xhci-fix` (mode `0755`). Before sleep it unbinds one USB controller from the `xhci_hcd` driver, after waking it binds it again. Its own comment says this works around an XHCI resume bug of the AMD A520 chipset and that the resume errors disappeared in testing. The controller is designated by a fixed PCI address, written in the script and not repeated here.
- **Syncthing**, through the import of `modules/syncthing.nix`, run under the maintainer's account: `services.syncthing.user = owner`, `group = "users"` (otherwise nixpkgs creates and uses a `syncthing` group), `dataDir = "/home/${owner}"`. Its settings and database go to `/home/anatole/.config/syncthing`. The other account of this machine does not get its own instance.
- **`.local` names** resolved through NSS, through the import of `modules/avahi.nix`.
- **Memory exhaustion**, through the import of `modules/memory-safety.nix`: a zram swap of a quarter of the RAM, `earlyoom`, and `kernel.sysrq = 244`. This machine froze on 12 December 2026 with 28 of its 31 GiB in use, as reported, and no swap.
- **Copy of the server's backups**, through the import of `modules/server-backup.nix`, run under the maintainer's account (`services.serverBackup = { enable = true; user = owner; }`). The server, the folder of the copies and the limits are not here but in that account's `~/.config/server-backup/config`.
- **Copy of a Minecraft server to the home server**, with nixpkgs' own module (`services.restic.backups.embrouilleTown2`), every day at 12:30, `Persistent`. It is the other direction from the line above. `restic-backups-embrouilleTown2.service` runs under `owner`, with an SSH key and a restic password of its own, both files outside this repository. It leaves out `logs` and `crash-reports`, creates the repository if needed, and keeps the last 2 copies. `ExecCondition` skips the run when something listens on port 25565 of this machine. The module also installs `restic-embrouilleTown2`, which is `restic` with these settings already given (`snapshots`, `restore`...). The [user page](../../../../user/minecraft-server.md#send-a-copy-to-another-computer-every-day) has a recipe for another server, which avoids the first two traps below.
- **`AMD_DEBUG=nodcc`**, set for every session through `environment.sessionVariables`: it turns off a color compression of Mesa, the graphics driver. On trial since 28 December 2026 against hangs of the graphics card that end the Hyprland session; whether it prevents them is not known.
- **Time zone, locale and keyboard.** A French time zone, `en_US.UTF-8` as the language, `fr_FR.UTF-8` for the regional formats (address, measurement, money, names, numbers, paper, telephone, time), and a French layout for both the graphical keyboard and the console.
- **`system.stateVersion = "25.11"`**, with the comment "never change it": the comment in the file says it is the release this machine was first installed with.

## Who depends on it

`flake.nix` (as `./hosts/${host}`). The EFI mount point set here must agree with `fileSystems."/boot/efi"` in `hardware-configuration.nix`. The EFI-partition move is described and was tested on 29 November 2026 ([status](../../../status.md#verified)); the repair procedures for the boot partition are in [troubleshooting](../../../troubleshooting.md#system).

## How to change it safely

- Anything here is for this machine only. If it would suit every machine, move it to `configuration.nix`.
- Build first: `nixos-rebuild build --flake ".#nixos-desktop"` from `/etc/nixos`, then `rm -f result`. A change to the boot loader or to `/boot` is the kind that can leave a machine that does not start: apply it with `nixos-rebuild boot` and keep the previous generation reachable from the boot menu, and read [troubleshooting](../../../troubleshooting.md#system) first.
- Never change `system.stateVersion` after installation. The same rule holds on other machines: `install.sh` copies the value from the installer's configuration in `/etc/nixos.orig`.
- Do not enable automatic suspend: the maintainer notes say it hard-locks the machine ([maintainer notes](../../../maintainer-notes.md)).

## Known traps

- **`--skip-if-unchanged` hardly ever skips.** With a full path in `paths`, restic also records the dates of the parent folders, and the home folder changes all the time. An unchanged server therefore gets a new copy every day, and with `--keep-last 2` both copies are soon the same: a damaged world noticed after two copies is in both. Copying `.` from a `WorkingDirectory` avoids it.
- **A power cut during the clean-up (`forget --prune`) blocks every later copy** until `restic-embrouilleTown2 unlock` is run by hand. The module does run `unlock`, but after the copy, which the lock already refuses.
- **A copy skipped or failed is not tried again before the next day**, and gives no notification. `server-backup --check` does not look at this one.
- **The port only tells that a server accepts players.** A server still starting, or started during the copy, is not seen, and another server on the same port skips the copy.
- **A key limited to file transfers can still write everywhere in its account on the server**, `~/.ssh/authorized_keys` included, and delete the copies.
- **`xhci-fix` is tied to one machine.** The address is fixed, and the script writes to `/sys/bus/pci/drivers/xhci_hcd/` without checking that it exists. What it does on another board is in [status](../../../status.md#not-verified). It is listed in [known gaps](../../../status.md#known-gaps).
- **The EFI partition size and the Windows sharing are only in a comment.** Nothing checks them.
- **This file is also the model of what `install.sh` generates** for other machines (imports, boot loader lines, time zone and keyboard lines, `stateVersion`), without the dual-boot and suspend parts. A change of structure here should be reflected in [`install.sh`](../../install.sh.md).
