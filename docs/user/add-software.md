# Add software

*Before: [first login](first-login.md). Everything here only affects your own account and needs no `sudo`.*

Your account has its own configuration file, `~/.config/home-manager/flake.nix`. It was written once when your account was created and is never overwritten afterwards: it is yours to edit. Your own Hyprland shortcuts go in a different file, `~/.config/hypr/local.lua` (see [shortcuts](shortcuts.md#personal-shortcuts-locallua)).

The file lists what your account has, in two lists written from your layout when the account was created: the **features** (one line each, such as `"${daily-driver}/users/features/hyprland-custom.nix"` for Hyprland) and the **applications** (one nixpkgs name per line, under `home.packages = with pkgs; [`). Everything else you add goes below the line `Personal additions go below this line`. Why it is laid out this way: [how this works](../dev/concepts.md#layouts-and-features).

After any edit below, apply it by running `home-manager switch --flake . -b bak` from the folder `~/.config/home-manager`.

## Remove or add a feature or an application

To remove a feature or an application, delete its line, then apply. Keep the line of `base.nix`: the other features need it. A feature's keyboard shortcuts go with it. The features that exist are the files in `/etc/nixos/users/features/`; to add one, copy one of the feature lines and change the name before `.nix`. A feature that the administrator adds later does not appear in your file by itself: you add its line.

## A package from nixpkgs

nixpkgs is the big collection of software that NixOS draws from. This is the usual case, even for an application that also offers another way to install it. Find the package's exact name on <https://search.nixos.org/packages?channel=26.05>: the address asks for the 26.05 channel, the one this machine uses; check that 26.05 is the channel selected on the page, and pick it if not. Then add it to the list of applications, one name per line, before the `];` that closes it:

```nix
            home.packages = with pkgs; [
              htop
              btop
            ];
```

Here `htop` and `btop` are the package names; put yours instead, without commas. Applications whose licence is not open source are allowed too.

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

   The exact name differs from one project to the next: `nix flake show github:author/monapp` lists what it provides. Some provide a set of settings for your account instead (often under `homeManagerModules.default`); its name then goes directly into the list of `modules`, and the project's own documentation says what you can configure.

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
