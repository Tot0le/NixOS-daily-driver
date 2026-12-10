# `templates/minecraft-server-kit.nix`

*Back to the [reference index](../README.md). Written from reading `templates/minecraft-server-kit.nix`, `scripts/setup_minecraft_server.sh` and `users/features/setup-minecraft-server.nix`.*

## What it is for

A `shell.nix` for a Minecraft server folder: Java, `tmux`, a `playit` binary and a Python with `discordpy`.

## Why it exists

The file does not state a reason beyond its comments: "Default JDK — overwritten automatically by `setup-minecraft-server`", and a note that Playit is fetched directly "since it's not in Nixpkgs yet".

## What it reads and what it produces

It takes `pkgs`. `targetJava` is `pkgs.jdk21`. `playit` is a derivation, version 1.0.10, whose source is a file downloaded from the GitHub releases of the Playit agent (`playit-linux-amd64`), copied to `$out/bin/playit` and made executable. `customPython` is `python3` with `discordpy`. The shell (`mkShell`) has `targetJava`, `playit`, `tmux` and `customPython`; on entering it exports `JAVA_HOME`, prints the first line of `java -version` and a short message that points to `start.sh`.

## Who depends on it

[`scripts/setup_minecraft_server.sh`](../scripts/setup_minecraft_server.sh.md) copies it to `./shell.nix` and rewrites `targetJava = pkgs.jdk<number>` with `sed`, both only when `shell.nix` does not already exist. The command is `setup-minecraft-server`. [`templates/minecraft-server-start.sh`](minecraft-server-start.sh.md) is the launcher that goes with it.

## How to change it safely

Keep the line `targetJava = pkgs.jdk...` in its current shape, since the script's `sed` pattern is `targetJava = pkgs\.jdk[0-9]*`. The Playit version is the `version` attribute of the `playit` derivation; the download URL is built from it, and the `sha256` attribute is a separate line.

## Known traps

- The script also substitutes `# Using JDK .*`; no line of this template begins like that (the comment above `targetJava` starts with `# Default JDK`), so that substitution changes nothing.
- The shell provides `discordpy`, but no file of the repository contains a Discord bot ([status](../../status.md#known-gaps)).
