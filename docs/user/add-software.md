# Add software

*Before: [concepts](../dev/concepts.md). Everything here runs as your own user, without `sudo`.*

Your flake belongs to you and is never overwritten. Put anything personal below the line `Personal additions go below this line` in `~/.config/home-manager/flake.nix`. Your Hyprland shortcuts go in `~/.config/hypr/local.lua` (see [shortcuts](shortcuts.md#personal-shortcuts-locallua)).

You cannot remove something your layout installs without editing the layout, which is an administrator's change (see [concepts](../dev/concepts.md#layouts-and-features)).

Everything here goes in your own flake, `~/.config/home-manager/flake.nix`, and affects only your account. An addition for every account goes through a layout or a feature, which is an administrator's change. Apply any of the edits below with `home-manager switch --flake . -b bak`, in `~/.config/home-manager`.

## A package from nixpkgs

This is the usual case, even for an application that also has its own flake. Find the name with `nix search nixpkgs <word>` or on <https://search.nixos.org/packages>, then add a module below the line `Personal additions go below this line`, before the closing `];` of the `modules` list:

```nix
          # Personal additions go below this line
          { home.packages = [ pkgs.htop pkgs.btop ]; }
```

`pkgs` is already defined in the file and allows unfree packages. Lists add up: a second `{ home.packages = [ ... ]; }` module also works, and both come in addition to what your layout installs. Entries in a Nix list are separated by spaces, not commas.

## An application that only exists as a flake

Three edits in `flake.nix`:

1. Declare the input, next to the others in `inputs`:

   ```nix
       monapp.url = "github:author/monapp";
   ```

   If the application's own flake has a `nixpkgs` input, `monapp.inputs.nixpkgs.follows = "nixpkgs";` makes it use yours instead of downloading a second copy, as `home-manager` does in the template.
2. Add its name to the arguments of `outputs`, next to `serpantinum`:

   ```nix
     outputs = { nixpkgs, home-manager, daily-driver, serpantinum, monapp, ... }:
   ```
3. Use it below the personal line. Most flakes export a package:

   ```nix
             { home.packages = [ monapp.packages.x86_64-linux.default ]; }
   ```

   The exact name differs from one flake to the next: `nix flake show github:author/monapp` lists what it exports. A flake that exports a Home Manager module instead (as Serpantinum does with `homeManagerModules.default`) goes straight into the `modules` list, and its own documentation says which options it adds.

The switch records the new input in your `flake.lock`. Update it later on its own with `nix flake update monapp`. To remove the software, delete the lines and switch again; the previous generation stays available ([rollback ladder](../troubleshooting.md#rollback-ladder)).

Nothing here changes the system flake, which only has `nixpkgs`: software for every account, or a system service, is an administrator's change in `/etc/nixos`.

## A Flatpak application

Flatpak is enabled system-wide (`services.flatpak.enable` in `configuration.nix`), so any user can install applications for their own account, without `sudo` and without touching the flake. Use the `--user` option, either with a `.flatpakref` file downloaded from the application's page:

```bash
flatpak --user install <file>.flatpakref
```

or from Flathub, after adding the repository to your account once:

```bash
flatpak --user remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpak
flatpak --user install flathub <application id>
```

The command asks to add the application's own repository and the runtimes it needs; answer yes. Applications installed this way are not described in Nix, so they are not part of your Home Manager generations and a rollback does not remove them. `flatpak --user update` updates them and `flatpak --user uninstall <application id>` removes one. After the first installation, log out and back in so that the application appears in the launcher.
