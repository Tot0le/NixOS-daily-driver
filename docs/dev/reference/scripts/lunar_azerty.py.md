# `scripts/lunar_azerty.py`

*Back to the [reference index](../README.md). Written from reading `scripts/lunar_azerty.py`, `users/features/lunar-azerty.nix`, and the sources of LWJGL 2 and libX11.*

## What it is for

It makes the digit row of an AZERTY keyboard usable everywhere in Minecraft 1.8 with Lunar Client, under Hyprland. The user page, with the reservations about the rules of Lunar and of servers, is [Lunar Client on a French keyboard](../../../user/lunar-client.md).

## Why it exists

LWJGL 2 names a key after a symbol it holds: the one on its first level, or on its second with `SHIFT`. `ampersand`, `eacute` and `quotedbl` have no name there, so these keys all get code 0. In the game, Minecraft 1.8 replaces code 0 by the typed character plus 256; in the inventory it does not. All keys of code 0 also share one "pressed" state, so the second of two quick presses is taken for a repeat and dropped.

What a key types is decided apart: the *type* of the key says which level each combination of modifiers reaches. The script adds a type whose first level is never reached, and puts the digit there: `[ 2, 2, eacute, asciitilde, oneeighth ]`, where no modifier reaches level 3 and `SHIFT` level 2.

It is loaded into XWayland with `xkbcomp`. Lunar's files, its process and Hyprland's settings are not touched. `LD_PRELOAD` would do the same inside the game alone, but cheats use it to enter Lunar, so it was ruled out.

## What it reads and what it produces

`lunar-azerty prepare` is what the feature's `lunarclient` runs before the system's one:

1. It returns at once outside Hyprland (`XDG_CURRENT_DESKTOP`, `HYPRLAND_INSTANCE_SIGNATURE`), or when XWayland's description is not a single AZERTY layout: `a` at the top left, and each digit behind `SHIFT`.
2. A process detached from the terminal loads the description, checks what XWayland then holds, and lets `lunarclient` go on, whether that worked or not.
3. That process looks every second whether the launcher or the game runs, from the programs in `/proc`. It loads the fix again when something replaced it, and leaves another layout alone.
4. Once both have been closed for five seconds, it puts the normal keyboard back.

`status` and `restore` are the user's commands. `restore` leaves a file `suspended`, which stops step 3 from loading the fix again until Lunar is next opened, even if it was still running. When Lunar is opened while that process is there, `prepare` leaves a file `starting` and waits for the process to take it away: it then keeps watching for this start too.

The lock, the description sent and a `log` are in `lunar-azerty/`, in Hyprland's own folder `$XDG_RUNTIME_DIR/hypr/<session>/`. Notifications are short; the cause of a failure is in the log.

## Who depends on it

The feature `users/features/lunar-azerty.nix` alone. It provides `xkbcomp`, `xdotool` and `notify-send`; `hyprctl` comes from the session. Its [tests](../tests/lunar-azerty.md) use a stand-in XWayland.

## How to change it safely

Run the tests, then try the change in a virtual machine, never in a session where Lunar is open: every X11 program shares the description. The feature must start Lunar whatever the script does; that is why `lunarclient` ignores its result and stops it after 25 seconds.

## Known traps

- **Hyprland leaves its folder behind when it ends**, without `.socket.sock` and `hyprland.lock`. The next session usually has the same `DISPLAY`, so the process checks both files before it touches the keyboard; otherwise it would act on the new session.
- **XWayland refuses a description with fewer key types than one it still holds** (`BadValue`), which makes a plain "load the saved copy" fail. So the normal keyboard keeps the added type, unused, and a refusal is tried again with more unused types.
- **An X11 program that was already typed in rereads only part of a new description**, and types digits instead of `é`. A key press from another keyboard makes it read everything: the script sends one with `xdotool`, on a key code that types nothing.
- `wtype` replaces the description of XWayland each time it types. The script loads the fix again within about a second.
- GNOME adds a second layout, `us`, to a French keyboard. The description is then not a single layout, so the script would do nothing there even without its check of the session.
- The process is found by the program's name, `lunarclient`, and by a `java` from `~/.lunarclient/jre`. If Lunar renames either, the normal keyboard comes back too early.
