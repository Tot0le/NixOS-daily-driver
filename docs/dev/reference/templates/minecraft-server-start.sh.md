# `templates/minecraft-server-start.sh`

*Back to the [reference index](../README.md). Written from reading `templates/minecraft-server-start.sh` and [`scripts/setup_minecraft_server.py`](../scripts/setup_minecraft_server.py.md). For users: [run a Minecraft server](../../../user/minecraft-server.md).*

## What it is for

The launcher of a Minecraft server folder: it runs the server in a `tmux` session with a restart loop, an optional Playit window, and one window per executable file of `start.d/`.

## Why it exists

A server should keep running when its terminal closes, restart after a crash, and keep its helpers (a tunnel, a bot) next to it. The session name and the marker files (`.server_running`, `.sleep_stop`, `.auto_restart`) are the interface that scripts kept outside this repository, such as a bot or a `sleep_mode.sh`, already rely on, so they are kept as they were.

## What it reads and what it produces

It runs in two modes, chosen by its first argument.

- **Outside the session** (no argument). The session is `$MC_SESSION`, `mc` by default, and must match `[A-Za-z0-9_-]+`: tmux turns `.` and `:` into `_`, after which the name no longer finds the session. `tmux` is not installed system-wide: when it is not on `PATH`, the script asks `shell.nix` for its path (`nix-shell --run 'command -v tmux'`) and runs that binary from its own environment. It does not run itself inside `nix-shell`: a tmux server started there keeps nix-shell's `TMPDIR`, which is deleted when that nix-shell exits, and every `nix-shell` started in the session then fails (seen on 17 December 2026). It needs `shell.nix` and `run.sh`. If the session exists (`tmux has-session -t "=<name>"`, exact name), it attaches to it and starts nothing, unless the session was created in another folder (`#{session_path}`, read with `list-sessions`): it then stops and suggests `MC_SESSION`. The folder is taken with `pwd -P`, so that a path through a symbolic link still matches the session's. Otherwise it stops unless `eula.txt` has a line `eula=true` (any case, Windows line ends allowed) (the server would exit at once and the loop restart it every 10 seconds), builds `shell.nix`'s `inputDerivation` with `nix-build --out-link .nix-gc-root`, then creates the session with `-e TMPDIR=<this environment's, or /tmp>` (a tmux server already running may hold the `TMPDIR` of a nix-shell long gone, which would make every `nix-shell` in the session fail); it stops if that fails. The session's first window, `minecraft`, runs `start.sh --server-loop <session> <path of tmux>`. The script then adds a window `playit` (`nix-shell shell.nix --run 'playit --socket-path $XDG_RUNTIME_DIR/playit-<session>.sock'`, `/tmp` when that variable is unset) unless `PLAYIT=0`, then one window per file of `start.d/` that is a regular executable file and does not end in `~`, named after it and started in the server folder. The `playit` and `start.d/` windows run their program through a small `bash -c` wrapper (`held`) that, once the program ends, prints its exit status and waits for Enter, so an error stays readable. `remain-on-exit`, set after the window was created, left only `Pane is dead (status 3)` for a script that failed at once (seen on 17 December 2026). It selects `minecraft` and attaches (`switch-client` when already inside tmux).
- **`--server-loop`** (inside the session). A loop: it creates `.server_running`, runs `nix-shell shell.nix --run './run.sh nogui'` under `systemd-inhibit --what=idle:sleep:handle-lid-switch` when that command exists, removes the marker, then: if `.sleep_stop` exists, removes it and stops; if `.auto_restart` exists, removes it and restarts at once; otherwise, if the server ran 30 seconds or more, asks `Restart the server? (Y/n)` with a 10-second timeout and restarts unless the answer is `n` or `N`, or `Ctrl+C` is typed at the question; if it ran less, asks `Restart it? (y/N)` with no timeout and restarts only on `y` or `Y`, so that a server failing at once (a port in use, a wrong option) is not restarted every 10 seconds. When the loop ends it kills the session, which ends the other windows too. Its `EXIT` trap removes `.server_running`; `INT` has a handler that only sets a flag (not an ignore, which Java would inherit), so `Ctrl+C` reaches Java and the loop goes on to the question once Java has exited; the flag is cleared just before the question, and set again by a `Ctrl+C` typed at it, which then stops the loop instead of counting as an empty answer. Minecraft 26.4 then exits with code 130 and writes `level.dat`, but logs none of the `Stopping server` and `Saving worlds` lines that `stop` logs; `stop` is the way the user page gives.

## Who depends on it

[`scripts/setup_minecraft_server.py`](../scripts/setup_minecraft_server.py.md) copies it to `start.sh`, mode `0755`, and never replaces an existing one. It runs `run.sh` and the programs of [`minecraft-server-kit.nix`](minecraft-server-kit.nix.md).

## How to change it safely

- Keep the session name `mc` by default and the three marker files: scripts outside this repository use them.
- [`bot.sh`](minecraft-bot/bot.sh.md) recognises the wrapper `held` by the fourth word of its command line; keep them in step.
- Programs of `start.d/` receive `SIGHUP` when the loop ends and kills the session. The [Discord bot](minecraft-bot/mc_bot.py.md) handles it to finish its work.
- Keep the `=` before session names in `tmux -t`: without it, `mc` also matches a session called `mctest`.
- A copy already in a server folder is not updated by a change here.
- To test a change, run servers in new scratch folders, never in a real server folder, with another session name (`MC_SESSION=mctest`) and a separate tmux server (`TMUX_TMPDIR`), and never on 25565/25575, which a real server on the machine may use. The tests take the first free pair of ports from 25566/25576 upwards (25567/25577, and so on), checked before each test, since other projects can use them too; the pair goes into the test folder's `server.properties` (`server-port`, `rcon.port`) before its first start, and into the `-P` of `mcrcon`.
- Delete the test servers at the end of the work ([maintenance](../../maintenance.md#clean-up-at-the-end-of-a-piece-of-work)).

## Known traps

- Tools that type into the console with `tmux send-keys -t mc` reach the *active* window: the script selects `minecraft` before attaching, but a user who stays on another window redirects them. Naming the window (`-t mc:minecraft`) avoids it.
- A window named after a file keeps its dot (`bot.sh`), and tmux reads `mc:bot.sh` as window `bot`, pane `sh` (`can't find pane: sh`, seen on 17 December 2026): target such a window by its number.
- The Playit socket is per session and per account; the former kit used `/tmp/playit.sock`, shared by every account ([status](../../status.md#not-verified)).
- `.nix-gc-root` is there because `nix-shell` registers no garbage-collector root. Files that running processes use are protected anyway (they appear as `{censored}` runtime roots in `nix-store --gc --print-roots`), but the rest of `shell.nix`'s environment would go with the weekly `nix.gc`, and the next start would download it again, or fail offline.
- All servers created by the script use ports 25565 and 25575; a second server running at the same time needs other ports in its `server.properties`.
