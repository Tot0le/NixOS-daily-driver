# Install on a new machine

*Afterwards: [first login](first-login.md). This procedure has not yet been followed on another real machine: [status](../dev/status.md#not-verified) lists what has been tested.*

This page turns a freshly installed NixOS into a machine running this configuration. You run a few commands, answer four questions, and restart. Commands that start with `sudo` change the whole machine and ask for your password.

## Requirements

- A computer freshly installed with the graphical NixOS installer and connected to the internet. Only standard 64-bit PCs (`x86_64-linux`) are supported.
- **An installer of the same NixOS version as this configuration: 26.05.** With an older installer, the installation also upgrades the whole system to 26.05; the script tells you when that happens.
- A computer that starts in UEFI mode. The script reuses the start-up settings the NixOS installer chose; if it cannot find them, it falls back to a setting that only works in UEFI mode, and stops on a computer that starts in the older "legacy" (BIOS) mode.
- Be logged in as the person who will use the machine. An account that this configuration does not list is normally removed from the system (its files in `/home` are kept), and the script warns you if the name you give is not the account you are logged in as.

## 1. Get the repository

The configuration lives in the folder `/etc/nixos`. The NixOS installer has already put its own configuration there. Move it aside to `/etc/nixos.orig` instead of deleting it: the script reads two things from it, how the machine starts and which NixOS version it was first installed with. The first command opens a temporary shell where `git` is available, which a fresh NixOS may not have yet; run the other two inside it.

```bash
nix-shell -p git
sudo mv /etc/nixos /etc/nixos.orig
sudo git clone --branch <branch> https://github.com/Tot0le/NixOS-daily-driver.git /etc/nixos
```

Replace `<branch>` with `main`, or with `flake-migration` as long as that work has not been merged into `main`. Before going on, check that `/etc/nixos.orig/configuration.nix` exists: without it the script has to fall back to defaults for how the machine starts.

## 2. Run the installer

```bash
cd /etc/nixos
sudo ./install.sh
```

The script asks four questions:

- your username and your full name;
- a *layout*: the set of applications and features your account starts with, `simple` or `all-Feature` (the default). Only `all-Feature` includes Hyprland (see [GNOME or Hyprland](desktop.md));
- a name for the machine, in lowercase letters, digits and `-`. It becomes the machine's name on the network.

It then writes this machine's own settings (its hardware, how it starts, your account) into a new folder, `hosts/<machine>/`, creates your account and asks you to choose its password, and prepares the new system. Preparing takes a long time and downloads a lot. Why the machine's settings get their own folder: [how this works](../dev/concepts.md#machines).

Nothing changes in the session you are using: the new system only takes over at the next restart, and at the end the script offers to restart now. Why it waits for a restart instead of switching straight away: [how this works](../dev/troubleshooting.md#system).

If preparing the new system fails, the script stops with an error. Once the cause is fixed, try again with this command, replacing `<machine>` with the name you gave: `sudo nixos-rebuild boot --flake /etc/nixos#<machine>`.

During the preparation, the message `Git tree '/etc/nixos' is dirty` is expected and harmless: the new `hosts/<machine>/` folder is deliberately left uncommitted, because it describes this machine only.

After the restart, continue at [first login](first-login.md).

## 3. Review what is shared by every machine

Some settings apply to every machine that uses this configuration, and were chosen for the maintainer's computer. Know that they are there before relying on the result, and change them in `configuration.nix` or `modules/` if they do not suit you:

- Steam, Lunar Client, LibreOffice and Firefox are installed for everyone, and network port 25565 (used by Minecraft servers) is open.
- Every account is added to the `docker` group. In practice this gives every account full administrator power over the machine, even one created as a non-administrator.
- Old versions of the system are deleted once a week when they are more than 14 days old. You can only go back to a version younger than that (see [undoing a change](troubleshooting.md#rollback-ladder)).

Time zone, language and keyboard are not on this list: the script takes them from what you chose in the NixOS installer and writes them into `hosts/<machine>/default.nix`, leaving out anything it could not read so that NixOS uses its own default. Check that file once the machine is up. Under Hyprland, though, the keyboard is always French (AZERTY), whatever you chose.

Anything specific to one machine belongs in `hosts/<machine>/default.nix` ([how this works](../dev/concepts.md#machines)).

## Add another account later

See [add an account](add-account.md).
