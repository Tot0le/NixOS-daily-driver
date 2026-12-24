# `templates/minecraft-bot/mc_bot.py`

*Back to the [reference index](../../README.md). Written from reading `mc_bot.py`, `locales/*.json` and `bot_config.example.json` in `templates/minecraft-bot/`, [`mc_backup.py`](mc_backup.py.md), [`bot.sh`](bot.sh.md) and [`minecraft-server-start.sh`](../minecraft-server-start.sh.md). For users: [control a Minecraft server from Discord](../../../../user/minecraft-bot.md).*

## What it is for

The Discord bot of one Minecraft server: a status message, a bridge between a channel and the game chat, and commands for the owner.

## What it reads and what it produces

**Place.** [`setup-minecraft-server --bot`](../../scripts/setup_minecraft_server.py.md) copies it to `<server>/bot/`. `mc_backup.find_server_dir` takes the parent folder when the file is in a folder called `bot`, otherwise the file's own folder, so a bot kept directly in the server folder works too.

**Same machine.** It reads `logs/latest.log`, `server.properties` and the marker files, asks the kernel who locks `world/session.lock`, creates `.sleep_stop` and `.auto_restart` for the launch script, and talks to RCON on the machine itself: `127.0.0.1`, or `server-ip` when `server.properties` sets it. It cannot run on another machine than the server.

**Settings.** `load_config` reads `bot_config.json`, next to the file, into the frozen dataclass `Config`. It reports every problem at once, by key, without printing any value, and the program stops there. `enable_shell`, `enable_poweroff` and `start_with_server` must be real booleans: the text `"false"` would count as true. A file other accounts may read gets a warning. `rcon_port` and `rcon_password`, used by older versions, are ignored with a notice: port and password come from `server.properties` at each connection.

**Texts.** `Translator` reads `locales/<language>.json`, then `en.json` for a missing key.

**State.** `.bot_state.json`, in the server folder: the ID of the status message, the maintenance and sleep modes, the address set by hand and the last one Playit gave, the wrong passwords, and the MOTD to put back after `!maintenance off`, in the escaped form of `server.properties`. `save_state` writes a temporary file, then renames it over the old one, so the file is never half-written. The bot never writes `bot_config.json`.

**Address.** `shown_address` gives the address of the status message and of `!status`. The mode is `auto` until the owner chooses: the address then comes from Playit ([`mc_playit.py`](mc_playit.py.md)), asked when the bot starts and every minute, for the tunnel that leads to `server-port`. `!address <address>` sets one by hand, which comes first; `parse_address` checks its form: IPv4, IPv6 (in brackets when there is a port) or a name with at least one dot, in ASCII, and a port from 1 to 65535. Playit's answers go through the same check. Nothing is said in Discord when Playit does not answer: the last known address stays.

**Who may do what.** `on_message` runs commands only for `owner_id` in `cmd_channel_id`. Any member can write in the chat channel, which is relayed with `tellraw`. The client is created with `AllowedMentions.none()`, so a player typing `@everyone` notifies nobody.

**Password.** `ask_password` guards `!stop`, `!restart`, `!sleep`, `!shutdown`, `!backup`, `!fixschem` and `!begin`: a stolen Discord account must not be enough to stop the server, fill the disk, power the machine off, replace files or open a shell. A command that has nothing to do (server already stopped) says so without asking. It asks for `shell_password` each time, whatever `enable_shell` says, deletes the answer, and refuses when no password is set. A failure is written to `.bot_state.json` (`password_guard`) before the comparison and taken back on success, so that stopping the bot gives no free attempt; if it cannot be written, no password is accepted. After `PASSWORD_ATTEMPTS` (5) failures in a row, all commands together, none is accepted for `PASSWORD_BLOCK_SECONDS` (15 minutes), which a restart does not shorten. The question names the command. Two commands that ask at the same time cancel each other, since one of them may come from a thief who waits for the owner's password. For `LATE_PASSWORD_SECONDS` after a question that got no answer, `on_message` deletes every message of the owner that is not a command, without comparing it: deleting only the right password would let a thief guess without limit. What could have changed meanwhile (a power-off, a backup) is checked again afterwards.

**Schematics.** `!fixschem` replaces each damaged `.nbt` of `schematics/uploaded/<player>/` with the closest healthy one of the same series, that is, with the same letters before the first number. Its argument is the name of one folder, not a path. `schematics/uploaded` must be inside the server, links followed; below it, no link is followed at all, whether a folder, a damaged file or a replacement. `replace_schematic` prepares the new file, gives the damaged one a second name (`.broken`, then `.broken_2`, never a name already taken), checks that it has not changed meanwhile, and only then puts the new one in place, in one step. A file or folder that cannot be read is reported, not taken for a damaged one; so is a file larger than `MAX_SCHEMATIC_SIZE` once decompressed, or written in the last `UPLOAD_SECONDS`. If the bot is killed in the middle, a `.fixschem-*.tmp` file can stay, which can be deleted.

