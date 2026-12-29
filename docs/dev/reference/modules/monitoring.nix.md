# `modules/monitoring.nix`

*Back to the [reference index](../README.md). Written from reading `modules/monitoring.nix` and `modules/cooling.nix`.*

## What it is for

It installs a script, `sysmon.r.2s.sh`, and the package `gnomeExtensions.argos`, and declares a user service that enables the extension and links the script into `~/.config/argos`. The comment in the file says that `.r.` in the script name places it "on the right side, near system tray".

## Why it exists

The file does not state a reason. The script reads the state file that `fan_control.sh` writes in [`modules/cooling.nix`](cooling.nix.md).

## What it reads and what it produces

The script:

- reads `/sys/class/thermal/thermal_zone0/temp` (0 if unreadable) and prints `CPU: <n>°C` when the value divided by 1000 is above 0;
- reads `/tmp/fan_speed_memory_<user>` and adds `Fan: <n>%` when the file exists;
- prints `Fan: Auto` when it has nothing else to print.

The unit `init-gnome-monitoring` is a **user** service, `wantedBy` and `partOf` `graphical-session.target`. Its start script runs `gnome-extensions enable argos@pew.worldwidemann.com`, creates `~/.config/argos`, runs `rm -f "$argosDir"/*` on it, then links the script into it.

## Who depends on it

[`configuration.nix`](../configuration.nix.md) imports it. It depends on the path `/tmp/fan_speed_memory_<user>`, which `cooling.nix` writes; the path is repeated in both files and must stay identical. Only `cooling.nix` writes that file in the repository, and only `hosts/nixos-victus` imports it.

## How to change it safely

Keep the state file path in step with `cooling.nix`. Build with `nixos-rebuild build --flake ".#nixos-desktop"`.

## Known traps

- The service runs `rm -f "$argosDir"/*` on `~/.config/argos` every time it runs, so a file the account put there by hand and matched by `*` is removed.
- `cooling.nix` is only imported by `hosts/nixos-victus`: on any other host, nothing writes the fan file.
- When the service runs, and what the extension and script do under each session, are in [status](../../status.md#not-verified).
