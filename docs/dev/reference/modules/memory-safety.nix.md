# `modules/memory-safety.nix`

*Back to the [reference index](../README.md). Written from reading `modules/memory-safety.nix`, nixpkgs' `nixos/modules/config/zram.nix`, `nixos/modules/services/system/earlyoom.nix` and `nixos/modules/system/boot/systemd/oomd.nix` at the pinned revision, systemd 260.4's `50-default.conf`, and from building `hosts/nixos-victus` and evaluating the desktop, then `hosts/nixos`, on 16 December 2026.*

## What it is for

It keeps a machine usable when its memory runs out: a compressed swap in RAM gives some time, `earlyoom` stops the process using the most memory before the machine freezes, and the Magic SysRq keys are opened enough to sync, remount read-only, call the kernel's OOM killer and reboot from the keyboard.

## Why it exists

On 12 December 2026 the desktop (now `hosts/nixos-desktop`) froze completely with 28 of its 31 GiB of RAM in use (as reported), no swap, and only the kernel's OOM killer, which acts too late, while a Minecraft server and client ran together ([status](../../status.md#not-verified)). Neither host has a swap device (`swapDevices = [ ]` in both `hardware-configuration.nix`). The module is shared by both hosts but imported by each `default.nix`, not by `configuration.nix`.

## What it reads and what it produces

It reads nothing. It sets:

- **`zramSwap.enable = true`, `memoryPercent = 25`.** nixpkgs' defaults are kept otherwise: `zstd` compression, priority 5. The build produces `/etc/systemd/zram-generator.conf` with `zram-size=25 / 100 * ram` and the `systemd-zram-setup@` unit: about 7.7 GiB of swap on the desktop (31 GiB) and 3.7 GiB on the laptop (15 GiB). A quarter rather than nixpkgs' half, because `earlyoom` only acts once swap is nearly full as well as memory: swapping pages that compress poorly to zram frees little RAM, so the larger the device, the longer the machine thrashes before swap is nearly full and `earlyoom` acts.
- **`services.earlyoom.enable = true`** (earlyoom 1.9.0), with nixpkgs' thresholds: SIGTERM to the process with the highest `oom_score` once available memory **and** free swap are both under 10 %, SIGKILL under 5 %. The service runs `earlyoom -m10 -r3600 -s10 --avoid <pattern>`.
- **`--avoid '^([.]?gnome-shell.*|[.]?Hyprland.*|[.]?quickshell.*|Xwayland|keyd)$'`**, matched against `/proc/<pid>/comm`. Wrapped NixOS binaries appear there under a leading dot, cut at 15 characters: `.Hyprland-wrapp` and `.quickshell-wra` were read on the laptop, `.gnome-shell-wr` in a `coredumpctl info` on the desktop on 10 December 2026. `keyd` is in the list because it carries every keystroke, SysRq included (below). `--avoid` subtracts 300 from their `oom_score` (earlyoom 1.9.0's `kill.c`) rather than exempting them: `--ignore` would exempt them, at the cost of nothing being killed if one of them were the leak. Against a Java process of several GiB, 300 is enough.
- **`boot.kernel.sysctl."kernel.sysrq" = 244`**, written to `/etc/sysctl.d/60-nixos.conf`, which is read after systemd's `50-default.conf` and so replaces its `16`. 244 = 4 (keyboard control: `R`) + 16 (sync: `S`) + 32 (remount read-only: `U`) + 64 (signals: `E`, `I`, and `F`, which runs the kernel's OOM killer once) + 128 (reboot and power off: `B`, `O`). This is enough for the whole `R E I S U B` sequence; the sequence recommended on these machines is `F`, then `S U B`, because `E` and `I` also stop `keyd` ([user troubleshooting](../../../user/troubleshooting.md#the-machine-freezes)). Console log level (2), debug dumps (8) and real-time nice (256) stay closed.

Building `hosts/nixos-victus` against the running system added `earlyoom` 1.9.0, `zram-generator` 1.2.1 and the units `earlyoom.service` and `systemd-zram-setup@.service`, and nothing else.

### Why `earlyoom` and not `systemd-oomd`

`systemd-oomd` is enabled by default in nixpkgs, and runs on both hosts, but `enableRootSlice`, `enableSystemSlice` and `enableUserSlices` all default to `false`: no unit carries a `ManagedOOM*` setting, so it watches nothing. Turned on, it kills a whole cgroup. Under Hyprland, the compositor runs in the login session's scope (`user-1000.slice/session-2.scope` on the laptop), and what it starts directly stays in that scope: killing it would end the whole session. `earlyoom` kills one process, SIGTERM first, which gives a Minecraft server a chance to save the world before it stops (SIGKILL follows if available memory keeps falling under 5 %). `systemd-oomd` is left as it is: watching nothing, it does not compete with `earlyoom`.

`earlyoom`'s notifications are left off: nixpkgs' description of `enableNotifications` warns that they let any local account flood the sessions with notifications, and these machines have several accounts. A kill is written to the journal (`journalctl -u earlyoom`).

## Who depends on it

[`hosts/nixos-desktop/default.nix`](../hosts/nixos-desktop/default.nix.md) and [`hosts/nixos-victus/default.nix`](../hosts/nixos-victus/default.nix.md) import it.

## How to change it safely

- Build first: `nixos-rebuild build --flake ".#<host>"`, then `nix store diff-closures /run/current-system ./result`.
- After activation: `swapon --show` lists `/dev/zram0`, `cat /proc/sys/kernel/sysrq` prints `244`, `systemctl status earlyoom` is active.
- Raising `memoryPercent` gives more time before `earlyoom` acts, at the risk described above; lowering the `earlyoom` thresholds has the same effect.
- A process to make less likely to be chosen goes in the `--avoid` pattern under its `comm` name (`cat /proc/<pid>/comm`), not the name of its command.

## Known traps

- **Backslashes in `extraArgs`.** nixpkgs passes the arguments through `EARLYOOM_ARGS`, and the unit runs `earlyoom $EARLYOOM_ARGS`. systemd removes one level of backslashes when it splits that variable: `\.` in the Nix string reached `earlyoom` as `.` (tested with `systemd-run --user` on 16 December 2026). Hence `[.]`, which needs no escape.
- **`Alt+SysRq+K` ends the session.** Bit 4 also allows SAK, which kills every process on the current virtual console, the graphical session included. `R E I S U B` never uses it.
- **SysRq goes through `keyd`.** [`modules/keyd.nix`](keyd.nix.md) takes every keyboard (`ids = [ "*" ]`) and sends its keys again through its own virtual keyboard, so the kernel only sees SysRq if `keyd` is running. With memory exhausted, `keyd` may be too slow to pass it on; whether this is why `Alt+SysRq+S` did nothing on 12 December 2026 is not established ([status](../../status.md#not-verified)).
