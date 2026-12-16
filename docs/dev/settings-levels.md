# Settings levels

*Before: [concepts](concepts.md). How a setting that people want to change is split between this repository and the accounts, so that nobody has to edit a file they did not write. Applied so far to Serpantinum's shortcuts.*

## The principle

This repository is public, and other people install it on their own machines. Its files are **upstream** for them: every update they fetch rewrites them. An administrator who edits one of these files to suit their machine gets a conflict each time an update touches the same file ([maintenance](maintenance.md#keep-receiving-upstream-updates)). A user who has to ask the administrator to edit `/etc/nixos` for a preference of their own waits for a commit for something that concerns nobody else.

So a setting that people are expected to change is split into levels, from the most general to the most specific, and each level only overrides the one before it:

1. **upstream**: the default, in a file of this repository, which only the maintainer changes;
2. **machine**: what an administrator wants for every account of their machine. Not provided yet: see [the open question](#the-machine-level-an-open-question);
3. **account**: what one user wants, in their own `~/.config/home-manager/flake.nix`, which nobody else reads and nothing overwrites.

A user changes the last level without `sudo` and without asking anyone. The administrator never needs to edit an upstream file.

## How it is built: Serpantinum shortcuts

The setting is an option of Home Manager, `my.serpantinum.shortcuts`, of type `attrsOf (nullOr str)`: one attribute per key, as upstream's `keybinds.lua` writes it, whose value is the new key or `null`.

- **Upstream** writes its defaults in `conf/hyprland-shortcuts.nix`. `users/features/hyprland-custom.nix` sets each of them with `lib.mkDefault`, in a module whose `_file` is that file, so that an error names it.
- **The account** sets the same option in its flake, with an ordinary definition. Its value wins over upstream's.
- **The feature** reads the merged result, `config.my.serpantinum.shortcuts`, and runs its checks (unknown key, key already taken, two shortcuts on one key) on that result. Each message lists, for the key at fault, the files whose definitions set it, read from `options.my.serpantinum.shortcuts.definitionsWithLocations`. A block written inline in a flake has no file name; the message then says it comes from the account's `flake.nix`.

Three details make this work, and each one is easy to get wrong when the pattern is reused for another setting:

- **The priority goes on each value, not on the whole attribute set.** Nix merges the definitions of an `attrsOf` option attribute by attribute, comparing priorities for each attribute separately: an account that sets one key overrides that key and keeps upstream's other defaults. A single `lib.mkDefault` wrapped around the whole set is compared at the level of the option instead, and the whole set loses as soon as the account defines any key. Checked with `lib.evalModules` on 16 December 2026 ([status](status.md#verified)).
- **The option is declared in `base.nix`, which every account has, not in the feature that reads it.** An account without that feature which sets the option (copied from the documentation, say) would otherwise fail with ``The option `…' does not exist``. Declared in `base.nix`, the option is simply unused there.
- **A way to keep the upstream value must exist.** Here, a key written to itself is filtered out before the checks and the rewriting: it cancels a default without being counted as a move.

## Adding a level to another setting

1. Declare the option in `base.nix`, with a type that merges by key (`attrsOf …`), and describe in its `description` what a key and a value mean.
2. Move the current values out of the code into a data file under `conf/`, which the feature sets with `lib.mkDefault` on each value.
3. Make the feature read only the merged option, and check the result there, naming the files at fault.
4. Document the account level first in `docs/user/`, then what upstream provides.

Candidates, not done yet:

- `conf/shortcuts.list.nix`, the application shortcut catalog. Its entries are positional lists (`[ name command binding ]`) whose option type, `uniq`, refuses a second definition. Overriding a single binding, or disabling an entry, would need a new type. GNOME already has its own runtime override (`~/.config/shortcuts-override.json`, written back by `shortcut-sync-back`), so one would have to decide which wins. And every feature that feeds `my.shortcuts`, as well as the Python bridge in `base.nix`, would change with it.
- `kb_layout = "fr"`, written in the code of `hyprland-custom.nix`: a typical machine setting, which today forces a French layout on every Hyprland account of every machine.

## The machine level: an open question

What an administrator wants for every account of their machine has no place yet. The obvious spot, `hosts/<machine>/`, does not work as it stands. Accounts read this repository through their `etc-nixos` input, `git+file:///etc/nixos?ref=HEAD`, which only sees committed files ([concepts](concepts.md#two-levels-two-flakes)). On any machine but the maintainer's, `hosts/<machine>/` is staged and never committed ([machines](concepts.md#machines)), so the accounts would not see it. Committing it would give the administrator local commits, and `git pull --ff-only` would then refuse every update.

The lead to evaluate: keep the machine's settings **outside the repository**, for example in `/etc/nixos-site`, read by each account as a separate input of its flake. The administrator would have nothing to commit in `/etc/nixos`, and `git pull --ff-only` would keep working. Open points: how such an input is locked when the folder is not a Git repository; how a new account's flake gets the input (`users/templates/home-flake.nix`) and how existing accounts add it; which priority the machine level takes between `lib.mkDefault` (1000) and an ordinary definition (100), for instance `lib.mkOverride 900`, applied by a loader rather than written by the administrator; and what happens on a machine that has no such folder.
