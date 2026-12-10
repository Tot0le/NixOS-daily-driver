# CLAUDE.md

Guidance for an AI assistant working in this repository.

## What this is

A personal, declarative NixOS configuration for a machine shared by several accounts: GNOME for everyone, an optional Hyprland session running the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell, and one Home Manager environment per user that each user can edit and apply without `sudo`. The repository is **public**: never write personal data into it (UUIDs, partition identifiers, real names/accounts beyond the ones already committed). Note that `hosts/nixos/hardware-configuration.nix` and `hosts/nixos-victus/hardware-configuration.nix` already contain UUIDs and are an open question in `docs/dev/maintainer-notes.md`; do not add more such data on top of them.

Primary branch under active work: `flake-migration` (not yet merged to `main`).

## Architecture

**Two levels of flakes.**
- System: `/etc/nixos/flake.nix`. Its only input is `nixpkgs` (pinned to `nixos-26.05`). Built with `nixos-rebuild` (needs `sudo`).
- User: `~/.config/home-manager/flake.nix`, one per account. Inputs: `nixpkgs`, `home-manager`, `serpantinum`, and `daily-driver`. Built with `home-manager` (no `sudo`).

**Host discovery.** `flake.nix` reads the directory names under `hosts/` at eval time (`builtins.readDir ./hosts`) and builds one `nixosConfigurations.<name>` per directory automatically. Adding a machine means adding `hosts/<name>/` (at least `default.nix` and `users.nix`); `flake.nix` itself does not need editing. The directory name must equal `networking.hostName`.

**The `daily-driver` input.** Every user flake declares `daily-driver.url = "path:/etc/nixos"; daily-driver.flake = false;`: this repository read as a plain source tree, not as a flake. `path:` is used instead of `git+file:` — the stated reason is that `git+file:` can refuse an account that does not own `/etc/nixos`, but this has never actually been tested (`docs/dev/status.md`'s "Not verified" list); treat it as a hypothesis, not a fact. The user's `flake.lock` pins the contents of `/etc/nixos`, including uncommitted changes and the `.git` directory itself (verified 10 December 2026: commits made from another working tree, which only wrote into `.git`, were enough) — a change here reaches a user only after `nix flake update daily-driver` in their flake directory. Consequence: any change to `/etc/nixos`, committed or not, and any commit even with no file changed, makes `home-manager build`/`switch` fail with `NAR hash mismatch in input 'path:/etc/nixos'` for every user until they run that update. The input name is historical and known to be misleading (see `docs/dev/maintainer-notes.md`); do not assume renaming it is free — it appears in the template, in every already-created user flake, and in the docs.

**Layouts and features.** Everything a user can have lives under `users/`:
- `users/features/*.nix` — Home Manager modules, one concern each. `base.nix` is required (it declares `my.shortcuts`); each feature adds the catalog shortcuts that call its own commands.
- `users/layouts/*.nix` — data, not modules: `{ features = [ ... ]; packages = [ ... ]; }`, the starting lists of a new account. `configuration.nix` asserts at build time, for the layouts this host's accounts use, that the format is right, `base` is listed, and every named feature file and nixpkgs attribute exists.
- `users/templates/home-flake.nix` — skeleton copied **once** into `~/.config/home-manager/flake.nix` by `configuration.nix`'s `setupUserHomes` activation script, rendered at build time by `users/render.nix` (`@USERNAME@`, `@NIXPKGS_REV@`, and `@MODULES@` = one line per feature plus a `with pkgs; [ ... ]` package list from the layout). An account drops a feature or package by deleting its line. After that the file belongs to the user and is never regenerated: changing `layout` in `hosts/<host>/users.nix` later has no effect on an existing account.
- Each account is declared in `hosts/<host>/users.nix` (the `my.users` option, defined in `modules/users.nix`), with a `layout` name, `fullName`, and `isAdmin`.

**Serpantinum is never copied into this repository.** `users/features/hyprland-custom.nix` reads its config straight from the flake input's source tree (`config.programs.serpantinum.package.src`) at build time to generate `~/.config/hypr/config` and `~/.config/hypr/hyprland.lua`; it only patches `keybinds.lua` according to `conf/hyprland-shortcuts.nix`. New accounts pin Serpantinum to a revision written in the `serpantinum.url` line of the template, so `nix flake update serpantinum` alone does not move it: updating means replacing that revision in the user's flake, then `nix flake update serpantinum` to record it (see `docs/user/updating.md`). Never edit or vendor its code.

**Three places for keyboard shortcuts**, pick by scope:
1. `conf/hyprland-shortcuts.nix` — move or disable an upstream Serpantinum shortcut. Applies to every user whose flake lists `hyprland-custom.nix`.
2. `conf/shortcuts.list.nix` — the shared application-shortcut catalog, read through `my.shortcuts`: an entry reaches an account only when one of its features adds it; GNOME gets every group, Hyprland every group but `fans` (converted to Lua at build time).
3. `~/.config/hypr/local.lua` — one user's own overrides, seeded once from `users/templates/hypr-local.lua`, never versioned, never overwritten afterwards.

## Verifying a change

**System** (from `/etc/nixos`):
```bash
nixos-rebuild build --flake ".#nixos"
nixos-rebuild build --flake ".#nixos-victus"
rm -f result
```
`hardware-configuration.nix` is a regular tracked file under `hosts/<host>/`, so no `git add -N` dance is needed to evaluate it — a new host just needs `git add` once its directory exists.

**User** (from `~/.config/home-manager`, not from `/etc/nixos` — the system flake has no `daily-driver` input):
```bash
nix flake update daily-driver
home-manager build --flake .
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
- When a file changes, update its page under `docs/dev/reference/` in the same commit.
- After any change under `docs/`, run `python3 -I tools/check-docs.py` and fix what it reports.
- The user's shell is zsh: always quote glob patterns (`'*.nix'`, not `*.nix`).
- A `hosts/<machine>/` generated by `install.sh` on a machine other than the maintainer's stays local: indexed with `git add` so the flake can see it, but never committed or pushed. Only the maintainer's machines are versioned: `hosts/nixos` (desktop) and `hosts/nixos-victus` (laptop).
- Never run `nix-collect-garbage -d`: `nix.gc` already deletes generations older than 14 days, and those are the only rollback points this setup has.
- Never enable automatic suspend. It hard-locks the maintainer's desktop, `hosts/nixos` (AMD A520 chipset XHCI bug, see `docs/dev/troubleshooting.md`).

## Git workflow

Work happens directly on `flake-migration`, without per-topic branches. The branch's history will be squashed before merging into `main`: do not treat individual commit hashes as stable. Never rewrite history (`rebase`, `reset` on commits already pushed) or `push --force` without asking first. The working directory can contain uncommitted changes that are not yours — never discard or overwrite them without checking `git status` first.

## Known traps

- Under the Lua Hyprland configuration, `hyprctl binds` does not show commands (`dispatcher: __lua`); read the generated files (`~/.config/hypr/config/keybinds.lua`, `~/.config/hypr/hyprland.lua`) instead.
- Stop the Serpantinum shell with `serpantinum kill`, never `pkill quickshell` (it leaves helper scripts running).
- `serpantinum msg workspace N` has no effect under the Lua configuration. Workspaces are bound directly by physical key code in `users/features/hyprland-custom.nix`, not through that command.
