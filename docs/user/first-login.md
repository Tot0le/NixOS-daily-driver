# First login

*Before: [install](install.md). This page applies the first time any account logs in, whether it was created by the installer or by `add_user.sh`.*

After the restart, the login screen lists your account. Log in with GNOME: the gear icon at the bottom right of the login screen is where you choose between GNOME and Hyprland (see [GNOME or Hyprland](desktop.md)). Then open a terminal.

## The first terminal

The first time you log in, your account's own environment (its applications, its shell, its settings) is not installed yet. It is set up from the first terminal you open. Before downloading anything, the terminal shows the path of your configuration file, `~/.config/home-manager/flake.nix`, which lists what will be installed: one line per feature (Hyprland, kitty, zsh, and so on) and one name per application. It then waits:

- **Enter** alone installs everything the file lists (anything typed before Enter installs nothing). This takes a few minutes and needs the internet, and ends with `Workspace ready`. Close the terminal and open a new one, as the message asks.
- **Ctrl+C** installs nothing, so that you can edit the file first: run `micro ~/.config/home-manager/flake.nix`, delete the lines of what you do not want (keep the line of `base.nix`), save with Ctrl+S, quit with Ctrl+Q, then open a new terminal from the menu or with a shortcut. The question comes back in each such terminal until the environment is installed; a terminal started by typing a command in the one where you pressed Ctrl+C does not ask.

What each line is, and how to add or remove one later, is in [add software](add-software.md#remove-or-add-a-feature-or-an-application).

If it ends with `ERROR: Installation failed!` instead, read the error printed above it, then open a new terminal: the question comes back until the setup has succeeded once. A mistake made while editing the file shows up here.

If nothing happens when you open a terminal, or you would rather not answer the question, start the setup yourself:

```bash
nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak
```

The `-b bak` at the end means that if a file the setup wants to write already exists in your home folder, the old one is kept with `.bak` added to its name instead of stopping everything.

To check that it worked, run `home-manager generations | head -1`: the command exists now, and it shows the version of your environment that was just created.

Why your environment is set up from a terminal rather than with the rest of the system: [how this works](../dev/concepts.md#two-levels-two-flakes).
