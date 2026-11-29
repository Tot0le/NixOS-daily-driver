# Updating

*Before: [concepts](../dev/concepts.md). Everything here runs as your own user, without `sudo`.*

Run commands as they are, in the directory shown. A command that only builds changes nothing on the machine until you run a `switch`.

## Apply a change made in this repository

Your flake pins the contents of `/etc/nixos` in its own `flake.lock`, so after any change there, run in **your flake directory** (not in `/etc/nixos`):

```bash
cd ~/.config/home-manager
nix flake update daily-driver
home-manager switch --flake . -b bak
```

`daily-driver` is the input that points at `/etc/nixos`; the first command moves only that pin, so `nixpkgs` stays where it was. `-b bak` renames a file Home Manager would overwrite to `<name>.bak` instead of failing. Run from `/etc/nixos`, the first command fails with `daily-driver does not match any input`, because the system flake has no such input.

If the change touches the Hyprland configuration, run `hyprctl reload` afterwards.

## Check a change without applying it

Replace the last command with a build, and delete the link it leaves:

```bash
home-manager build --flake .
rm -f result
```

## Update Serpantinum

Nothing changes in your desktop until you update your pin, so new upstream shortcuts never arrive by surprise. The pin that matters is the one in **your** flake.

1. **Read what changed.** Use a clone of the upstream repository, only to read code: `git pull` there does not change what is installed. Set `clone` to its path:

   ```bash
   clone=<path to your clone of ilyamiro/serpantinum>
   old=$(jq -r '.nodes.serpantinum.locked.rev' ~/.config/home-manager/flake.lock)
   git -C "$clone" pull --ff-only
   git -C "$clone" log --oneline "$old"..origin/master | head -20
   git -C "$clone" diff "$old" origin/master -- CHANGELOG.md compositors/hyprland/config/keybinds.lua
   ```

   Look for shortcuts that appeared, moved or were renamed, and check that none of the keys listed in `conf/hyprland-shortcuts.nix` changed meaning. The build also fails by itself if a key you moved was renamed or removed upstream.

2. **Update the pin and only build:**

   ```bash
   cd ~/.config/home-manager
   nix flake update serpantinum
   home-manager build --flake .
   rm -f result
   ```

3. **Note your current generation** (see the [rollback ladder](../troubleshooting.md#rollback-ladder)), then apply from a session that is **not** the Hyprland session (a console with `Ctrl+Alt+F3`, or GNOME), because a faulty Lua configuration can leave Hyprland without shortcuts:

   ```bash
   home-manager switch --flake ~/.config/home-manager -b bak
   ```

4. **Log out and back in to Hyprland.** A running shell keeps the version it was started with, and a `serpantinum` command from a newer version may not find it. Then run `hyprctl configerrors`: it must print nothing.

To know which version is installed, read the store path: `readlink -f "$(command -v serpantinum)"` contains it. `serpantinum -V` is not reliable here, because it reads a state file written at first launch.

If upstream adds a module to `hyprland.lua`, nothing needs to change: the file is read from the pinned source, not retyped. A shortcut or settings target you use may be renamed in a release (`guide` became `settings` in v2.3.0), so test your own shortcuts by hand after an update.
