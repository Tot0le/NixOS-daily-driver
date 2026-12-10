# Move a machine from the older configuration

*Afterwards: [first login](first-login.md). Its sequence was followed once, before the page was written, on the maintainer's laptop on 10 December 2026, which hit the four problems listed at the end of this page: [status](../dev/status.md#verified).*

This page is for a machine that already runs the older version of this repository, the one on the `main` branch before flakes. You recognise it by three things: `/etc/nixos` holds a `configuration.nix` that declares the accounts itself (in a `usersConfigs` block), next to a `hardware-configuration.nix` and possibly a `local.nix` that Git ignores; and each account has a `~/.config/home-manager/home.nix`, installed through a `home-manager` channel. A machine with a NixOS configuration of its own, not taken from this repository, follows [install](install.md) instead.

The move is a new installation done over the old one: the old configuration is set aside rather than converted, `install.sh` writes the machine's folder under `hosts/`, and you then carry over by hand what was specific to this machine and to your account. Nothing is converted for you, because the older layout mixed in one file what every machine shares and what only yours needed. Read the whole page once before starting: two steps need you to stop before restarting.

## 1. Save what is yours

Two things are only on this machine and would be hard to rebuild: the changes you made to the older repository, and each account's `home.nix`.

In `/etc/nixos`, `git status` lists what you changed or added. Save the changes to files Git tracks as a patch in your home folder, so that you can read them again later:

```bash
cd /etc/nixos
git status
git diff HEAD > ~/nixos-before-migration.diff
git log --oneline @{u}..
```

`git diff HEAD` covers every change to a tracked file, staged or not; `git log @{u}..` lists the commits you made and never pushed, which the patch does not contain. If these commands stop with `detected dubious ownership`, the folder belongs to `root`: put `sudo` in front of them. Nothing is lost either way: the whole old repository, its `.git` and the files Git ignores (`hardware-configuration.nix`, `local.nix`) included, moves to `/etc/nixos.orig` at the next step and stays readable there.

Then, as each account, copy its Home Manager folder:

```bash
cp -r ~/.config/home-manager ~/home-manager-before-migration
```

The new setup never deletes or rewrites `home.nix`: it only writes a `flake.nix` next to it. But `home.nix` reads its features from `/etc/nixos`, whose contents are about to change, so it will no longer build, and the copy is there to be read, not used.

## 2. Move the old configuration aside and get the repository

