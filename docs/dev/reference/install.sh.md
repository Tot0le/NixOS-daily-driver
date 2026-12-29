# `install.sh`

*Back to the [reference index](README.md). Written from reading `install.sh`; run on a virtual machine on 7 December 2026 (see [status](../status.md#verified)).*

## What it is for

The first installation of this configuration on a machine that already runs a fresh NixOS. It asks a few questions, creates `hosts/<machine>/` from what the NixOS installer decided for this machine, declares the first account, builds the system, and makes it the one that starts at the next boot. How to run it, step by step, is in [install](../../user/install.md).

## Why it exists

A machine other than the maintainer's needs its own hardware description, boot loader, release and accounts. The script header says it creates `hosts/<machine>/` from what the NixOS installer decided for this machine. How machines are discovered is in [concepts](../concepts.md#machines).

## What it reads

- **Questions:** primary username (default: the user who ran `sudo`), full name, layout (the `*.nix` files in `users/layouts`, default `all-Feature`; two lines before the question say that it is the starting list of features and applications, which can be trimmed before the first install), machine name (default `<username>-pc`, underscores turned into `-`).
- **`/etc/nixos.orig/configuration.nix`**, the installer's own configuration moved aside before cloning: the first `system.stateVersion` line, and every single-line, uncommented `boot.loader.*` setting. If no `system.stateVersion` is read, it uses the running release (`nixos-version`). Either way, a release newer than the configuration's is replaced by the configuration's, with a message. If no `boot.loader` line is read, it uses systemd-boot when `/sys/firmware/efi` exists, and otherwise stops.
- **The running system:** `timedatectl` for the time zone, `localectl status` for the locale (`LANG` and `LC_*`), the console keymap and the X11 layout and variant; `nixos-version` for the running release; `nixos-generate-config --show-hardware-config` for the hardware. Values reported as `n/a` or `(unset)` are left out so that NixOS applies its own default.
- **A confirmation of the file systems.** Before writing anything else, it stops if the filtered file has no `/` file system, then prints the mount points left in the generated `hardware-configuration.nix` and asks whether they are all there at every boot; `n` stops it with nothing changed.
- **`flake.nix`**, only to read the release it is built on. It stops if it cannot read one.

## What it checks first

Before the questions, it compares the running release (the leading `<digits>.<digits>` of `nixos-version`, so that a pre-release image counts as its release) with the configuration's, and stops if it cannot read it. When the running release is newer, it says that installing would take the machine back to an older release, gives the address of the configuration's installer image (`https://channels.nixos.org/nixos-<release>/latest-nixos-graphical-x86_64-linux.iso`) and stops unless the answer is `y`. When it is older, it only says that the installation also upgrades the system.

## What it produces

- `hosts/<machine>/hardware-configuration.nix`, filtered by an `awk` program: each `fileSystems."<mount point>" = { … };` block whose type is `overlay`, or whose mount point is `/var/lib/docker`, `/var/lib/containers` or below them, is removed, and its mount point printed. A block that does not end with a line `    };` is kept as it came.
- `hosts/<machine>/users.nix` (the first account, as administrator) and `default.nix` (the boot loader lines, the time zone, locale and keyboard lines, and `system.stateVersion`). The directory is written under `hosts/.new.XXXXXX` first, every generated `.nix` is checked with `nix-instantiate --parse`, and only then it is renamed. An exit trap removes the temporary directory.
- The system account (`useradd -m` and `passwd`) if it does not exist.
- `git config --global --add safe.directory /etc/nixos` for root, then `git add hosts/<machine>`, so the flake sees the new directory. It does not commit: on any machine but the maintainer's two (`nixos-desktop` and `nixos-victus`, committed by hand), that directory stays local.
- `chown -R <username>:users /etc/nixos`, before the build: the clone made with `sudo` belongs to root, and Nix refuses a repository owned by someone else (`repository path '/etc/nixos' is not owned by current user`), so the administrator could not run `nixos-rebuild build` or Git without `sudo`. The price: anything running as that account can change what root builds next, which the account, an administrator, could already do with `sudo`.
- `nixos-rebuild boot --flake /etc/nixos#<machine>`, then a message saying that the personal environment is set up from the first terminal, which shows where `~/.config/home-manager/flake.nix` is, so that items can be deleted from it, and installs on Enter or after editing, with the download size for `all-Feature` and a reminder that nothing installs the environment before a terminal is opened after logging in; then an offer to reboot.

## Who depends on it

[`docs/user/install.md`](../../user/install.md) tells people to run it, and the script's own messages point back to that page. It relies on [`flake.nix`](flake.nix.md) (the release pattern, the `hosts/` directory). The `default.nix` it generates has the same shape as [`hosts/nixos-desktop/default.nix`](hosts/nixos-desktop/default.nix.md), without the machine-specific parts of that one.

## How to change it safely

- It must be run with `sudo`, from the clone in `/etc/nixos`; it refuses otherwise.
- Test changes on a virtual machine, not on a machine you depend on: it builds and activates a new system for the next boot. The current version, with `boot`, was run that way on 7 December 2026 ([status](../status.md#verified)).
- Whatever goes into the generated files comes from the running system or from your answers and ends up inside Nix strings. Keep the checks: the username and machine name patterns, the refusal of `"`, `\`, `$` and backticks in the full name, and the `nix-instantiate --parse` pass.
- If you change what the generated `default.nix` contains, update [`hosts/nixos-desktop/default.nix.md`](hosts/nixos-desktop/default.nix.md) and [concepts](../concepts.md#machines).

## Known traps

- **`boot`, not `switch`, on purpose.** In an earlier test, switching live restarted the installing person's desktop session, left a black screen and killed the terminal running the script ([troubleshooting](../troubleshooting.md#system)).
- **If the build fails**, the script has already created `hosts/<machine>` and staged it. The message gives the command to run again after fixing the cause: `sudo nixos-rebuild boot --flake /etc/nixos#<machine>`. Running `install.sh` again asks the questions again and refuses a machine name whose directory exists, so give another name or remove the directory first.
- **The hardware file is what is mounted at that moment.** `nixos-generate-config` only skips `/proc`, `/dev`, `/sys`, `/run` and a few special cases. The `awk` filter relies on the exact text that `nixos-generate-config` prints for a file system (two spaces, `fileSystems."…" =`, a closing `    };`); if that text changes, nothing is filtered any more; the script only notices when no `fileSystems."/"` line is left, and then stops. Other temporary mounts (a USB disk under `/mnt`) are only caught by the person answering the confirmation. Why the filter exists: [dev/troubleshooting](../troubleshooting.md#system).
- **The build runs as root on a repository root no longer owns.** That root can still use it rests on the `safe.directory` line and on root's builds of the maintainer's own repository, which belongs to the maintainer's account; the build right after the `chown` was not run in a real installation ([status](../status.md#not-verified)).
- **Boot loader lines are matched by a pattern.** `^[[:space:]]*boot\.loader\.[^#]*;` copies single lines only; a setting spread over several lines, or a line with a `#` comment after it, is not copied. The script prints what it copied; check it.
- **The release check depends on the text of `flake.nix`** (`nixpkgs/nixos-<digits>.<digits>`); with a different address shape the script stops at once, so changing the `nixpkgs` address means changing that pattern too.
- **Declared accounts only.** If the person running `sudo` is not the primary username, the script warns that NixOS "normally removes" accounts the configuration does not declare, and asks for confirmation. That claim is the script's, not something checked here.
- **The time zone, locale and keyboard it captures** have not been compared with what ends up written in `default.nix` ([not verified](../status.md#not-verified)).
