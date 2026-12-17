# `templates/minecraft-server-kit.nix`

*Back to the [reference index](../README.md). Written from reading `templates/minecraft-server-kit.nix`, [`scripts/setup_minecraft_server.py`](../scripts/setup_minecraft_server.py.md) and `users/features/setup-minecraft-server.nix`.*

## What it is for

The `shell.nix` of a Minecraft server folder: the JDK the server needs, `tmux`, `playit` and `mcrcon`.

## Why it exists

`start.sh`, `run.sh` and the installers need a given Java, and `tmux` is not installed system-wide. The file is copied unchanged into every server folder: what differs between servers, the JDK, is read from `minecraft-kit.json` next to it, so it is never edited with `sed`. Playit is fetched from GitHub because nixpkgs does not package it (checked 17 December 2026).

## What it reads and what it produces

It takes `pkgs`, by default `import <nixpkgs> {}`; on the maintainer's desktop `<nixpkgs>` is the nixpkgs of the running system, checked on 17 December 2026 by comparing `nix-instantiate --find-file nixpkgs` with the system flake's locked input. It reads `./minecraft-kit.json` and takes `pkgs.jdk<java>`, failing with a message when nixpkgs has no such attribute. `playit` is a derivation, version 1.0.10, whose source is `playit-linux-amd64` from the agent's GitHub releases, with a fixed hash. The shell (`mkShell`) has the JDK, `playit`, `tmux` and `mcrcon`; on entering it exports `JAVA_HOME` and prints one line: loader, Minecraft version, JDK and nixpkgs version.

## Who depends on it

[`scripts/setup_minecraft_server.py`](../scripts/setup_minecraft_server.py.md) copies it to `shell.nix` and runs the installers inside it. [`templates/minecraft-server-start.sh`](minecraft-server-start.sh.md) runs `run.sh`, Playit and itself (when `tmux` is missing) inside it.

## How to change it safely

The Playit version is the `version` attribute; the URL is built from it, and the `sha256` line must change with it. Version 2.1.1 (15 December 2026) still has `--socket-path` in its help, and its file hashes to `sha256-t+w9WJQleIG0ewlV9nxeI5YTOMk05f27q/5ErZMw6wk=` ([status](../../status.md#not-verified) for moving an existing agent). A copy already in a server folder is not updated by a change here.

## Known traps

- `<nixpkgs>` follows the running system, not `flake.lock`: between `nix flake update` and the next `switch` they differ, and a personal channel named `nixpkgs` in `~/.nix-defexpr/channels` would come first.
- No Python: a bot brings its own environment from `start.d/` ([run a Minecraft server](../../../user/minecraft-server.md#add-a-program-that-starts-with-the-server)).
