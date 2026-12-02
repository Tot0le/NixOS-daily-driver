# GNOME or Hyprland

*Before: [install](install.md) or [first login](first-login.md).*

Every account gets GNOME. Your account was also created with a "layout" — the set of applications and features it starts with, either `simple` or `all-Feature` — and only `all-Feature` additionally includes a Hyprland session, with the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell around it. To see your own layout:

```bash
grep layouts ~/.config/home-manager/flake.nix
```

Look for the line containing `users/layouts/`: the name just before `.nix`, `simple` or `all-Feature`, is your layout.

If anything about your account's desktop is unclear, ask whoever administers the machine.

At the login screen, the gear icon at the bottom right is where you pick a session. The Hyprland entry shows up there for every account, even ones whose layout does not include it — if that's you, don't choose it; what it shows in that case has not been checked. Hyprland also generally needs 3D acceleration, so it may not start in a virtual machine; GNOME is the safe choice there, and the one to fall back to if a Hyprland change leaves you without a bar or shortcuts (see [troubleshooting](troubleshooting.md#rollback-ladder)).

[Shortcuts](shortcuts.md) covers both GNOME and Hyprland.

Why two desktops exist, and what Serpantinum actually is, is explained in [concepts](../dev/concepts.md#the-desktop-shell).
