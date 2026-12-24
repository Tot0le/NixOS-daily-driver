# `scripts/setup_minecraft_server.py`

*Back to the [reference index](../README.md). Written from reading `scripts/setup_minecraft_server.py`, `users/features/setup-minecraft-server.nix`, [`templates/minecraft-server-kit.nix`](../templates/minecraft-server-kit.nix.md) and [`templates/minecraft-server-start.sh`](../templates/minecraft-server-start.sh.md). For users: [run a Minecraft server](../../../user/minecraft-server.md).*

## What it is for

It creates a Minecraft server folder: it installs a Vanilla, Paper, Fabric, Forge or NeoForge server from the official sources, checks each file it downloads itself against the checksum its source publishes, and writes the files [`start.sh`](../templates/minecraft-server-start.sh.md) needs.

## Why it exists

It replaced `scripts/setup_minecraft_server.sh` on 17 December 2026. That script only chose a JDK from a fixed menu, copied `shell.nix` and `start.sh`, and assumed the server itself (with its `run.sh`) was installed by hand. It is Python, standard library only, because it reads JSON and Maven XML, sorts versions such as `26.1.2.130` against `26.1.2.130-beta`, and computes checksums, which shell and `jq` do poorly.

## What it reads and what it produces

**How it is installed.** `users/features/setup-minecraft-server.nix` builds the command `setup-minecraft-server` with `writeShellApplication`: it runs this file with nixpkgs' `python3 -I`, sets `SSL_CERT_FILE` to `cacert`'s bundle, and passes the templates as store paths in `MC_KIT_SHELL`, `MC_KIT_START` and `MC_KIT_BOT`. The command therefore uses the templates of the commit the account locked, not what `/etc/nixos` holds when it runs. Run straight from the repository, the script falls back to `../templates/` next to itself. `nix-shell` and `nix-instantiate` come from the system's `PATH`, so they match the running daemon.

**Sources.** Every request carries the User-Agent `setup-minecraft-server (NixOS configuration tool)`.

| Loader | Versions | Download and checksum |
|---|---|---|
| Vanilla | Mojang's `version_manifest_v2.json` (releases; snapshots with `--unstable`) | `downloads.server` of the version's JSON, SHA-1 |
| Paper | `fill.papermc.io/v3/projects/paper` and `.../versions/<v>/builds`; a build is stable when its `channel` is `STABLE` | `downloads."server:default"`, SHA-256 |
| Fabric | `meta.fabricmc.net/v2/versions/{game,loader,installer}`, `stable` flags | Mojang's `server.jar` (SHA-1), then the installer from `maven.fabricmc.net` (`.sha256`) |
| Forge | `promotions_slim.json`; `recommended` is the stable build, `latest` the other | installer from `maven.minecraftforge.net` (`.sha256`); for Minecraft 1.7.10 to 1.9.4 Forge's Maven names it with the Minecraft version repeated (`1.7.10-10.13.4.1614-1.7.10`), so that form is tried when the plain one has no `.sha256` |
| NeoForge | `maven-metadata.xml` of `maven.neoforged.net`; a version ending in `-beta` is unstable | installer (`.sha256`) |

The description of each Minecraft version is itself checked against the SHA-1 the manifest gives for it. NeoForge numbers Minecraft `1.X.Y` as `X.Y.N` (`1.21` as `21.0.N`) and `26.A.B` as `26.A.B.N` (`26.A` as `26.A.0.N`); `neoforge_minecraft` maps one to the other and ignores anything else (such as April Fools versions).

**Choices.** The loader, then a Minecraft version from the loader's own list, then a loader version. The default Minecraft version is the newest in the loader's list. Without `--unstable` that list holds Mojang releases for Vanilla and Paper, versions marked `stable` for Fabric, versions with a `recommended` build for Forge, and versions with a build not ending in `-beta` for NeoForge; Paper's default is the newest of the first ten that has a `STABLE` build, with or without `--unstable`; the default loader version is the newest stable one, or the newest one when none is stable (with `--unstable`). Unstable ones are offered only with `--unstable`. A loader version not marked stable prints a warning, also when given with `--loader-version`; for Forge, a version given that way is not checked against any list, and a wrong one fails when its installer is downloaded; for Vanilla, the option is refused. Every choice can be given as an option (`--loader`, `--mc`, `--loader-version`, `--xmx`, `--java`); `--yes` takes the defaults for the others. The EULA is never accepted by default: only `--accept-eula`, or `y` typed at the prompt.

