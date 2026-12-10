# Maintenance

*Before: [concepts](concepts.md). For whoever administers the machine: everything here needs `sudo`, or changes what every user gets. Per-user tasks are in [updating](../user/updating.md) and [add software](../user/add-software.md). Adding or changing an account is in [add an account](../user/add-account.md). If something goes wrong, read the [rollback ladder](../user/troubleshooting.md#rollback-ladder) first.*

## Build and activate the system

`hardware-configuration.nix` is a normally tracked file under `hosts/<host>/`, like the rest of that directory, so a new one just needs `git add` before the flake can see it (flakes only see Git-tracked files).

```bash
cd /etc/nixos
nixos-rebuild build --flake .#nixos
nix store diff-closures /run/current-system ./result
sudo nixos-rebuild switch --flake .#nixos
rm -f result
```

- `build` changes nothing.
- `switch` makes the result the default generation; the previous one stays available for a rollback (see the [rollback ladder](../user/troubleshooting.md#rollback-ladder)). For a change that moves to a different NixOS release, use `sudo nixos-rebuild boot --flake .#nixos` followed by a reboot instead of `switch` from a graphical session: switching under a desktop session during a release change has frozen it before, see [troubleshooting](troubleshooting.md#system).
- `test` (`sudo nixos-rebuild test --flake .#nixos`) activates the result only until the next reboot, without making it the default: useful to try something riskier first. After a reboot from a `test` activation, the system returns to the previous default generation, whatever that is — see [troubleshooting](../user/troubleshooting.md#flakes-and-git) if that generation predates the flake setup.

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
git -C /etc/nixos worktree add ~/dev/<name> <branch>
```

Rewriting the history of the branch the accounts follow (a squash, a rebase), or checking out another branch in `/etc/nixos` and deleting the old one (the merge of `flake-migration` into `main`), can leave an account's lock naming a commit the repository no longer has; what Nix does then is not verified ([status](status.md#not-verified)). Once the new history is checked out in `/etc/nixos`, each account runs `nix flake update etc-nixos` when it chooses, which locks a commit of the new history.

## Move to a newer nixpkgs

Update the system first, then bring each user to the same revision; otherwise a user flake locks a newer nixpkgs than the system, which can fail to build something the system builds (see [troubleshooting](../user/troubleshooting.md#flakes-and-git)).

```bash
cd /etc/nixos
nix flake update nixpkgs
jq -r '.nodes.nixpkgs.locked.rev' flake.lock
```

Then, for each user, with `<rev>` the revision printed above:

```bash
cd ~/.config/home-manager
nix flake lock --override-input nixpkgs github:nixos/nixpkgs/<rev>
```

A kernel update can also fill a small `/boot` partition (see [troubleshooting](troubleshooting.md#system)).
