# Maintainer notes

*The only page written for one person: you, the maintainer. It holds what is specific to your machine and what is left to do, so that the other pages can stay about the project. Delete a line when it is done.*

## To do before merging `flake-migration` into `main`

1. **Squash the branch** into a few clean commits (a merge with `git merge --squash`, or an interactive rebase). The commit hashes you may have noted in other files will not survive it; the documentation cites none.
2. **Test the rewritten `install.sh` and `add_user.sh` on a virtual machine.** A new run of the installer on the virtual machine passed without the earlier blocking bug (`boot` does not touch the running session), but only GNOME on a new account was seen. Still to exercise: the `nixos-rebuild boot` version, reading `/etc/nixos.orig/configuration.nix` (the VM fell back to systemd-boot), `add_user.sh`, and a second account. Then move each line to "Verified" in [status](status.md).
3. **Validate the per-user opt-out, then switch your own account to it.** The work is on the branch `feat/per-user-opt-out`, checked out in `~/dev/nixos-opt-out` so that `/etc/nixos` stays untouched until it is merged. Each account's flake now lists its features and applications one per line, written once from its layout ([concepts](concepts.md#layouts-and-features)); the first terminal shows where that file is and waits for Enter. In order:
   - the branch exists only locally: push it first (a VM install clones from GitHub, see [install](../user/install.md)), or copy the working tree onto the VM;
   - on a virtual machine, a fresh install of the branch with `all-Feature`; at that account's first terminal: the path is shown, Ctrl+C, remove the line of `hyprland-custom` and one application, open a new terminal, Enter, and check that both are absent;
   - then a `simple` account with `add_user.sh`, and its first terminal: its flake lists only `base.nix`;
   - merge the branch into `flake-migration`, and rebuild the system so that the new first-terminal question and layout checks are installed;
   - straight after, on your account: `/etc/nixos/tools/migrate-home-flake.sh` to see the change, then with `--apply` (it keeps `flake.nix.bak`); then, from `~/.config/home-manager`, `nix flake update daily-driver`, `home-manager build --flake .`, and only then `home-manager switch`. Between the merge and the migration your flake no longer builds ([updating](../user/updating.md#move-an-older-flake-to-one-line-per-feature)). Leave the `alice` test account as it is: its flake, if it has one, stops building like any older flake.

   Then move the matching lines of [status](status.md) to "Verified".
4. **After that, two commands could soften the cost of the copy** (a feature added to a layout later does not reach existing accounts): one that lists what a layout has beyond an account's flake, and one that rewrites an account's flake from a layout, with a `.bak` backup, which would also answer changing an account's layout.
5. **Rename the `daily-driver` input.** Its name is historical and misleading; it appears in `users/templates/home-flake.nix`, in every existing user flake (the line is never overwritten, so each account needs the change by hand), and in the docs.
6. **Add a "what's new" command** that prints the changes between the locked Serpantinum revision and upstream's `master` (the commands are in [updating](../user/updating.md#update-serpantinum)).
7. **Decide the open questions:**
   - an automatic lock under Hyprland (Serpantinum's idle interface limited to locking, or your own `hypridle` with `lock_cmd = "serpantinum lock"`);
   - what to do with the six actions without a shortcut ([status](status.md#known-gaps));
   - whether Serpantinum's colour generation should drive kitty and fastfetch;
   - whether `modules/cooling.nix` should be imported again by your host, and what the fan shortcuts should call.
8. **Choose a license for this repository.** The root has no `LICENSE` file. Serpantinum is inconsistent on its side: its `LICENSE.md` is the AGPL-3.0, while its Nix package metadata says MIT.
9. **`hosts/nixos/hardware-configuration.nix` is public**, UUIDs included. Decide whether that is acceptable.
10. **Work through the "Not verified" list** in [status](status.md#not-verified), and move each line you check to "Verified" with its date.

## Your machine

- **`/boot`.** Fixed and applied on 29 November 2026 ([status](status.md#verified)): `/boot` now lives on the root partition and the EFI partition is mounted at `/boot/efi`, so the small-ESP failure described in [troubleshooting](troubleshooting.md#system) no longer applies. What is left: delete the old GRUB installation kept on the EFI partition (`EFI/NixOS-boot`, `kernels/`, `grub/`), left there for now as a fallback.
- **Suspend.** Automatic suspend hard-locks the machine until it is powered off, because of the AMD A520 XHCI controller. Nothing in the repository disables it, so keep it off in your own settings: in Serpantinum's idle tab, if you enable it, keep the suspend action off and only the lock on.
- **Fan curve.** `modules/cooling.nix` applies the HP Victus curve (`hp-victus-custom.json`) only when the host name is `nixos-victus`, and no host imports the module now. Your host is called `nixos`: if you want fan control back, import the module from `hosts/nixos/default.nix`, and check which package the build uses.
- **Firefox.** If a site renders a black page while a fresh profile works, "Refresh Firefox" in `about:support` fixed it once. It leaves an `Old Firefox Data` folder on the desktop with your old passwords and cookies: keep it until you are sure, then delete it.
- **Upstream fixes.** Your list of candidate pull requests is kept outside the repository (`01-pr-ideas.md`).
