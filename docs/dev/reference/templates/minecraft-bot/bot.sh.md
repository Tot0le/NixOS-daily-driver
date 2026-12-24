# `templates/minecraft-bot/bot.sh`

*Back to the [reference index](../../README.md). Written from reading `templates/minecraft-bot/bot.sh` and [`minecraft-server-start.sh`](../minecraft-server-start.sh.md).*

## What it is for

The launcher of the Discord bot, copied to `start.d/bot.sh` of a server: `start.sh` runs it with the server, and it can be run by hand.

## What it reads and what it produces

It runs [`bot/mc_bot.py`](mc_bot.py.md) from the server folder, inside `nix-shell -p 'python3.withPackages (ps: [ ps.discordpy ])'`, so servers without a bot never download Python. `exec` makes the bot the window's own program, which is how it receives the signals of tmux.

When `bot/bot_config.json` contains `"start_with_server": false` and `start.sh` started it, it ends the window instead. It recognises `start.sh` by its parent process: the wrapper `held`, which keeps a window open once its program has ended, is `bash -c <text> held <program>`. Killing that wrapper closes the window. Run by hand, it has another parent and always starts the bot.

## Who depends on it

[`setup-minecraft-server --bot`](../../scripts/setup_minecraft_server.py.md) copies it, mode `0755`.

## How to change it safely

If the wrapper `held` of `start.sh` changes, the test on `parent[3]` must follow: otherwise the bot starts in spite of the setting. The [tests](../../tests/minecraft-bot.md) use a copy of that command line.

## Known traps

- The setting is read with `grep`, since no Python is there yet: it must stay written as `"start_with_server": false`, which is what JSON gives.
- The weekly cleanup of the Nix store may remove Python and `discord.py`; the next start downloads them again.
