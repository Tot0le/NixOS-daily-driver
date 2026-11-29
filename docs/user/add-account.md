# Add or change an account

*Needs `sudo`: this changes the machine, not just your own account. Before: [concepts](../dev/concepts.md).*

Accounts are the entries of `my.users` in `hosts/<host>/users.nix`:

```nix
newname = { fullName = "New Name"; isAdmin = false; layout = "simple"; };
```

Build and activate the system (see [maintenance](../dev/maintenance.md#build-and-activate-the-system)). The system creates the Linux account (without a password) and, at activation, the account's `~/.config/home-manager/flake.nix`. Then give it a password with `sudo passwd newname`. The account's first terminal starts its first activation (see [first login](first-login.md)).

`sudo ./add_user.sh` in `/etc/nixos` automates adding the entry and rebuilding; see [status](../dev/status.md#not-verified) for what has and has not been checked on it.

Changing an entry later has two different effects. `isAdmin` takes effect at the next system activation. `layout` is only used to **create** the account's flake, which is never overwritten: for an existing account, change the line `"${daily-driver}/users/layouts/<layout>.nix"` in its `~/.config/home-manager/flake.nix`, then apply the change as described in [updating](updating.md#apply-a-change-made-in-this-repository).