This is the same step as for a new machine, described in [install](install.md#1-get-the-repository): `sudo mv /etc/nixos /etc/nixos.orig`, then `sudo git clone` into `/etc/nixos`. Keep `/etc/nixos.orig` until the end: `install.sh` reads the boot loader settings and `system.stateVersion` from `/etc/nixos.orig/configuration.nix`, and the older `configuration.nix` writes them in the form the script reads (one setting per line).

## 3. Run the installer

Run `sudo ./install.sh` from `/etc/nixos`, as in [install](install.md#2-run-the-installer), with two cautions.

Give your existing username, so that your account and its home folder carry on. Any other account of the old configuration is not declared yet; you add it at the next step. For the machine name, reuse the host name the machine already had (`hostname` prints it): it is also the name of the folder under `hosts/`, and a module can depend on it, as the fan curve of `modules/cooling.nix` does for `nixos-victus`.

Before writing anything, the script shows the file systems it will mount at every boot. A Docker container left running put its own mount there on the laptop, and the machine then stopped in emergency mode at the next start (problem 1 below). The script now leaves such mounts out and names them; check the list anyway, and unmount anything you mounted by hand.

At the end, **answer no to the offer to restart**: the machine settings of the next step are not there yet.

## 4. Carry over the machine's settings

In the older layout, `configuration.nix` held almost everything, and `local.nix` what one machine added. Now what every machine shares is in `configuration.nix` and `modules/`, and what only this machine needs goes into `hosts/<machine>/default.nix` ([how this works](../dev/concepts.md#machines)). Read `/etc/nixos.orig/local.nix` and `~/nixos-before-migration.diff`, and copy into `hosts/<machine>/default.nix` every setting that was there for this machine. `hosts/nixos-victus/default.nix` shows what the laptop needed: Steam options, 32-bit graphics libraries, `nix-ld`, the GNOME keyring unlocked at login, Bluetooth off at start-up.

Two more things moved. The older `configuration.nix` imported `modules/cooling.nix` on every machine; it is now imported only by a host that has a fan controller it supports, with the line `../../modules/cooling.nix` in the `imports` of `hosts/<machine>/default.nix`. And the other accounts of the older `usersConfigs` block go into `hosts/<machine>/users.nix`, in the same form, or with [add an account](add-account.md) once the machine has restarted.

Then build without activating anything, which shows mistakes at no risk, and prepare the new system for the next start:

```bash
cd /etc/nixos
nixos-rebuild build --flake ".#<machine>"
sudo nixos-rebuild boot --flake /etc/nixos#<machine>
```

The first command works without `sudo` because `install.sh` gave the folder to your account. A repository cloned before that change still belongs to `root`, and the build then stops with `repository path '/etc/nixos' is not owned by current user` (problem 2): `sudo chown -R <username>:users /etc/nixos` fixes it. The first command also leaves a `result` link in `/etc/nixos`; `rm result` removes it. Then restart.

## 5. Install your environment from GNOME

After the restart, log in with **GNOME**, even if you use Hyprland every day: the installation replaces your session's services, and started from the older setup's Hyprland session, it failed and broke that session (problem 4). Open a terminal and answer the question as described in [first login](first-login.md#the-first-terminal).

If the terminal asks nothing, the system was built from a version of this repository older than 10 December 2026, which only asked when no `home-manager` command existed, and the older setup provides one (problem 3). Start the installation yourself with the command given in [first login](first-login.md#the-first-terminal).

If it fails while stopping `hypridle.service` (`NoSuchUnit`), follow [troubleshooting](troubleshooting.md#home-manager).

## 6. Carry over your `home.nix`

Your new `~/.config/home-manager/flake.nix` was written from your layout, not from your `home.nix`. Your `home.nix` itself began as a copy of the older layout file: the shortcut catalog, the scripts and the imports of `/etc/nixos/users/features/<name>.nix` it holds are what the new features now provide, so they are not to be carried over. What is yours is what you changed in that copy. To see it, compare it with the layout it came from, which `/etc/nixos.orig` still holds (the lines naming features and the last lines with your username differ in any case):

```bash
diff /etc/nixos.orig/users/layouts/<layout>.nix ~/home-manager-before-migration/home.nix
```

If you had removed a feature's import, delete its line `"${daily-driver}/users/features/<name>.nix"` from the flake. An import of `waybar-custom.nix` has no counterpart: that feature no longer exists. Your own settings (packages, options of a program, a wallpaper) go below the line `Personal additions go below this line`, as a block of their own:

```nix
          # Personal additions go below this line
          ({ pkgs, ... }: {
            home.packages = with pkgs; [ htop ];
          })
```

An option your `home.nix` set may no longer exist under the same name in the new features: the build stops and names it. Apply as in [add software](add-software.md#remove-or-add-a-feature-or-an-application). Once you are satisfied, `/etc/nixos.orig` and the copies of step 1 are only kept as a reference.

## The four problems of the first migration

1. **Emergency mode at the first restart.** `nixos-generate-config` recorded the overlay mount of a running Docker container. Removing that block from `hosts/<machine>/hardware-configuration.nix` fixed it; the script now leaves such mounts out ([dev/troubleshooting](../dev/troubleshooting.md#system)).
2. **`repository path '/etc/nixos' is not owned by current user`.** The clone made with `sudo` belonged to `root`. `sudo chown -R <username>:users /etc/nixos` fixed it; the script now does it.
3. **The first terminal asked nothing.** The older setup's `home-manager` command made the hook believe the environment was installed. The installation was started by hand; the hook now also asks when the flake was never built.
4. **The installation failed while stopping `hypridle.service` and broke the Hyprland session.** Started again from GNOME after `systemctl --user daemon-reload`, it succeeded ([troubleshooting](troubleshooting.md#home-manager)).