**Log.** `parse_log_line` turns a line into a `LogEvent`. It accepts `[time] [thread/INFO]: text` (Vanilla, Paper, Fabric) and the same with a logger name (Forge, NeoForge), and looks for chat first, so that what a player types is never taken for a server message. A death is any other line that starts with the name of a connected player, minus `NOT_A_DEATH`: mods write their own texts.

**Shell.** `shell_command_slot` guards every shell command: it refuses them when `enable_shell` is false or no session is open, and counts the running ones. `expire_shell` closes the session after `shell_timeout_minutes`; the delay restarts at the end of each command and does not run during one. Each command has its own limit of 30 seconds.

**Power-off.** `!shutdown` and `!sleep … --shutdown` need `enable_poweroff`. `stop_and_power_off` waits for backups, stops the server, sends the last messages, checks the server and the backups once more, then runs `systemctl --no-ask-password poweroff`; a refusal is reported in Discord. A message that Discord does not take, or a state that cannot be saved, does not stop it. Meanwhile, `!restart`, `!backup` and `!begin` are refused, for 5 more minutes once `systemctl` has accepted. `stop_and_wait` sends `stop`, again if it did not get through, and waits up to 5 minutes for the world to be released; if it is not, nothing is powered off and the owner is told.

**Stop or restart.** `request_stop` creates `.sleep_stop` or `.auto_restart` for the launch script, and removes the other one: the last request wins. It takes the file back only if the request could not be sent; a `stop` sent whose answer is lost is obeyed all the same.

**Players.** `get_player_info` returns `None` when the server runs but does not answer. Unknown is never treated as empty: the sleep mode then behaves as if someone were playing. It never stops the server during a backup: it counts the players again afterwards. `!reload` is refused while it is active, since the new program would not know about it.

**End of the session.** When the server stops for good, `start.sh` runs `tmux kill-session`, and the bot started from `start.d/` receives `SIGHUP`, whose default action would kill it in the middle of a backup or before a power-off. `main` handles it like `SIGTERM`: it lets go of the terminal, then `finish_work` waits until `pending_work` is zero, writes the last status and disconnects. Work that must not be cut runs inside `async with must_finish()`.

**One bot per server.** `take_instance_lock` holds a `flock` on `.bot.lock`. A second bot exits with a message, except when the file says `closing`: the former bot is then finishing its work, and the new one waits for it.

## Who depends on it

[`bot.sh`](bot.sh.md) starts it. [`setup_minecraft_server.py`](../../scripts/setup_minecraft_server.py.md) copies it with `locales/` and `bot_config.example.json`, and creates `bot_config.json` from the latter.

## How to change it safely

- Never commit a `bot_config.json`: `.gitignore` excludes it, with `.bot_state.json`. Tests use a fake token.
- A new command is a `handle_xxx` function and a line in `COMMAND_REGISTRY`; if it can stop the server, fill the disk, power off, replace files or run something, it calls `ask_password` first; its texts go into both `locales/` files, with the same placeholders.
- A new setting goes into `Config`, `load_config`, `bot_config.example.json` and the [user page](../../../../user/minecraft-bot.md#3-fill-in-the-settings).
- Anything that must survive the end of the tmux session goes inside `must_finish()`.
- Run the [tests](../../tests/minecraft-bot.md). They never need Discord, a token or a server.
- A copy already in a server folder is not updated by a change here.

## Known traps

- While the server stops, no RCON query must be sent: the RCON thread would wait for the server thread and Java would not exit. `send_server_command` refuses to send anything while `get_server_state().stopping` is true.
- discord.py reconnects by itself, but not when the first connection fails: `connect_to_discord` retries. Closing the client does not interrupt its waits, so `main` cancels that task.
- `tmux` is not used, on purpose: programs of `start.d/` do not have it on `PATH`.
- Never tell, outside `ask_password`, whether a text is the password, not even by a different behaviour: only that function counts the attempts.
- The password goes through Discord: whoever reads the channel at that moment sees it.
- Tests that reach `stop_and_power_off` must put a fake `systemctl` first on `PATH`.
- `run_sleep_mode` is still one long function, and the program keeps its state in module variables; splitting it is left for later.
