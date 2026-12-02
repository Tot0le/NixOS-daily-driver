# Add software

*Before: [first login](first-login.md). Everything here only affects your own account and needs no `sudo`.*

Your account has its own configuration file, `~/.config/home-manager/flake.nix`. It was written once when your account was created and is never overwritten afterwards: it is yours to edit. Anything you add goes below the line `Personal additions go below this line`. Your own Hyprland shortcuts go in a different file, `~/.config/hypr/local.lua` (see [shortcuts](shortcuts.md#personal-shortcuts-locallua)).

You can add to what your account has, but you cannot remove something your layout installs: that changes every account with the same layout, so it is the administrator's job. Software for every account works the same way. Why: [how this works](../dev/concepts.md#layouts-and-features).

After any edit below, apply it by running `home-manager switch --flake . -b bak` from the folder `~/.config/home-manager`.

## A package from nixpkgs

nixpkgs is the big collection of software that NixOS draws from. This is the usual case, even for an application that also offers another way to install it. Find the package's exact name with `nix search nixpkgs <word>` or on <https://search.nixos.org/packages>. Then add a line like this one below `Personal additions go below this line`, before the `];` that closes the list:

```nix
          # Personal additions go below this line
          { home.packages = [ pkgs.htop pkgs.btop ]; }
```

Here `htop` and `btop` are the package names; put yours instead, separated by spaces, not commas. Applications that are free of charge but not open source are allowed too. You can add several such lines; they all add to what your layout already installs.

## An application that only exists as a flake

Some applications are not in nixpkgs and are only published as a flake, a self-contained Nix project usually hosted on GitHub. Adding one takes three edits in `flake.nix`. Below, `monapp` and `github:author/monapp` stand for the application's name and address.

1. Say where it comes from, next to the other entries under `inputs`:

   ```nix
       monapp.url = "github:author/monapp";
   ```

   Many such projects bring their own copy of nixpkgs. Adding `monapp.inputs.nixpkgs.follows = "nixpkgs";` below that line makes it reuse yours instead of downloading a second one.
2. Add its name to the list after `outputs =`, next to `serpantinum`:

   ```nix
     outputs = { nixpkgs, home-manager, daily-driver, serpantinum, monapp, ... }:
   ```
3. Use it below the personal line. Most such projects provide a package:

   ```nix
             { home.packages = [ monapp.packages.x86_64-linux.default ]; }
   ```

   The exact name differs from one project to the next: `nix flake show github:author/monapp` lists what it provides. Some provide a set of settings for your account instead (Serpantinum does, under `homeManagerModules.default`); its name then goes directly into the list of `modules`, and the project's own documentation says what you can configure.

Later, to update that application on its own, run `nix flake update monapp` in `~/.config/home-manager`, then apply as above. To remove it, delete the lines you added and apply again; your previous version stays available if you need to go back (see [undoing a change](troubleshooting.md#rollback-ladder)).

None of this touches the system or other accounts. Software for every account, or a background service for the whole machine, is a change the administrator makes in `/etc/nixos`.

## A Flatpak application

Flatpak is another way to install desktop applications, enabled on this machine for everyone. It installs an application for your account only, without `sudo` and without editing any file. Always add `--user`. Either download the application's `.flatpakref` file from its web page and run:

```bash
flatpak --user install <file>.flatpakref
```

or install from Flathub, the main Flatpak catalogue. The first command is needed only once per account:

```bash
flatpak --user remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpak
flatpak --user install flathub <application id>
```

The installation asks whether to add the application's own source and the components it needs; answer yes. After the first installation, log out and back in so that the application appears in the list of applications.

Flatpak applications live outside the rest of your configuration: going back to a previous version of your environment does not remove them. Update them with `flatpak --user update`, and remove one with `flatpak --user uninstall <application id>`.
