# `templates/minecraft-server-start.sh`

*Back to the [reference index](../README.md). Written from reading `templates/minecraft-server-start.sh` and `scripts/setup_minecraft_server.sh`.*

## What it is for

The launcher of a Minecraft server folder. Its header says it starts the server in a `tmux` session named `mc`, with a first window `minecraft` (the server console) and a second window `playit` (the Playit tunnel), and lists the keys to switch windows, detach and reattach.

## Why it exists

The file does not state a reason beyond that header.

## What it reads and what it produces

It runs in two modes, chosen by whether it is already inside the `mc` session.

- **Outside the session:** it kills any leftover `mc` session, creates a detached one with the window `minecraft` (running this same script, with `TMUX_SESSION_NAME=mc`), adds the window `playit` running `playit --socket-path /tmp/playit.sock`, selects window 0 and attaches.
- **Inside the session:** a loop. It creates the marker `.server_running`, runs `./run.sh nogui` from the script's folder under `systemd-inhibit` (`idle:sleep:handle-lid-switch`), removes the marker, then: if `.sleep_stop` exists, removes it and stops; if `.auto_restart` exists, removes it and restarts at once; otherwise asks `Restart the server? (Y/n)` with a 10-second timeout and restarts unless the answer is `n` or `N`. When the loop ends it kills the `mc` session.

A trap on `EXIT`, `SIGINT` and `SIGTERM` removes `.server_running`.

## Who depends on it

[`scripts/setup_minecraft_server.sh`](../scripts/setup_minecraft_server.sh.md) copies it to `./start.sh` and makes it executable, only when `shell.nix` does not already exist and `start.sh` does not exist. [`minecraft-server-kit.nix`](minecraft-server-kit.nix.md) provides `tmux` and `playit` and mentions `start.sh`.

## How to change it safely

The comments say `.sleep_stop` is written by `sleep_mode.sh` and `.auto_restart` by the Discord bot (`!restart`). A copy already in a server folder is not updated by a change here.

## Known traps

- It needs `./run.sh` in the server folder; the repository does not provide one.
- The file mentions `sleep_mode.sh` and a Discord bot, and neither is in the repository ([status](../../status.md#known-gaps)).
