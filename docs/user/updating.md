# Updating

*Before: [shortcuts](shortcuts.md). Everything here only affects your own account and needs no `sudo`.*

Your account does not pick up changes by itself: it keeps exactly the versions it was last set up with until you ask for newer ones. That is deliberate, so nothing changes under your feet. Updating is always two steps, fetching the newer version and then applying it, and you can check that it builds in between without changing anything. Why it works this way: [how this works](../dev/concepts.md#version-pinning).

## Apply a change made in this repository

When the administrator changes the shared configuration in `/etc/nixos`, for example a feature or the shortcut list, your account does not see it at once. It arrives in three steps:

1. the administrator **commits** the change in `/etc/nixos` (with Git); what is not committed yet cannot be fetched at all;
2. you **fetch** it, from your own configuration folder:

   ```bash
   cd ~/.config/home-manager
   nix flake update etc-nixos
   ```

   This fetches the last commit of `/etc/nixos` (`etc-nixos` is the name your configuration gives to that repository) without updating anything else. The commands only work from your configuration folder: run from `/etc/nixos` by mistake, the second one only prints `warning: 'etc-nixos' does not match any input of this flake` and changes nothing;
3. you **apply** it, as after any change to your own file: build, compare, switch, as described in [apply a change](customize.md#apply-a-change). In short, `home-manager switch --flake . -b bak` from the same folder.

Why it takes a command: next to your `flake.nix`, the file `flake.lock` records the exact commit of `/etc/nixos` your account was built from, and your account keeps using that commit until `nix flake update etc-nixos` replaces it with the latest one.

Nothing breaks if you wait: your account keeps building the commit it last fetched, whatever the administrator commits or changes in `/etc/nixos` meanwhile. If your `flake.nix` still has an input named `daily-driver`, move it to the current format first ([below](#move-an-older-flake-to-the-current-format)).

If the change concerns Hyprland, run `hyprctl reload` afterwards so that the running session reads it.

If the build stops with ``has conflicting definition values`` after the update, your own file sets something the shared configuration now sets too: [one setting, one place](customize.md#one-setting-one-place).

## Serpantinum shortcuts now live in your own flake

*Only for an account whose flake lists `hyprland-custom.nix`, and only once.*

Until December 2026, `/etc/nixos/conf/hyprland-shortcuts.nix` moved four Serpantinum shortcuts for every Hyprland account: closing a window on `SUPER + X` instead of `SUPER + Q`, reloading the shell on `SUPER + SHIFT + R` instead of `SUPER + R`, the clipboard on `SUPER + V` instead of `SUPER + C`, and the volume panel, on `SUPER + V`, disabled. That file now ships Serpantinum's shortcuts unchanged, and each account moves its own in its flake ([shortcuts](shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself)).

To keep those four shortcuts, add this block to your `~/.config/home-manager/flake.nix`, under `# Personal additions go below this line`, **before** fetching the new commit:

```nix
          # Serpantinum shortcuts moved (new key) or disabled (null). The full
          # list of keys is in /etc/nixos/conf/hyprland-shortcuts.nix
          {
            my.serpantinum.shortcuts = {
              "SUPER + Q" = "SUPER + X";          # close the window
              "SUPER + R" = "SUPER + SHIFT + R";  # serpantinum reload
              "SUPER + C" = "SUPER + V";          # clipboard
              "SUPER + V" = null;                 # volume panel, frees the key
            };
          }
```

Then fetch, build, compare and apply as [above](#apply-a-change-made-in-this-repository), and run `hyprctl reload`.

The order matters, though neither mistake breaks anything. Fetch first without the block, and the build succeeds, but your four shortcuts quietly go back to Serpantinum's. Add the block but do not fetch, and the build stops with ``The option `my.serpantinum' does not exist``, because the commit your account reads does not have it yet; nothing is applied, and `nix flake update etc-nixos` fixes it. If you do not want these four shortcuts, fetch without the block: Serpantinum's own come back.

## From Serpantinum 2.3.0 to 2.7.4

*Only for an account whose flake lists `hyprland-custom.nix`, and only once. The steps are those of [update Serpantinum](#update-serpantinum); this is what this version changes.*

- **Fetch the shared configuration too**, with `nix flake update serpantinum etc-nixos`, so that the tools Serpantinum no longer uses are left out.
- **Copy Serpantinum's own files before switching.** Going back to an older generation restores the programs, not the files the new version rewrites: `~/.config/serpantinum` (your settings) and `~/.local/state/serpantinum`. Copy `~/.cache/cliphist` too, as a precaution: it is the old clipboard history, which the new version only reads.
- **The equalizer has to be set again.** Serpantinum now has its own audio engine instead of EasyEffects, and v2.7.4 does not take over the old settings. EasyEffects is no longer installed; if you use it for something else, such as your microphone, add `easyeffects` to your applications ([add software](add-software.md#a-package-from-nixpkgs)).
- **The clipboard history is kept by Serpantinum itself**, instead of `cliphist`, which is no longer installed. According to its documentation, it imports the old history once.
- **Once a day, Serpantinum sends an empty request to its author's server**, to count its users. This configuration turns that off for new accounts only, because it never rewrites your settings. To turn it off, uncheck **Daily ping** in the General tab of Serpantinum's settings, or, before the first start of the new version, set `"dailyPing": false` inside `"general"` in `~/.config/serpantinum/settings.json`.
- **Ski becomes your file manager** if your flake is in the current format; otherwise Nautilus stays ([below](#ski-as-the-file-manager)).

## Ski as the file manager

*For an account whose flake lists `hyprland-custom.nix`. Any other keeps Nautilus unless it [asks for Ski](customize.md#choose-your-file-manager).*

Since the end of December 2026, an account with Hyprland uses Ski, the file manager that comes with Serpantinum, instead of Nautilus, once its flake hands Serpantinum over to the shared features. Accounts created since 9 December 2026 do, and get Ski at their next `nix flake update etc-nixos` if their Serpantinum has it (v2.7.4 does, v2.3.0 does not). To keep Nautilus, or to choose later: [choose your file manager](customize.md#choose-your-file-manager).

An older flake loads Serpantinum itself, with this line in its list of `modules`:

```nix
          serpantinum.homeManagerModules.default
```

It keeps Nautilus, without any error. To get Ski, delete that line and add this one just under `inherit pkgs;`:

```nix
        extraSpecialArgs = { inherit serpantinum; };
```

Do both or neither: with only one of them, the build stops. Then fetch, build, compare and apply as [above](#apply-a-change-made-in-this-repository), and log out and back in.

## Check a change without applying it

To make sure a change builds before applying it, run these two instead of `home-manager switch`, from `~/.config/home-manager`. The first builds everything but changes nothing on your account; the second deletes the `result` link it leaves in the folder. To also see what would change, see [apply a change](customize.md#apply-a-change).

```bash
home-manager build --flake .
rm -f result
```

## Move an older flake to the current format

An older account's `flake.nix` can differ from the current format in two ways. It may have a single line for its whole layout, such as `"${daily-driver}/users/layouts/all-Feature.nix"`, instead of one line per feature and application; once `/etc/nixos` has the current code, that file no longer builds (see [troubleshooting](troubleshooting.md#home-manager)). And it may read `/etc/nixos` through an input named `daily-driver`, at `path:/etc/nixos`: then any change in `/etc/nixos`, even a commit alone, makes applying anything fail with `NAR hash mismatch` until you update. A command makes both changes, each only if the file needs it, and leaves everything else in the file as it is, your own additions included: it writes the lists, and it renames the input `etc-nixos` with the address new accounts get, everywhere the file uses it. First, see what it would change:

```bash
/etc/nixos/tools/migrate-home-flake.sh
```

It prints the change and writes nothing. If it looks right, run it again with `--apply`: it keeps your current file as `flake.nix.bak` next to it, then writes the new one. Then fetch the last commit of `/etc/nixos` under the new name and check that it builds, as above:

```bash
cd ~/.config/home-manager
nix flake update etc-nixos
home-manager build --flake .
rm -f result
```

Run it as yourself, not with `sudo`. A file already in the current format gets `nothing to do`. It stops without writing anything if `flake.nix.bak` already exists, if `flake.nix` cannot be written, if the file has more than one layout line, or neither a layout line nor a line for `base.nix`, if its layout no longer exists in `/etc/nixos`, if it does not have exactly one line `url = "path:/etc/nixos";`, if it already uses the name `etc-nixos` besides `daily-driver`, or if the result would not be valid Nix. To go back, put `flake.nix.bak` back in place of `flake.nix`. The lists it writes are the layout's lists as they are today. From then on, removing or adding a feature works as in [add software](add-software.md#remove-or-add-a-feature-or-an-application).

## Update one package taken from unstable

If you took a package from `nixos-unstable` ([how](add-software.md#one-package-in-a-newer-version)), it stays at the version recorded in your `flake.lock` until you ask for a newer one:

```bash
cd ~/.config/home-manager
nix flake update nixpkgs-unstable
home-manager switch --flake . -b bak
```

The name after `update` is what limits the change: only that input moves, so only the packages you take from it can change. `nix flake update` without a name would move every input at once.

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
   new=$(git -C "$clone" tag --list 'v*' --sort=-version:refname | head -1)
   echo "$new"
   git -C "$clone" log --oneline "$old".."$new" | head -20
   git -C "$clone" diff "$old" "$new" -- CHANGELOG.md compositors/hyprland/config/keybinds.lua
   ```

   The first two lines remember where the copy is and which version you have now; the next three update the copy and print the newest published version, such as `v2.7.4`; the last two show what changed since your version, then the changes to its changelog and to its shortcuts. Before going further, write down the version you have now: the value of `old`, which `echo "$old"` prints. It is what lets you go back if step 2 goes wrong. Look for shortcuts that appeared, moved or were renamed, and check that none of the keys you move in your own `my.serpantinum.shortcuts` ([shortcuts](shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself)) now does something else. If a shortcut that you move was renamed or removed, the next step fails with a message saying so.

2. **Fetch the new version and only build it.** How depends on the `serpantinum.url` line of your `~/.config/home-manager/flake.nix`.

   If it ends with a revision, a long hexadecimal number after `serpantinum/` (accounts created since 9 December 2026 have one), your account stays on that revision until you change it, and `nix flake update serpantinum` does nothing. Replace the number with the revision of the newest published version, which this prints:

   ```bash
   git -C "$clone" rev-parse "$new^{commit}"
   ```

   If the line is only `"github:ilyamiro/serpantinum"`, without a revision, `nix flake update serpantinum` fetches whatever its author wrote last, published or not, and that may not build. Add `/` and the revision at the end of the address, to take the published version instead.

   Then record the revision you wrote, and build:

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
