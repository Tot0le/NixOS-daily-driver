# `scripts/setup_minecraft_server.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/setup_minecraft_server.sh`, `users/features/setup-minecraft-server.nix`, `templates/minecraft-server-kit.nix` and [`templates/minecraft-server-start.sh`](../templates/minecraft-server-start.sh.md).*

## What it is for

It prepares a Minecraft server work folder in the current directory: it asks which JDK to use, copies a `shell.nix` and a launcher script, opens `shell.nix` in `nano`, then runs `nix-shell`.

## Why it exists

The file does not state a reason. The template's own comment says its JDK line is overwritten automatically by this script.

## What it reads and what it produces

It does its work only if `shell.nix` does not exist in the current directory. It then offers a numbered menu:

1. `NeoForge 1.21.1 / recent Fabric, Paper (1.20.5+)`: JDK 21
2. `Paper Experimental / latest builds (2026+)`: JDK 25
3. `Minecraft 1.18 to 1.20.4`: JDK 17
4. `Minecraft 1.8 to 1.16`: JDK 8
5. `Other (enter JDK number manually)`: it asks for the number

It copies `/etc/nixos/templates/minecraft-server-kit.nix` ([page](../templates/minecraft-server-kit.nix.md)) to `./shell.nix` and, with `sed`, replaces `targetJava = pkgs.jdk<digits>` in it with `targetJava = pkgs.jdk<number>`. The script has a second `sed` expression, for a line `# Using JDK ...`; the template has no such line ([status](../../status.md#known-gaps)). If `start.sh` does not exist, it copies `/etc/nixos/templates/minecraft-server-start.sh` to it and makes it executable. It then always runs `nano shell.nix` and `nix-shell`.

## Who depends on it

The feature `users/features/setup-minecraft-server.nix` installs it as the command `setup-minecraft-server`, for the accounts whose flake lists that feature. The template's comment points back to this script by that name.

## How to change it safely

Keep the `sed` pattern `targetJava = pkgs\.jdk[0-9]*` in step with the line `targetJava = pkgs.jdk21;` of `templates/minecraft-server-kit.nix`. Add a menu entry as a `"label|number"` line of the `options` array.

## Known traps

- The number typed for "Other" is written into `shell.nix` as `pkgs.jdk<number>` without any check.
- `shell.nix` and `start.sh` are copied only if absent, but the editor and `nix-shell` run every time.
- The copied `start.sh` is described in [`templates/minecraft-server-start.sh`](../templates/minecraft-server-start.sh.md).