A menu shows its first 15 entries with their position, except for Paper builds: they are numbers themselves, so the list has no positions and only a build number is accepted.

**Java.** The required major version is the larger of `javaVersion.majorVersion` in Mojang's description and, for Paper, `java.version.minimum`. The JDK is the smallest of `NIX_JDKS` (8, 11, 17, 21, 25: the `pkgs.jdk<N>` nixpkgs has) at or above it, so 16 (Minecraft 1.17) becomes 17. `--java N` overrides it; N must be one of `NIX_JDKS`, and a warning is printed when it is below the required version. It is written to `minecraft-kit.json`, which `shell.nix` reads.

**Folder checks.** A folder may only contain `start.d`, `bot` and copies of this version's `shell.nix` and `start.sh` (a different one, from an older kit, stops the install: it would start the server with another JDK); hidden `.setup-minecraft-*` folders left by a killed run are ignored. With anything else, nothing is installed; it offers (or, with `--repair`, does) only to copy the missing `shell.nix`, `start.sh` and `start.d/`, and writes a `minecraft-kit.json` only when `--java` is given; if it stops half-way, the message says that some files may be there; a kept `shell.nix` that differs from the template gets a warning, and so does a broken link named `shell.nix`, `start.sh` or `start.d`, which is kept too; one named `minecraft-kit.json` stops the repair. A `minecraft-kit.json` without a server is refused, and so is a broken link named `shell.nix`, `start.sh`, `minecraft-kit.json` or `start.d`, before anything is downloaded. Before installing, it warns if `nix-instantiate --find-file nixpkgs` resolves into `~/.nix-defexpr`, since a personal channel would then provide the JDK.

**Installation.** Everything happens in a hidden `.setup-minecraft-*` folder inside the target, downloads in a second one. Installers run inside that folder's `shell.nix` (`nix-shell --run`), so with the deduced JDK: Fabric's with `server -dir <dir> -mcversion <v> -loader <l>` and no `-downloadMinecraft`, so that the launcher uses the checked `server.jar`; Forge's and NeoForge's with `--installServer <dir>`. It then writes `user_jvm_args.txt` (`-Xmx`, and `-Xms1G`, or `-Xms` equal to `-Xmx` below 1G, since Java refuses an initial heap above the maximum; `-Xmx` must be a positive number of `M` or `G`; for Forge and NeoForge, appended to theirs after removing any `-Xms`/`-Xmx`), `run.sh` when the installer wrote none (Vanilla, Paper, Fabric: `java @user_jvm_args.txt -jar <jar>`; for Java 8, which has no `@` files, the non-comment lines of that file as arguments), `server.properties` (`server-port=25565`, `enable-rcon=true`, `rcon.port=25575`, `rcon.password=` from `secrets.token_urlsafe(24)`, mode `0600`) and `eula.txt`. Only then are the files moved into the folder: every name is checked first, a kit file already there is kept, and any other existing name stops everything before the first move. An error or a signal during the moves puts back what was moved; what cannot be is named. Both hidden folders are deleted at the end, also on failure, `Ctrl+C` or `SIGTERM`.

**The Discord bot.** `--bot` adds the files of `BOT_FILES`, from `templates/minecraft-bot/`: the program in `bot/` and its launcher in `start.d/`. After a new install, or in a folder that already holds a server, where it does nothing else unless `--repair` is given too. A file already there is never replaced; one that differs gets a warning. `bot/bot_config.json` is created from the example with `O_EXCL` and mode `0600`: the creation fails if the file exists, so it cannot be overwritten. A folder with an `mc_bot.py` at its root is refused: it already has a bot. If the copy stops half-way, the message says that the server is in place and that the bot may be incomplete: running `--bot` again adds the missing files, but keeps one that was cut short, with a warning when it differs. Details: [`mc_bot.py`](../templates/minecraft-bot/mc_bot.py.md).

