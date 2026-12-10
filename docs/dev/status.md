# Status

*Last updated 10 December 2026. Before: [concepts](concepts.md). This page is the only place where doubt is written down: the other pages state what is established. When you check something listed here, update this page in the same commit and date the line.*

Written against NixOS 26.05, Home Manager `release-26.05`, Hyprland 0.55 and Serpantinum v2.3.0.

## Checked against the sources

On 27 October 2026, the file names, options, assertions, scripts and commands that these pages name were compared with the `flake-migration` branch and with Serpantinum's `master` (version 2.3.0). The pages on `hosts/` and the installer were written on 6 November 2026 from the description of the changes, not compared with the code again. That covers what the code says. It does not cover how the programs behave when they run: the exit status of `hyprctl dispatch workspace` under a Lua configuration, or the output of `hyprctl binds`, come from tests made on the maintainer's machine.

## Verified

On the maintainer's machine, 26 October 2026:

- Building and activating the user flake, with layouts read from `/etc/nixos`.
- Serpantinum v2.3.0 started by the Hyprland autostart, and the `serpantinum` commands used by the shortcuts.
- Moving and disabling upstream shortcuts through `conf/hyprland-shortcuts.nix`, and adding a shortcut through `~/.config/hypr/local.lua`.
- Switching workspace by key code on an AZERTY keyboard.
- Taking a screenshot once `pactl` is installed.

On 27 October 2026:

- Moving a window to a workspace (`SUPER + SHIFT + <key code>`).

On 30 October 2026:

- Installing a Flatpak application from a `.flatpakref` file with `flatpak --user install`, once `services.flatpak.enable` was activated with `nixos-rebuild test`.

On a virtual machine, early November 2026, with the earlier version of the installer (it ended with `switch`):

- The installer generated `hosts/<machine>`, created the account and built the flake.
- After a reboot the machine was configured as declared, the activation script created the account's flake, and the first terminal ran Home Manager.

On the maintainer's machine, 29 November 2026:

- Mounting the EFI partition at `/boot/efi` and moving `/boot` onto the root partition (`boot.loader.efi.efiSysMountPoint`, commit `a2012e3`). Applied with `sudo nixos-rebuild boot --flake /etc/nixos#nixos` followed by a reboot; no live USB or `nixos-enter` was needed.
- After the reboot, the machine started on the flake generation, with the kernel and initrd on the root partition, and Windows still started from the regenerated GRUB menu.

