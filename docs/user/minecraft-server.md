# Run a Minecraft server

*Before: [what is installed](installed.md). How to create a Minecraft server folder with `setup-minecraft-server`, start it, stop it, and add your own programs next to it. The technical details are on the [reference page](../dev/reference/scripts/setup_minecraft_server.py.md).*

You need the `setup-minecraft-server` feature in your own `~/.config/home-manager/flake.nix` (`grep minecraft ~/.config/home-manager/flake.nix` shows whether it is there; [add software](add-software.md#remove-or-add-a-feature-or-an-application) explains how to add it).

## Commands at a glance

Typed in a terminal, in the server folder:

| Command | What it does |
|---|---|
| `setup-minecraft-server` | Creates a server in this folder, by asking a few questions ([details](#create-a-server)) |
| `setup-minecraft-server --help` | Lists every option |
| `setup-minecraft-server --bot` | Adds the Discord bot ([details](minecraft-bot.md)) |
| `setup-minecraft-server --repair --java 21` | Adds the missing kit files to an existing server, without replacing any ([details](#if-the-folder-already-holds-a-server)) |
| `./start.sh` | Starts the server, or brings you back to its console if it runs ([details](#start-the-server)) |
| `PLAYIT=0 ./start.sh` | Starts the server without Playit |
| `MC_SESSION=other ./start.sh` | The same as `./start.sh`, for a second server running at the same time, which needs its own ports ([details](#start-the-server)) |
| **Ctrl+B then D**, in the console | Leaves the console without stopping the server |
| `stop`, in the console | Saves the world and stops the server; answer `n` when asked whether to restart it, or it starts again after 10 seconds ([details](#stop-the-server)) |

## Create a server

Make an empty folder, go into it, and run the command:

```bash
mkdir -p ~/servers/my-server
cd ~/servers/my-server
setup-minecraft-server
```

It asks, in this order:

1. **The server type**: Vanilla (Mojang's own server), Paper (faster, runs plugins), Fabric, Forge or NeoForge (run mods).
2. **The Minecraft version.** Only the versions that this server type supports are listed. Press Enter for the newest one that has a stable release (with `--unstable`, snapshots and test versions are listed too, and Enter takes the newest of all, except for Paper, where it still takes the newest one with a stable build).
3. **The version of the server type** (for example the Paper build or the NeoForge version). Press Enter for the newest stable one.
4. **The memory** the server may use at most (`-Xmx`). The default is a quarter of the machine's memory, at least 1G and at most 4G. A server and a game client on the same machine share its memory: do not give the server more than you can spare ([the machine freezes](troubleshooting.md#the-machine-freezes)).
5. **The Minecraft EULA** ([read it](https://aka.ms/MinecraftEULA)). The server only starts once you accept it. If you say no, the folder is still created, `./start.sh` refuses to start, and you can accept later by writing `eula=true` in `eula.txt`.

You can also give the answers on the command line, which skips those questions:

```bash
setup-minecraft-server --loader neoforge --mc 1.21.1 --xmx 6G
```

`setup-minecraft-server --help` lists every option.

The command downloads from the official sites, and checks each file it downloads itself against the checksum that site publishes; if one does not match, it stops and deletes it. The Fabric, Forge and NeoForge installers then download their own libraries; this command does not check those. It picks the right Java version by itself, from what Mojang says each Minecraft version needs.

### What the folder contains afterwards

| File | What it is |
|---|---|
| `start.sh` | Starts the server. This is the file you run. |
| `run.sh` | Starts Java with the server. `start.sh` runs it for you. |
| `shell.nix` | Gives `start.sh` the right Java, `tmux`, Playit and `mcrcon`. Same file for every server. |
| `minecraft-kit.json` | What was installed: server type, versions, and the Java version (`"java": 21`). Change that number to use another Java. Going down to 8 also needs a new `run.sh`, since Java 8 cannot read `@user_jvm_args.txt`. |
| `user_jvm_args.txt` | Java options. `-Xmx4G` is the memory limit; change it here. |
| `server.properties` | The server settings (port, game mode, ...). The server adds the missing ones the first time it starts. |
| `eula.txt` | Whether you accepted the EULA. |
| `start.d/` | Programs that start with the server ([below](#add-a-program-that-starts-with-the-server)). Empty at first. |
| `.nix-gc-root` | Created by `start.sh`: a link that keeps the Java, `tmux`, Playit and `mcrcon` of this server through the weekly cleanup of the Nix store, so a start does not have to download them again. |

### If the folder already holds a server

The command never touches an existing server: it installs only into an empty folder, or one holding nothing but a `start.d/` folder and copies of this version's `shell.nix` and `start.sh`. As soon as there is anything else (a world, a `server.properties`, a `run.sh`...), it installs nothing. A `shell.nix` or `start.sh` from an older version of this command also stops it: move them away first. It only offers to add the kit files that are missing (`shell.nix`, `start.sh`, `start.d/`), and never replaces one that is there. Without a `minecraft-kit.json`, give the Java version yourself:

```bash
setup-minecraft-server --repair --java 21
```

## Start the server

```bash
./start.sh
```

The server runs inside `tmux`, a program that keeps it running even when you close the terminal. You see the server console, where you can type server commands (`list`, `op <name>`, `stop`...). The session is called `mc`. Inside it, each program has its own tab, called a *window*:

- **Ctrl+B then D** leaves the console without stopping the server (*detach*).
- **`./start.sh`** again brings you back to it. If the server is already running, it is not started a second time.
- If you started the server under another name (`MC_SESSION=other ./start.sh`, explained below), give the same name to come back to it: `MC_SESSION=other ./start.sh`. Without it, `start.sh` looks for `mc`, does not find it, and tries to start the server a second time.
- **Ctrl+B then a number**, or **Ctrl+B then N / P**, switches between windows: `minecraft` (the first one), `playit`, and one per program of `start.d/`.

A session belongs to one server folder: if `mc` is already used by the server of another folder, `./start.sh` says so and starts nothing. To run two servers at once, the second one needs its own ports: in its `server.properties`, change `server-port` (for example to 25566) and `rcon.port` (for example to 25576, and the same number after `-P` in the `mcrcon` command below), then give its session another name, made of letters, digits, `_` and `-` only: `MC_SESSION=other ./start.sh`. Players on the local network can only reach the second server if its port is opened too, which only the administrator can do.

## Stop the server

Type `stop` in the server console (rather than pressing Ctrl+C, which stops the server without showing what it saves). The server saves the world and stops; `start.sh` then asks whether to restart it, and restarts by itself after 10 seconds unless you answer `n` or press Ctrl+C. If the server stopped less than 30 seconds after starting, something is wrong (a port already in use, a wrong setting...): `start.sh` then waits for your answer, without restarting by itself, and stops unless you answer `y`. Answering `n` closes the whole session, including the programs of `start.d/` and Playit.

Without opening the console, the same `stop` can be sent over RCON, the remote-console protocol the server listens to on port 25575:

```bash
MCRCON_PASS="$(sed -n 's/^rcon\.password=//p' server.properties)" nix-shell --run 'mcrcon -H 127.0.0.1 -P 25575 stop'
```

`start.sh` then asks whether to restart, as above.

The RCON password is in `server.properties`, generated when the folder was created. **Never open port 25575**: neither in the firewall, nor in Playit. Whoever reaches it with the password controls the server. Only port 25565, the game port, is meant for players.

## Play with friends

- **On the same network**: port 25565 is open on this machine, so friends connect to its address.
- **From elsewhere**: the `playit` window runs [Playit](https://playit.gg) (this window has not been tried with this kit yet: [status](../dev/status.md#not-verified)), which makes the server reachable from the internet without opening anything on your router. Linking it to your Playit account and creating the tunnel are explained in [Playit's documentation](https://playit.gg/support/); the tunnel goes to port 25565, and nothing ever goes to 25575. If you do not use Playit, start with `PLAYIT=0 ./start.sh`.

## Control the server from Discord

`setup-minecraft-server --bot` adds a Discord bot to a new or existing server: status, link with the game chat, stop, restart, backups. See [control a Minecraft server from Discord](minecraft-bot.md).

## Add a program that starts with the server

The `start.d/` folder is for programs that should run next to the server, such as [the Discord bot](minecraft-bot.md) or one of your own. It works like this:

- Put a script in `start.d/` and make it executable (`chmod +x start.d/bot.sh`).
- Each time `./start.sh` opens the session, every executable script of `start.d/` gets its own window, named after the file, and starts in the server folder.
- It keeps running when the server restarts, and stops when the session closes.
- To disable it without deleting it, make it non-executable: `chmod -x start.d/bot.sh`.
- When it stops, its window stays open with the message `exited with status N` under its last output, so an error can be read; press Enter to close the window.

A program that needs something the kit does not give, such as Python with `discord.py`, asks for it in its own first lines. This launcher, saved as `start.d/bot.sh`, starts a bot kept in `bot/bot.py`:

```bash
#!/usr/bin/env nix-shell
#!nix-shell -i bash -p "python3.withPackages (ps: [ ps.discordpy ])"
exec python3 ./bot/bot.py
```

The first time, Nix downloads Python and `discord.py` into the local Nix store; the weekly cleanup of that store may remove them, and the next start then downloads them again. That way, servers without a bot get no Python at all.

A bot can ask `start.sh` to restart the server right away by creating the file `.auto_restart` and then stopping the server. While the server runs, the file `.server_running` exists.

### `sleep_mode.sh` and other scripts you run yourself

A script that you start by hand when you need it, like a `sleep_mode.sh` that stops an empty server, stays in the server folder itself, not in `start.d/`: `start.sh` never starts it. Such a script can ask `start.sh` not to restart the server by creating `.sleep_stop` before stopping it. If it types commands into the console with `tmux send-keys`, it should name the window, `-t mc:minecraft`, and not only the session, `-t mc`: otherwise the keys go to whichever window is open.

`tmux` is not installed on the system: it only exists in the server's `shell.nix`. A script that calls it, or a command you type yourself, must therefore go through `nix-shell`, from the server folder:

```bash
nix-shell --run 'tmux send-keys -t mc:minecraft "say Hello" Enter'
nix-shell --run ./sleep_mode.sh
```

Without `nix-shell`, the answer is `tmux: command not found`.

## Back up the world

Stop the server, then copy its folder (or at least `world/`) elsewhere. A copy made while the server runs can be incomplete. With the Discord bot, `!backup` does it for you, also while the server runs ([back up](minecraft-bot.md#back-up)).

### Send a copy to another computer at every start

A copy on the same disk does not survive that disk. This recipe sends one each time the PC starts, encrypted, with [restic](https://restic.net), to a Linux computer you can reach over SSH. You need to be an administrator of this machine. What has been tried, and what has not, is in [status](../dev/status.md#not-verified). Replace `alice` and `my-server` with your own names.

**1. An account that holds nothing else, on the other computer.** Whoever has the key can write and delete everything in that account, so do not reuse one that matters.

**2. A key for this use only.** On this machine:

```bash
ssh-keygen -t ed25519 -N '' -f ~/.ssh/minecraft-backup
cat ~/.ssh/minecraft-backup.pub
```

On the other computer, add one line to `~/.ssh/authorized_keys` of that account, with the text that `cat` printed at the end. The start of the line limits the key to file transfers: it opens no terminal there.

```text
restrict,command="internal-sftp" ssh-ed25519 AAAA...
```

**3. Its address.** In `~/.ssh/config` on this machine, and not in this repository, which is public:

```text
Host minecraft-backup
  HostName <address of the other computer>
  User <the account>
  IdentityFile ~/.ssh/minecraft-backup
  IdentitiesOnly yes
```

Run `sftp minecraft-backup` once, accept the computer's key after checking it, then type `exit`. The automatic copy cannot answer that question for you.

**4. The password that encrypts the copies.**

```bash
mkdir -p -m 700 ~/.config/restic
(umask 077; head -c 32 /dev/urandom | base64 > ~/.config/restic/my-server)
cat ~/.config/restic/my-server
```

**Save this password now somewhere other than this PC**: a password manager, or on paper. The copies cannot be read without it, by anyone. If its only copy is on the PC, it is lost with the PC, and the backups with it. Keep the address and the account name next to it.

**5. The automatic copy.** This configuration has a module for it, [`minecraft-backup`](../dev/reference/modules/minecraft-backup.nix.md): you only say what to copy, and where. In `hosts/<machine>/default.nix`, add it to the `imports` list:

```nix
    ../../modules/minecraft-backup.nix
```

and below, next to the other settings:

```nix
  services.minecraftBackup = {
    enable = true;
    user = "alice";
    folder = "/home/alice/servers/my-server";
    # The name chosen in step 3
    host = "minecraft-backup";
    remoteFolder = "backups/my-server";
    sshKey = "/home/alice/.ssh/minecraft-backup";
    passwordFile = "/home/alice/.config/restic/my-server";
    # In days: the last copy of each of the last 7 days that have one.
    # Without this line, 2 days
    keep = 7;
  };
```

If the `server-port` of your `server.properties` is not `25565`, add `port = <your port>;`: this is how the copy knows that the server is running. A single server per machine can be copied this way.

The copy starts about one minute after the PC, at no fixed hour. It leaves out `logs` and `crash-reports`, and makes no new copy when the server has not changed. What you play after it is copied at the next start of the PC.

The copy is tried once per start. If the server is already running, it is skipped; if the other computer cannot be reached, it fails. In both cases nothing tries again before the next start of the PC: to make the copy sooner, stop the server and use the first command below. The server is only looked for before the copy begins: starting it during the copy does not stop the copy, which can then be incomplete. Wait until the copy is over before you start the server: `systemctl is-active restic-backups-minecraft` prints `activating` while it runs.

`keep` counts days, not copies: if the PC starts several times in a day, only the last copy of that day stays, and days without a copy do not count. Until `keep` different days have a copy, the very first one is kept as well.

Stop the server, build, then activate (`nixos-rebuild build`, then `sudo nixos-rebuild switch`, both with `--flake /etc/nixos#<machine>`). Activating may already start a first copy. Start one by hand in any case, which waits for the one under way, if any:

```bash
sudo systemctl start restic-backups-minecraft
systemctl status restic-backups-minecraft
restic-minecraft snapshots
```

Nothing warns you when a copy fails: run the last command from time to time, and look at the date.

If you rename the machine later, run `restic-minecraft rewrite --new-host <new name> --forget` once: otherwise the copies made under the old name are never deleted ([why](../dev/reference/modules/minecraft-backup.nix.md#known-traps)).

### Restore from the other computer

**On this machine**, into a new folder, so that nothing is overwritten:

```bash
restic-minecraft restore latest --target ~/servers/my-server-restored
```

To take an older copy, replace `latest` with an identifier listed by `restic-minecraft snapshots`. Try it once before you need it.

**If the PC is dead**, its key and its password file are gone too. On any computer with restic:

1. Make a new key and allow it on the other computer, as in step 2, then describe it as in step 3.
2. Restore. restic asks for the password you saved elsewhere:

```bash
restic -r sftp:minecraft-backup:backups/my-server restore latest --target my-server
```

The folder contains the world, the settings and the server itself. On a machine with this configuration, `./start.sh` starts it.

## Official documentation

| Server type | Documentation |
|---|---|
| Vanilla | [Minecraft server on the Minecraft wiki](https://minecraft.wiki/w/Server), [EULA](https://aka.ms/MinecraftEULA) |
| Paper | <https://docs.papermc.io/paper/> |
| Fabric | <https://docs.fabricmc.net/> |
| Forge | <https://docs.minecraftforge.net/> |
| NeoForge | <https://docs.neoforged.net/> |
| Playit | <https://playit.gg/support/> |
