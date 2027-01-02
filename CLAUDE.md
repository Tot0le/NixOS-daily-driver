# CLAUDE.md

Guidance for an AI assistant working in this repository.

## What this is

A personal, declarative NixOS configuration for a machine shared by several accounts: GNOME for everyone, an optional Hyprland session running the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell, and one Home Manager environment per user that each user can edit and apply without `sudo`. The repository is **public**: never write personal data into it (UUIDs, partition identifiers, real names/accounts beyond the ones already committed). Note that `hosts/nixos-desktop/hardware-configuration.nix` and `hosts/nixos-victus/hardware-configuration.nix` already contain UUIDs and are an open question in `docs/dev/maintainer-notes.md`; do not add more such data on top of them.

Primary branch: `main`.

## Architecture

**Two levels of flakes.**
- System: `/etc/nixos/flake.nix`. Inputs: `nixpkgs` (`nixos-26.11`), which the system is built from, and `home-manager` (`release-26.11`) and `serpantinum` (a fixed revision), which only the accounts use: every version is written here and recorded in its `flake.lock`. Built with `nixos-rebuild` (needs `sudo`).
- User: `~/.config/home-manager/flake.nix`, one per account. Inputs: `etc-nixos`, and `nixpkgs`, `home-manager`, `serpantinum` declared as `follows = "etc-nixos/<name>"`. Built with `home-manager` (no `sudo`).

**Host discovery.** `flake.nix` reads the directory names under `hosts/` at eval time (`builtins.readDir ./hosts`) and builds one `nixosConfigurations.<name>` per directory automatically. Adding a machine means adding `hosts/<name>/` (at least `default.nix` and `users.nix`); `flake.nix` itself does not need editing. The directory name must equal `networking.hostName`.

**The `etc-nixos` input.** Every user flake seeded by a system that has this configuration active declares `etc-nixos.url = "git+file:///etc/nixos?ref=HEAD";`: this repository read as a flake, at the last commit of the branch checked out in `/etc/nixos`, so that the three `follows` reach its `flake.lock`. The user's `flake.lock` records that commit, so uncommitted changes and files only added to the index are invisible to the accounts, and a new commit or uncommitted work does not break their builds; a change, versions included, reaches a user once it is committed and they run `nix flake update etc-nixos` (`nix flake lock` alone keeps the recorded commit; see `docs/dev/status.md`). Other accounts read the repository through the `safe.directory = /etc/nixos` that `configuration.nix` writes to `/etc/gitconfig` (Nix, through libgit2, otherwise refuses with `not owned by current user`; verified with a second account on 10 December 2026). Keep it to that exact path, never `*`. Never leave a branch other than the one the machine runs checked out in `/etc/nixos`: the accounts follow `HEAD`; use a separate working tree (`git worktree add`) instead. Accounts seeded earlier have an older form: `daily-driver` at `path:/etc/nixos`, whose lock hashes the whole folder, `.git` included, so that any change there fails their builds with `NAR hash mismatch` until they update; or `etc-nixos` with `flake = false` and their own `nixpkgs`, `home-manager` and `serpantinum` addresses. `tools/migrate-home-flake.sh` moves both to the current form.

**Layouts and features.** Everything a user can have lives under `users/`:
- `users/features/*.nix` — Home Manager modules, one concern each. `base.nix` is required (it declares `my.shortcuts` and `my.serpantinum.shortcuts`); each feature adds the catalog shortcuts that call its own commands.
- `users/layouts/*.nix` — data, not modules: `{ features = [ ... ]; packages = [ ... ]; }`, the starting lists of a new account, plus an optional `notes = { <feature> = [ "..." ]; }`, comments written above that feature's line (not checked by the build: one line per string). `configuration.nix` asserts at build time, for the layouts this host's accounts use, that the format is right, `base` is listed, and every named feature file and nixpkgs attribute exists.
- `users/templates/home-flake.nix` — skeleton copied **once** into `~/.config/home-manager/flake.nix` by `configuration.nix`'s `setupUserHomes` activation script, rendered at build time by `users/render.nix` (`@USERNAME@`, and `@MODULES@` = one line per feature plus a `with pkgs; [ ... ]` package list from the layout). An account drops a feature or package by deleting its line. After that the file belongs to the user and is never regenerated: changing `layout` in `hosts/<host>/users.nix` later has no effect on an existing account.
- Each account is declared in `hosts/<host>/users.nix` (the `my.users` option, defined in `modules/users.nix`), with a `layout` name, `fullName`, and `isAdmin`.

**Serpantinum is never copied into this repository.** `users/features/hyprland-custom.nix` reads its config straight from the flake input's source tree (`config.programs.serpantinum.package.src`) at build time to generate `~/.config/hypr/config` and `~/.config/hypr/hyprland.lua`; it only patches `keybinds.lua` according to `my.serpantinum.shortcuts` (defaults from `conf/hyprland-shortcuts.nix`, overridden per account). Serpantinum is pinned to a revision written in the `serpantinum.url` line of `/etc/nixos/flake.nix`: updating means replacing that revision there, `nix flake lock`, building an account with `--override-input etc-nixos git+file:///etc/nixos`, committing, then each account runs `nix flake update etc-nixos` (see `docs/user/updating.md`). Never edit or vendor its code.

