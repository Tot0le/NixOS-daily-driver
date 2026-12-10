# `conf/nbfc/`

*Back to the [reference index](../README.md). Folder page for `hp-victus-custom.json`. Written from reading it and `modules/cooling.nix`.*

## What it is for

A fan configuration for `nbfc-linux`, for the laptop model named in its `NotebookModel` field (an HP Victus 15 model).

## Why it exists

`modules/cooling.nix` installs it into a custom build of `nbfc-linux` with "our fan curve bundled in" (its comment). The file has an `Author` field naming its original author.

## What it contains

Two fans (`Fan1`, `Fan2`), each with its own read and write register, both using the sensors `@CPU` and `@GPU` with `TemperatureAlgorithmType` `Max`. Each has the same six thresholds, each an `UpThreshold` and a `DownThreshold` with a `FanSpeed`: 35 gives 20 %, 45 gives 40 %, 52 gives 60 %, 60 gives 75 %, 70 gives 90 %, 78 gives 100 %; the down thresholds are 0, 35, 45, 52, 60 and 70. Other fields: `EcPollInterval` 1000, `CriticalTemperature` 85, `ReadWriteWords` false, and an empty `RegisterWriteConfigurations`.

## Who depends on it

`modules/cooling.nix`, which copies it to `share/nbfc/configs/HP Victus 15-fb0xxx Custom.json` in its own build of the package, and uses that build only when the host name is `nixos-victus`. Only the laptop's host, [`hosts/nixos-victus`](../hosts/nixos-victus/default.nix.md), imports that module, so it is the only machine that uses this file.

## How to change it safely

Edit the thresholds here, then build a host that imports `cooling.nix`. The file holds register numbers (`ReadRegister`, `WriteRegister`) for each fan; the repository does not document them.

## Known traps

- `cooling.nix` uses the package that contains this file only when `networking.hostName` is `nixos-victus`, the laptop's host, which imports the module.
- The sudo and service behaviour is in [`modules/cooling.nix`](../modules/cooling.nix.md).
