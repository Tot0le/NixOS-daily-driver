# First login

*Before: [install](install.md). This page applies the first time any account logs in, whether it was created by the installer or by `add_user.sh`.*

After the restart, the login screen lists your account. Log in with GNOME: the gear icon at the bottom right of the login screen is where you choose between GNOME and Hyprland (see [GNOME or Hyprland](desktop.md)). Then open a terminal.

Do the first installation from GNOME even if you mean to use Hyprland afterwards, and above all on a machine moved from an older setup that already had a Hyprland session of its own. The installation replaces the services that run inside your session; started from that older Hyprland session, it once failed while stopping one of them (`hypridle.service`, `NoSuchUnit`) and broke the session ([troubleshooting](troubleshooting.md#home-manager)). Started again from GNOME, after `systemctl --user daemon-reload`, it succeeded.

## The first terminal

The first time you log in, your account's own environment (its applications, its shell, its settings) is not installed yet. It is set up from the first terminal you open. Before downloading anything, the terminal shows the path of your configuration file, `~/.config/home-manager/flake.nix`, which lists what will be installed: one line per feature (Hyprland, kitty, zsh, and so on) and one name per application. It then asks what to do:

- **Enter** alone installs everything the file lists. This needs the internet and can take a long time (with the whole `all-Feature` list, on the order of 4 GB to download and 10 GB on disk), and ends with `Workspace ready`. Close the terminal and open a new one, as the message asks.
- **e**, then Enter, opens the file in an editor first; the question names the editor and its keys before you choose. Delete the lines of what you do not want (keep the line of `base.nix`), save, and close the editor: the installation starts as soon as it closes. Which editor opens depends on what is there:
  - in a graphical session, **GNOME Text Editor** opens in a new window: save with Ctrl+S, then close the window;
  - in a text console (Ctrl+Alt+F3, for instance), where there is no window, **nano** opens in the terminal: save with Ctrl+O then Enter, close with Ctrl+X;
  - if you have set the `VISUAL` variable yourself, that editor opens instead, in either case.
- Anything else, then Enter, installs nothing. Open a new terminal window from the menu or with a shortcut when you are ready: the question comes back in each new window until the environment is installed. A terminal started by typing a command in this one does not ask.

Pressing **Ctrl+C** during the installation stops it, with the message `Installation stopped before the end`: nothing is wrong with your file, and a new terminal window asks again. If it was stopped late and a new window does not ask, start the setup yourself as below. Pressing Ctrl+C at the question itself installs nothing either.

What each line is, and how to add or remove one later, is in [add software](add-software.md#remove-or-add-a-feature-or-an-application).

If it ends with `Installation failed` instead, read the error printed above it: a mistake made while editing the file shows up here. `repository path '/etc/nixos' is not owned by current user` is not your mistake: see [troubleshooting](troubleshooting.md#flakes-and-git). Fix the file, then open a new terminal: the question comes back until the setup has succeeded once. On a machine moved from the older setup ([move a machine](migrate.md)) it may not come back, because your account already had a `home-manager` command: start the setup yourself as below.

If nothing happens when you open a terminal, or you would rather not answer the question, start the setup yourself:

```bash
nix run --inputs-from 'git+file:///etc/nixos?ref=HEAD' home-manager -- switch --flake ~/.config/home-manager -b bak
```

`--inputs-from 'git+file:///etc/nixos?ref=HEAD' home-manager` runs the Home Manager that `/etc/nixos/flake.lock` records, the version your flake follows. The `-b bak` at the end means that if a file the setup wants to write already exists in your home folder, the old one is kept with `.bak` added to its name instead of stopping everything.

To check that it worked, run `home-manager generations | head -1`: the command exists now, and it shows the version of your environment that was just created.

Why your environment is set up from a terminal rather than with the rest of the system: [how this works](../dev/concepts.md#two-levels-two-flakes).