**Three places for keyboard shortcuts**, pick by scope and by what you change:
1. `my.serpantinum.shortcuts` in the account's own `~/.config/home-manager/flake.nix` — move (new key) or disable (`null`) an upstream Serpantinum shortcut for that account. Upstream defaults come from `conf/hyprland-shortcuts.nix`, which ships Serpantinum unchanged and is never edited to suit one machine or account; the option is declared in `base.nix` so that accounts without Hyprland ignore it, and the assertions in `hyprland-custom.nix` run on the merged result.
2. `conf/shortcuts.list.nix` — the shared application-shortcut catalog, read through `my.shortcuts`: an entry reaches an account only when one of its features adds it; GNOME gets every group, Hyprland every group but `fans` (converted to Lua at build time).
3. `~/.config/hypr/local.lua` — what Nix does not express: arbitrary commands, per-user Hyprland settings. Seeded once from `users/templates/hypr-local.lua`, never versioned, never overwritten afterwards.

## Verifying a change

**System** (from `/etc/nixos`):
```bash
nixos-rebuild build --flake ".#nixos-desktop"
nixos-rebuild build --flake ".#nixos-victus"
rm -f result
```
`hardware-configuration.nix` is a regular tracked file under `hosts/<host>/`, so no `git add -N` dance is needed to evaluate it — a new host just needs `git add` once its directory exists.

**User** (from `~/.config/home-manager`, not from `/etc/nixos` — the system flake has no `etc-nixos` input). The account's lock only sees committed work; to build tracked but uncommitted changes without touching the lock (untracked files stay invisible, as they will be in the commit):
```bash
home-manager build --flake . --override-input etc-nixos git+file:///etc/nixos
rm -f result
```

Never go further than `build` (i.e. never run `nixos-rebuild switch`/`boot`/`test` or `home-manager switch`, and never run anything with `sudo`) without asking the user first.

## Rules

- Never `git add -A` or `git commit -a`. Always name files explicitly.
- Never `git reset --hard` while `git status` is non-empty.
- Never run `sudo`, `nixos-rebuild switch`/`boot`/`test`, or `home-manager switch` without asking first.
- Never copy code from Serpantinum into this repository.
- Commit messages in English, `type(scope): summary` (`feat`, `fix`, `chore`, `refactor`, `docs`), one subject per commit.
- Comments explain *why*, not *what*.
- `docs/dev/status.md` is the only place that records what is unverified; the other doc pages state what is established. When you verify something listed there, update that page in the same commit and date the line.
- After any code change, check whether a page under `docs/` becomes false as a result, and flag it. Do not rewrite documentation unless asked to.
- When you change a file, update its page under `docs/dev/reference/` in the same commit; for code the maintainer wrote, see [Git workflow](#git-workflow).
- After any change under `docs/`, run `python3 -I tools/check-docs.py` and fix what it reports.
- The user's shell is zsh: always quote glob patterns (`'*.nix'`, not `*.nix`).
- A `hosts/<machine>/` generated by `install.sh` on a machine other than the maintainer's stays local: indexed with `git add` so the flake can see it, but never committed or pushed. Only the maintainer's machines are versioned: `hosts/nixos-desktop` (desktop) and `hosts/nixos-victus` (laptop).
- Never run `nix-collect-garbage -d`: `nix.gc` already deletes generations older than 14 days, and those are the only rollback points this setup has.
- Never enable automatic suspend. It hard-locks the maintainer's desktop, `hosts/nixos-desktop` (AMD A520 chipset XHCI bug, see `docs/dev/troubleshooting.md`).

## Git workflow

`/etc/nixos` always has `main` checked out. Small changes are committed directly on `main`. Larger work happens on a branch in a separate worktree and reaches `main` by fast-forward only. Never rewrite history (`rebase`, `reset` on commits already pushed) or `push --force` without asking first. The working directory can contain uncommitted changes that are not yours — never discard or overwrite them without checking `git status` first.

**Author of a commit.** Commit your own work with `git commit --author="Claude <noreply@anthropic.com>"`, without a `Co-Authored-By` line: the author says who wrote the change, and the maintainer, who stays the committer, does not get the credit for yours. Never change the Git configuration for this, nor the author of the maintainer's commits.

**What goes in a commit.**
- You write the code: one commit per logical change, with its documentation.
- The maintainer wrote the code and you document it afterwards: a single documentation commit for the whole piece of work. If you also change code, that change has its own commit, with its documentation.

## Known traps

- Under the Lua Hyprland configuration, `hyprctl binds` does not show commands (`dispatcher: __lua`); read the generated files (`~/.config/hypr/config/keybinds.lua`, `~/.config/hypr/hyprland.lua`) instead.
- Stop the Serpantinum shell with `serpantinum kill`, never `pkill quickshell` (it leaves helper scripts running).
- `serpantinum msg workspace N` has no effect under the Lua configuration. Workspaces are bound directly by physical key code in `users/features/hyprland-custom.nix`, not through that command.