This removes the cause of the `No space left on device` failure described in [troubleshooting](troubleshooting.md#system): the kernel and initrd no longer have to fit twice on the small EFI partition. `switch` itself was not separately re-tested after this change, but nothing in the fix is specific to `test` versus `switch`.

On the maintainer's machine, 5 December 2026:

- Going back after a failed Serpantinum update: once the build had failed, `nix flake lock --override-input serpantinum` to the previous revision restored the whole lock (Serpantinum, its own nixpkgs, its wallpapers input, and the removal of `ski`), and `home-manager build` passed again. This is the way back described in [updating](../user/updating.md#update-serpantinum) for an address without a revision.

On the maintainer's machine, 5 December 2026, in a separate working tree:

- The layout checks of `configuration.nix`: a layout naming an unknown feature or an unknown package, a layout without `base`, a layout still written as a module, and a layout file that does not exist each stopped the evaluation with its own message.
- `tools/migrate-home-flake.sh` on a copy of the maintainer's own flake, which has its own inputs and additions: only the layout line changed, `flake.nix.bak` was identical to the original and `flake.lock` untouched; after `nix flake update daily-driver`, the result built the same environment as the original (only the wallpaper tutorial, corrected on purpose, differs). A second run, an existing `flake.nix.bak`, a read-only `flake.nix`, an unknown layout and unknown arguments each stopped without writing; a repository path containing a space gave the same result.

On the maintainer's machine, 6 December 2026, in a separate working tree:

- The first-terminal question of `configuration.nix` in its version of that day (Ctrl+C to edit), with the hook text taken from the built configuration and loaded with `bash --rcfile` (with `NOSYSBASHRC=1`, so that the installed `/etc/bashrc` stayed out), in a pseudo-terminal, with bash 5.3, a stand-in `nix` and a temporary home: Enter alone ran the installation command; `no` then Enter, Ctrl+C and Ctrl+D installed nothing, and the shell stayed usable; without a terminal nothing was printed or set; a shell started from the first one after Ctrl+C did not ask again; no answer variable was left in the shell.
- A copy of the maintainer's flake in the older format, evaluated against the new code, stopped with ``The option `home.stateVersion' was accessed but has no value defined``, the message [troubleshooting](../user/troubleshooting.md#home-manager) names.

On a virtual machine, 7 December 2026, on the branch `feat/per-user-opt-out`, test run by the maintainer:

- A new installation from a NixOS 26.05 installer image with `install.sh` and the `all-Feature` layout. The GRUB boot loader chosen by the NixOS installer was carried over (the script can only take it from `/etc/nixos.orig/configuration.nix`).
- The account's flake was written by the activation script in the list format (one line per feature, one name per application).
- Deleting the lines of `hyprland-custom.nix`, of the Serpantinum module and of `gitkraken` before the first installation: none of the three was installed. Adding `htop` to the list afterwards: it was installed.
- `add_user.sh`, its first real run, with a `simple` account: the account was created, its password asked, `hosts/<machine>/users.nix` updated, and its `nixos-rebuild switch`, run from inside the GNOME session, did not freeze it. That account has neither `kitty` nor `code` (VS Code), and its shell is bash, as its `simple` layout (`base` only) intends.

On the maintainer's machine, 9 December 2026, on copies of a new account's flake in the scratch area:

- With a revision in Serpantinum's address: `nix flake update serpantinum` left the lock on that revision; replacing the revision in the address moved the lock to it at the next `nix flake lock`, and putting the old one back moved it back.
- A flake rendered from the template that names `e0c1d79` locked that revision by itself, and built the same generation, store path for store path, as the former template locked on the same revisions, for `all-Feature` and for `simple`.
- The three additions of [add software](../user/add-software.md#an-application-that-only-exists-as-a-flake) for an application published as a flake, with Serpantinum's own flake standing in for the application under the name `monapp`: the line `monapp.packages.${pkgs.stdenv.hostPlatform.system}.default` built, and the build recorded the new input in `flake.lock` by itself; written with `pkgs.system`, the same build succeeded and printed `evaluation warning: 'system' has been renamed to/replaced by 'stdenv.hostPlatform.system'`; removing the three additions removed the input from `flake.lock` at the next build and gave back the same generation as before.
- `hyprland-custom.nix` loading Serpantinum's module from `extraSpecialArgs`, compared with the former template, all locked on the same revisions: `simple` built the same generation; `all-Feature` built the same files (the two `home-manager-path` trees are identical), its only difference being the position of the `serpantinum` package in the package list; deleting the `hyprland-custom.nix` line alone built the same generation as deleting both lines from the former template; a flake in the former format (module listed, no `extraSpecialArgs`) built against the new code gave the same generation as before; and deleting only the `hyprland-custom.nix` line from such a flake, the module line staying, gave the same generation as deleting it from the new template.

Recorded on 10 December 2026: the size quoted in [install](../user/install.md#4-after-the-restart-open-a-terminal) and [first login](../user/first-login.md#the-first-terminal) (on the order of 4 GB downloaded, 10 GB on disk) comes from the first virtual machine of 7 December 2026, with the whole `all-Feature` layout (nothing removed), the `flake-migration` branch, and Serpantinum's upstream revision of that day. The measurement gave about 3.8 GB and 10 GB; it was made once, so the docs give orders of magnitude.

On the maintainer's machine, 9 December 2026, the first-terminal question in its new form (Enter, `e` or anything else), with the hook text taken from the built configuration and loaded as on 6 December (`bash --rcfile`, `NOSYSBASHRC=1`, pseudo-terminal, bash 5.3, temporary home):

- With a stand-in `nix` that, like the real one, prints `error: interrupted by the user` and exits with 1 on Ctrl+C, and a stand-in `micro`: Enter alone installed; `e` opened the file then installed; `e` with an editor exiting in error, other text, Ctrl+D and Ctrl+C at the question installed nothing; a failure printed the failure message; Ctrl+C during the installation, once or twice, printed the stopped message and the stand-in received `INT`; a job that suspended itself once (`SIGSTOP`) was resumed and finished with the ready message, one that kept suspending itself was killed after ten rounds with the failure message; the shell stayed usable with no job notice, no variable left but `HM_IS_INSTALLING`; without a terminal nothing was printed, set or run.
- With the real `nix run github:nix-community/home-manager/release-26.05`, the command changed from `switch` to `build` on a copy of a new account's flake: Ctrl+C during a build printed the stopped message and left no process behind; a build that succeeded printed the ready message; a flake naming a package that does not exist printed the failure message.
- Before `set -m` was added, the background job ran in the shell's own process group and ignored Ctrl+C: the stopped message never came.

On the maintainer's machine, 10 December 2026, the choice of editor for `e`, with the hook text taken from the configuration (`nix eval`), sourced by `bash --norc --noprofile` in a pseudo-terminal (`script`), a temporary home, a stand-in `nix` and stand-in editors that record their arguments:

- `VISUAL="myvis --wait"` with a display: the question named `myvis --wait (your VISUAL editor)` and the editor received `--wait` and the flake's path. `WAYLAND_DISPLAY` alone, and `DISPLAY` alone, without `VISUAL`: GNOME Text Editor was named and called with `--standalone` and the path, and what it wrote on its standard error did not appear. No display (as in a text console), with `EDITOR=nano` or with `EDITOR` unset: `nano` with its keys, its standard error still shown. `EDITOR=micro`: `micro` with its keys. A display but no `gnome-text-editor` on the `PATH`: `nano`. `VISUAL=false`: the message that nothing was installed. In each case the installation followed when the editor exited with 0, and no `hmFirstEditor*` variable was left.
- With the real `nano` 9.2 instead of a stand-in, no display: a `nano` process was running on the flake while the hook waited, Ctrl+X closed it, and the (stand-in) installation started.
- The real `gnome-text-editor --standalone` (Text Editor 50.1), run by hand in the maintainer's GNOME session on a scratch file: the command only returned when its window was closed, four minutes later, with status 0, after printing two GTK warnings (`Adwaita-WARNING`, `Gtk-WARNING`) on its standard error. The file was unchanged afterwards, so saving from that window was not shown, and whether another GNOME Text Editor window was open at the time was not noted.

On the maintainer's machine, 10 December 2026, after `configuration.nix` stopped setting `EDITOR` and `VISUAL`:

- `nix eval` of the configuration gave `EDITOR` = `nano` and no `VISUAL`, and the `/etc/set-environment` of a `nixos-rebuild build` contained `export EDITOR="nano"` alone. The `nano` default is `lib.mkDefault` in nixpkgs' `nixos/modules/programs/environment.nix`, read in the pinned source.
- Git, in a scratch repository with no system or global configuration (`GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`): `git var GIT_EDITOR` gave `nano` with `EDITOR=nano` and no `VISUAL`, `micro` with `VISUAL=micro` added, `micro` with `core.editor=micro` (the `git.nix` feature's setting), and `vi` with neither variable; a `git commit` with no `VISUAL` called the program named by `EDITOR`.
- `sudoedit`, not run (it needs `sudo`): read from the build instead. nixpkgs builds sudo with `--with-env-editor` and `--with-editor=/run/current-system/sw/bin/nano`, and the `sudoers.so` of the system's sudo contains `SUDO_EDITOR`, `VISUAL` and `EDITOR`, so `sudoedit` should take the invoking user's `SUDO_EDITOR`, `VISUAL` or `EDITOR`, and `nano` otherwise. What `sudo git commit` opens, where sudo resets the environment, was not checked.

On a virtual machine, 10 December 2026, test run by the maintainer, with the first-terminal question in its form of 9 December (`e` opened `micro`, before the editor choice of the same day):

- The first terminal showed the three choices; `e` opened the file, then installed; Ctrl+C during the installation printed `Installation stopped before the end` with the command to start it again.
- A full installation was carried through to the end, and the new account's `flake.lock` locked Serpantinum at revision `e0c1d79`.

On a virtual machine, 10 December 2026, test run by the maintainer, with the editor choice of the same day:

- In the GNOME session's terminal, `e` opened the flake in GNOME Text Editor; the change saved from it was the one installed, and the installation started when its window was closed.
- The line of a feature (`kathara.nix`) deleted in that window: after the installation, that feature was absent from the account.
- The machine, with NixOS 26.05, hung at boot with `rcu_preempt detected expedited stalls` messages with 4 virtual processors, and started with 2. The host runs Windows, and VirtualBox there runs on top of Hyper-V (its green turtle icon). See [troubleshooting](troubleshooting.md#testing-in-a-virtual-machine).

On the maintainer's machine, 10 December 2026, under GNOME:

- The mouse cursor was drawn as a white square. `org.gnome.desktop.interface cursor-theme` was `'default'`, no `~/.icons/default` folder existed, and neither this repository nor Serpantinum (`e0c1d79`) sets that key. Setting it to `'Adwaita'` by hand with `gsettings` gave the normal cursor back. `users/features/gnome-custom.nix` now declares that value through dconf.

On the maintainer's machine, 10 December 2026:

- The hash that a user's `flake.lock` records for the `path:/etc/nixos` input covers `/etc/nixos/.git` too. Commits made in a separate working tree, which changed no file of `/etc/nixos` itself but wrote into its `.git`, were enough to make the maintainer's flake fail with `NAR hash mismatch in input 'path:/etc/nixos'`.

On the maintainer's machine, 10 December 2026, moving the maintainer's own account to one line per feature, once the branch `feat/per-user-opt-out` had been merged into `flake-migration`:

- `tools/migrate-home-flake.sh` on the maintainer's real flake. After `nix flake update daily-driver`, `home-manager build` gave the same environment as before the migration: `nix store diff-closures` between the two printed nothing.
- `home-manager switch`, then the system's `nixos-rebuild switch`, both without incident; the GNOME session did not freeze.
- The separate working tree (`~/dev/nixos-opt-out`) and the branch `feat/per-user-opt-out` have since been deleted. The entries above that mention them were made there, before the merge.

On the maintainer's laptop (`hosts/nixos-victus`), 10 December 2026, moving it from the older configuration without flakes (branch `main`, `home.nix`) to this one, as reported by the maintainer:

- `install.sh` recorded in `hardware-configuration.nix` the overlay mount of a Docker container that was running (`/var/lib/docker/rootfs/overlayfs/…`). At the next boot that mount failed and the machine stopped in emergency mode. Removing the block by hand fixed it. `install.sh` now leaves such mounts out and asks to confirm the list of file systems; that change was only run on sample text and on this machine's own `nixos-generate-config` output (unchanged by the filter), not in a real installation.
- `/etc/nixos`, cloned with `sudo`, belonged to root, and `nixos-rebuild build` without `sudo` stopped with `repository path '/etc/nixos' is not owned by current user`. `sudo chown -R anatole:users /etc/nixos` fixed it. `install.sh` now runs the same `chown` for the account it declares.
- The first terminal asked nothing: the older setup had already installed a `home-manager` command, and the hook only asked when there was none. The first installation was started by hand with `nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak`.
- That first installation, started from the Hyprland session of the older setup's theme, failed while stopping `hypridle.service` (`NoSuchUnit`) and broke the session. Started again from GNOME after `systemctl --user daemon-reload`, it succeeded. Why the unit was missing at that moment was not investigated; the docs now say to do the first installation from GNOME.

On the maintainer's machine, 10 December 2026, the hook's new condition (it also asks when `~/.config/home-manager/flake.lock` does not exist), with the hook text taken from the configuration (`nix eval`) and sourced by `bash --norc --noprofile` in a pseudo-terminal (`script`), a temporary home holding a `flake.nix`, the answer `no`: with a stand-in `home-manager` on the `PATH` and no `flake.lock`, the question came; with both, nothing was printed; with no `home-manager`, the question came with or without `flake.lock`. Not run on a migrated account.

## Not verified

- The `chown` of `/etc/nixos` that `install.sh` runs before its build (10 December 2026): that root's `nixos-rebuild boot` still works on a repository it no longer owns is expected from the maintainer's own machine, whose repository belongs to the maintainer's account, and was not run in an installation.
- The warnings of `install.sh` (an installer of another release, a logged-in account the configuration does not declare) and its reboot offer: the run of 7 December 2026 did not report on them. The release check and the `system.stateVersion` limit added on 9 December 2026 were only run with stand-in commands (`nixos-version`, `useradd`, `nixos-rebuild`, …) in a private mount namespace, on a copy of the repository: a newer release, and a pre-release image reported as `26.11pre…`, stopped before the questions, `y` went on and recorded 26.05 instead of 26.11, a `system.stateVersion` of 26.11 read from the old configuration was also recorded as 26.05, an older release only printed the upgrade message, and an unreadable `flake.nix` release stopped.
- A new account's flake being pinned to the system's nixpkgs revision: the virtual machine of 7 December 2026 built such a flake (the `all-Feature` account's), but whether the revision written in them was the system's was not checked.
- The first-terminal question in a real graphical terminal (GNOME Console, kitty) and in a text console, and whether Ctrl+C at the question there also skips `~/.bashrc`: only tried in a pseudo-terminal (6 and 9 December 2026). The form of 9 December (`e` with `micro`, Ctrl+C during the installation) ran on a created account in a virtual machine on 10 December 2026 (see Verified), and a full installation completed there; what a Ctrl+C during the activation leaves behind is still not known.
- The editor choice of 10 December 2026 for `e` on a created account, beyond GNOME Text Editor from a GNOME terminal (run in a virtual machine on 10 December 2026, see Verified): `nano` from a text console (Ctrl+Alt+F3); a `VISUAL` set by the user. Only tried in a pseudo-terminal with stand-ins (see Verified, 10 December 2026). `--standalone` while another GNOME Text Editor window is already open was not tried.
- The first terminal under Hyprland: the hook should find `WAYLAND_DISPLAY` there and open GNOME Text Editor, read from the code only. Hyprland does not start in a virtual machine, so this needs the maintainer's machine with a test account.
- The `-O` condition of the first-terminal hook (a flake owned by someone else, such as a root shell that kept a user's `HOME`): not tried, it needs a second owner (6 December 2026).
- A package name that nixpkgs keeps as an alias of a removed package passes the layout check (`lib.hasAttrByPath` only sees that the name exists) and would only fail at the account's first `home-manager switch`. Read from the code, not tried (5 December 2026).
- Hyprland on a freshly created account. The virtual machine test only validated GNOME, and Hyprland does not start in a virtual machine (see [troubleshooting](../user/troubleshooting.md#hyprland-serpantinum-and-shortcuts)). It is to be tried on the maintainer's machine with a test account, activated with `nixos-rebuild test` so a throwaway account does not become the default generation.
- Whether the time zone, locale and keyboard that `install.sh` captures from the running installer session actually match it once written into `hosts/<machine>/default.nix` (see [install](../user/install.md#3-review-what-is-shared-by-every-machine)).
- A virtual-machine account that the configuration no longer declares was still offered by the login screen. Not investigated.

- Flatpak applications appearing in the launcher after logging out and back in.
- Adding Flathub system-wide: on 30 October 2026, `flatpak remote-add --if-not-exists flathub <url>` run without `--user` printed `GPG verification enabled, but no summary found`, and `flatpak remote-ls flathub` then failed with the same message. The cause is unknown. The `--user` installation above is not affected.

- Moving or disabling a shortcut from `local.lua`. It follows Hyprland's documented `hl.unbind`; adding one works.
- The seeding of `local.lua` on a freshly created account.
- Adding an application from an external flake with `home-manager switch` on a real account, as described in [add software](../user/add-software.md#an-application-that-only-exists-as-a-flake): only built on a copy, with a stand-in project (see Verified, 9 December 2026). `nix flake update monapp`, the `follows` line, and a project's settings module (`homeManagerModules`) placed in the list of `modules` were not tried.
- The size of the personal environment for `simple`, and for any list other than the whole of `all-Feature` (see Verified, 10 December 2026).
- Whether <https://search.nixos.org/packages?channel=26.05>, given in [add software](../user/add-software.md#a-package-from-nixpkgs) and in each new account's flake, opens on the 26.05 channel: only an HTTP 200 answer was seen (9 December 2026). The site may also stop offering 26.05 once that release reaches its end of life, while this machine still runs it.
- The installation sequence on real hardware.
- Installing over a machine that already had its own NixOS configuration. What `install.sh` keeps from `/etc/nixos.orig/configuration.nix` (single-line, uncommented `boot.loader` settings and the first `system.stateVersion`) and what it does when that file is missing (the running release recorded as `system.stateVersion`, systemd-boot on UEFI, a stop on legacy BIOS) comes from reading the script, not from a run. See [install](../user/install.md#requirements).
- Choosing the Hyprland session with an account whose flake does not list `hyprland-custom.nix`, and what Hyprland shows then. No way is known to hide the session entry for some accounts only.
- `home-manager build --flake . --override-input serpantinum <path>` (see [CONTRIBUTING](../../CONTRIBUTING.md#serpantinum)).
- What the `modules/` files do when they run, which the reference pages do not claim: for `modules/keyd.nix`, what `ids = [ "*" ]`, `overload(navigation, capslock)` and the `navigation` section do, for which keyboards and under which session; for `modules/monitoring.nix`, when `init-gnome-monitoring` runs, what the Argos extension and the script show, in particular under Hyprland, whether `thermal_zone0` is the CPU sensor on the maintainer's machine, and what `rm -f "$argosDir"/*` leaves behind; for `modules/cooling.nix`, whether the sudo rule that names the `nbfc` binary alone covers every argument, and what `fan_control.sh` does at runtime; for `modules/docker.nix`, what membership of the `docker` group allows (the known gap above says it is equivalent to root: general knowledge, not read from a file); and the whole of `modules/corsair.nix` and `modules/virtualization.nix`, which no host imports.
- Read from the scripts and the files, not run (found on 5 December 2026): that a `hosts/.new.*` directory left behind by `install.sh` would be evaluated by `flake.nix` as a machine; what `xhci-fix` does on a board whose USB controller sits at another PCI address; what `hardware-configuration.nix` and `efiSysMountPoint` do when they disagree.
- The `conf/` files at run time, which the reference pages do not claim: whether the user service `kitty-theme-sync`, which runs `bash switch_theme` by its bare name, finds the script; whether kitty accepts the `include current-theme.conf` line when no such file exists; whether fastfetch accepts the `$schema` line of `fastfetch.jsonc`, which is written as a Markdown link; what the Victus fan curve does on the laptop (no host imports `modules/cooling.nix`).
- `scripts/pick_color.sh` under Hyprland: it calls GNOME Shell's `org.gnome.Shell.Screenshot` interface over D-Bus, and the catalog binds it under Hyprland too; whether it works there was not tested.
- The `scripts/` at run time (read, not run; 5 December 2026): that `SIGUSR1` makes kitty reload (`set_opacity.sh`, `switch_theme.sh`); that `SIGUSR2` reaches the `TRAPUSR2` of running zsh sessions (`toggle_prompt.sh`); that `wl-copy` and `notify-send` work from the shell that runs `copy_git_token.sh` and `pick_color.sh`; that the answer of `PickColor` matches the pattern of `pick_color.sh`.
- The development kits in `templates/` when entered with `nix-shell` (never run for the reference pages): the FHS environment of `java-kit.nix` (including `ffmpeg_4`, and whether its line `Maven: \$(mvn -v ...)`, written with an escaped `$`, prints the Maven version or the literal text), the Playit download of `minecraft-server-kit.nix`, the local MariaDB of `php-kit.nix` (including whether `root` really has no password) and the local PostgreSQL of `postgres-kit.nix` (including whether the connection details it prints work).
- Services started by systemd user units under Hyprland (for example `easyeffects`), now that Home Manager's Hyprland module no longer exports the session variables.
- Why `users/features/git.nix` sets `GIT_ASKPASS` and `SSH_ASKPASS` to empty strings: the values come from the former `all-Feature` layout, which did not say why, and their effect was not tested (5 December 2026).
- Where the `'default'` cursor theme of the maintainer's GNOME account came from (see Verified, 10 December 2026), and whether the `cursor-theme = "Adwaita"` declared since then in `users/features/gnome-custom.nix` keeps the cursor right after a `home-manager switch` and a new session: only built, not activated.
- Serpantinum's colour generation for kitty and fastfetch. fastfetch's configuration is a read-only link managed by Home Manager.
- `path:` instead of `git+file:` for the `daily-driver` input: the reason (refusal for users who do not own the repository) was not tested. Against `path:`: its hash covers `.git` (see Verified, 10 December 2026), so any Git operation that writes there (a commit, a fetch, a branch, work in another working tree) breaks every user's flake, even when no tracked file changed. That `git+file:` would only hash the tracked files, and so avoid this, is an assumption that was not tried; it would also hide untracked files from the users.
- The behaviour of the GRUB installer described in [troubleshooting](troubleshooting.md#system) (copy before delete, menu written last) comes from memory, not from reading the code. The `/boot` repair with `nixos-enter`, and the backups with `dd` and `sfdisk`, have never been run.
- Hyprland's announcement of the Lua configuration (<https://hypr.land/news/26_lua/>) says the older hyprlang syntax stays supported for one or two releases starting with 0.55, then is dropped. This claim was not re-read when these pages were written.

## Known gaps

- **Some things are system-wide**, with no per-account opt-out: Steam, Lunar Client, LibreOffice, Flatpak, TCP port 25565, and the `docker` group for every account (equivalent to root). What an account's flake lists, on the other hand, it can drop line by line ([add software](../user/add-software.md)).
- **A feature added to a layout later does not reach existing accounts** (5 December 2026, by design): the layout is only read when an account is created, so each existing account adds the line to its own flake.
- **`users/features/curseforge.nix` is in no layout** (5 December 2026): the feature is unfinished. An account can still add its line.
- **Activating from the desktop can freeze it.** On a virtual machine a `switch` from inside the GNOME session ended on a black screen ([troubleshooting](troubleshooting.md#system)). Cause not established. On 7 December 2026 the `switch` of `add_user.sh`, run from inside the GNOME session of a virtual machine, did not freeze it, nor did the maintainer's own `nixos-rebuild switch` of 10 December 2026 (see Verified); two runs without a freeze do not show that the problem is gone.
- **A virtual machine installed from a NixOS 26.11 installer image did not start** (7 December 2026). After `install.sh` (the configuration is built on 26.05), it hung at boot with `rcu_preempt detected expedited stalls` messages. A 26.05 virtual machine hung the same way on 10 December 2026 with 4 virtual processors and started with 2 (see Verified), so going back from 26.11 to 26.05 is no longer the suspected cause. Whether the 26.11 machine starts with 2 virtual processors was not tried. Since 9 December 2026 `install.sh` stops on an installer newer than the configuration's release unless told to continue, and never records a `system.stateVersion` newer than that release.
- **Fan control.** No host imports `modules/cooling.nix` at the moment. Two fan shortcuts (`fanMinus10`, `fanPlus10`) are still bound for GNOME for every account by `users/features/base.nix`, the six others for the accounts that have `users/features/fan-shortcuts.nix`, and none under Hyprland; they call `fan_control.sh` from `modules/cooling.nix`, and what that script does at runtime was not checked.
- **Three optional modules are imported by no host.** `modules/cooling.nix`, `modules/corsair.nix` and `modules/virtualization.nix` are meant to be imported from a host's `default.nix` by a machine that needs them (the comment in `configuration.nix` now says so). `hosts/nixos/default.nix` imports only its hardware file and `users.nix`, and no `.nix` file of the repository references them (found on 5 December 2026, reading the files).
- **`add_user.sh` resets the owner of a whole home folder.** At the end it runs `chown -R <name>:users /home/<name>`, meant for a new account whose flake was created by root. When the account already existed on the system (the script then skips the creation), the same command changes the owner of every file in that home (found on 5 December 2026, reading the script; the script is unchanged).
- **`modules/cooling.nix` only applies its fan curve to a host named `nixos-victus`.** The only host is `nixos`, and the comment above the test mentions a `local.nix` that is not in the repository. The module is also imported by no host (see above). Found on 5 December 2026, reading the file.
- **Unreferenced or unresolved pieces of `conf/`** (found on 5 December 2026, reading the files and searching the repository): `systemOverrides` in `conf/shortcuts.list.nix` is read by no `.nix` or `.sh` file, nor, since the shortcuts moved into the features (5 December 2026), the empty group `adminApps`; `conf/micro/micro-nix.yaml` is referenced by no `.nix`, `.sh` or `.lua` file, so nothing installs it; `conf/kitty/kitty.conf` names the font `Departure Mono`, which no `.nix` file installs (only two Nerd Fonts are, in `hyprland-custom.nix`), and has an uncommented `include current-theme.conf` that nothing creates.
- **The `setup-*` scripts depend implicitly on a NixOS default.** They run `nano` (`scripts/setup_db.sh`, `setup_java.sh`, `setup_php.sh`, `setup_minecraft_server.sh`), which no `.nix` file of the repository installs: it comes from `programs.nano.enable`, which is `true` by default (checked with `nix eval` on 5 December 2026). The scripts would break if that setting were turned off. Since 10 December 2026 the system's `EDITOR` is also NixOS's default `nano`, which the first terminal falls back to when there is no `VISUAL` and no display.
- **`setupUserHomes` gives the whole `~/.config` of an account to that account.** When it creates an account's flake, it runs `chown -R <user>:users` on `/home/<user>/.config`, not only on the new directory (found on 5 December 2026, reading `configuration.nix`).
- **The Minecraft kit refers to files the repository does not contain** (found on 5 December 2026, reading the files and searching the repository). `templates/minecraft-server-start.sh` runs `./run.sh` and names `sleep_mode.sh` and a Discord bot (`!restart`) as the writers of `.sleep_stop` and `.auto_restart`; `templates/minecraft-server-kit.nix` installs `discordpy`; no file of the repository is a Discord bot, a `run.sh` or a `sleep_mode.sh`. Also, `scripts/setup_minecraft_server.sh` substitutes `# Using JDK .*` in the copied template, and the template has no such line.
- **Updating Serpantinum from v2.3.0 to v2.7.2 fails to build** (5 December 2026). The update from `e0c1d79` (v2.3.0) to `b927648` (v2.7.2) stops with a `hash mismatch` in `serpantinum-gamma-0.7.1-vendor`. The cause was not verified; the hypothesis is a hash not updated in the upstream package. The lock stays on `e0c1d79`. Moving to 2.7.x is a separate piece of work, since the remaps and overrides here were written against 2.3.0.
- **Accounts created before 9 December 2026 follow Serpantinum's `master`** when they update. Until then the template named no revision, so a new account took upstream's revision of that day: the virtual machine of 7 December 2026 got `21bb799`, which already has `ski`, where the maintainer's account is on `e0c1d79` (v2.3.0). The template now names `e0c1d79`; existing accounts keep their address until they change it.
- **A suspend workaround for one chipset** (`xhci-fix`, AMD A520, fixed PCI address) exists only in `hosts/nixos/default.nix`.
- **Old generations are deleted after 14 days** by a weekly garbage collection, which limits rollback ([troubleshooting](../user/troubleshooting.md#rollback-ladder)).
- **A French keyboard is built in** under Hyprland: `kb_layout = "fr"` and the AZERTY key codes of the workspaces are written in `users/features/hyprland-custom.nix`, with no setting for them.
- **No automatic screen lock.** This repository configures none, under Hyprland or GNOME. Serpantinum's own idle module is not configured here (its default behaviour has not been checked).
- **Six Serpantinum actions without a shortcut:** `settings`, `monitors`, `focustime`, `togglePerf`, `toggleDraw` and `toggleTimer`. `local.lua` can add them.
- **Adding another Quickshell theme** needs one more input in `users/templates/home-flake.nix` (existing accounts must add the line by hand), a feature file, and a choice in the layout.
- **Any change to `/etc/nixos`, committed or not, can break every user's flake until they update their pin.** `daily-driver` is a `path:` input: Nix locks a content hash of the whole directory, `.git` included (so a commit alone is a change), and a mismatch between that hash and what is now on disk makes building or activating the user flake (`home-manager build`/`switch`) fail with `NAR hash mismatch in input 'path:/etc/nixos'` ([troubleshooting](../user/troubleshooting.md#flakes-and-git)). `nix flake update daily-driver` in `~/.config/home-manager` is the fix, and is itself unaffected by the mismatch.
