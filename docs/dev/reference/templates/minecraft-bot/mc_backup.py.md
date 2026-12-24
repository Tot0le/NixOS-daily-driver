# `templates/minecraft-bot/mc_backup.py`

*Back to the [reference index](../../README.md). Written from reading `templates/minecraft-bot/mc_backup.py` and [`mc_bot.py`](mc_bot.py.md). For users: [back up](../../../../user/minecraft-bot.md#back-up) and [restore](../../../../user/minecraft-bot.md#restore).*

## What it is for

It makes the backups of the Discord bot, and lists, restores and removes them from the command line. It also tells whether the server runs. Standard library only, and it never reads the bot's settings, so it can be tested and used without a token.

## What it reads and what it produces

**Layout.** Backups go to `<parent of the server>/backup/<server>_backups/`:

- `<server>_backup_<date>/`: the server without `logs/`, `libraries/`, marker files, `*.tmp`, and the `.jar` files of the root, of `mods/` and of `mods_*/`. It holds `mods_list.json` (name, size and SHA-256 of each jar) and `backup_info.json` (loader and version, whether the world was paused, whether it may have changed).
- `mods_<start>/`, renamed `mods_<start>_to_<end>/` once the mods change: the jars of one period. A jar identical to the previous period's is a hard link to it, never to the server's own file; any other is copied. Archived jars are read-only.

A backup finds its mods folder by content (`set_id`, a hash of the names and SHA-256), never by name.

**Never half-done.** Everything is prepared under `.<name>.partial` and renamed at the end; the mods folder is published before the backup that refers to it. A `flock` on `.lock` allows one operation at a time.

**Pause.** On a running server: marker `.backup_save_off`, `save-off`, `save-all flush`, copy, then `save-on` in every case. If the bot dies in between, the marker makes the next one send `save-on`. The state is read again after the copy: a server that started, stopped or restarted meanwhile marks the backup as possibly changed.

**State.** `probe_state` asks the kernel (`F_GETLK`) which process locks the `session.lock` of any world of the folder: Java holds that lock as long as the world is open. `level-name` alone would not do, since it may already name the world of the next start. Without a lock, `java_process` looks in `/proc` for a `java` running in the server's folder: it covers the time before the world is open, the end of a stop, and Minecraft before 1.16, which locks nothing. Without either, the server is *starting* if `.server_running` is newer than the last opening of the world, for at most `START_LIMIT` (15 minutes), so a marker left by a crash does not count forever.

**Commands.** `list`, `restore <backup> <new folder>` and `remove <backup> [--yes]`, with `--server` for another server folder. `restore` only writes to a new or empty folder, and exits with 2 if a jar is missing or damaged. `remove` keeps a mods folder that another backup uses, the current one, and all of them if a backup cannot be read. `list` also shows backups next to the server and in `backups/`, where an older version put them.

## Who depends on it

[`mc_bot.py`](mc_bot.py.md) imports it, and does not start without it.

## How to change it safely

Run the [tests](../../tests/minecraft-bot.md), which kill the program at every disk operation of a backup. Never link to a file of the server: editing it in place would change the archive.

## Known traps

- `save-off` does not stop everything: on Vanilla 26.4.1, `level.dat` and a few small files (weather, clocks, points of interest) were still written; blocks and entities were not.
- Mods may write their own files at any time, paused or not.
- A backup contains `bot_config.json` and `server.properties`, with their secrets.
