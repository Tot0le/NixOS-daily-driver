# GNOME or Hyprland

*Before: [install](install.md) or [first login](first-login.md).*

Every account gets GNOME. An account also has a Hyprland session, with the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell around it, when its configuration file lists the feature `hyprland-custom`. Accounts created with the `all-Feature` layout start with it, accounts created with `simple` do not, and any account can add or remove the line ([add software](add-software.md#remove-or-add-a-feature-or-an-application)). To check yours:

```bash
grep hyprland-custom ~/.config/home-manager/flake.nix
```

A line such as `"${etc-nixos}/users/features/hyprland-custom.nix"` (`${daily-driver}` in an older flake) means you have it; no output means you do not.

If anything about your account's desktop is unclear, ask whoever administers the machine.

At the login screen, the gear icon at the bottom right is where you pick a session. The Hyprland entry shows up there for every account, even ones that do not have it — if that's you, don't choose it; what it shows in that case has not been checked. Hyprland also generally needs 3D acceleration, so it may not start in a virtual machine; GNOME is the safe choice there, and the one to fall back to if a Hyprland change leaves you without a bar or shortcuts (see [troubleshooting](troubleshooting.md#rollback-ladder)).

[Shortcuts](shortcuts.md) covers both GNOME and Hyprland.

Why two desktops exist, and what Serpantinum actually is, is explained in [concepts](../dev/concepts.md#the-desktop-shell).
