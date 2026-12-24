# Add software

*Before: [GNOME or Hyprland](desktop.md). Everything here only affects your own account and needs no `sudo`.*

Your account has its own configuration file, `~/.config/home-manager/flake.nix`. It was written once when your account was created and is never overwritten afterwards: it is yours to edit. Moving or disabling one of Serpantinum's shortcuts for yourself is done in this file too; adding a Hyprland shortcut of your own goes in a different file, `~/.config/hypr/local.lua` (see [shortcuts](shortcuts.md)).

The file lists what your account has, in two lists written from your layout when the account was created: the **features** (one line each, such as `"${etc-nixos}/users/features/hyprland-custom.nix"` for Hyprland) and the **applications** (one nixpkgs name per line, under `home.packages = with pkgs; [`). Everything else you add goes below the line `Personal additions go below this line`. Why it is laid out this way: [how this works](../dev/concepts.md#layouts-and-features).

Which section to read depends on how the application is distributed. If the application's own website distributes it officially as a Flatpak, often through Flathub, use [Flatpak](#a-flatpak-application), even if nixpkgs also has it. Otherwise look in nixpkgs first, where most applications are: [a package from nixpkgs](#a-package-from-nixpkgs). One published only as a flake goes through [a flake](#an-application-that-only-exists-as-a-flake). Each section below can be read on its own.

## Remove or add a feature or an application

Open `~/.config/home-manager/flake.nix`, for example with `micro ~/.config/home-manager/flake.nix`.

To remove a feature or an application, delete its line. Keep the line of `base.nix`: the other features need it. A feature's keyboard shortcuts go with it. The features that exist are the files in `/etc/nixos/users/features/`; to add one, copy one of the feature lines and change the name before `.nix`. A feature that the administrator adds later does not appear in your file by itself: you add its line, once the administrator has committed it and you have fetched and applied it ([pick up a change made in `/etc/nixos`](updating.md#apply-a-change-made-in-this-repository)).

Then apply the change:

```bash
cd ~/.config/home-manager
home-manager switch --flake . -b bak
```

## A package from nixpkgs

nixpkgs is the big collection of software that NixOS draws from, and the usual place to get an application. Find the package's exact name on <https://search.nixos.org/packages?channel=26.05>: the address asks for the 26.05 channel, the one this machine uses; check that 26.05 is the channel selected on the page, and pick it if not.

Then open `~/.config/home-manager/flake.nix` and add the name to the list of applications, one name per line, before the `];` that closes it:

```nix
            home.packages = with pkgs; [
              htop
              btop
            ];
```

Here `htop` and `btop` are the package names; put yours instead, without commas. Applications whose licence is not open source are allowed too. Then apply the change:

```bash
cd ~/.config/home-manager
home-manager switch --flake . -b bak
```

To remove it later, delete its line and apply again.

### One package in a newer version

The 26.05 channel mostly brings fixes: a program that changes every week can be too old there. You can take that one package from `nixos-unstable`, the channel that receives new versions first, and leave everything else as it is. For example, for `claude-code`, in `~/.config/home-manager/flake.nix`:

1. Next to the other `inputs`, add a second nixpkgs:

   ```nix
       nixpkgs-unstable.url = "github:nixos/nixpkgs/nixos-unstable";
   ```

2. Add its name to the line that starts with `outputs`:

   ```nix
     outputs = { nixpkgs, nixpkgs-unstable, home-manager, etc-nixos, serpantinum, ... }:
   ```

3. Below the `pkgs = import nixpkgs { ... };` block, add the same one for the new input:

   ```nix
         pkgsUnstable = import nixpkgs-unstable {
           system = "x86_64-linux";
           config.allowUnfree = true;
         };
   ```

4. Below `Personal additions go below this line`, install the package from it:

   ```nix
             { home.packages = [ pkgsUnstable.claude-code ]; }
   ```

Then apply the change as above. The package comes with its own libraries, so it takes more disk space than the same one from 26.05, and nothing else on your account uses them. To update it later without touching the rest: [updating](updating.md#update-one-package-taken-from-unstable).

## An application that only exists as a flake

Some applications are not in nixpkgs and are only published as a flake, a self-contained Nix project usually hosted on GitHub. Adding one takes three additions to `~/.config/home-manager/flake.nix`. Below, `monapp` and `github:author/monapp` stand for the application's name and address.

1. Say where it comes from, next to the other entries under `inputs`, before the `};` that closes them:

   ```nix
       monapp.url = "github:author/monapp";
   ```

   Many such projects bring their own copy of nixpkgs. Adding `monapp.inputs.nixpkgs.follows = "nixpkgs";` below that line makes it reuse yours instead of downloading a second one.
2. Add its name to the list after `outputs =`, next to `serpantinum`:

   ```nix
     outputs = { nixpkgs, home-manager, etc-nixos, serpantinum, monapp, ... }:
   ```
3. Use it anywhere between the line `Personal additions go below this line` and the `];` that closes the list of modules. Most such projects provide a package:

   ```nix
             ({ pkgs, ... }: { home.packages = [ monapp.packages.${pkgs.stdenv.hostPlatform.system}.default ]; })
   ```

Then apply the change; the first time, it records the new entry in `flake.lock` by itself:

```bash
cd ~/.config/home-manager
home-manager switch --flake . -b bak
```

Later, to update that application on its own, run `nix flake update monapp` in `~/.config/home-manager`, then apply as above. Your previous version stays available if you need to go back (see [undoing a change](troubleshooting.md#rollback-ladder)).

None of this touches the system or other accounts. Software for every account, or a background service for the whole machine, is a change the administrator makes in `/etc/nixos`; it reaches your account as described in [pick up a change made in `/etc/nixos`](updating.md#apply-a-change-made-in-this-repository). To choose between the two: [your file or a shared feature?](customize.md#your-file-or-a-shared-feature)

### Translating a project's README

A project's README often shows the package as `inputs.monapp.packages.${pkgs.system}.default`. Two things change in your file:

- drop `inputs.`: your flake has no variable called `inputs`; each entry is reached by its own name, the one you added after `outputs =` in step 2;
- write `pkgs.stdenv.hostPlatform.system` instead of `pkgs.system`, which still works but prints `evaluation warning: 'system' has been renamed to/replaced by 'stdenv.hostPlatform.system'` when you build.

So `inputs.monapp.packages.${pkgs.system}.default` becomes `monapp.packages.${pkgs.stdenv.hostPlatform.system}.default`, inside the line of step 3, and you apply as above. The exact name after `packages.` differs from one project to the next: `nix flake show github:author/monapp` lists what it provides. Some provide a set of settings for your account instead (often under `homeManagerModules.default`); its name then goes directly into the list of `modules`, and the project's own documentation says what you can configure.

### When the project itself is broken

A flake is maintained by its author, not by this configuration, and it can break on its side. For example, a Hytale flake failed to build because it downloads an icon that no longer exists. Usually only the project's author can fix such a failure. To go back, remove the three additions from `~/.config/home-manager/flake.nix`: the `monapp.url` line under `inputs` (and its `follows` line if you added one), `monapp` in the list after `outputs =`, and the line you added below `Personal additions go below this line`. Then apply again: the entry also disappears from `flake.lock` by itself.

```bash
cd ~/.config/home-manager
home-manager switch --flake . -b bak
```

## A Flatpak application

Flatpak is another way to install desktop applications, enabled on this machine for everyone. Use it for an application whose own website distributes it officially as a Flatpak. It installs an application for your account only, without `sudo` and without editing any file: `~/.config/home-manager/flake.nix` does not change, and there is no `home-manager switch` to run. Always add `--user`. Either download the application's `.flatpakref` file from its web page and run:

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
