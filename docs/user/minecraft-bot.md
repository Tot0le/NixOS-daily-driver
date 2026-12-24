# Control a Minecraft server from Discord

*Before: [run a Minecraft server](minecraft-server.md). How to add the Discord bot to a server, set it up, back up and restore. The technical details are on the [reference page](../dev/reference/templates/minecraft-bot/mc_bot.py.md).*

The bot does three things:

- it keeps one message up to date with the state of the server and who is playing;
- it links a Discord channel with the game chat, in both directions;
- it lets you, and only you, control the server: stop, restart, back up...

**It must run on the same machine as the Minecraft server.** It reads the server's files and log, looks at the lock Minecraft puts on the world to know whether the server runs, and sends its commands over RCON on the machine itself (`127.0.0.1`). On another computer, none of that would work. Discord does not need to reach your machine: the bot connects to Discord, so there is no port to open.

## Commands at a glance

In a terminal, in the server folder:

| Command | What it does |
|---|---|
| `setup-minecraft-server --bot` | Adds the bot to the server |
| `./start.d/bot.sh` | Starts the bot by hand ([details](#start-the-bot)) |
| `python3 bot/mc_backup.py list` | Lists the backups |
| `python3 bot/mc_backup.py restore <backup> <folder>` | Rebuilds a server from a backup, in a new or empty folder ([details](#restore)) |
| `python3 bot/mc_backup.py remove <backup>` | Shows what would be deleted, and deletes nothing |
| `python3 bot/mc_backup.py remove <backup> --yes` | Deletes that backup, and its mods if no other backup needs them; the current mods folder is always kept |

In the commands channel on Discord ([details](#commands)):

| Command | Password | What it does |
|---|---|---|
| `!help` | no | Lists the commands |
| `!status` | no | Tells whether the server runs and who is playing |
| `!logs [n]` | no | Shows the last lines of the log (40 if you give no number) |
| `!address` | no | Shows the address players type, or changes it |
| `!maintenance on` / `off` | no | Shows or removes a maintenance message |
| `!sleepinfo on` / `off` | no | Shows or hides the sleep mode in the status |
| `!cancelsleep` | no | Cancels `!sleep` |
| `!reload` | no | Restarts the bot |
| `!stop` | **yes** | Stops the server |
| `!restart` | **yes** | Restarts the server |
| `!sleep [minutes]` | **yes** | Stops the server once it has been empty for that long |
| `!backup` | **yes** | Backs up the server |
| `!fixschem [player]` | **yes** | Repairs damaged schematics (Create mod) |
| `!shutdown` | **yes** | Stops the server and powers off the machine, if `enable_poweroff` is on |
| `!begin` | **yes** | Opens the remote shell, if `enable_shell` is on ([read this first](#the-remote-shell)) |
| `!cmd`, `!ls`, `!cat`, `!get`, `!put`, `!mkdir`, `!mv`, `!cp`, `!rm` | no, but only after `!begin` | Run a command or handle files on your machine |
| `!endcmd` | no | Closes the remote shell |

## 1. Add the bot to the server

In the server folder, new or existing:

```bash
setup-minecraft-server --bot
```

In an empty folder, this installs a server and the bot. In a folder that already holds a server, it only adds the bot. It never replaces a file, and never touches a `bot_config.json` that exists.

| File | What it is |
|---|---|
| `bot/bot_config.json` | Your settings, with the secret token. Only your account can read it. |
| `bot/mc_bot.py`, `bot/mc_backup.py`, `bot/mc_playit.py`, `bot/locales/` | The program and its texts. |
| `bot/bot_config.example.json` | The settings as they were at first, to look at. |
| `start.d/bot.sh` | Starts the bot. |

## 2. Create the bot on Discord

1. In Discord, turn on *Developer Mode* (User Settings, Advanced). It adds *Copy ID* to the right-click menus, which you need in step 3.
2. Open the [Discord developer portal](https://discord.com/developers/applications), create an application, then open its *Bot* page.
3. On that page, turn on **Message Content Intent**: without it, the bot cannot read messages. Then use *Reset Token* and copy the token. Discord shows it only once.
4. On the *OAuth2* page, tick `bot`, then these permissions: *View Channels*, *Send Messages*, *Manage Messages* (to pin its status and delete your password), *Embed Links*, *Attach Files*, *Read Message History*, *Add Reactions*. Open the address it gives you to invite the bot to your Discord server.
5. Create three text channels: one for the status, one for the chat, one for the commands. **Make the commands channel private**, open to you and the bot only.

**The token is the bot's password.** Whoever has it controls the bot. Never send it to anyone, and never put it in a Git repository. If it leaks, use *Reset Token* again: the old one stops working.

## 3. Fill in the settings

Open `bot/bot_config.json`. For each ID, right-click the channel, or your own name, and choose *Copy ID*.

| Setting | What it does | At first |
|---|---|---|
| `token` | The token of step 2 | to fill in |
| `status_channel_id`, `chat_channel_id`, `cmd_channel_id` | The three channels | to fill in |
| `owner_id` | You: the only person the bot obeys | to fill in |
| `language` | `"en"` or `"fr"` | `"en"` |
| `start_with_server` | Whether the bot starts with the server ([below](#start-the-bot)) | `true` |
| `enable_shell` | Commands on your machine from Discord ([read this first](#the-remote-shell)) | `false` |
| `shell_password` | The password that the bot asks before it stops, backs up or changes anything important ([below](#the-password)). Without it, those commands are refused | empty |
| `shell_timeout_minutes` | Closes the shell after this many minutes without a command | `10` |
| `playit_socket` | Where Playit listens, if not in a usual place ([below](#show-the-address-to-your-players)) | absent |
| `enable_poweroff` | Lets the bot power off the machine ([below](#power-off-the-machine)) | `false` |

`true`, `false` and numbers go without quotes. The RCON password is not asked for: the bot reads it in `server.properties`.

If something is missing, the bot does not start and says what to fill in. A change is taken into account when the bot restarts (`!reload`).

## Start the bot

With `start_with_server` on `true`, `./start.sh` starts the bot in its own window, next to the server. The bot stays when the server restarts, and ends when the server stops for good: with `!stop`, it sends its last message, then closes. **You can then no longer start the server from Discord**: run `./start.sh` on the machine.

With `false`, `./start.sh` does not start the bot, and opens no window for it. You start it yourself, in another terminal:

```bash
./start.d/bot.sh
```

It then lives its own life: it stays connected when the server is stopped, showing it offline, until you press Ctrl+C. This command starts the bot whatever the setting says.

The first start downloads Python and `discord.py`. Only one bot can run per server: a second one says so and stops.

## Commands

You type them in the commands channel. The bot ignores everyone else. 🔐 marks those that ask for [the password](#the-password).

| Command | What it does |
|---|---|
| `!status`, `!logs [n]` | State of the server, last lines of its log |
| `!address [address]` | Shows or sets the address players type ([below](#show-the-address-to-your-players)) |
| `!stop`, `!restart` 🔐 | Stops or restarts the server |
| `!backup` 🔐 | Backs up the server ([below](#back-up)) |
| `!shutdown` 🔐 | Stops the server and powers off the machine ([below](#power-off-the-machine)) |
| `!sleep [delay 1h30m] [minutes]` 🔐 | Stops the server once it has been empty for that long (10 minutes if you give nothing); `!cancelsleep` cancels |
| `!maintenance on` / `off` | Shows a maintenance message, then puts your own back |
| `!sleepinfo on` / `off` | Shows or hides the sleep mode in the status message |
| `!fixschem [player]` 🔐 | Repairs damaged schematics, of all players or of one (Create mod): each damaged `.nbt` file of `schematics/uploaded/` is replaced with the closest healthy one of the same series. The damaged one is kept next to it, as `<file>.broken`, and the bot says where. It never touches a file outside the server's folder, follows no link, and leaves alone a file written less than a minute ago, which may still be on its way |
| `!reload` | Restarts the bot, with its new settings or its new code (not while a sleep mode is active: `!cancelsleep` first) |
| `!help` | The whole list |

## The password

Your Discord account is what gives you access to the bot. So that a stolen account is not enough to stop your server, fill your disk or power off your machine, `!stop`, `!restart`, `!sleep`, `!shutdown`, `!backup`, `!fixschem` and `!begin` also ask for `shell_password`, **every time**:

1. type the command;
2. the bot asks for the password and **names the command it is for: check that it is yours**;
3. send the password as a message, within 30 seconds. The bot deletes your message. If it cannot, it tells you: delete it yourself, and give the bot the *Manage Messages* permission.

Choose a password of 12 characters or more that you use nowhere else, above all not on Discord. It does not turn the remote shell on: that is `enable_shell`.

- **Two of these commands at the same time cancel each other.** If you typed only one, someone else is using your account: do not send your password, and change your Discord password.
- **After 5 wrong passwords in a row**, all commands together, the bot accepts none for 15 minutes, even if it is restarted. A thief can block you that way again and again: you then have to act on the machine itself.
- A password sent too late is deleted too. For two minutes, the bot deletes every message that is not a command, whatever it says.
- If the disk is full, the bot cannot count the attempts, and refuses every password until there is room again. You can still stop the server from its console.

**What the password does not protect you from.** Someone who is reading your commands channel *while you type the password* sees it before the bot deletes it. If you think that your account was used by someone else, do not type it: change your Discord password first, then `shell_password`.

**The other commands ask for nothing.** Someone who has your Discord account can read the last lines of your server's log (which can hold the names and IP addresses of your players), change the address shown in the status, announce a false maintenance, cancel a sleep mode, restart the bot, or use a shell session that you left open. Protect your account with two-factor authentication, keep the commands channel private, and close your shell sessions with `!endcmd`.

## Show the address to your players

The status message can show what players must type in Minecraft, ready to copy.

**With Playit, there is nothing to do.** The bot asks the Playit program of your machine for the address of the tunnel that leads to your server (the `server-port` of `server.properties`), when it starts and then every minute. Tunnels to other ports, such as voice chat, are ignored. If Playit is stopped, the bot keeps the last address it knew.

**Without Playit**, or to show another address, set it yourself:

| Command | What it does |
|---|---|
| `!address` | Tells which address is shown, and where it comes from |
| `!address play.example.com` | Shows this one, whatever Playit says. It can be a name or an IP address, with a port if it is not the usual 25565: `203.0.113.7:25566` |
| `!address auto` | Goes back to Playit's |
| `!address off` | Shows no address |

**An address in the status does not prove that players can join.** For an address you typed, the bot only checks how it is written. For Playit's, it only knows that the tunnel is listed: a tunnel you disabled on Playit's website can still be listed. Ask a friend to try.

**Everyone who can see the status channel can see the address**, and anyone who has it can try to join. If you use Playit and do not want that, type `!address off`. In any case, turn on the whitelist, so that only the players you choose get in. In the server console:

```
whitelist on
whitelist add <player>
```

The bot looks for Playit where `start.sh` puts its socket (the file other programs talk to it through), then in `/tmp/playit.sock`. If yours is elsewhere, add its path to `bot_config.json`: `"playit_socket": "/path/to/playit.sock"`. The bot only accepts a Playit started by your own account.

## Back up

`!backup` asks for [the password](#the-password), then makes a copy of the server, running or not, in a folder next to it:

```
servers/
  my-server/
  backup/my-server_backups/
    my-server_backup_24dec26_15h00/     world and settings
    mods_2026-12-24/                    the mods, stored once
```

- If the server runs, the bot asks it to save and to stop writing during the copy. If that fails, or if the server starts or stops meanwhile, the backup is kept and the bot tells you it may be inconsistent.
- The mods are copied only when they change.
- It refuses to start if less than 10 GiB would stay free on the disk.
- If the server stops during a backup, the bot finishes the backup before closing.
- Old backups are never deleted by themselves.

**A backup contains `bot_config.json` and `server.properties`, with your token and passwords, and the address of your server.** Do not share it as it is.

The backups are on the same disk as the server. They protect you from a mistake, not from a broken disk: copy them elsewhere from time to time.

## Restore

From the server folder:

```bash
python3 bot/mc_backup.py list
python3 bot/mc_backup.py restore my-server_backup_24dec26_15h00 ~/servers/my-server-restored
```

The second folder must be new or empty: your current server is never overwritten. The command says which server type and version the backup needs. The server program itself is not in the backup: for Vanilla, Paper and Fabric, copy the `.jar` files and the `libraries/` folder from your current server, if its version is still the same; for Forge and NeoForge, install the version it shows. The restored server keeps the same ports and the same bot, so do not run both at once.

To delete a backup, `python3 bot/mc_backup.py remove <backup>` shows what would go, and deletes only with `--yes`. It keeps the mods another backup still needs.

## The remote shell

With `enable_shell` on `true`, `!begin` opens a session in which you type commands that run on your machine: `!cmd`, `!ls`, `!cat`, `!get`, `!put`, `!mkdir`, `!mv`, `!cp`, `!rm`.

**Think twice before turning it on.** These commands have the same rights as your account: they can read and delete all your files, not just the server's. Someone who takes over your Discord account *and* knows `shell_password` could do the same. Your password also passes through Discord in clear text ([the password](#the-password)).

If you do turn it on:

- protect your Discord account with two-factor authentication;
- close the session with `!endcmd` when you are done.

`!begin` makes a backup first, and stays closed if it fails. The session closes by itself after `shell_timeout_minutes` without a command; a command that is running is not cut by that. Separately, each command is limited to 30 seconds.

## Power off the machine

With `enable_poweroff` on `true`, `!shutdown` asks for [the password](#the-password), stops the server, waits until the world is saved, then powers off **the whole machine**, including what other people are doing on it and any other Minecraft server it runs. `!sleep 20 --shutdown` asks for it too, when you type it, and does the same once the server has been empty for 20 minutes. If the server has not stopped after 5 minutes, the machine stays on, so that the world is not damaged. If the machine refuses, for example because someone else is logged in, it stays on too. The bot tells you in both cases.

## Update the bot

The files in `bot/` belong to you and are never updated by themselves. To take a newer version, move the old program away, then add it again; your settings stay in place:

```bash
mkdir bot-old
mv bot/mc_bot.py bot/mc_backup.py bot/mc_playit.py bot/locales start.d/bot.sh bot-old/
setup-minecraft-server --bot
```

## When it does not work

| What you see | What to do |
|---|---|
| `This command needs a password` | Fill in `shell_password`, then `!reload` |
| `needs to be completed` | Fill in the settings it lists |
| `Discord refused the token` | Copy the token again, with *Reset Token* if needed |
| `Turn on "Message Content Intent"` | Step 2, point 3 |
| `A bot is already running for this server` | Use that one, or stop it first |
| `Discord cannot be reached` | Check the internet connection; the bot tries again every 30 seconds |
| `The server does not answer yet` | It is still starting: try again in a moment |
| The bot is connected but ignores you | Check `owner_id` and `cmd_channel_id` |
