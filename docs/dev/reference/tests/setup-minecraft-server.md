# `tests/setup-minecraft-server/`

*Back to the [reference index](../README.md). Written from reading `tests/setup-minecraft-server/`.*

## What it is for

The tests of [`setup_minecraft_server.py`](../scripts/setup_minecraft_server.py.md). They need Python 3 and `bash`, and nothing else: no network, Nix or Java.

```bash
python3 -B tests/setup-minecraft-server/test_setup_minecraft_server.py
nix-shell -p mypy --run 'mypy --strict tests/setup-minecraft-server/test_setup_minecraft_server.py'
```

To run them with the Python of the nixpkgs recorded in `/etc/nixos/flake.lock`, whichever one is installed (this needs Nix):

```bash
cd /etc/nixos/tests/setup-minecraft-server && nix shell --inputs-from /etc/nixos nixpkgs#python3 -c python3 -B -m unittest test_setup_minecraft_server
```

## What it contains

One file, `test_setup_minecraft_server.py`. Almost every test runs `main()` as the command would, then compares the messages, the exit status and the files of the folder:

- `network()` is the network: a dictionary from each URL to its answer, with invented versions in the format of the real sources. Any other URL answers 404.
- Small shell scripts placed first on `PATH` replace `nix-instantiate`, `nix-shell` and `java`. The last one stands for the installers of Fabric, Forge and NeoForge; `FAKE_INSTALLER` chooses what it writes, or makes it fail or hang.
- `Terminal` holds the answers typed at the questions.

It covers the order of versions, NeoForge's numbering, the choice of the JDK, each loader, wrong checksums and other failures, folders that already hold something, `--repair`, `--bot`, the menu, the pages asked for and their order, broken links, signals (`SIGINT`, `SIGTERM`, `SIGHUP`, a second one, an installer that does not stop), and errors or signals during the final move, which must leave the folder as it was.

## How to change it safely

- Go through `main()` rather than an inner function, so that a test still holds after the script is reorganised.
- A new source needs its pages in `network()`, in the format the real one has: these tests cannot see that a source changed.

## Known traps

They do not show that a server starts, nor that the real sources and installers still behave this way: what was tried with real servers is in the [status page](../../status.md).
