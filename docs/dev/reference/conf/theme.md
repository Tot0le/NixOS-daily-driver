# `conf/theme/`

*Back to the [reference index](../README.md). Folder page for `wallpaper.jpg`. Written from reading `users/features/gnome-custom.nix` and `users/templates/home-flake.nix`.*

## What it is for

The default desktop wallpaper: a single `.jpg` image of about 24 KB.

## Why it exists

`gnome-custom.nix` copies it into the account's home the first time, so that every account starts with a wallpaper it can replace without Nix.

## What it reads and what it produces

It is a binary file; it reads nothing. `gnome-custom.nix` refers to it as `defaultWallpaper` and, when activating an account, copies it to the path `my.gnome.wallpaper` names if there is no file there yet (with mode 644, creating the folder if needed). The same option sets the GNOME `picture-uri` and `picture-uri-dark`.

## Who depends on it

`gnome-custom.nix`, whose option `my.gnome.wallpaper` defaults to `~/Pictures/default_wallpaper.jpg`: every account that has the feature gets a copy of this image there, unless its flake sets the option to another path.

## How to change it safely

The path `conf/theme/wallpaper.jpg` is written in `gnome-custom.nix`; if the file is renamed, change that line. Accounts that already have `default_wallpaper.jpg` keep their copy, because the copy is made only when the target does not exist. The tutorial that `gnome-custom.nix` writes into `~/Pictures` says that replacing an account's own image under the same name is not seen by GNOME until logout, or a different file name.

## Known traps

- To use another image, the account adds `{ my.gnome.wallpaper = "<path>"; }` below the personal line of its flake, as the tutorial `~/Pictures/README-wallpaper.txt` written by `gnome-custom.nix` explains.
