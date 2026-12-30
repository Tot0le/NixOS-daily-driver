# `modules/avahi.nix`

*Back to the [reference index](../README.md). Written from reading `modules/avahi.nix`, nixpkgs' `nixos/modules/services/networking/avahi-daemon.nix` and `nixos/modules/services/desktop-managers/gnome.nix` at the pinned revision, and from `nix eval` of both hosts on 11 December 2026.*

## What it is for

Resolving `.local` names, such as a server that announces itself with Avahi on the local network, from every program on the machine, through the system's name service (NSS).

## Why it exists

The maintainer reaches an always-on server of the local network by its `.local` name. Before this module, `/etc/nsswitch.conf` had `hosts: mymachines files myhostname dns`, so the name did not resolve, even though the Avahi daemon was already running.

## What it reads and what it produces

It reads nothing. It sets:

- `services.avahi.enable = true`. GNOME's module in nixpkgs already sets it with `mkDefault`, so it was on before. Declaring it here at normal priority keeps the resolution working if GNOME is removed, and does not conflict with GNOME's value.
- `services.avahi.nssmdns4 = true`. nixpkgs adds the `nssmdns` NSS module, and the `hosts` line becomes `mymachines mdns4_minimal [NOTFOUND=return] files myhostname dns` (read in the build of `nixos-desktop` on 26.11; 26.05 also had `mdns4` at the end). `mdns4_minimal` only answers for names in `.local`. It covers IPv4 only. nixpkgs' description of `nssmdns6` warns that most mDNS responders only announce IPv4 addresses and that IPv6 lookups add timeouts.

The firewall already opens UDP 5353: nixpkgs' `services.avahi.openFirewall` defaults to `true`, and this module leaves it there.

## Who depends on it

[`hosts/nixos-desktop/default.nix`](../hosts/nixos-desktop/default.nix.md) and [`hosts/nixos-victus/default.nix`](../hosts/nixos-victus/default.nix.md) import it. Printing (`services.printing` in [`configuration.nix`](../configuration.nix.md)) uses Avahi through nixpkgs' CUPS module, which follows `services.avahi.enable` but does not set it.

## How to change it safely

Import it from a host with `../../modules/avahi.nix`, then build: `nixos-rebuild build --flake ".#<host>"`. Setting `services.avahi.enable = false` elsewhere would conflict with this module's `true`. Remove the import instead.

## Known traps

- **Avahi was already on without this module**, through GNOME. Removing the import does not stop the daemon; it only removes the `.local` resolution.
- Whether the resolution works on the network, and whether Syncthing itself resolves `.local` names through NSS, is in [status](../../status.md#not-verified).
