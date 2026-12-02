# First login

*Before: [install](install.md). This page applies the first time any account logs in, whether it was created by the installer or by `add_user.sh`.*

After the restart, the login screen lists your account. Log in with GNOME: the gear icon at the bottom right of the login screen is where you choose between GNOME and Hyprland (see [GNOME or Hyprland](desktop.md)). Then open a terminal.

## The first terminal

The first time you log in, your account's own environment (its applications, its shell, its settings) is not installed yet. It is set up the first time you open a terminal. A message says `Initializing personal workspace environment...`, the setup downloads what your account needs, which takes a few minutes and needs the internet, and it ends with `Workspace ready`. Close the terminal and open a new one, as the message asks.

If it ends with `ERROR: Installation failed!` instead, read the error printed above it, then open a new terminal: the setup starts again by itself until it has succeeded once.

If nothing happens when you open a terminal, start the setup yourself:

```bash
nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak
```

The `-b bak` at the end means that if a file the setup wants to write already exists in your home folder, the old one is kept with `.bak` added to its name instead of stopping everything.

To check that it worked, run `home-manager generations | head -1`: the command exists now, and it shows the version of your environment that was just created.

Why your environment is set up from a terminal rather than with the rest of the system: [how this works](../dev/concepts.md#two-levels-two-flakes).
