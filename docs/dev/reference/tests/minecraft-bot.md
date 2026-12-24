# `tests/minecraft-bot/`

*Back to the [reference index](../README.md). Written from reading `tests/minecraft-bot/`.*

## What it is for

The tests of the [Discord bot](../templates/minecraft-bot/mc_bot.py.md) and of its [backups](../templates/minecraft-bot/mc_backup.py.md). They need Python 3 and nothing else: no Discord, token, Minecraft or `tmux`.

```bash
python3 -B tests/minecraft-bot/test_mc_backup.py
python3 -B tests/minecraft-bot/test_mc_bot.py
```

## What it contains

- `test_mc_backup.py`: mods folders, pause, server state, interruption, restore and removal, with small fake jars. One test kills a backup at every disk operation.
- `test_mc_bot.py`: settings, shell, commands and log lines with the bot loaded as a module; then the bot as a real program in a terminal that is closed under it, as tmux does.
- `discord_stub/discord.py`: replaces discord.py. With `FAKE_DISCORD=<folder>`, the files of `inbox/` are the owner's messages, and `outbox` receives what the bot sends.

## How to change it safely

- Never put a real token, Discord ID or server name in a test.
- `systemctl` is replaced by a script placed first on `PATH`. Keep it that way for anything that reaches a power-off: the real one would turn the machine off.
- Everything is written in temporary folders.

## Known traps

They do not show how the real Discord or a real Minecraft behaves: what was tried with a real server is in the [status page](../../status.md).