## How it is organised

One file, read from top to bottom; `run()` near the end gives the order of an install:

1. `complete_existing_server` for a folder already in use, or `refuse_leftover_kit` for one whose kit files would not fit.
2. `make_choices` asks every question, one function each (`choose_minecraft`, `choose_build`, `choose_java`, `choose_xmx`), and returns a `Choices`.
3. `install_server` creates the hidden folders, `write_server` fills the first one, `move_into` moves its content, or puts it back with `move_back`.
4. `add_bot` with `--bot`, then `print_summary`.

Each type of server is a subclass of `Loader`, which says what the rest of the script asks of it: `minecraft_versions`, `default_minecraft`, `builds`, `extra_java_minimum` and `install`. Outside these classes, no code tests which loader it has. Forge and NeoForge share `install_with_forge_installer`, since both installers take the same options.

## Who depends on it

The feature `users/features/setup-minecraft-server.nix`, listed by the `all-Feature` layout. [`start.sh`](../templates/minecraft-server-start.sh.md) expects the `run.sh`, `shell.nix` and `minecraft-kit.json` it writes.

## How to change it safely

- A new JDK in nixpkgs goes into `NIX_JDKS`; [`minecraft-server-kit.nix`](../templates/minecraft-server-kit.nix.md) needs no change.
- A new loader is one subclass of `Loader`, added to `LOADER_CLASSES`, whose order is that of the menu. `mypy` does not report a missing method: the command stops with `internal error` once that loader is chosen, so give it a test.
- Run the [tests](../tests/setup-minecraft-server.md), then `nix-shell -p mypy --run 'mypy --strict scripts/setup_minecraft_server.py'`, which must report nothing. Answers of the sources are `Any` for `mypy`: only a real run shows that a source changed.
- Check a source's URL and format before relying on it: Paper's former `api.papermc.io/v2` answers 410 since its move to Fill (checked 17 December 2026).
- Test servers follow the rules of [`minecraft-server-start.sh`](../templates/minecraft-server-start.sh.md#how-to-change-it-safely): scratch folders, session `mctest`, and the first free pair of ports from 25566/25576.
- The installers' options were read from their help (`fabric-installer help`) and from use, on 17 December 2026.

## Known traps

- `token_urlsafe` produces only `A-Z a-z 0-9 - _`, which a Java `.properties` reader takes literally, so the password is written without quotes; tools that compare it with their own copy (a bot, for example) see the same value.
- The Fabric, Forge and NeoForge installers download their libraries themselves; the script checks only what it downloads. A `.sha256` served by the same host as the file proves the file arrived intact, not that the host is genuine.
- Installers run in their own process group: `Ctrl+C`, `SIGTERM` or `SIGHUP` (the terminal closing) stops them, and the staging folder is deleted once the whole group has ended; after 20 seconds, it is killed. Only the first signal counts: the next ones are ignored, so that they cannot cut the cleanup short. Network and file-system errors, format changes in a source and end of input end with a message, not a traceback. The target folder is created only once every choice is made, and `--loader-version`, which becomes part of a URL, must look like a version.
- Between the last name check and the move, a file created in the folder by something else would be replaced: `rename` does not refuse, and folders such as `libraries/` cannot be moved with `link`.
- RCON listens on every interface (`*:25575`); only the firewall, which opens 25565 alone, keeps it local.
- When an installer writes no `run.sh` (Forge 1.12.2 does not), the script launches the last `forge-*.jar` in the order of `version_key` (there is one) ([status](../../status.md#verified)).
- Paper's newest Minecraft version can have only `ALPHA` builds (26.4 on 17 December 2026): the default then falls back to an older version (26.3).
