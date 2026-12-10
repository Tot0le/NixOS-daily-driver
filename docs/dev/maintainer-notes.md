# Maintainer notes

*The only page written for one person: you, the maintainer. It holds what is specific to your machine and what is left to do, so that the other pages can stay about the project. Delete a line when it is done.*

## To do before merging `flake-migration` into `main`

1. **Squash the branch** into a few clean commits (a merge with `git merge --squash`, or an interactive rebase). The commit hashes you may have noted in other files will not survive it; the documentation cites none. The accounts' locks do name commits of this branch ([maintenance](maintenance.md#deliver-a-change-to-the-accounts)): after the merge, with `main` checked out in `/etc/nixos`, each account runs `nix flake update etc-nixos` when it chooses, which locks a commit of `main`.
2. **Exercise what the virtual machine test of 7 December 2026 left out:** the warnings of `install.sh` and its reboot offer ([status](status.md#not-verified)).
3. **Two commands could soften the cost of the copy** (a feature added to a layout later does not reach existing accounts): one that lists what a layout has beyond an account's flake, and one that rewrites an account's flake from a layout, with a `.bak` backup, which would also answer changing an account's layout.
4. **Add a "what's new" command** that prints the changes between the locked Serpantinum revision and upstream's `master` (the commands are in [updating](../user/updating.md#update-serpantinum)).
5. **Decide the open questions:**
   - an automatic lock under Hyprland (Serpantinum's idle interface limited to locking, or your own `hypridle` with `lock_cmd = "serpantinum lock"`);
   - what to do with the six actions without a shortcut ([status](status.md#known-gaps));
   - whether Serpantinum's colour generation should drive kitty and fastfetch;
   - what the fan shortcuts should call on the desktop, which does not import `modules/cooling.nix` (the laptop does since 10 December 2026).
6. **Choose a license for this repository.** The root has no `LICENSE` file. Serpantinum is inconsistent on its side: its `LICENSE.md` is the AGPL-3.0, while its Nix package metadata says MIT.
7. **`hosts/nixos/hardware-configuration.nix` and `hosts/nixos-victus/hardware-configuration.nix` are public**, UUIDs included. Decide whether that is acceptable.
8. **Work through the "Not verified" list** in [status](status.md#not-verified), and move each line you check to "Verified" with its date.

## Your machines

The desktop is `hosts/nixos`, the laptop `hosts/nixos-victus`; both are versioned, unlike any other machine's folder.

- **`/boot` (desktop).** Fixed and applied on 29 November 2026 ([status](status.md#verified)): `/boot` now lives on the root partition and the EFI partition is mounted at `/boot/efi`, so the small-ESP failure described in [troubleshooting](troubleshooting.md#system) no longer applies. What is left: delete the old GRUB installation kept on the EFI partition (`EFI/NixOS-boot`, `kernels/`, `grub/`), left there for now as a fallback.
- **Suspend (desktop).** Automatic suspend hard-locks the machine until it is powered off, because of the AMD A520 XHCI controller. Nothing in the repository disables it, so keep it off in your own settings: in Serpantinum's idle tab, if you enable it, keep the suspend action off and only the lock on.
- **Fan curve.** The laptop imports `modules/cooling.nix` since 10 December 2026, and you reported `nbfc_service` active there. The module applies the HP Victus curve (`hp-victus-custom.json`) only when the host name is exactly `nixos-victus`: keep that directory name. The desktop does not import it.
- **Firefox.** If a site renders a black page while a fresh profile works, "Refresh Firefox" in `about:support` fixed it once. It leaves an `Old Firefox Data` folder on the desktop with your old passwords and cookies: keep it until you are sure, then delete it.
- **Upstream fixes.** Your list of candidate pull requests is kept outside the repository (`01-pr-ideas.md`).
