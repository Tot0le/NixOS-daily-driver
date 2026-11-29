# First login

*Before: [install](install.md) or [concepts](../dev/concepts.md). Applies the first time an account logs in, whether it was just created by the installer or by `add_user.sh`.*

After the reboot, the login screen lists your account. Log in with GNOME and open a terminal.

For an account whose layout includes Hyprland, the gear icon on the login screen offers the Hyprland session next to GNOME. Hyprland generally needs 3D acceleration, so it may not start in a virtual machine.

## The first terminal

When your flake exists but the `home-manager` command does not, a hook starts the first activation for you. It needs the network and takes a few minutes; close and reopen the terminal when it says so.

If it does not start by itself, run it yourself:

```bash
nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak
```

The run ends without an error, and `home-manager generations | head -1` then shows the new generation.
