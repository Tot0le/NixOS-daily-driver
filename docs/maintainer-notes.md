# Maintainer notes

*The only page written for one person: you, the maintainer. It holds what is specific to your machine and what is left to do, so that the other pages can stay about the project. Delete a line when it is done.*

## To do before merging `flake-migration` into `main`

1. **Squash the branch** into a few clean commits (a merge with `git merge --squash`, or an interactive rebase). The commit hashes you may have noted in other files will not survive it; the documentation cites none.
2. **Test the rewritten `install.sh` and `add_user.sh` on a virtual machine.** A new run of the installer on the virtual machine passed without the earlier blocking bug (`boot` does not touch the running session), but only GNOME on a new account was seen. Still to exercise: the `nixos-rebuild boot` version, reading `/etc/nixos.orig/configuration.nix` (the VM fell back to systemd-boot), `add_user.sh`, and a second account. Then move each line to "Verified" in [status](status.md).
3. **Implement the per-user opt-out (design decided, not written).** Today a layout is a fixed bundle that the flake loads in one block, and Nix cannot un-import a module, so Hyprland or one package cannot be dropped from a layout. The design: each account's flake lists its own features and applications, written at creation from the layout.

   ```nix
   modules = [
     serpantinum.homeManagerModules.default
     "${daily-driver}/users/features/base.nix"
     # Features: delete a line to drop one
     "${daily-driver}/users/features/gnome-custom.nix"
     "${daily-driver}/users/features/kitty-terminal.nix"
     "${daily-driver}/users/features/zsh-shell.nix"
     "${daily-driver}/users/features/hyprland-custom.nix"
     "${daily-driver}/users/features/kathara.nix"
     # Apps: delete a line to drop one, add any nixpkgs name
     ({ pkgs, ... }: { home.packages = with pkgs; [ gitkraken vscode obsidian pinta jdk21 dbeaver-bin ]; })
   ];
   ```

   Layouts then become starting lists, read once at creation. Work required, on a separate branch validated on a virtual machine before merging (it touches existing accounts, yours included, whose flake must be regenerated once):
   - split `all-Feature.nix` into a base feature (the content of `simple.nix`), a Git feature (identity and editor), a feature for the `setup-*` scripts, `copyGitToken` and `pick_color`, and the nixpkgs packages as a list of names; the `my.gnome.*` settings move into `gnome-custom.nix` as defaults;
   - rewrite `setupUserHomes` to build an account's flake from the two lists instead of `@LAYOUT@`;
   - update the template, the first-terminal hook and `install.sh` (the layout is still asked).

   Cost of the copy: a feature or application added to a layout later does not reach existing accounts, each adds the line itself. Two mitigations for after the MVP: a command that lists what the layout has beyond an account's flake, and one that regenerates the flake from a layout (with a `.bak` backup), which also answers changing an account's layout. Until then the layout in `hosts/<machine>/users.nix` is only used at creation.
4. **First-terminal choice.** Before downloading everything, the hook should print the path of the account's flake, invite the user to remove what is not needed (`micro ~/.config/home-manager/flake.nix`) and wait for Enter to install, or Ctrl+C to edit first (the hook runs again at the next terminal, since Home Manager is not installed yet). A checklist can replace this later.
5. **Move locale, time zone and keyboard into `hosts/<machine>/`.** `install.sh` copies them from the installer's configuration, `configuration.nix` stops fixing them, and your machine keeps its present values (`en_US.UTF-8` with French formats, `Europe/Paris`, `fr`) in `hosts/nixos/`.
6. **Rename the `daily-driver` input.** Its name is historical and misleading; it appears in `users/templates/home-flake.nix`, in every existing user flake (the line is never overwritten, so each account needs the change by hand), and in the docs.
7. **Add a "what's new" command** that prints the changes between the locked Serpantinum revision and upstream's `master` (the commands are in the [how-to](how-to.md#update-serpantinum)).
8. **Decide the open questions:**
   - an automatic lock under Hyprland (Serpantinum's idle interface limited to locking, or your own `hypridle` with `lock_cmd = "serpantinum lock"`);
   - what to do with the six actions without a shortcut ([status](status.md#known-gaps));
   - whether Serpantinum's colour generation should drive kitty and fastfetch;
   - whether `modules/cooling.nix` should be imported again by your host, and what the fan shortcuts should call.
9. **Choose a license for this repository.** The root has no `LICENSE` file. Serpantinum is inconsistent on its side: its `LICENSE.md` is the AGPL-3.0, while its Nix package metadata says MIT.
10. **`hosts/nixos/hardware-configuration.nix` is public**, UUIDs included. Decide whether that is acceptable.
11. **Work through the "Not verified" list** in [status](status.md#not-verified), and move each line you check to "Verified" with its date.

## Your machine

- **`/boot`.** The EFI system partition is 96 MB and shared with Windows, so `switch` fails and the system is only activated with `test`. The old kernel and initrd (6.18.42) are still in `/boot/kernels`. The durable fix and its preparation are in [troubleshooting](troubleshooting.md#system); what is specific to you is that the EFI partition is `/dev/nvme0n1p1` and the disk `/dev/nvme0n1`. About 23 GB of personal data must be copied separately before that session.
- **Suspend.** Automatic suspend hard-locks the machine until it is powered off, because of the AMD A520 XHCI controller. Nothing in the repository disables it, so keep it off in your own settings: in Serpantinum's idle tab, if you enable it, keep the suspend action off and only the lock on.
- **Fan curve.** `modules/cooling.nix` applies the HP Victus curve (`hp-victus-custom.json`) only when the host name is `nixos-victus`, and no host imports the module now. Your host is called `nixos`: if you want fan control back, import the module from `hosts/nixos/default.nix`, and check which package the build uses.
- **Firefox.** If a site renders a black page while a fresh profile works, "Refresh Firefox" in `about:support` fixed it once. It leaves an `Old Firefox Data` folder on the desktop with your old passwords and cookies: keep it until you are sure, then delete it.
- **Upstream fixes.** Your list of candidate pull requests is kept outside the repository (`01-pr-ideas.md`).
