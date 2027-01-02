# Using this machine

Start here if you are installing this configuration on a machine, or using an account on one that already has it.

## Find your answer

**Lunar Client and Minecraft**

- [My number keys do nothing in the inventory, or while I sneak](lunar-client.md) (Minecraft 1.8, French keyboard)
- [The bar stays over my game in full screen](lunar-client.md#full-screen-under-hyprland)
- [Lunar disappeared, or no longer opens](lunar-client.md#if-lunar-disappeared-or-no-longer-opens)
- [I want my own Minecraft server](minecraft-server.md#create-a-server)
- [I want my friends to join my server](minecraft-server.md#play-with-friends)
- [I want to back up my world](minecraft-server.md#back-up-the-world)
- [My Discord bot does not work](minecraft-bot.md#when-it-does-not-work)

**Windows, bar and shortcuts**

- [The bar is gone](troubleshooting.md#rollback-ladder)
- [I see two bars, or the volume jumps by 10](troubleshooting.md#hyprland-serpantinum-and-shortcuts)
- [I want to change a shortcut](shortcuts.md)
- [The shortcut I moved does nothing](troubleshooting.md#hyprland-serpantinum-and-shortcuts)
- [My shortcuts stopped working after an update](troubleshooting.md#hyprland-serpantinum-and-shortcuts)
- [My screenshot says `missing dependencies`](troubleshooting.md#hyprland-serpantinum-and-shortcuts)
- [Every new kitty window hides the others](troubleshooting.md#applications)
- [I want another file manager](customize.md#choose-your-file-manager)

**Programs**

- [My programs are not there after my first login](first-login.md#the-first-terminal)
- [I want to install a program](add-software.md)
- [My program is too old, I want the new version](add-software.md#one-package-in-a-newer-version)
- [Git refuses to commit, or says `could not lock config file`](customize.md#set-your-git-name-and-e-mail)
- [My Docker container does not come back after a restart](installed.md#modules-the-whole-machine)

**The computer and my settings**

- [Everything is frozen](troubleshooting.md#the-machine-freezes)
- [I changed something and now it is broken: how do I go back?](troubleshooting.md#rollback-ladder)
- [Applying a change stops with `conflicting definition values`](customize.md#one-setting-one-place)
- [A `nix` command shows a warning or an error I do not understand](troubleshooting.md#flakes-and-git)
- [A change made in `/etc/nixos` does not reach my account](updating.md#apply-a-change-made-in-this-repository)

## All the pages

1. [Install](install.md) — set up a fresh NixOS machine, or [move one from the older configuration](migrate.md) of this repository.
2. [First login](first-login.md) — what happens the first time an account logs in.
3. [What is installed](installed.md) — each feature an account can have and each module the machine runs, in a sentence or two.
4. [GNOME or Hyprland](desktop.md) — the two desktop choices.
5. [Add software](add-software.md) — install a package or application for your own account.
6. [Change your own environment](customize.md) — your own aliases and settings, [your Git name and e-mail](customize.md#set-your-git-name-and-e-mail), applying a change, picking up a change made in `/etc/nixos`, and when to use which.
7. [Shortcuts](shortcuts.md) — keyboard shortcuts, and how to change your own.
8. [Run a Minecraft server](minecraft-server.md) — create a server folder with `setup-minecraft-server`, start it, stop it, add programs such as a bot.
9. [Control a Minecraft server from Discord](minecraft-bot.md) — add the bot, set it up, back up and restore.
10. [Lunar Client](lunar-client.md) — install it, with or without the fix for the number keys of a French keyboard.
11. [Updating](updating.md) — pick up a change made in this repository, [new versions of nixpkgs, Home Manager and Serpantinum](updating.md#new-versions-of-nixpkgs-home-manager-and-serpantinum), or [move an older account to the current format](updating.md#move-an-older-flake-to-the-current-format).
12. [Add an account](add-account.md) — add another person to the machine (needs `sudo`).
13. [Troubleshooting](troubleshooting.md) — rollback ladder and common problems.

Architecture and administration live under [docs/dev](../dev/concepts.md), for whoever maintains this repository.
