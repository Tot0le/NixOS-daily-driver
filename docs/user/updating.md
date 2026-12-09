# Updating

*Before: [add software](add-software.md). Everything here only affects your own account and needs no `sudo`.*

Your account does not pick up changes by itself: it keeps exactly the versions it was last set up with until you ask for newer ones. That is deliberate, so nothing changes under your feet. Updating is always two steps, fetching the newer version and then applying it, and you can check that it builds in between without changing anything. Why it works this way: [how this works](../dev/concepts.md#version-pinning).

## Apply a change made in this repository

When the administrator changes the shared configuration in `/etc/nixos`, for example a feature or the shortcut list, your account sees nothing until you run:

```bash
cd ~/.config/home-manager
nix flake update daily-driver
home-manager switch --flake . -b bak
```

The first line moves to your own configuration folder; the commands only work from there. The second fetches the current state of `/etc/nixos` (`daily-driver` is the name your configuration gives to that folder) without updating anything else. The third applies it. If you run the second one from `/etc/nixos` by mistake, it fails with `daily-driver does not match any input`. The `-b bak` at the end keeps any file it would overwrite under the same name with `.bak` added, instead of stopping.

Until you run these commands after a change in `/etc/nixos`, applying any change to your own account fails with `NAR hash mismatch in input 'path:/etc/nixos'`. Running them is also the fix for that message (see [troubleshooting](troubleshooting.md#flakes-and-git)).

If the change concerns Hyprland, run `hyprctl reload` afterwards so that the running session reads it.

## Check a change without applying it

To make sure a change builds before applying it, replace the last command with these two. The first builds everything but changes nothing on your account; the second deletes the `result` link it leaves in the folder:

```bash
home-manager build --flake .
rm -f result
```

## Move an older flake to one line per feature

An older account has a single line for its whole layout in its `flake.nix`, such as `"${daily-driver}/users/layouts/all-Feature.nix"`, instead of one line per feature and application. Once `/etc/nixos` has the current code, that file no longer builds (see [troubleshooting](troubleshooting.md#home-manager)). A command replaces that one line with the lists, and leaves everything else in the file as it is, your own additions included. First, see what it would change:

```bash
/etc/nixos/tools/migrate-home-flake.sh
```

It prints the change and writes nothing. If it looks right, run it again with `--apply`: it keeps your current file as `flake.nix.bak` next to it, then writes the new one. Then fetch the current `/etc/nixos` and check that it builds, as above:

```bash
cd ~/.config/home-manager
nix flake update daily-driver
home-manager build --flake .
rm -f result
```

Run it as yourself, not with `sudo`. It stops without writing anything if `flake.nix.bak` already exists, if `flake.nix` cannot be written, if the file has no layout line or more than one, if its layout no longer exists in `/etc/nixos`, or if the result would not be valid Nix. To go back, put `flake.nix.bak` back in place of `flake.nix`. The lists it writes are the layout's lists as they are today. From then on, removing or adding a feature works as in [add software](add-software.md#remove-or-add-a-feature-or-an-application).

## Update Serpantinum

Serpantinum, the desktop shell around Hyprland, only changes on your account when you update it, so new shortcuts or a redesigned panel never arrive by surprise. This only concerns accounts with Hyprland (see [GNOME or Hyprland](desktop.md)).

1. **Read what changed.** This needs a copy of Serpantinum's own repository in your home folder. It is only used to read what changed; updating that copy does not change what is installed. Download it once, here into `~/serpantinum`:

   ```bash
   git clone https://github.com/ilyamiro/serpantinum.git ~/serpantinum
   ```

   Then, each time you update, replace `<path to your clone of ilyamiro/serpantinum>` below with where you put it (`~/serpantinum` with the command above):

   ```bash
   clone=<path to your clone of ilyamiro/serpantinum>
   old=$(jq -r '.nodes.serpantinum.locked.rev' ~/.config/home-manager/flake.lock)
   git -C "$clone" pull --ff-only
   git -C "$clone" log --oneline "$old"..origin/master | head -20
   git -C "$clone" diff "$old" origin/master -- CHANGELOG.md compositors/hyprland/config/keybinds.lua
   ```

   The first two lines remember where the copy is and which version you have now; the next three update the copy and show what changed since your version, then the changes to its changelog and to its shortcuts. Before going further, write down the version you have now: the value of `old`, which `echo "$old"` prints. It is what lets you go back if step 2 goes wrong. Look for shortcuts that appeared, moved or were renamed, and check that none of the keys listed in `conf/hyprland-shortcuts.nix` now does something else. If a shortcut that this configuration moves was renamed or removed, the next step fails with a message saying so.

2. **Fetch the new version and only build it.** How depends on the `serpantinum.url` line of your `~/.config/home-manager/flake.nix`.

   If it ends with a revision, a long hexadecimal number after `serpantinum/` (accounts created since 9 December 2026 have one), your account stays on that revision until you change it, and `nix flake update serpantinum` does nothing. Replace the number with the new revision; this prints the newest one:

   ```bash
   git -C "$clone" rev-parse origin/master
   ```

   If the line is only `"github:ilyamiro/serpantinum"`, without a revision, it follows upstream: `nix flake update serpantinum` fetches the newest one.

   Then, in both cases (with a revision in the line, `nix flake update serpantinum` only records the revision you wrote):

   ```bash
   cd ~/.config/home-manager
   nix flake update serpantinum
   home-manager build --flake .
   rm -f result
   ```

   The new version is already recorded in `flake.lock` by the time the build runs, so if the build fails, it stays recorded, and every `home-manager switch` fails until you undo that. To go back to the version you wrote down in step 1: with a revision in the line, first put that version back in place of the new one. Then, in both cases, record it and check that it builds:

   ```bash
   nix flake lock --override-input serpantinum github:ilyamiro/serpantinum/<the version you wrote down>
   home-manager build --flake .
   rm -f result
   ```

3. **Note your current version** so you can go back to it. This command shows it:

   ```bash
   home-manager generations | head -1
   ```

   It prints one line such as `2026-12-02 11:49 : id 167 -> /nix/store/…-home-manager-generation (current)`. Copy the path after `->`, from `/nix/store/` to `-home-manager-generation`, somewhere you can find it again: it is what lets you go back (see [undoing a change](troubleshooting.md#rollback-ladder)). Then apply the update from somewhere other than the Hyprland session: a text console (`Ctrl+Alt+F3`) or a GNOME session. A broken Hyprland configuration can leave you without any shortcut to recover with.

   ```bash
   home-manager switch --flake ~/.config/home-manager -b bak
   ```

4. **Log out and back in to Hyprland.** The panels that are running were started with the old version, and the new `serpantinum` command may not be able to talk to them. Then run `hyprctl configerrors`: it must print nothing.

To see which version is installed, run `readlink -f "$(command -v serpantinum)"`: the path it prints contains the version number. Do not rely on `serpantinum -V`, which repeats what it recorded the first time Serpantinum started.

A release can rename an action that a shortcut calls (`guide` became `settings` in v2.3.0), so after an update, try your own shortcuts by hand.
