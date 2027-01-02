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

Why it takes a command: next to your `flake.nix`, the file `flake.lock` records the exact commit of `/etc/nixos` your account was built from, and your account keeps using that commit until `nix flake update etc-nixos` replaces it with the latest one. The same command also brings the versions of nixpkgs, Home Manager and Serpantinum recorded in that commit ([below](#new-versions-of-nixpkgs-home-manager-and-serpantinum)).

Nothing breaks if you wait: your account keeps building the commit it last fetched, whatever the administrator commits or changes in `/etc/nixos` meanwhile. If your `flake.nix` still has an input named `daily-driver`, or its own `nixpkgs.url` line, move it to the current format first ([below](#move-an-older-flake-to-the-current-format)).

If the change concerns Hyprland, run `hyprctl reload` afterwards so that the running session reads it.

If the build stops with ``has conflicting definition values`` after the update, your own file sets something the shared configuration now sets too: [one setting, one place](customize.md#one-setting-one-place).

## New versions of nixpkgs, Home Manager and Serpantinum

The versions every account uses are written in one place, `/etc/nixos/flake.nix`, and recorded in `/etc/nixos/flake.lock`. A flake in the current format names none of them. Its inputs say where the versions come from:

```nix
    etc-nixos.url = "git+file:///etc/nixos?ref=HEAD";
    nixpkgs.follows = "etc-nixos/nixpkgs";
    home-manager.follows = "etc-nixos/home-manager";
    serpantinum.follows = "etc-nixos/serpantinum";
```

`follows` means: the version that `/etc/nixos` recorded in the commit this account reads. Your personal inputs, packages and `my.serpantinum.shortcuts` are not concerned: they stay as you wrote them.

### For the administrator

1. **Choose the versions** in `/etc/nixos/flake.nix`, if they change: the release (`nixos-26.11` in the `nixpkgs` address and `release-26.11` in the `home-manager` one, always the same release, see [maintenance](../dev/maintenance.md#move-to-a-newer-nixos-release)), or the Serpantinum revision ([update Serpantinum](#update-serpantinum)).
2. **Record them** in `/etc/nixos/flake.lock`:

   ```bash
   cd /etc/nixos
   nix flake update nixpkgs home-manager
   ```

   This takes the latest commit of each branch. Serpantinum is pinned by a revision in its address, so it only moves when you change that address; `nix flake lock` is then enough to record it.
3. **Build before committing**, the system and your own account. The `--override-input` option makes the account read `/etc/nixos` as it is on disk, `flake.lock` included, without recording anything in your own lock:

   ```bash
   nixos-rebuild build --flake /etc/nixos#<machine>
   rm -f result
   cd ~/.config/home-manager
   home-manager build --flake . --override-input etc-nixos git+file:///etc/nixos
   rm -f result
   ```

4. **Activate the system** ([maintenance](../dev/maintenance.md#build-and-activate-the-system)), then **commit** the two files. Until then, no account sees the new versions:

   ```bash
   git -C /etc/nixos add flake.nix flake.lock
   git -C /etc/nixos commit -m "chore(flake): update nixpkgs and home-manager"
   ```

Then each account, yours included, takes them as below.

### For an account

```bash
cd ~/.config/home-manager
nix flake update etc-nixos
home-manager build --flake .
nix store diff-closures ~/.local/state/nix/profiles/home-manager ./result
home-manager switch --flake . -b bak
rm -f result
```

The first command is the only one that moves the versions: it fetches the last commit of `/etc/nixos`, and with it the versions recorded there. The second builds without changing anything, the third shows what changes, the fourth applies.

**`nix flake lock` is not enough.** It only records what is missing from `flake.lock`: the commit of `/etc/nixos` already recorded stays, and with it the old versions. `nix flake update nixpkgs` does nothing either: your flake has no `nixpkgs` of its own to update, and Nix only prints `warning: 'nixpkgs' does not match any input of this flake` (the same for `home-manager` and `serpantinum`).

### Keep your own version of an input

To stop following `/etc/nixos` for one input, replace its `follows` line with an address of your own, for example:

```nix
    serpantinum.url = "github:ilyamiro/serpantinum/<revision>";
```

or `nixpkgs.url = "github:nixos/nixpkgs/nixos-26.11";`. Then run `nix flake lock` in `~/.config/home-manager` to record it, and build as above. From then on that input no longer moves with `nix flake update etc-nixos`: it moves with `nix flake update serpantinum` (or `nixpkgs`), when you choose, and the other two keep following `/etc/nixos`. Keep the release `/etc/nixos` uses: the shared features are written and built for it. To follow `/etc/nixos` again, put the `follows` line back and run `nix flake lock`.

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

- **Fetch the shared configuration too**, so that the tools Serpantinum no longer uses are left out. A flake that follows `/etc/nixos` gets both with `nix flake update etc-nixos`; one with its own `serpantinum.url` line, with `nix flake update serpantinum etc-nixos`. Moving an older flake to the current format ([below](#move-an-older-flake-to-the-current-format)) also makes this step, if `/etc/nixos` has v2.7.4 or later.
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

An older account's `flake.nix` can differ from the current format in three ways:

- it may have a single line for its whole layout, such as `"${daily-driver}/users/layouts/all-Feature.nix"`, instead of one line per feature and application; once `/etc/nixos` has the current code, that file no longer builds (see [troubleshooting](troubleshooting.md#home-manager));
- it may read `/etc/nixos` through an input named `daily-driver`, at `path:/etc/nixos`: then any change in `/etc/nixos`, even a commit alone, makes applying anything fail with `NAR hash mismatch` until you update;
- it may name its own versions: a `nixpkgs.url` line (a revision, or a branch such as `nixos-26.11`), a `home-manager` block with a release, a `serpantinum.url` line with a revision, and an `etc-nixos` block with `flake = false`. Accounts created before January 2027 have this form; the current one [follows `/etc/nixos`](#new-versions-of-nixpkgs-home-manager-and-serpantinum).

A command makes these changes, each only if the file needs it, and leaves everything else in the file as it is: your other inputs (such as `nixpkgs-unstable`), your packages, your `my.serpantinum.shortcuts` and your comments. It writes the lists, renames `daily-driver` to `etc-nixos` everywhere the file uses it, and replaces the definitions of the four inputs with the template's lines. Run it as yourself, not with `sudo`:

```bash
/etc/nixos/tools/migrate-home-flake.sh
```

It lists what it would change, prints the change line by line (`-` removed, `+` added), then the versions your account would use afterwards, such as `nixpkgs  4feb8eb8bf30 -> 2b3e32f383b8`, and asks `Write this to …/flake.nix? (y/N)`. Only `y` writes anything. Before writing, it copies `flake.nix` and `flake.lock` to `flake.nix.bak-<date>-<time>` and `flake.lock.bak-<date>-<time>` next to them; it never replaces an older backup. Then fetch the versions and check before applying:

```bash
cd ~/.config/home-manager
nix flake update etc-nixos
home-manager build --flake .
nix store diff-closures ~/.local/state/nix/profiles/home-manager ./result
home-manager switch --flake . -b bak
rm -f result
```

Read the versions it shows before answering: an older account moves to the versions of `/etc/nixos`, which can be a new release of Home Manager or of Serpantinum ([From Serpantinum 2.3.0 to 2.7.4](#from-serpantinum-230-to-274) says what that one changes), or an older nixpkgs than the one a branch such as `nixos-26.11` had brought. To keep your own version of one of them, answer `y`, then put your own line back afterwards ([keep your own version of an input](#keep-your-own-version-of-an-input)).

A file already in the current format gets `nothing to do`. It stops without writing anything if `flake.nix` or its folder cannot be written, if the file has more than one layout line, or neither a layout line nor a line for `base.nix`, if its layout no longer exists in `/etc/nixos`, if it does not have exactly one line `url = "path:/etc/nixos";` while it still has `daily-driver`, if it already uses the name `etc-nixos` besides `daily-driver`, if the definition of one of the four inputs holds something the template never wrote (another setting, or a comment of your own inside it), which would be lost, if it would change one of your own inputs, or if the result would not be valid Nix. It then says which line, and the change is yours to make by hand: the template's lines are in the example [above](#new-versions-of-nixpkgs-home-manager-and-serpantinum).

To go back, copy the two backups over `flake.nix` and `flake.lock`, then build and switch. The lists it writes are the layout's lists as they are today: with `all-Feature`, that includes `lunar-azerty.nix`, Lunar Client with a fix that no rule of Lunar or of Hypixel explicitly allows ([read this first](lunar-client.md)). From then on, removing or adding a feature works as in [add software](add-software.md#remove-or-add-a-feature-or-an-application).

## Update one package taken from unstable

If you took a package from `nixos-unstable` ([how](add-software.md#one-package-in-a-newer-version)), it stays at the version recorded in your `flake.lock` until you ask for a newer one:

```bash
cd ~/.config/home-manager
nix flake update nixpkgs-unstable
home-manager switch --flake . -b bak
```

The name after `update` is what limits the change: only that input moves, so only the packages you take from it can change. `nix flake update` without a name would move every input at once.

## Update Serpantinum

Serpantinum, the desktop shell around Hyprland, only changes when its revision changes in `/etc/nixos/flake.nix` and an account fetches it, so new shortcuts or a redesigned panel never arrive by surprise. Steps 1 and 2 are the administrator's, steps 3 and 4 each account's. An account that [keeps its own](#keep-your-own-version-of-an-input) `serpantinum.url` line makes all four in its own flake, as noted at each step. This only concerns accounts with Hyprland (see [GNOME or Hyprland](desktop.md)).

1. **Read what changed.** This needs a copy of Serpantinum's own repository in your home folder. It is only used to read what changed; updating that copy does not change what is installed. Download it once, here into `~/serpantinum`:

   ```bash
   git clone https://github.com/ilyamiro/serpantinum.git ~/serpantinum
   ```

   Then, each time you update, replace `<path to your clone of ilyamiro/serpantinum>` below with where you put it (`~/serpantinum` with the command above). With your own `serpantinum.url` line, read `~/.config/home-manager/flake.lock` instead of `/etc/nixos/flake.lock`:

   ```bash
   clone=<path to your clone of ilyamiro/serpantinum>
   old=$(jq -r '.nodes.serpantinum.locked.rev' /etc/nixos/flake.lock)
   git -C "$clone" pull --ff-only
   new=$(git -C "$clone" tag --list 'v*' --sort=-version:refname | head -1)
   echo "$new"
   git -C "$clone" log --oneline "$old".."$new" | head -20
   git -C "$clone" diff "$old" "$new" -- CHANGELOG.md compositors/hyprland/config/keybinds.lua
   ```

   The first two lines remember where the copy is and which version is recorded now; the next three update the copy and print the newest published version, such as `v2.7.4`; the last two show what changed since, then the changes to its changelog and to its shortcuts. Before going further, write down the current version: the value of `old`, which `echo "$old"` prints. It is what lets you go back if step 2 goes wrong. Look for shortcuts that appeared, moved or were renamed, and check that none of the keys an account moves in its `my.serpantinum.shortcuts` ([shortcuts](shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself)) now does something else. If a shortcut that an account moves was renamed or removed, its build fails with a message saying so.

2. **Write the new revision and only build it.** In the `serpantinum.url` line of `/etc/nixos/flake.nix` (with your own line: of `~/.config/home-manager/flake.nix`), replace the long hexadecimal number after `serpantinum/` with the revision of the newest published version, which this prints:

   ```bash
   git -C "$clone" rev-parse "$new^{commit}"
   ```

   If your own line is only `"github:ilyamiro/serpantinum"`, without a revision, add `/` and the revision at the end of the address: without one, Nix takes whatever its author wrote last, published or not, and that may not build.

   Then record the revision and build your own account with it, without committing anything yet:

   ```bash
   cd /etc/nixos
   nix flake lock
   cd ~/.config/home-manager
   home-manager build --flake . --override-input etc-nixos git+file:///etc/nixos
   rm -f result
   ```

   With your own line, record and build in your flake instead: `nix flake lock`, then `home-manager build --flake .` and `rm -f result`, from `~/.config/home-manager`.

   If the build fails, put the version you wrote down in step 1 back in place of the new one, run `nix flake lock` again, and build again to check. Once it builds, the administrator commits the two files, as in [for the administrator](#for-the-administrator):

   ```bash
   git -C /etc/nixos add flake.nix flake.lock
   git -C /etc/nixos commit -m "chore(flake): take Serpantinum <version>"
   ```

3. **Note your current version** so you can go back to it. This command shows it:

   ```bash
   home-manager generations | head -1
   ```

   It prints one line such as `2026-12-02 11:49 : id 167 -> /nix/store/…-home-manager-generation (current)`. Copy the path after `->`, from `/nix/store/` to `-home-manager-generation`, somewhere you can find it again: it is what lets you go back (see [undoing a change](troubleshooting.md#rollback-ladder)). Then fetch the new version (not needed with your own line, already recorded in step 2), and apply it from somewhere other than the Hyprland session: a text console (`Ctrl+Alt+F3`) or a GNOME session. A broken Hyprland configuration can leave you without any shortcut to recover with.

   ```bash
   cd ~/.config/home-manager
   nix flake update etc-nixos
   home-manager switch --flake ~/.config/home-manager -b bak
   ```

4. **Log out and back in to Hyprland.** The panels that are running were started with the old version, and the new `serpantinum` command may not be able to talk to them. Then run `hyprctl configerrors`: it must print nothing.

To see which version is installed, run `readlink -f "$(command -v serpantinum)"`: the path it prints contains the version number. Do not rely on `serpantinum -V`, which repeats what it recorded the first time Serpantinum started.

A release can rename an action that a shortcut calls (`guide` became `settings` in v2.3.0), so after an update, try your own shortcuts by hand.
