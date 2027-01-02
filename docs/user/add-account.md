# Add or change an account

*Needs `sudo`: this changes the whole machine, not just your own account, so it is the administrator's job. Afterwards, the new person follows [first login](first-login.md).*

## With the script

From the folder `/etc/nixos`, run `sudo ./add_user.sh`. It asks four questions: the username, the full name, whether the person is an administrator (an administrator can use `sudo`; the default is no), and the layout, the list of applications and features the account starts with (`simple` by default, or `all-Feature`, the only one that includes Hyprland; it also includes Lunar Client with a keyboard fix that no rule of Lunar or of Hypixel explicitly allows: [read this first](lunar-client.md)). It then creates the account, asks you to choose its password, adds the account to this machine's list, and applies the change straight away. The new person can remove items from the list at their first terminal, before anything is installed ([first login](first-login.md)). What has been tested of this script: [status](../dev/status.md#not-verified).

Whatever you answer to the administrator question, every account on this machine can in practice act as an administrator (see [what is shared by every machine](install.md#3-review-what-is-shared-by-every-machine)).

## By hand

The machine's accounts are listed in `hosts/<host>/users.nix`, under `my.users`, one line per account:

```nix
newname = { fullName = "New Name"; isAdmin = false; layout = "simple"; };
```

After adding a line, apply the change to the system (see [maintenance](../dev/maintenance.md#build-and-activate-the-system)). The account then exists, without a password, along with its own configuration file, `~/.config/home-manager/flake.nix`. Give it a password with `sudo passwd newname`. Its own environment is set up the first time it opens a terminal (see [first login](first-login.md)).

## Changing an account later

The two settings do not behave the same way:

- `isAdmin` can be changed in `hosts/<host>/users.nix` at any time; it takes effect the next time the system change is applied.
- `layout` is only used once, when the account is created. Changing it in `hosts/<host>/users.nix` afterwards does nothing for an existing account, because its configuration file is never overwritten. Instead, the account adds or deletes the lines of features and applications in its own `~/.config/home-manager/flake.nix` ([add software](add-software.md#remove-or-add-a-feature-or-an-application)); the layouts' lists are in `/etc/nixos/users/layouts/`. To give new accounts another list, [add a layout](../dev/reference/users/layouts/README.md#add-a-layout) rather than change one of those. Why it works this way: [how this works](../dev/concepts.md#layouts-and-features).
