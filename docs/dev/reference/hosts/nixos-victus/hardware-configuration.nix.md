# `hosts/nixos-victus/hardware-configuration.nix`

*Back to the [reference index](../../README.md). Written from reading the file. This repository is public and the file identifies disk partitions: **this page deliberately quotes none of those identifiers**, only the structure.*

## What it is for

The laptop's hardware as NixOS needs it to boot: early-boot kernel modules, file systems, swap, processor architecture, CPU microcode.

## Why it exists

It is the output of `nixos-generate-config`, written by `install.sh` on 10 December 2026 ([`install.sh`](../../install.sh.md)). Its header says not to edit it. It was nevertheless edited once by hand: the generated file held the overlay mount of a Docker container that was running during the installation, and the laptop stopped in emergency mode at the next boot until that block was removed ([status](../../../status.md#verified)). `install.sh` now leaves such mounts out.

## What it contains

It imports `installer/scan/not-detected.nix` from nixpkgs, then sets:

- **Early-boot kernel modules**: `nvme`, `xhci_pci` and `rtsx_pci_sdmmc`. No forced initrd module, no extra module package.
- **`kvm-amd`** as a kernel module to load.
- **Two file systems, each referenced by the UUID of its partition**: `/` formatted `ext4`, and `/boot`, formatted `vfat`, with the permission masks `fmask=0077` and `dmask=0077`.
- **No swap.**
- **`nixpkgs.hostPlatform`** `x86_64-linux`, as an overridable default, and **AMD microcode updates** when redistributable firmware is enabled.

## Who depends on it

[`hosts/nixos-victus/default.nix`](default.nix.md) imports it; its boot loader settings expect the EFI partition at `/boot`.

## How to change it safely

Regenerate rather than edit: on the laptop, `nixos-generate-config --show-hardware-config` prints a new version to compare against the file. Check that it holds no mount that will be missing at the next boot (a container, a USB disk). Build with `nixos-rebuild build --flake ".#nixos-victus"` and apply with `nixos-rebuild boot`.

## Known traps

- **Identifiers in a public repository**, as for [`hosts/nixos-desktop`](../nixos-desktop/hardware-configuration.nix.md): the file contains the UUIDs of two partitions, an open question in the [maintainer notes](../../../maintainer-notes.md). Do not copy the values into documentation.
