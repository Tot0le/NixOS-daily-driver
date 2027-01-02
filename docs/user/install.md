# Install on a new machine

*Afterwards: [first login](first-login.md). This procedure has not yet been followed on another real machine: [status](../dev/status.md#not-verified) lists what has been tested.*

This page turns a freshly installed NixOS into a machine running this configuration. A machine that runs the older version of this repository, from before flakes, follows [move a machine from the older configuration](migrate.md) instead, which reuses the steps below. You run a few commands, answer four questions, and restart. Commands that start with `sudo` change the whole machine and ask for your password.

## Requirements

- A computer freshly installed with the graphical NixOS installer and connected to the internet. Only standard 64-bit PCs (`x86_64-linux`) are supported.
- **An installer of the same NixOS version as this configuration: 26.11.** Download it from <https://channels.nixos.org/nixos-26.11/latest-nixos-graphical-x86_64-linux.iso>, even if the NixOS website offers a newer one. With an older installer, the installation also upgrades the whole system to 26.11; the script tells you when that happens. With a newer installer, the script stops before asking anything: installing would take the machine back to an older release, and a test machine installed that way no longer started.
- A computer that starts in UEFI mode. The script reuses the start-up settings the NixOS installer chose; if it cannot find them, it falls back to a setting that only works in UEFI mode, and stops on a computer that starts in the older "legacy" (BIOS) mode.
- **If this machine already has its own NixOS configuration**, not just the one the installer wrote: the script keeps only two things from it, both read from `/etc/nixos.orig/configuration.nix`. These are the start-up settings (the `boot.loader` lines, and only those written on a single line and not commented out) and `system.stateVersion`, the release the machine was first installed with. Time zone, language and keyboard come from the running system, and the hardware description is generated again. Nothing else is carried over: not your packages, not your services, not your other settings. Only the account you give the script is declared; any other account of your old configuration is normally removed, though its files in `/home` stay, and the script gives no warning about these accounts (it only warns about the one you are logged in as). If your configuration has no `configuration.nix` at that place, for example a flake organised differently, the script reads neither setting: it records the NixOS version currently running as the first-install release, and uses systemd-boot on a UEFI machine or stops on a legacy one. In that case, before restarting, open `hosts/<machine>/default.nix` and set `system.stateVersion` back to the value your old configuration had (you will find it in its files under `/etc/nixos.orig`), then run `sudo nixos-rebuild boot --flake /etc/nixos#<machine>` again. If that value is newer than 26.11, keep 26.11: the script never writes a release newer than the configuration's. This is a general NixOS rule: that value must stay the release the machine was first installed with, because NixOS relies on it to keep handling data that already exists the way it was created. What has been tested: [status](../dev/status.md#not-verified).
- Be logged in as the person who will use the machine. An account that this configuration does not list is normally removed from the system (its files in `/home` are kept), and the script warns you if the name you give is not the account you are logged in as.

## 1. Get the repository

The configuration lives in the folder `/etc/nixos`. The NixOS installer has already put its own configuration there. Move it aside to `/etc/nixos.orig` instead of deleting it: the script reads two things from it, how the machine starts and which NixOS version it was first installed with.

First, open a temporary shell where `git` is available, which a fresh NixOS may not have yet. If `git --version` already prints a version number, `git` is installed and you can skip this command.

```bash
nix-shell -p git
```

Then, in the shell that command just opened (or in your usual terminal if you skipped it), move the installer's configuration aside and download this repository in its place:

```bash
sudo mv /etc/nixos /etc/nixos.orig
sudo git clone --branch main https://github.com/Tot0le/NixOS-daily-driver.git /etc/nixos
```

Before going on, check that `/etc/nixos.orig/configuration.nix` exists: without it the script has to fall back to defaults for how the machine starts.

## 2. Run the installer

```bash
cd /etc/nixos
sudo ./install.sh
```

The script asks four questions:

- your username and your full name;
- a *layout*: the list of applications and features your account starts with, `simple` or `all-Feature` (the default). Only `all-Feature` includes Hyprland (see [GNOME or Hyprland](desktop.md)). It also includes Lunar Client with a keyboard fix that no rule of Lunar or of Hypixel explicitly allows ([read this first](lunar-client.md)). It is only a starting point: your first terminal shows where that list is before installing anything, and you can remove items then or later ([first login](first-login.md));
- a name for the machine, in lowercase letters, digits and `-`. It becomes the machine's name on the network.

Before writing anything, it lists the file systems it will mount at every boot (usually `/` and `/boot` or `/boot/efi`) and asks you to confirm them. It takes that list from what is mounted at the moment, so unmount anything you mounted by hand, such as a USB disk under `/mnt`, before running it: a file system recorded there but missing at the next start stops the machine in emergency mode. The mounts of running Docker containers are left out by the script, which names them ([dev/troubleshooting](../dev/troubleshooting.md#system)).

It then writes this machine's own settings (its hardware, how it starts, your account) into a new folder, `hosts/<machine>/`, creates your account and asks you to choose its password, gives the whole `/etc/nixos` folder to your account, and prepares the new system. Cloned with `sudo`, the folder belonged to the administrator account of the system, `root`, and Nix refuses to build from a folder that belongs to someone else: without that step, even `nixos-rebuild build`, which changes nothing, would need `sudo`. Preparing takes a long time and downloads a lot. Why the machine's settings get their own folder: [how this works](../dev/concepts.md#machines).

Nothing changes in the session you are using: the new system only takes over at the next restart, and at the end the script offers to restart now. Why it waits for a restart instead of switching straight away: [how this works](../dev/troubleshooting.md#system).

If preparing the new system fails, the script stops with an error. Once the cause is fixed, try again with this command, replacing `<machine>` with the name you gave: `sudo nixos-rebuild boot --flake /etc/nixos#<machine>`.

During the preparation, the message `Git tree '/etc/nixos' is dirty` is expected and harmless: the new `hosts/<machine>/` folder is deliberately left uncommitted, because it describes this machine only.

After the restart, your own environment is not installed yet: see [after the restart](#4-after-the-restart-open-a-terminal) at the end of this page.

## 3. Review what is shared by every machine

> [!WARNING]
> `configuration.nix`, `modules/` and every other file that came with the repository are **upstream**: the maintainer's updates rewrite them. Editing one on your machine makes Git refuse every later update that touches it. Before changing anything there, read [keep receiving upstream updates](../dev/maintenance.md#keep-receiving-upstream-updates); your own `hosts/<machine>/` is the only part that is yours.

Some settings apply to every machine that uses this configuration, and were chosen for the maintainer's computer. Know that they are there before relying on the result:

- Steam, LibreOffice and Firefox are installed for everyone, and network port 25565 (used by Minecraft servers) is open.
- Every account is added to the `docker` group. In practice this gives every account full administrator power over the machine, even one created as a non-administrator.
- Old versions of the system are deleted once a week when they are more than 14 days old. You can only go back to a version younger than that (see [undoing a change](troubleshooting.md#rollback-ladder)).

Time zone, language and keyboard are not on this list: the script takes them from what you chose in the NixOS installer and writes them into `hosts/<machine>/default.nix`, leaving out anything it could not read so that NixOS uses its own default. Check that file once the machine is up. Under Hyprland, though, the keyboard is always French (AZERTY), whatever you chose.

Anything specific to one machine belongs in `hosts/<machine>/default.nix` ([how this works](../dev/concepts.md#machines)).

## 4. After the restart: open a terminal

After the restart the system is ready, but your own environment (your applications, your shell, your settings) is not: it is installed from the first terminal you open, and nothing starts it before you open one. So log in with GNOME, then open a terminal from the list of applications. It shows the file that lists what will be installed and asks what to do; [first login](first-login.md) explains each answer.

Expect a long download: with the `all-Feature` layout, the installation downloads on the order of 4 GB and takes on the order of 10 GB on disk. These are orders of magnitude from a single measurement, and they change with the layout and with what you delete from your list ([status](../dev/status.md#verified)). Leave the terminal open until it finishes: it ends with `Workspace ready`, or with a message that [first login](first-login.md) explains.

## Add another account later

See [add an account](add-account.md).
