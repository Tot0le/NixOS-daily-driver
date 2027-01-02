# Lunar Client

*Before: [change your own environment](customize.md). For an account that plays Minecraft with Lunar Client, under Hyprland or GNOME. Most of this page is about a fix for the number keys of a French (AZERTY) keyboard in Minecraft 1.8.*

Lunar Client comes with one line of your file, `~/.config/home-manager/flake.nix`. There are two, and you need only one:

| Line | What you get |
| --- | --- |
| `lunar-client.nix` | Lunar Client |
| `lunar-azerty.nix` | Lunar Client, with the fix for AZERTY keyboards |

An account created with the `all-Feature` layout since 2 January 2027, or [moved to the current format](updating.md#move-an-older-flake-to-the-current-format) from that layout since then, has **the fix**. Any other account has neither line until you add one. To see what you have: `grep lunar ~/.config/home-manager/flake.nix`.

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
- **With a keyboard that is not AZERTY, nothing happens**: Lunar opens as if the fix were not there. If you set up several layouts, the first one of the list counts: with French first, the fix is loaded, and each layout still types its own characters; with another one first, nothing is touched. Two variants of the French layout are not recognised either: "French (AZERTY)" and "French (AZERTY, AFNOR)". Plain "French" is.
- If you change your keyboard settings during a game, the fix comes back by itself within a second or two.

## Install Lunar without the fix

Close the game and Lunar. Open your file (`micro ~/.config/home-manager/flake.nix`) and add this line next to the other features. If `lunar-azerty.nix` is there, replace its line with this one, and delete the comment above it if there is one:

```nix
          "${etc-nixos}/users/features/lunar-client.nix"
```

Then run `nix flake update etc-nixos` in `~/.config/home-manager`, and [apply the change](customize.md#apply-a-change).

If you used the fix before, [choose slots 1 to 4 again](#choose-slots-1-to-4-again).

## Install Lunar with the fix

Read the warning at the top of this page first. Then do the same with this line, instead of the one of `lunar-client.nix`:

```nix
          "${etc-nixos}/users/features/lunar-azerty.nix"
```

It installs Lunar too.

## Choose slots 1 to 4 again

Do this once. The game remembers the old, unknown keys.

1. Open Lunar, then the game, and go to Options, Controls.
2. For slots 1 to 4, click the slot, then press `&`, `é`, `"` and `'`, without `SHIFT`.
3. With the fix, the game shows `1`, `2`, `3` and `4`. That is expected.

If you use other number keys (`(`, `-`, `è`, `_`, `ç`, `à`), for a slot or anything else, choose them again too.

From then on, when the fix is not there, these slots only answer with `SHIFT`.

## Full screen under Hyprland

If the bar stays visible over the game after `F11`, turn on **Borderless Fullscreen** in Lunar's settings. This has nothing to do with the fix.

Lunar's **Modern Keybind Handling** setting does not solve the problem of the number keys; you can leave it as it is.

## Two commands

```bash
lunar-azerty status
lunar-azerty restore
```

- `status` says whether the fix is loaded, and whether Lunar is running. It changes nothing.
- `restore` puts the normal keyboard back at once, even during a game. The fix comes back the next time you open Lunar. Use it if a program types digits instead of `&` or `é`.

## Before an update

Close the game and Lunar before you apply a new version of your environment: the old version of the fix would otherwise keep running next to the new one.

## If Lunar disappeared, or no longer opens

Until 2 January 2027, Lunar was installed for every account of the machine. Now each account installs its own, so the order matters on a machine that still has the older system: **first the accounts, then the system**.

1. The administrator [fetches this version](../dev/maintenance.md#keep-receiving-upstream-updates) into `/etc/nixos`, without activating the system yet.
2. Each account that wants Lunar checks that its file has one of the two lines above, runs `nix flake update etc-nixos`, and applies the change.
3. Then the administrator [activates the system](../dev/maintenance.md#build-and-activate-the-system).

In the other order, nothing is lost, but until step 2 is done:

- an account with neither line no longer has Lunar;
- an account that already had `lunar-azerty.nix` still has the menu command of the older version, which starts the system's Lunar. That one is gone, so Lunar does not open.

Step 2 repairs both. Once the system is the new one, they also come back if you [go back](troubleshooting.md#rollback-ladder) to a version of your account older than this change: return to a newer version to have Lunar again.

## Remove it

To remove only the fix and keep Lunar, [install Lunar without the fix](#install-lunar-without-the-fix). Slots 1 to 4 then work as before the fix, with the same problems.

To remove Lunar too:

1. Close the game and Lunar.
2. Delete the line `lunar-azerty.nix` or `lunar-client.nix` from your file, with the comment above it if there is one.
3. [Apply the change](customize.md#apply-a-change).
