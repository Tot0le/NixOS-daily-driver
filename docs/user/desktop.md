# GNOME or Hyprland

*Before: [install](install.md) or [first login](first-login.md).*

Every account gets GNOME. An account whose layout also imports `hyprland-custom.nix` additionally gets a Hyprland session, with the [Serpantinum](https://github.com/ilyamiro/serpantinum) desktop shell around it.

At the login screen, the gear icon next to your account offers a choice of session when more than one is available. Hyprland generally needs 3D acceleration, so it may not start in a virtual machine; GNOME is the safe choice there, and the one to fall back to if a Hyprland change leaves you without a bar or shortcuts (see [troubleshooting](troubleshooting.md#rollback-ladder)).

Shortcuts differ between the two: see [shortcuts](shortcuts.md), which only applies to accounts whose layout imports `hyprland-custom.nix`.

Why two desktops exist, and what Serpantinum actually is, is explained in [concepts](../dev/concepts.md#the-desktop-shell).
