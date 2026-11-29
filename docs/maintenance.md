# Maintenance

*Before: [concepts](dev/concepts.md). For whoever administers the machine: everything here needs `sudo`, or changes what every user gets. Per-user tasks are in [updating](user/updating.md) and [add software](user/add-software.md). If something goes wrong, read the [rollback ladder](troubleshooting.md#rollback-ladder) first.*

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
- `switch` makes the result the default generation; the previous one stays available for a rollback (see the [rollback ladder](troubleshooting.md#rollback-ladder)). For a change that moves to a different NixOS release, use `sudo nixos-rebuild boot --flake .#nixos` followed by a reboot instead of `switch` from a graphical session: switching under a desktop session during a release change has frozen it before, see [troubleshooting](troubleshooting.md#system).
- `test` (`sudo nixos-rebuild test --flake .#nixos`) activates the result only until the next reboot, without making it the default: useful to try something riskier first. After a reboot from a `test` activation, the system returns to the previous default generation, whatever that is — see [troubleshooting](troubleshooting.md#flakes-and-git) if that generation predates the flake setup.

Do not use `git commit -a`.

## Add or change an account

Accounts are the entries of `my.users` in `hosts/<host>/users.nix`:

```nix
newname = { fullName = "New Name"; isAdmin = false; layout = "simple"; };
```

Build and activate the system as above. The system creates the Linux account (without a password) and, at activation, the account's `~/.config/home-manager/flake.nix`. Then give it a password with `sudo passwd newname`. The account's first terminal starts its first activation (see [first login](user/first-login.md)).

`add_user.sh` automates adding the entry and rebuilding; see [status](dev/status.md#not-verified) for what has and has not been checked on it.

Changing an entry later has two different effects. `isAdmin` takes effect at the next system activation. `layout` is only used to **create** the account's flake, which is never overwritten: for an existing account, change the line `"${daily-driver}/users/layouts/<layout>.nix"` in its `~/.config/home-manager/flake.nix`, then apply the change as described in [updating](user/updating.md#apply-a-change-made-in-this-repository).

## Move to a newer nixpkgs

Update the system first, then bring each user to the same revision; otherwise a user flake locks a newer nixpkgs than the system, which can fail to build something the system builds (see [troubleshooting](troubleshooting.md#flakes-and-git)).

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
