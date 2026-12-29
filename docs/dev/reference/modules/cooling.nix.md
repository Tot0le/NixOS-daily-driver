# `modules/cooling.nix`

*Back to the [reference index](../README.md). Written from reading `modules/cooling.nix`, `conf/nbfc/hp-victus-custom.json` (its first lines), `conf/shortcuts.list.nix` and `monitoring.nix`.*

## What it is for

Fan control through `nbfc-linux`: the unit `nbfc_service`, a script `fan_control.sh` to change the fan speed, and sudo rules for each account.

## Why it exists

The file does not state a reason. It installs nbfc, a fan curve for one laptop model (the curve file names it in its `NotebookModel` field), and the helper `fan_control.sh`, which the `fan*` entries of `conf/shortcuts.list.nix` call.

## What it reads and what it produces

It reads `userList` ([`configuration.nix`](../configuration.nix.md)), `config.networking.hostName`, and `conf/nbfc/hp-victus-custom.json`.

- **The package.** If the host name is exactly `nixos-victus`, it builds its own `nbfc-linux` 0.4.1 from the upstream sources, with `sysconfdir=/etc`, and copies the fan curve file into the package's configs under a model name. Otherwise it uses the stock `nbfc-linux`.
- **`fan_control.sh`**, installed system-wide, takes an action: `auto`, `set <n>`, `plus <step>`, `minus <step>`. It makes sure the service `nbfc_service` is active (restarting it with `sudo`), remembers the last speed in `/tmp/fan_speed_memory_<user>`, caps values between 0 and 100, and starts a `plus` from at least 30.
- **Services.** `nbfc_service` is wanted by `multi-user.target`, after `systemd-udev-settle`; on the Victus host it first waits up to 30 seconds for an `amdgpu` entry under `/sys/class/hwmon`. A one-shot `nbfc-auto` service sets automatic mode after `nbfc_service` at boot.
- **Sudo rules.** For each account in `userList`, two commands with `NOPASSWD`: `/run/current-system/sw/bin/systemctl restart nbfc_service`, and the `nbfc` binary path alone.

## Who depends on it

The `fan*` shortcuts of the catalog call `fan_control.sh`. [`monitoring.nix`](monitoring.nix.md) reads its state file. [`hosts/nixos-victus/default.nix`](../hosts/nixos-victus/default.nix.md) imports it, and is the only host that does.

## How to change it safely

Importing it means adding `../../modules/cooling.nix` to the `imports` of a `hosts/<host>/default.nix`. Build first: `nixos-rebuild build --flake ".#<host>"`. The sudo paths are written as absolute store or system paths so that the rules match exactly; keep them absolute.

## Known traps

- The custom curve is gated on the exact host name `nixos-victus`, the laptop's. Imported by another host, such as `nixos-desktop`, the module installs the stock package without the curve; renaming the laptop's directory would drop the curve silently. The comment above the gate speaks of a `local.nix`, which belonged to the older configuration and no longer exists ([status](../../status.md#known-gaps)).
- [`configuration.nix`](../configuration.nix.md) already installs `nbfc-linux` for everyone; this module adds its own package to the system profile too.
- The rule for `nbfc` names the binary path alone, with `NOPASSWD`, for every account of `userList` ([status](../../status.md#not-verified)).
- Two `fan*` entries of the catalog (`fanMinus10`, `fanPlus10`) are bound for GNOME for every account, and the six others for the accounts that have the feature `fan-shortcuts.nix`, whether or not this module is imported ([status](../../status.md#known-gaps)).
- The fan state file is in `/tmp`. When it does not exist, `fan_control.sh` reads the current speed from `nbfc status`, and uses 20 if that gives nothing.
- How the service behaves at runtime is in [troubleshooting](../../troubleshooting.md#system).
