# Lunar Client on a French keyboard

*Before: [change your own environment](customize.md). For an account that plays Minecraft 1.8 with Lunar Client, under Hyprland, on an AZERTY keyboard. The fix is off until you add it.*

> [!WARNING]
> **No rule of Lunar or of Hypixel explicitly allows this fix.** It does not touch Lunar's files, enter the game or play for you: one key press stays one key press. But Hypixel leaves every modification at your own risk, and says that what does not clearly fit its list of allowed ones should be taken as forbidden. Nobody can promise that you will not be punished for it. Read the rules of the servers you play on, then decide.

## The problem

In Minecraft 1.8, with `&`, `é`, `"` and `'` chosen for slots 1 to 4:

- the first three change slot in the game, but do nothing in the inventory;
- none of the four works while you sneak (`SHIFT`);
- a key pressed before the previous one is released is sometimes lost.

Minecraft 1.8 relies on an old library that recognises a key by the character it types, not by its place on the keyboard. It has never heard of `&`, `é` or `"`: for it, they are all the same unknown key. With `SHIFT`, the same keys type `1`, `2`, `3`, and become other keys.

## What the fix changes

While Lunar is open, the number keys are known to the game as `1` to `0`, with or without `SHIFT`. **What they type does not change**: `é` is still `é` in the chat.

You open Lunar as usual, from a menu or with `lunarclient`. The fix is loaded just before, and taken away a few seconds after both the game and Lunar's own window are closed. If closing that window leaves Lunar running in the background, the fix stays until you quit it.

- It also applies to the other programs that use X11, the older display system, while Lunar is open. A notification names those already open. They should type as before; if one does not, close it and open it again.
- If the fix cannot be loaded, Lunar opens anyway and a notification says so.
- **Under GNOME, or with a keyboard that is not AZERTY, nothing happens**: Lunar opens as if the fix were not there. The same goes for a keyboard set up with several layouts.

## Add it

Close Lunar completely. Open your file (`micro ~/.config/home-manager/flake.nix`) and add this line next to the other features:

```nix
          "${etc-nixos}/users/features/lunar-azerty.nix"
```

Then run `nix flake update etc-nixos` in `~/.config/home-manager`, and [apply the change](customize.md#apply-a-change).

## Choose slots 1 to 4 again

Do this once. The game remembers the old, unknown keys.

1. Open Lunar, then the game, and go to Options, Controls.
2. For slots 1 to 4, click the slot, then press `&`, `é`, `"` and `'`, without `SHIFT`.
3. The game shows `1`, `2`, `3` and `4`. That is expected.

If you use other number keys (`(`, `-`, `è`, `_`, `ç`, `à`), for a slot or anything else, choose them again too.

From then on, when the fix is not there (under GNOME, for example), these slots only answer with `SHIFT`.

## Two commands

```bash
lunar-azerty status
lunar-azerty restore
```

- `status` says whether the fix is loaded, and whether Lunar is running. It changes nothing.
- `restore` puts the normal keyboard back at once, even during a game. The fix comes back the next time you open Lunar. Use it if a program types digits instead of `&` or `é`.

## Remove it

1. Close the game and Lunar.
2. Delete the line from your file and [apply the change](customize.md#apply-a-change).
3. Open Lunar and choose slots 1 to 4 again, as above. They go back to working as before the fix, with the same problems.
