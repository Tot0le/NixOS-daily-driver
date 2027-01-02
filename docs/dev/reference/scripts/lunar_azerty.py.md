# `scripts/lunar_azerty.py`

*Back to the [reference index](../README.md). Written from reading `scripts/lunar_azerty.py`, `users/features/lunar-azerty.nix`, and the sources of LWJGL 2 and libX11.*

## What it is for

It makes the digit row of an AZERTY keyboard usable everywhere in Minecraft 1.8 with Lunar Client, under Hyprland and GNOME. The user page, with the reservations about the rules of Lunar and of servers, is [Lunar Client](../../../user/lunar-client.md).

## Why it exists

LWJGL 2 names a key after a symbol it holds: the one on its first level, or on its second with `SHIFT`. `ampersand`, `eacute` and `quotedbl` have no name there, so these keys all get code 0. In the game, Minecraft 1.8 replaces code 0 by the typed character plus 256; in the inventory it does not. All keys of code 0 also share one "pressed" state, so the second of two quick presses is taken for a repeat and dropped.

What a key types is decided apart: the *type* of the key says which level each combination of modifiers reaches. The script adds a type whose first level is never reached, and puts the digit there: `[ 2, 2, eacute, asciitilde, oneeighth ]`, where no modifier reaches level 3 and `SHIFT` level 2.

It is loaded into XWayland with `xkbcomp`. Lunar's files, its process and the settings of Hyprland or GNOME are not touched. Only the first layout of the description is changed: LWJGL reads no other. GNOME always adds one after the account's own, the layout of the system's language (`us` here), so that the shortcuts of menus work. `LD_PRELOAD` would do the same inside the game alone, but cheats use it to enter Lunar, so it was ruled out.

## What it reads and what it produces

`lunar-azerty prepare` is what the feature's `lunarclient` runs before the one of the package `lunar-client`:

1. It returns at once outside a Wayland session of Hyprland or GNOME (`XDG_CURRENT_DESKTOP`, `WAYLAND_DISPLAY`), or when the first layout of XWayland's description is not AZERTY: `a` at the top left, and each digit behind `SHIFT`, on keys of four levels. `fr(azerty)` and `fr(afnor)` are written otherwise and are left alone.
2. A process detached from the terminal loads the description, checks what XWayland then holds, and lets `lunarclient` go on, whether that worked or not.
3. That process looks every second whether the launcher or the game runs, from the programs in `/proc`. It loads the fix again when something replaced it, and leaves another layout alone.
4. Once both have been closed for five seconds, it puts the normal keyboard back. It tries again for thirty seconds when XWayland does not answer, then says so.

`status` and `restore` are the user's commands. `restore` leaves a file `suspended`, which stops step 3 from loading the fix again until Lunar is next opened, even if it was still running. When Lunar is opened while that process is there, `prepare` leaves a file `starting` and waits for the process to take it away: it then keeps watching for this start too.

The lock, the description sent and a `log` are in `$XDG_RUNTIME_DIR/lunar-azerty-<display>/`, `lunar-azerty-0` for the display `:0`. Notifications are short; the cause of a failure is in the log.

## Who depends on it

The feature `users/features/lunar-azerty.nix` alone. It provides `xkbcomp`, `xprop`, which names the X11 programs already open, and `notify-send`.

## How to change it safely

Try the change in a virtual machine, never in a session where Lunar is open: every X11 program shares the description. The feature must start Lunar whatever the script does; that is why `lunarclient` ignores its result and stops it after 25 seconds.

The script had tests, with a stand-in XWayland, until 2 January 2027. They were removed to keep the repository light; `git log -- tests/lunar-azerty` finds the commits that hold them.

## Known traps

- **The next session usually has the same `DISPLAY`.** The process therefore notes which one listens on the display's socket, and stops touching the keyboard once that one is gone; otherwise it would act on the new session.
- XWayland can go before the rest of the session. A keyboard that cannot be read is then not reported as a lost fix.
- **XWayland refuses a description with fewer key types than one it still holds** (`BadValue`), which makes a plain "load the saved copy" fail. So the normal keyboard keeps the added type, unused, and a refusal is tried again with more unused types.
- **An X11 program that was already typed in rereads only part of a new description**, and types digits instead of `é`. When the range of key codes changes, it takes the keyboard for a new one and reads everything: the script sends the description without its last code, then whole. A false key press (`xdotool`) does it too, but GNOME puts those behind a request for permission.
- `xkbcomp` takes a path that contains `:` for a display.
- `wtype` replaces the description of XWayland each time it types. The script loads the fix again within about a second.
- A change of the keyboard settings, under Hyprland or GNOME, replaces the description too. Switching between the layouts already set up does not, as long as GNOME has three of them at most: beyond, it loads them by groups.
- The process is found by the program's name, `lunarclient`, and by a `java` from `~/.lunarclient/jre`. If Lunar renames either, the normal keyboard comes back too early.
