# `modules/syncthing.nix`

*Back to the [reference index](../README.md). Written from reading `modules/syncthing.nix`, nixpkgs' `nixos/modules/services/networking/syncthing.nix` at the pinned revision, and from `nix eval` of both hosts on 11 December 2026.*

## What it is for

It runs Syncthing as a system service, opens its transfer and discovery ports, and keeps its web interface on the machine itself. Devices and shared folders are managed in that web interface (`http://127.0.0.1:8384`), not in Nix.

## Why it exists

The maintainer synchronises a Minecraft save with an always-on server on the local network. The module holds what any machine running Syncthing this way needs. Which account the service runs as is personal, so the module leaves it to the host that imports it.

## What it reads and what it produces

It reads nothing. It sets:

- `services.syncthing.enable`.
- `openDefaultPorts = true`: the firewall opens 22000 TCP and UDP (transfers) and 21027 UDP (local discovery).
- `guiAddress = "127.0.0.1:8384"`, the nixpkgs default, written out because the web interface must only be reachable from the machine. The firewall does not open 8384 (checked with `nix eval` on both hosts).
- `overrideDevices = false` and `overrideFolders = false`, so that an activation does not overwrite the devices and folders added in the web interface. With nothing in `services.syncthing.settings`, nixpkgs does not create the `syncthing-init` unit (checked with `nix eval`).

The host sets `services.syncthing.user`, `group` and `dataDir`. With nixpkgs' defaults and a `system.stateVersion` of 19.03 or later (both hosts are on 25.11), the settings and keys go to `<dataDir>/.config/syncthing` (`configDir`), and so does the database (`databaseDir` defaults to `configDir`). For the maintainer's hosts that is `/home/anatole/.config/syncthing`.

At the pinned nixpkgs revision the package is Syncthing 2.1.3.

## Who depends on it

[`hosts/nixos-desktop/default.nix`](../hosts/nixos-desktop/default.nix.md) and [`hosts/nixos-victus/default.nix`](../hosts/nixos-victus/default.nix.md) import it, and each sets the account.

## How to change it safely

- Import it from a host with `../../modules/syncthing.nix`. In that host, set `services.syncthing.user`, `group` and `dataDir`. If you set none of them, nixpkgs creates a dedicated `syncthing` user with its home in `/var/lib/syncthing`.
- Build first: `nixos-rebuild build --flake ".#<host>"`.
- Keep `guiAddress` on `127.0.0.1` (or a Unix socket path), and do not add 8384 to the firewall: the interface is meant to be reachable from the machine itself only, and this module sets no password for it.
- Setting `overrideDevices` or `overrideFolders` to `true` makes Nix the owner of the list. With no list declared, the devices or folders set up in the interface would be removed.

## Known traps

- **`group` must be set together with `user`.** nixpkgs' `group` defaults to `syncthing` and creates that group. With only `user` set, the service runs as `<user>:syncthing`. The maintainer's hosts set `group = "users"`.
- **Only one instance per machine with these ports.** `openDefaultPorts` opens a single set of ports. A second account running its own Syncthing would need its own ports (nixpkgs' description of the option).
- **Version 2.x against a 1.x peer.** The release notes of 2.0.0 and 2.1.3 say nothing explicit about compatibility with 1.x devices ([status](../../status.md#not-verified)).
- **A Syncthing that ran before under the same account.** It may have left its state in `~/.config/syncthing` or `~/.local/state/syncthing`. Check before the first activation on a machine: the service would start from what it finds in `configDir`.
