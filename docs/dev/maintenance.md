# Maintenance

*Before: [concepts](concepts.md). For whoever administers the machine: everything here needs `sudo`, or changes what every user gets. Per-user tasks are in [updating](../user/updating.md) and [add software](../user/add-software.md). Adding or changing an account is in [add an account](../user/add-account.md). If something goes wrong, read the [rollback ladder](../user/troubleshooting.md#rollback-ladder) first.*

## Keep receiving upstream updates

> [!WARNING]
> **Never modify a file that came with this repository.** On a machine installed from this public repository, every tracked file except your own `hosts/<machine>/` is upstream: the maintainer's next commits rewrite it. If you edit one, Git refuses every later update that touches the same file, until you undo your edit.

Personal settings go in each account's own `~/.config/home-manager/flake.nix`: applications ([add software](../user/add-software.md)), aliases and other options ([change your own environment](../user/customize.md)), Serpantinum shortcuts ([shortcuts](../user/shortcuts.md#move-or-disable-a-serpantinum-shortcut-for-yourself)). Settings shared by every account of one machine are not provided yet ([settings levels](settings-levels.md)): until then, set them in each account's flake. Your `hosts/<machine>/` is the only part of `/etc/nixos` that is yours to edit; it stays staged and never committed ([machines](concepts.md#machines)). A [layout you add](reference/users/layouts/README.md#add-a-layout) is treated the same way.

To fetch the maintainer's updates, run this as the administrator, who owns `/etc/nixos` since the installation (no `sudo`):

```bash
git -C /etc/nixos pull --ff-only
```

`--ff-only` only moves your copy forward to the maintainer's last commit, and refuses anything else instead of mixing your changes with the maintainer's. Your staged `hosts/<machine>/` is left as it is. Then [build and activate the system](#build-and-activate-the-system) if the update changed it, and each account takes the new commit when it chooses ([deliver a change to the accounts](#deliver-a-change-to-the-accounts)).

**One exception:** the update of 2 January 2027 moves Lunar Client from the system to the accounts. The accounts that use it must take the new commit **before** you activate the system ([Lunar Client](../user/lunar-client.md#if-lunar-disappeared-or-no-longer-opens)).

**If you already modified an upstream file**, the pull stops:

- with `Your local changes to the following files would be overwritten by merge` when the change is not committed. Save it, put the file back as upstream wrote it, then pull again:

  ```bash
  cd /etc/nixos
  git diff -- <file> > ~/my-change.diff
  git restore <file>
  git pull --ff-only
  ```

  `git restore` throws your edit away, which is why it is saved in `~/my-change.diff` first. Then redo it at the right level, usually in the accounts' flakes, reading that file for what you had changed.
- with `Diverging branches can't be fast-forwarded` when you committed it. Save your commits, then move your copy back onto the maintainer's history:

  ```bash
  cd /etc/nixos
  git fetch
  git log --oneline origin/main..HEAD
  git format-patch origin/main -o ~/my-commits
  git reset --keep origin/main
  git add hosts/<machine>
  ```

  The second command lists the commits that are only yours; the third saves each of them as a file in `~/my-commits`. `git reset --keep` stops rather than overwrite a file you changed without committing. It also **unstages** your `hosts/<machine>/`, which then shows as untracked and becomes invisible to the system flake: the last command stages it again, so do not skip it. Do the same with a layout you added in `users/layouts/`. An account whose lock names one of the commits you dropped is in the situation described under [deliver a change to the accounts](#deliver-a-change-to-the-accounts) (rewritten history). Then redo your changes at the right level.

These three outcomes (a clean pull with `hosts/<machine>/` staged, and both ways out) were reproduced on two clones of this repository on 16 December 2026 ([status](status.md#verified)).

## Build and activate the system

`hardware-configuration.nix` is a normally tracked file under `hosts/<host>/`, like the rest of that directory, so a new one just needs `git add` before the flake can see it (flakes only see Git-tracked files).

```bash
cd /etc/nixos
nixos-rebuild build --flake .#nixos-desktop
nix store diff-closures /run/current-system ./result
sudo nixos-rebuild switch --flake .#nixos-desktop
rm -f result
```

- `build` changes nothing.
- `switch` makes the result the default generation; the previous one stays available for a rollback (see the [rollback ladder](../user/troubleshooting.md#rollback-ladder)). For a change that moves to a different NixOS release, use `sudo nixos-rebuild boot --flake .#nixos-desktop` followed by a reboot instead of `switch` from a graphical session: switching under a desktop session during a release change has frozen it before, see [troubleshooting](troubleshooting.md#system).
- `test` (`sudo nixos-rebuild test --flake .#nixos-desktop`) activates the result only until the next reboot, without making it the default: useful to try something riskier first. After a reboot from a `test` activation, the system returns to the previous default generation, whatever that is — see [troubleshooting](../user/troubleshooting.md#flakes-and-git) if that generation predates the flake setup.

Do not use `git commit -a`.

## Deliver a change to the accounts

Each account reads this repository at a commit of the branch checked out in `/etc/nixos` ([concepts](concepts.md#two-levels-two-flakes)). A change under `users/`, `conf/` or `scripts/` therefore reaches the accounts once it is committed there; each account then takes it when it chooses, with `nix flake update etc-nixos` ([updating](../user/updating.md#apply-a-change-made-in-this-repository)). Work not committed yet is invisible to them, and neither a new commit nor uncommitted work breaks their builds.

To try an uncommitted change on your own account first, build it from the working tree without recording anything in your lock. `git+file:` without `?ref=` reads tracked files as they are on disk and leaves out untracked ones, as the commit will: a new file you forgot to `git add` fails here too.

```bash
cd ~/.config/home-manager
home-manager build --flake . --override-input etc-nixos git+file:///etc/nixos
rm -f result
```

**Keep only the branch the machine runs checked out in `/etc/nixos`.** The accounts follow `HEAD`: an account that updates while another branch is checked out takes that branch. Work on any other branch in a separate working tree, which shares the repository but leaves `/etc/nixos` on its branch:

```bash
git -C /etc/nixos worktree add <folder> <branch>
```

Rewriting the history of the branch the accounts follow (a squash, a rebase), or checking out another branch in `/etc/nixos` and deleting the old one, can leave an account's lock naming a commit the repository no longer has; what Nix does then is not verified ([status](status.md#not-verified)). Once the new history is checked out in `/etc/nixos`, each account runs `nix flake update etc-nixos` when it chooses, which locks a commit of the new history.

## Clean up at the end of a piece of work

A test Minecraft server takes 130 to 220 MB, and tests are often run several times: left in place, they fill the disk. At the end of each piece of work, before the report, delete the test servers and every other test folder it created, wherever they are (scratch area, tmux socket folders in `$XDG_RUNTIME_DIR`), then the working tree and the branch once merged.

First check that nothing runs in them any more (`pgrep -x java`, then `readlink /proc/<pid>/cwd` for each process found; the same for `tmux`, `nix-shell` and a bot's `python3`). Delete only folders this work created, named one by one: a pattern could match those of another piece of work, or a real server.

## Move to a newer nixpkgs

The versions of nixpkgs, Home Manager and Serpantinum are written in `flake.nix` and recorded in `flake.lock`, for the system and for every account that follows them ([concepts](concepts.md#two-levels-two-flakes)). Update them here, build the system and your own account, activate, then commit; each account takes them with `nix flake update etc-nixos`. The commands: [updating](../user/updating.md#new-versions-of-nixpkgs-home-manager-and-serpantinum).

```bash
cd /etc/nixos
nix flake update nixpkgs home-manager
```

An account that defines its own `nixpkgs` ([keep your own version](../user/updating.md#keep-your-own-version-of-an-input)) does not follow: it moves with `nix flake update nixpkgs` in its own flake, and until then may fail to build something the system builds (see [troubleshooting](../user/troubleshooting.md#flakes-and-git)).

A kernel update can also fill a small `/boot` partition (see [troubleshooting](troubleshooting.md#system)).

## Move to a newer NixOS release

The same steps, after changing the release itself: in `flake.nix`, the `nixpkgs` address (`nixos-26.11`) and the `home-manager` one (`release-26.11`), which must name the same release, and the places that go with it, listed in [`configuration.nix`](reference/configuration.nix.md#known-traps). An account that follows `/etc/nixos` changes nothing in its own `flake.nix`: it gets the release with `nix flake update etc-nixos`. One that defines its own `nixpkgs` or `home-manager` changes that line itself. Never change `system.stateVersion` or `home.stateVersion` ([concepts](concepts.md)).

Activate the system with `nixos-rebuild boot` and a restart, not `switch` ([why](#build-and-activate-the-system)), then commit, then each account.

Going back to an older generation brings the programs back, not their data. Close Firefox and copy `~/.mozilla/firefox` before the first start on the new release: nixpkgs' Firefox 157 was built to open a profile already used by a newer version without refusing it (`MOZ_ALLOW_DOWNGRADE`), and Mozilla does not support that.
